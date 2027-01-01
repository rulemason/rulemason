"""只核验调用方提供的验证证据，不执行记录里的命令。"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from rulemason import result_check as rc

ARCHIVE_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-")
LEGACY_IDENTITY = "旧归档未声明 change，无法确认归属"
_LIMITS = "只核对记录完整性和一致性，未执行命令，无法证明记录真实。"
_LABELS = {"passed": "通过", "failed": "失败", "not_run": "未执行",
           "not_applicable": "不适用", "no_changes": "无检查对象"}
_Name = Annotated[str, StringConstraints(min_length=1)]


class _Row(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True, hide_input_in_errors=True)


class _Check(_Row):
    id: _Name
    status: Literal["passed", "failed", "not_run", "not_applicable", "no_changes"]
    evidence: str = ""
    reason: str = ""
    retry: str = ""


class _Failure(_Row):
    id: _Name
    reason: str = ""
    rerun: Literal["passed", "failed", "not_run"] | None = None
    evidence: str = ""
    retry: str = ""


class _Before(_Row):
    count: int = Field(ge=0)
    failures: list[_Failure]


class _Record(_Row):
    version: int = Field(alias="schema", ge=1, le=1)
    change: _Name | None = None
    required: list[_Name]
    scope: str = ""
    checks: list[_Check]
    before: _Before | None = None


def _unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("记录字段重复")
    return obj


def _known(value: str) -> bool:
    visible = "".join(ch for ch in value if ch.isprintable()).strip()
    return visible not in ("", "未存档")


def _assess(row: _Check, required: bool) -> rc.ItemResult:
    state = row.status
    details = ["必需" if required else "可选", _LABELS[state]]
    missing = []
    if state == "passed" and not _known(row.evidence):
        missing.append("依据")
    if state != "passed":
        if _known(row.reason):
            details.append(row.reason)
        else:
            missing.append("原因")
    if state == "not_run":
        if _known(row.retry):
            details.append("补跑方式 " + row.retry)
        else:
            missing.append("补跑方式")
    if missing:
        details.append("、".join(missing) + "未存档")
    if state == "failed":
        status = rc.STATUS_FAIL
    elif missing or (required and state != "passed"):
        status = rc.STATUS_UNKNOWN
    else:
        status = rc.STATUS_PASS if state == "passed" else rc.STATUS_HINT
    return rc.ItemResult(row.id, status, "，".join(details), row.evidence or None)


def _before_items(record: _Record) -> list[rc.ItemResult]:
    before = record.before
    if "before" not in record.model_fields_set:
        return [rc.ItemResult("改前", rc.STATUS_UNKNOWN, "测试先行记录未存档")]
    if before is None:
        return [rc.ItemResult("改前", rc.STATUS_HINT, "声明未采用测试先行")]
    items = []
    count = len(before.failures)
    if count != before.count:
        items.append(rc.ItemResult("改前", rc.STATUS_UNKNOWN,
                                   f"声明失败 {before.count} 项，明细 {count} 项，数量不符或失败未存档"))
    else:
        items.append(rc.ItemResult("改前", rc.STATUS_HINT, f"声明改前失败 {count} 项"))
    for row in before.failures:
        summary = f"首因 {row.reason or '未存档'}，复跑 {_LABELS.get(row.rerun, '未存档')}"
        ok = _known(row.reason) and row.rerun == "passed" and _known(row.evidence)
        status = rc.STATUS_FAIL if row.rerun == "failed" else rc.STATUS_UNKNOWN
        if row.rerun == "not_run":
            summary += f"，补跑方式 {row.retry or '未存档'}"
        items.append(rc.ItemResult("改前/" + row.id, rc.STATUS_PASS if ok else status,
                                   summary, row.evidence or "复跑依据未存档"))
    return items


@dataclass
class VerificationReport(rc.CheckReport):
    outcome: str = "invalid"
    legacy_identity: bool = False
    identity_mismatch: bool = False
    undeclared: tuple[str, ...] = ()
    counts: dict[str, int] = field(default_factory=dict)
    retry: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return super().to_dict() | {"outcome": self.outcome, "counts": self.counts, "retry": self.retry}


def _outcome(record: _Record, items: list[rc.ItemResult], missing: set[str],
             before: list[rc.ItemResult]) -> str:
    if any(item.status == rc.STATUS_FAIL for item in items):
        return "failed"
    if all(item.status in (rc.STATUS_PASS, rc.STATUS_HINT) for item in items):
        return "passed"
    if (record.checks and not missing and _known(record.scope)
            and all(row.status == "no_changes" and _known(row.reason) for row in record.checks)
            and all(item.status in (rc.STATUS_PASS, rc.STATUS_HINT) for item in before)):
        return "no_changes"
    return "incomplete"


def _retry_steps(record: _Record) -> list[dict[str, str]]:
    checks = (row for row in record.checks if row.status == "not_run")
    failures = record.before.failures if record.before else []
    reruns = (row for row in failures if row.rerun == "not_run")
    return [{"source": source, "id": row.id, "retry": row.retry if _known(row.retry) else "未存档"}
            for source, rows in (("checks", checks), ("before", reruns)) for row in rows]


def _read_record(path: Path) -> _Record:
    try:
        record = _Record.model_validate(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys))
    except RecursionError as exc:
        raise ValueError("验证记录嵌套过深") from exc
    except ValidationError as exc:
        raise ValueError("验证记录格式错误，请核对 schema、字段和状态") from exc
    ids = [row.id for row in record.checks]
    failures = [row.id for row in record.before.failures] if record.before else []
    for group in (record.required, ids, failures):
        if len(group) != len(set(group)):
            raise ValueError("同一清单内的标识重复")
    return record


def in_archive(directory: Path) -> bool:
    return directory.absolute().parent.parts[-3:] == ("openspec", "changes", "archive")


def _archived_name(directory: Path) -> str | None:
    """仅识别标准归档路径，保留名称本身的日期，不递归去前缀。"""
    if not in_archive(directory):
        return None
    match = ARCHIVE_NAME.match(directory.name)
    if not match:
        return None
    try:
        date.fromisoformat(match[1])
    except ValueError:
        return None
    return directory.name[match.end():] or None


def _archive_identity(directory: Path, record: _Record) -> tuple[bool, bool]:
    """返回旧格式和归属不符两种状态。显式空值不能享受旧格式兼容。"""
    original = _archived_name(directory)
    if "change" not in record.model_fields_set and original is not None:
        return True, False
    return False, record.change is None or record.change not in (directory.name, original)


def load_evidence(path: Path, *, archive: bool = False) -> VerificationReport:
    if archive and (not path.is_file() or path.resolve() != path.absolute()):
        raise ValueError("归档记录路径无效")
    record = _read_record(path)
    required = set(record.required)
    archive_gaps = []
    legacy = mismatch = False
    undeclared = []
    if archive:
        legacy, mismatch = _archive_identity(path.absolute().parent, record)
        if mismatch:
            archive_gaps.append(rc.ItemResult("change", rc.STATUS_UNKNOWN, "变更名称缺失或与所在目录不符"))
        for key in ("tests", "review"):
            if not legacy and key not in required:
                undeclared.append(key)
                archive_gaps.append(rc.ItemResult(key, rc.STATUS_UNKNOWN, "归档必需项未声明"))
            required.add(key)
    missing = required.difference(row.id for row in record.checks)
    items = [_assess(row, row.id in required) for row in record.checks]
    counts = dict.fromkeys(_LABELS, 0)
    counts.update(unverified=0, missing=len(missing))
    for row, item in zip(record.checks, items, strict=True):
        unverified = row.status == "passed" and item.status != rc.STATUS_PASS
        counts["unverified" if unverified else row.status] += 1
    items.extend(rc.ItemResult(name, rc.STATUS_UNKNOWN, "必需检查未存档") for name in sorted(missing))
    if not _known(record.scope):
        items.append(rc.ItemResult("范围", rc.STATUS_UNKNOWN, "检查范围未存档"))
    if not any(row.status in ("passed", "failed") for row in record.checks):
        items.append(rc.ItemResult("执行", rc.STATUS_UNKNOWN, "无实际执行记录"))
    before = _before_items(record)
    items.extend(before)
    items.extend(archive_gaps)
    # 旧记录缺少新要求的检查时仍不通过，但保留原始空比较结论。
    outcome = _outcome(record, items, missing.intersection(record.required) if legacy else missing, before)
    if archive_gaps and outcome == "no_changes":
        outcome = "incomplete"
    ok = outcome == "passed"
    return VerificationReport(rc.SCHEMA, ok, rc.EXIT_OK if ok else rc.EXIT_NOT_PASS,
                              items, scope=record.scope, limits=_LIMITS + (LEGACY_IDENTITY if legacy else ""),
                              legacy_identity=legacy, identity_mismatch=mismatch, undeclared=tuple(undeclared),
                              outcome=outcome, counts=counts, retry=_retry_steps(record))


def _literal(value: str) -> str:
    # 缩进为代码块，避免把记录中的标题、链接等渲染成指令。
    text = " ".join(value.split())
    return "    " + "".join(ch if ch.isprintable() else ascii(ch)[1:-1] for ch in text)


def render_markdown(report: VerificationReport) -> str:
    lines = ["## 可观察期望", "", _literal(report.scope or "范围未存档"), "", "## 验证走查", ""]
    lines.extend([f"核验结论 `{report.outcome}`", ""])
    if report.counts:
        names = _LABELS | {"unverified": "通过缺证", "missing": "必需项缺失"}
        lines.extend(["本次检查" + "，".join(f"{name} {report.counts[key]}" for key, name in names.items()), ""])
    gaps = list(report.input_errors)
    for item in sorted(report.items, key=lambda item: item.status != rc.STATUS_FAIL):
        lines.append(_literal(" ".join([item.id, item.status, item.explanation, item.evidence or ""])))
        if item.status not in (rc.STATUS_PASS, rc.STATUS_HINT):
            gaps.append(item.id + " " + item.explanation)
    if report.retry:
        lines.extend(["", "### 补跑方式", ""])
        lines.extend(_literal(f"{row['source']}/{row['id']} {row['retry']}") for row in report.retry)
    lines.extend(["", "## 差距与待决", "", *map(_literal, gaps), "",
                  "记录核验通过。" if report.overall_pass else "记录核验未通过。", report.limits])
    return "\n".join(lines)
