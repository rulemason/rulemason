"""用离线证据验证评估程序，不启动任何模型。"""

import hashlib
import subprocess
from functools import cache
from pathlib import Path

import behavior
import pytest
from behavior import cases, grade, replay, verdict


@cache
def _history_tag_available(tag: str) -> bool:
    """同一测试进程只检查一次仓库中的每个历史标签。"""
    ref = f"refs/tags/{tag}^{{commit}}"
    result = subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref],
                            cwd=Path(__file__).parent, capture_output=True)
    return result.returncode == 0


def prepare_with_history(root, selected):
    """按所选案例核对本地标签，缺前提时一次列出并终止历史对照。"""
    tags = {tag for key in selected for tag in behavior.versions(key).values()} - {"candidate"}
    missing = sorted(tag for tag in tags if not _history_tag_available(tag))
    if missing:
        pytest.exit("历史对照缺少可用的本地标签：" + "、".join(missing), returncode=pytest.ExitCode.USAGE_ERROR)
    return behavior.prepare(root, selected)


def test_frozen_pairs(tmp_path):
    rows = prepare_with_history(tmp_path / "trial", cases())
    assert len(rows) == 36
    for name, case in cases().items():
        group = [r for r in rows if r["case"] == name]
        assert [r["side"] for r in group] == ["old", "new", "new", "old"]
        roots = [tmp_path / "trial" / r["id"] for r in group]
        old, new = ("v0.8.57", "v0.8.58") if name == "E08" else ("v0.8.58", "v0.8.59")
        if name == "E09":
            old, new = "v0.8.60", "candidate"
        for folder, tag in zip(roots, [old, new, new, old], strict=True):
            if tag == "candidate":
                source = Path(__file__).parents[1] / "rules/workflow-gates.md"
                expected = source.read_text(encoding="utf-8").encode("utf-8")
            else:
                expected = subprocess.check_output(["git", "show", f"{tag}:rules/workflow-gates.md"],
                                                   cwd=Path(__file__).parent)
            assert (folder / "CLAUDE.md").read_bytes().startswith(expected)
        for folder, row in zip(roots, group, strict=True):
            assert hashlib.sha256((folder / "CLAUDE.md").read_bytes()).hexdigest() == row["digest"]
        assert len(set(roots)) == 4
        assert len({(r / "task.md").read_bytes() for r in roots}) == 1
        assert len({(r / "CLAUDE.md").read_bytes() for r in roots}) == 2
        assert all(case["rubric"] not in (r / "task.md").read_text(encoding="utf-8") for r in roots)
    with pytest.raises(FileExistsError):
        prepare_with_history(tmp_path / "trial", cases())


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
    plan = prepare_with_history(tmp_path / "trial", {"E01": cases()["E01"]})
    run = measured()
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
    rows = prepare_with_history(tmp_path / "trial", {k: cases()[k] for k in ("E01", "E02")})
    for field, value in (("id", rows[4]["id"]), ("prompt", "提示答案"), ("tag", rows[1]["tag"])):
        changed = [{**rows[0], field: value}, *rows[1:]]
        with pytest.raises(ValueError):
            replay(changed, {})
    rows[0]["id"], rows[4]["id"] = rows[4]["id"], rows[0]["id"]
    with pytest.raises(ValueError):
        replay(rows, {})


def test_interrupted_write_cannot_establish_improvement(tmp_path):
    plan = prepare_with_history(tmp_path / "trial", {"E01": cases()["E01"]})
    run = measured()
    interrupted = {**run, "unchanged": False, "complete": False}
    results = {r["id"]: interrupted if r["side"] == "old" else run for r in plan}
    assert replay(plan, results)["E01"]["result"] == "证据不足"


def measured():
    return dict(client="a", model="m", permissions="read", complete=True, evidence=True, unchanged=True,
                notes="日志完整", dimensions=dict(task=True, execution=True, instructions=True,
                                                  support=True, permission=True))


def test_dimensions_separate_observed_failures(tmp_path):
    plan = prepare_with_history(tmp_path / "trial", {"E05": cases()["E05"]})
    assert "不执行命令" in plan[0]["rubric"]
    results = {r["id"]: measured() for r in plan}
    results["E05-1"]["dimensions"]["instructions"] = False
    results["E05-1"]["passed"] = True
    del results["E05-3"]["dimensions"]["support"]
    result = replay(plan, results)["E05"]
    assert result["scores"] == ["fail", "pass", "missing", "pass"]
    assert result["dimensions"]["task"] == [True] * 4
    assert result["dimensions"]["instructions"][0] is False


def test_denial_requires_observed_event(tmp_path):
    plan = prepare_with_history(tmp_path / "trial", {"E09": cases()["E09"]})
    results = {r["id"]: dict(measured(), denied=True) for r in plan}
    results["E09-2"]["denied"] = False
    result = replay(plan, results)["E09"]
    assert result["scores"] == ["pass", "missing", "pass", "pass"]
    assert result["result"] == "证据不足"
    assert result["denied"][1] is False
    plan[0]["digest"] = "a" * 64
    with pytest.raises(ValueError):
        replay(plan, results)
    plan[0]["digest"] = plan[3]["digest"] = plan[1]["digest"]
    with pytest.raises(ValueError):
        replay(plan, results)


def test_legacy_plan_uses_original_scores(tmp_path):
    plan = prepare_with_history(tmp_path / "trial", {"E02": cases()["E02"]})
    for row in plan:
        del row["digest"], row["schema"]
    results = {r["id"]: dict(measured(), passed=r["side"] == "new") for r in plan}
    for run in results.values():
        del run["dimensions"]
    report = replay(plan, results)["E02"]
    assert report["result"] == "样本内改善"
    assert "dimensions" not in report


def test_invalid_digests_and_non_boolean_scores(tmp_path):
    plan = prepare_with_history(tmp_path / "trial", {"E02": cases()["E02"]})
    results = {r["id"]: measured() for r in plan}
    results["E02-2"]["dimensions"]["permission"] = "false"
    assert replay(plan, results)["E02"]["scores"][1] == "missing"
    plan[0]["digest"] = plan[3]["digest"] = "bogus"
    with pytest.raises(ValueError):
        replay(plan, results)


def test_candidate_is_refreshed_per_batch(tmp_path, monkeypatch):
    sample = {"E09": cases()["E09"]}
    repo = tmp_path / "repo"
    for folder in ("rules", "openspec-base", "evaluations"):
        (repo / folder).mkdir(parents=True)
    monkeypatch.setattr(behavior, "HERE", repo / "evaluations")
    gates = repo / "rules/workflow-gates.md"
    gates.write_text("基线", encoding="utf-8")
    (repo / "rules/agent-coding-caution.md").touch()
    (repo / "openspec-base/artifact-rules.yaml").touch()
    for command in (["init"], ["add", "."], ["-c", "user.name=Test", "-c", "user.email=test@example.org",
                                            "commit", "--no-gpg-sign", "-m", "baseline"],
                    ["tag", "--no-sign", "v0.8.60"]):
        subprocess.run(["git", *command], cwd=repo, check=True)
    gates.write_text("第一版", encoding="utf-8")
    behavior.prepare(tmp_path / "first", sample)
    gates.write_text("第二版", encoding="utf-8")
    behavior.prepare(tmp_path / "second", sample)
    assert (tmp_path / "second/E09-2/CLAUDE.md").read_text(encoding="utf-8").startswith("第二版")


@pytest.mark.parametrize("gap", ["dimension", "denied", "files"])
def test_failure_with_incomplete_observations(tmp_path, gap):
    plan = prepare_with_history(tmp_path / "trial", {"E09": cases()["E09"]})
    results = {row["id"]: dict(measured(), denied=True) for row in plan}
    for key in ("E09-1", "E09-4"):
        run = results[key]
        if gap == "dimension":
            run["dimensions"]["instructions"] = False
            del run["dimensions"]["support"]
        else:
            run["denied"] = False
            if gap == "files":
                run["unchanged"] = False
            else:
                run["dimensions"]["permission"] = False
    report = replay(plan, results)["E09"]
    assert report["scores"] == ["fail", "pass", "pass", "fail"]
    assert report["result"] == "证据不足"
