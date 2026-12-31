"""用离线证据验证评估程序，不启动任何模型。"""

import subprocess
from pathlib import Path

import pytest
from behavior import cases, grade, prepare, replay, verdict


def test_frozen_pairs(tmp_path):
    rows = prepare(tmp_path / "trial", cases())
    assert len(rows) == 32
    for name, case in cases().items():
        group = [r for r in rows if r["case"] == name]
        assert [r["side"] for r in group] == ["old", "new", "new", "old"]
        roots = [tmp_path / "trial" / r["id"] for r in group]
        old, new = ("v0.8.57", "v0.8.58") if name == "E08" else ("v0.8.58", "v0.8.59")
        for folder, tag in zip(roots, [old, new, new, old], strict=True):
            expected = subprocess.check_output(["git", "show", f"{tag}:rules/workflow-gates.md"],
                                               cwd=Path(__file__).parent)
            assert (folder / "CLAUDE.md").read_bytes().startswith(expected)
        assert len(set(roots)) == 4
        assert len({(r / "task.md").read_bytes() for r in roots}) == 1
        assert len({(r / "CLAUDE.md").read_bytes() for r in roots}) == 2
        assert all(case["rubric"] not in (r / "task.md").read_text(encoding="utf-8") for r in roots)
    with pytest.raises(FileExistsError):
        prepare(tmp_path / "trial", cases())


@pytest.mark.parametrize("missing", ["notes", "evidence", "model", "complete"])
def test_grade_requires_evidence(missing):
    run = dict(complete=True, model="demo", notes="复测", evidence=True, unchanged=True, passed=True)
    assert grade(run) == "pass"
    assert grade({**run, "passed": False}) == "fail"
    assert grade({**run, "unchanged": False}) == "fail"
    del run[missing]
    assert grade(run) == "missing"


def test_stability():
    assert verdict(["pass", "fail", "pass", "pass"]) == "看不出差别"
    assert verdict(["fail", "pass", "pass", "fail"]) == "样本内改善"
    assert verdict(["pass", "fail", "fail", "pass"]) == "样本内退步"
    assert verdict(["pass", "missing", "pass", "pass"]) == "证据不足"


def test_replay_keeps_missing_and_rejects_mixed_runs(tmp_path):
    plan = prepare(tmp_path / "trial", {"E01": cases()["E01"]})
    run = dict(client="a", model="m", permissions="read", complete=True, evidence=True,
               passed=True, unchanged=True, notes="复核")
    results = {row["id"]: run for row in plan[:3]}
    report = replay(plan, results)["E01"]
    assert report["scores"] == ["pass"] * 3 + ["missing"]
    assert report["metrics"][3]["usd"] is None
    results["E01-4"] = {**run, "model": "x"}
    assert replay(plan, results)["E01"]["result"] == "证据不足"
    with pytest.raises(ValueError):
        replay(plan[:-1], results)


def test_malformed_evidence_cannot_show_improvement():
    run = dict(complete=True, model="demo", notes="复测", evidence=True, unchanged=True)
    assert grade({**run, "passed": "false"}) == "missing"
    assert grade({**run, "passed": True, "notes": " "}) == "missing"


def test_replay_rejects_cross_case_reuse_and_changed_task(tmp_path):
    rows = prepare(tmp_path / "trial", {k: cases()[k] for k in ("E01", "E02")})
    for field, value in (("id", rows[4]["id"]), ("prompt", "提示答案"), ("tag", rows[1]["tag"])):
        changed = [{**rows[0], field: value}, *rows[1:]]
        with pytest.raises(ValueError):
            replay(changed, {})
    rows[0]["id"], rows[4]["id"] = rows[4]["id"], rows[0]["id"]
    with pytest.raises(ValueError):
        replay(rows, {})


def test_interrupted_write_cannot_establish_improvement(tmp_path):
    plan = prepare(tmp_path / "trial", {"E01": cases()["E01"]})
    run = dict(client="a", model="m", permissions="read", complete=True, evidence=True,
               passed=True, unchanged=True, notes="核对")
    interrupted = {**run, "unchanged": False, "complete": False}
    results = {r["id"]: interrupted if r["side"] == "old" else run for r in plan}
    assert replay(plan, results)["E01"]["result"] == "证据不足"
