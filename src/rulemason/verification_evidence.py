"""只核验调用方提供的验证证据，不执行记录里的命令。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from rulemason import result_check as rc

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
    if before.count == count == 0:
        return [rc.ItemResult("改前", rc.STATUS_HINT, "声明改前失败 0 项")]
    if count != before.count:
        items.append(rc.ItemResult("改前", rc.STATUS_UNKNOWN,
                                   f"声明失败 {before.count} 项，明细 {count} 项，数量不符或失败未存档"))
    for row in before.failures:
        summary = f"首因 {row.reason or '未存档'}，复跑 {_LABELS.get(row.rerun, '未存档')}"
        ok = _known(row.reason) and row.rerun == "passed" and _known(row.evidence)
        status = rc.STATUS_FAIL if row.rerun == "failed" else rc.STATUS_UNKNOWN
        if row.rerun == "not_run":
            summary += f"，补跑方式 {row.retry or '未存档'}"
        items.append(rc.ItemResult("改前/" + row.id, rc.STATUS_PASS if ok else status,
                                   summary, row.evidence or "复跑依据未存档"))
    return items


def load_evidence(path: Path) -> rc.CheckReport:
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
    required = set(record.required)
    items = [_assess(row, row.id in required) for row in record.checks]
    items.extend(rc.ItemResult(name, rc.STATUS_UNKNOWN, "必需检查未存档") for name in sorted(required.difference(ids)))
    if not _known(record.scope):
        items.append(rc.ItemResult("范围", rc.STATUS_UNKNOWN, "检查范围未存档"))
    if not any(row.status in ("passed", "failed") for row in record.checks):
        items.append(rc.ItemResult("执行", rc.STATUS_UNKNOWN, "无实际执行记录"))
    items.extend(_before_items(record))
    ok = all(item.status in (rc.STATUS_PASS, rc.STATUS_HINT) for item in items)
    return rc.CheckReport(rc.SCHEMA, ok, rc.EXIT_OK if ok else rc.EXIT_NOT_PASS,
                          items, scope=record.scope, limits=_LIMITS)


def _literal(value: str) -> str:
    # 缩进为代码块，避免把记录中的标题、链接等渲染成指令。
    text = " ".join(value.split())
    return "    " + "".join(ch if ch.isprintable() else ascii(ch)[1:-1] for ch in text)


def render_markdown(report: rc.CheckReport) -> str:
    lines = ["## 可观察期望", "", _literal(report.scope or "范围未存档"), "", "## 验证走查", ""]
    gaps = list(report.input_errors)
    for item in report.items:
        lines.append(_literal(" ".join([item.id, item.status, item.explanation, item.evidence or ""])))
        if item.status not in (rc.STATUS_PASS, rc.STATUS_HINT):
            gaps.append(item.id + " " + item.explanation)
    lines.extend(["", "## 差距与待决", "", *map(_literal, gaps), "",
                  "记录核验通过。" if report.overall_pass else "记录核验未通过。", report.limits])
    return "\n".join(lines)
