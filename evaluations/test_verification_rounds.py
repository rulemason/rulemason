"""用隔离记录复核补测的归属、缺项和计数。"""
import pytest
from pydantic import ValidationError


def audit(data):
    from verification_rounds import Trial, audit_rounds

    return audit_rounds(Trial.model_validate(data))


@pytest.fixture
def sample():
    return {
        "plan": [{"id": "initial", "count": 1}, {"id": "review", "count": 1}],
        "rounds": [
            {"id": "initial", "failures": [{"case": "cart", "reason": "少一项", "run": "A"}]},
            {"id": "review", "failures": [{"case": "cart", "reason": "多一项", "run": "B"}]},
        ],
        "runs": [
            {"id": "A", "round_id": "initial", "results": {"cart": "passed"}},
            {"id": "B", "round_id": "review", "results": {"cart": "passed"}},
        ],
    }


def test_repeat_across_rounds(sample):
    sample["runs"].reverse()
    report = audit(sample)
    assert not report.gaps
    assert report.counts == {"initial": 1, "review": 1}
    assert (report.occurrences, report.unique_cases) == (2, 1)


def test_distinct_cases_in_shared_run(sample):
    sample["plan"][0]["count"] = 2
    sample["rounds"][0]["failures"].append({"case": "index", "reason": "空页", "run": "A"})
    sample["runs"][0]["results"]["index"] = "passed"
    report = audit(sample)
    assert not report.gaps and report.occurrences == 3 and report.unique_cases == 2


def test_wrong_run_for_same_case(sample):
    sample["rounds"][0]["failures"][0]["run"] = "B"
    assert "initial/cart：复跑归属不符" in audit(sample).gaps


@pytest.mark.parametrize("run,reason", [
    ({"cart": "failed"}, "复跑失败"), ({"other": "passed"}, "缺少用例结果"),
    ({"cart": "not_run"}, "复跑未执行"),
])
def test_rerun_status(sample, run, reason):
    sample["runs"][0]["results"] = run
    assert f"initial/cart：{reason}" in audit(sample).gaps


def test_duplicate_does_not_fill_count(sample):
    sample["plan"][0]["count"] = 2
    sample["rounds"][0]["failures"] *= 2
    report = audit(sample)
    assert report.occurrences == 2 and report.unique_cases == 1
    assert "initial/cart：同轮重复" in report.gaps
    assert "initial：声明 2 项，实际 1 项" in report.gaps


def test_missing_round_and_missing_proof(sample):
    sample["rounds"].pop()
    sample["runs"].clear()
    sample["rounds"][0]["failures"][0]["reason"] = "未存档"
    gaps = audit(sample).gaps
    assert "review：缺少轮次" in gaps and "initial/cart：缺少首因" in gaps
    assert "initial/cart：缺少复跑" in gaps


@pytest.mark.parametrize("key", ["plan", "rounds", "runs"])
def test_duplicate_ids(sample, key):
    sample[key].append(sample[key][0])
    assert any("编号重复" in gap for gap in audit(sample).gaps)


def test_zero_must_be_declared(sample):
    sample["plan"].append({"id": "empty", "count": 0})
    assert "empty：缺少轮次" in audit(sample).gaps
    sample["rounds"].append({"id": "empty", "failures": []})
    assert not audit(sample).gaps
    sample["plan"].pop()
    assert "empty：未声明轮次" in audit(sample).gaps


def test_no_plan():
    assert audit({"plan": [], "rounds": [], "runs": []}).gaps


@pytest.mark.parametrize("count", [True, -1, "1"])
def test_invalid_count(sample, count):
    sample["plan"][0]["count"] = count
    with pytest.raises(ValidationError):
        audit(sample)
