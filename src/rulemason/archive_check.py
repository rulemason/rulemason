"""对照两次主规格严格校验，只诊断，不归档、不巡检。"""
from __future__ import annotations

import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from rulemason.shared import sha256_file, sha256_text

Text = Annotated[str, Field(pattern=r"\S")]
Digest = Annotated[str, Field(pattern="^[0-9a-f]{64}$")]


class _Model(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, hide_input_in_errors=True)


class Issue(_Model):
    level: Literal["ERROR", "WARNING", "INFO"]
    path: Text
    message: Text


class Item(_Model):
    id: Text
    type: Literal["spec"]
    valid: bool
    issues: list[Issue]


class Totals(_Model):
    items: int
    passed: int
    failed: int


class Summary(_Model):
    totals: Totals
    byType: dict[str, Totals]


class Location(_Model):
    path: Text


class Report(_Model):
    version: Literal["1.0"]
    root: Location
    items: list[Item]
    summary: Summary


class Requirement(_Model):
    name: Text
    text: Text


class SpecDetail(_Model):
    id: Text
    requirementCount: int
    requirements: list[Requirement]


class Evidence(_Model):
    title: Digest
    body: Digest
    length: int = Field(gt=500)
    unique: bool


_LONG = ("Requirement text is very long (>500 characters). Move examples and edge cases into scenarios, "
         "or split it into separate requirements that each state one behavior.")


def _length_issues(item: Item) -> list[Issue]:
    return [i for i in item.issues if i.level == "WARNING" and i.message == _LONG
            and re.fullmatch(r"requirements\[[0-9]+\]", i.path)]


class Snapshot(_Model):
    format: Literal["archive-check-1", "archive-check-2"]
    evidence: dict[str, dict[str, Evidence]] | None = None
    project: Digest
    tool: Text
    files: dict[Text, Digest]
    items: list[Item]

    def exit_code(self) -> int:
        """严格通过返回 0，有失败返回 1。覆盖不全或状态矛盾时拒绝比较。"""
        if not self.files or len(self.items) != len(self.files) or {i.id for i in self.items} != self.files.keys():
            raise ValueError("主规格缺测或重复")
        for item in self.items:
            blocking = any(issue.level in ("ERROR", "WARNING") for issue in item.issues)
            if item.valid == blocking:
                raise ValueError("严格校验状态与问题级别矛盾")
        self._check_evidence()
        return int(any(not i.valid for i in self.items))

    def _check_evidence(self) -> None:
        if (self.format == "archive-check-1") != (self.evidence is None):
            raise ValueError("基线格式与要求证据不符")
        if not self.evidence:
            return
        if self.evidence.keys() - self.files.keys():
            raise ValueError("要求证据含未知规格")
        for item in self.items:
            if item.id not in self.evidence:
                continue
            rows = self.evidence[item.id]
            if not rows or Counter(i.path for i in _length_issues(item)) != Counter(rows.keys()):
                raise ValueError("要求证据与警告位置不符")
            titles = Counter(row.title for row in rows.values())
            if any(row.unique and titles[row.title] != 1 for row in rows.values()):
                raise ValueError("要求名称的唯一性矛盾")

    def diagnostics(self) -> Counter[tuple[str, Issue]]:
        return Counter((item.id, issue) for item in self.items for issue in item.issues)


def _inventory(root: Path) -> dict[str, str]:
    base = root / "openspec/specs"
    if base.parent.is_symlink() or base.is_symlink():
        raise ValueError("主规格目录不能是符号链接")
    files = {}
    for folder in base.iterdir():
        if folder.is_symlink():
            raise ValueError("规格目录不能是符号链接")
        if not folder.is_dir():
            continue
        spec = folder / "spec.md"
        if spec.is_symlink() or not spec.is_file():
            raise ValueError("缺少普通规格文件")
        files[folder.name] = sha256_file(spec)
    return files


def _openspec(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["openspec", *args], cwd=root, capture_output=True, encoding="utf-8",
                          stdin=subprocess.DEVNULL, timeout=60, check=False)


def _measure(root: Path, item: Item) -> dict[str, Evidence]:
    # 仅信任本机解析出的同一规格。普通诊断和非标准标识无需再启动进程。
    issues = _length_issues(item)
    if not issues or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", item.id):
        return {}
    result = _openspec(root, "show", item.id, "--type", "spec", "--json", "--no-scenarios")
    if result.returncode:
        return {}
    try:
        detail = SpecDetail.model_validate_json(result.stdout)
    except ValueError:
        return {}
    if detail.id != item.id or detail.requirementCount != len(detail.requirements):
        return {}

    # OpenSpec 的 text.length 以 UTF-16 代码单元计，正文由解析器剔除场景等内容。
    counts = Counter(row.name for row in detail.requirements)
    rows = {}
    for index, row in enumerate(detail.requirements):
        length = len(row.text.encode("utf-16-le")) // 2
        if length > 500:
            rows[f"requirements[{index}]"] = Evidence(
                title=sha256_text(row.name), body=sha256_text(row.text), length=length, unique=counts[row.name] == 1,
            )
    return rows if Counter(i.path for i in issues) == Counter(rows.keys()) else {}


def _capture(root: Path) -> Snapshot:
    # 1. 校验前后确认扫描范围和内容稳定。
    files = _inventory(root)
    version = _openspec(root, "--version")
    if version.returncode or not version.stdout.strip():
        raise ValueError("无法读取 OpenSpec 版本")
    result = _openspec(root, "validate", "--specs", "--strict", "--json")
    report = Report.model_validate_json(result.stdout)
    location = Path(report.root.path)
    if not location.is_absolute() or not location.samefile(root) or files != _inventory(root):
        raise ValueError("校验项目不符或校验期间主规格发生变化")

    # 2. 不单凭退出码或汇总推断严格校验是否完成。
    snapshot = Snapshot(format="archive-check-2", evidence={}, project=sha256_text(str(root)),
                        tool=version.stdout.strip(), files=files, items=report.items)
    failed = sum(not item.valid for item in report.items)
    totals = Totals(items=len(files), passed=len(files) - failed, failed=failed)
    if report.summary.totals != totals or report.summary.byType != {"spec": totals}:
        raise ValueError("校验汇总与明细不符")
    if result.returncode != snapshot.exit_code():
        raise ValueError("校验退出码与明细不符")
    evidence = {item.id: rows for item in report.items if (rows := _measure(root, item))}
    if any(_length_issues(item) for item in report.items) and files != _inventory(root):
        raise ValueError("读取要求期间主规格发生变化")
    return snapshot.model_copy(update={"evidence": evidence})


Counts = Counter[tuple[str, Issue]]


def _trend(old: Evidence, new: Evidence) -> str:
    if old.body == new.body and old.length == new.length:
        return "已有"
    if old.body == new.body or old.length == new.length:
        return "无法确认"
    return "恶化" if new.length > old.length else "改善，仍超标"


def _uncertain(left: list[Issue], right: list[Issue]) -> list[Issue]:
    # 当前位置优先展示。补列多出的旧警告时先去掉两侧重合的位置，不能由此推断身份。
    missing = max(0, len(left) - len(right))
    unmatched = Counter(left) - Counter(right)
    return right + list(unmatched.elements())[:missing]


def _match_lengths(name: str, previous: dict[Issue, Evidence], current: dict[Issue, Evidence],
                   groups: dict[str, Counts], notes: dict[tuple[str, str, Issue], str]) -> None:
    # 标题在任一侧重复时，两侧都不按位置配对。
    ambiguous = {e.title for e in (*previous.values(), *current.values()) if not e.unique}
    for title in sorted(ambiguous):
        left = [i for i, e in previous.items() if e.title == title]
        right = [i for i, e in current.items() if e.title == title]
        groups["无法确认"].update((name, issue) for issue in _uncertain(left, right))
    pending = {e.title: (issue, e) for issue, e in previous.items() if e.title not in ambiguous}
    for issue, row in current.items():
        if row.title in ambiguous:
            continue
        prior = pending.pop(row.title, None)
        if prior is None:
            label = "新增"
        else:
            _, old = prior
            label = _trend(old, row)
            notes[label, name, issue] = f"（{old.length} → {row.length}）"
        groups[label][name, issue] += 1
    for issue, _ in pending.values():
        groups["已消失"][name, issue] += 1


def _compare_lengths(before: Snapshot, after: Snapshot, old: Counts, new: Counts,
                     groups: dict[str, Counts]) -> dict[tuple[str, str, Issue], str]:
    notes = {}
    if before.evidence is None or after.evidence is None:
        return notes
    original = {item.id: item for item in before.items}
    for item in after.items:
        name = item.id
        prior = original.get(name)
        left = _length_issues(prior) if prior else []
        right = _length_issues(item)
        if not left and not right:
            continue
        for issue in left:
            del old[name, issue]
        for issue in right:
            del new[name, issue]

        # 主报告有错误或辅助定位不可靠时，不用消失的下标证明警告已解决。
        a, b = before.evidence.get(name, {}), after.evidence.get(name, {})
        errors = any(i.level == "ERROR" for source in (prior, item) if source for i in source.issues)
        if errors or (left and not a) or (right and not b):
            groups["无法确认"].update((name, issue) for issue in _uncertain(left, right))
            continue
        _match_lengths(name, {i: a[i.path] for i in left}, {i: b[i.path] for i in right}, groups, notes)
    return notes


def _compare(before: Snapshot, after: Snapshot) -> str:
    # 1. 删除整个规格不能证明该规格的问题已修复。
    before.exit_code()
    if before.project != after.project or before.tool != after.tool:
        raise ValueError("项目或 OpenSpec 版本与基线不符")
    if before.files.keys() - after.files.keys():
        raise ValueError("缺少基线中的主规格")

    # 2. 先比较能定位的长度警告，其余诊断仍按原位置逐个抵消。
    old, new = before.diagnostics(), after.diagnostics()
    groups = {key: Counter() for key in ("新增", "无法确认", "已有", "已消失", "恶化", "改善，仍超标")}
    notes = _compare_lengths(before, after, old, new, groups)
    groups["新增"].update(new - old)
    groups["已消失"].update(old - new)
    for (name, issue), count in (old & new).items():
        label = "已有" if before.files[name] == after.files[name] else "无法确认"
        groups[label][name, issue] = count

    # 3. 每条诊断独占一行，转义消息内的换行与控制字符。
    lines = ["，".join(f"{label} {entries.total()}" for label, entries in groups.items())]
    for label, entries in groups.items():
        for (name, issue), count in entries.items():
            detail = json.dumps([name, issue.path, issue.level, issue.message], ensure_ascii=False)
            note = notes.get((label, name, issue), "")
            lines.append(f"{label} ×{count} {detail}{note}")
    return "\n".join(lines)


def _create_baseline(root: Path, save: Path) -> int:
    """校验结束后核对父目录身份，返回独占新建的文件描述符。"""
    parent = Path(os.path.realpath(save.parent, strict=True))
    identity = parent.stat()
    if any(folder.samefile(root) for folder in (parent, *parent.parents)):
        raise ValueError("基线必须是项目外的新文件")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if os.open not in os.supports_dir_fd:
        # 不支持目录描述符的平台只用已解析的绝对路径。
        return os.open(parent / save.name, flags, 0o600)
    directory = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        if not os.path.samestat(identity, os.fstat(directory)):
            raise ValueError("保存目录已改变")
        return os.open(save.name, flags, 0o600, dir_fd=directory)
    finally:
        os.close(directory)


def run(root: Path, save: Path | None, compare: Path | None) -> tuple[str, int]:
    """返回诊断和严格退出状态。输入与工具错误交给命令行报告。"""
    # 1. 校验有旧问题也可保存有效记录，退出码保持失败。
    current = _capture(root)
    if save is not None:
        with os.fdopen(_create_baseline(root, save), "w", encoding="utf-8") as out:
            out.write(current.model_dump_json())
        report = f"基线已保存，记录 {current.diagnostics().total()} 项问题"
    else:
        if compare is None or compare.is_symlink() or not compare.is_file():
            raise ValueError("需要普通基线文件")
        report = _compare(Snapshot.model_validate_json(compare.read_bytes()), current)

    # 2. 诊断只补充问题来源，不改严格校验结果。
    code = current.exit_code()
    status = "严格校验失败，停止" if code else "严格校验通过"
    return f"{status}\n{report}", code
