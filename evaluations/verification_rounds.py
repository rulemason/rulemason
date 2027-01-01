"""在仓库内离线核对已声明的测试轮次、失败首因和独立复跑记录。"""
from dataclasses import dataclass, field
from typing import Annotated, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def _identifier(value: str) -> str:
    # 不静默裁剪标识，避免两个用例在结果映射中合并。
    if not value or not value.isprintable() or value != value.strip() or value == "未存档":
        raise ValueError("缺少有效标识")
    return value


Id = Annotated[str, AfterValidator(_identifier)]


class _Row(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class _Named(_Row):
    id: Id


class _Plan(_Named):
    count: int = Field(ge=0)


class _Failure(_Row):
    case: Id
    reason: str = ""
    run: Id | None = None


class _Round(_Named):
    failures: list[_Failure]


class _Run(_Named):
    round_id: Id
    results: dict[Id, Literal["passed", "failed", "not_run"]]


class Trial(_Row):
    plan: list[_Plan]
    rounds: list[_Round]
    runs: list[_Run]


@dataclass
class RoundAudit:
    """数量只描述已提供的不同轮次与用例组合，缺口不为空时不能判作完整。"""

    counts: dict[str, int] = field(default_factory=dict)
    unique_cases: int = 0
    gaps: list[str] = field(default_factory=list)

    @property
    def occurrences(self) -> int:
        return sum(self.counts.values())


T = TypeVar("T", bound=_Named)


def _index(rows: list[T], label: str, gaps: list[str]) -> dict[str, T]:
    index = {}
    for row in rows:
        if row.id in index:
            gaps.append(f"{row.id}：{label}编号重复")
        else:
            index[row.id] = row
    return index


def _check_failure(round_id: str, row: _Failure, runs: dict[str, _Run], gaps: list[str]) -> None:
    key = f"{round_id}/{row.case}"
    reason = "".join(ch for ch in row.reason if ch.isprintable()).strip()
    if reason in ("", "未存档"):
        gaps.append(f"{key}：缺少首因")
    if row.run not in runs:
        gaps.append(f"{key}：缺少复跑")
        return
    run = runs[row.run]
    if run.round_id != round_id:
        gaps.append(f"{key}：复跑归属不符")
        return
    status = run.results.get(row.case)
    if status != "passed":
        labels = {None: "缺少用例结果", "failed": "复跑失败", "not_run": "复跑未执行"}
        gaps.append(f"{key}：{labels[status]}")


def audit_rounds(trial: Trial) -> RoundAudit:
    # 1. 单独核对计划和实际轮次，零失败也要有该轮记录。
    report = RoundAudit()
    gaps = report.gaps
    plan = _index(trial.plan, "计划", gaps)
    rounds = _index(trial.rounds, "轮次", gaps)
    runs = _index(trial.runs, "复跑", gaps)
    if not plan:
        gaps.append("没有声明轮次")
    for key in sorted(plan.keys() - rounds.keys()):
        gaps.append(f"{key}：缺少轮次")

    # 2. 同轮只计一次，仍检查每条证据，避免重复项遮住复跑失败。
    cases = set()
    for key, batch in rounds.items():
        seen = set()
        for row in batch.failures:
            if row.case in seen:
                gaps.append(f"{key}/{row.case}：同轮重复")
            seen.add(row.case)
            _check_failure(key, row, runs, gaps)
        cases.update(seen)
        report.counts[key] = len(seen)
        if key not in plan:
            gaps.append(f"{key}：未声明轮次")
        elif plan[key].count != len(seen):
            gaps.append(f"{key}：声明 {plan[key].count} 项，实际 {len(seen)} 项")
    report.unique_cases = len(cases)
    return report
