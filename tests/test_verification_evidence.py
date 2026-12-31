"""从真实 CLI 入口核对验证记录、缺失证据和旧版标题预设。"""
import json
import re
from pathlib import Path

import pytest

from rulemason.cli import main


def sample():
    return {"schema": 1, "scope": "base..HEAD", "required": ["tests"], "before": None,
            "checks": [{"id": "tests", "status": "passed", "evidence": "pytest 8 passed"}]}


def check(tmp_path, capsys, data, code, *, markdown=False):
    path = tmp_path / "record.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    args = ["result-check", "--record", str(path), "--preset", "verification-evidence"]
    with pytest.raises(SystemExit) as exc:
        main(args if markdown else [*args, "--json"])
    out, err = capsys.readouterr()
    assert exc.value.code == code, err
    if markdown:
        return out
    report = json.loads(out)
    assert report["exit_code"] == code and report["overall_pass"] == (code == 0)
    return out


def test_complete_and_markdown(tmp_path, capsys):
    record = sample()
    record["checks"].extend([
        {"id": "web", "status": "not_applicable", "reason": "没有界面"},
        {"id": "diff", "status": "no_changes", "reason": "没有改动"},
    ])
    check(tmp_path, capsys, record, 0)
    out = check(tmp_path, capsys, record, 0, markdown=True)
    for word in ("## 验证走查", "## 差距与待决", "base..HEAD", "不适用", "无检查对象", "pytest 8 passed"):
        assert word in out


@pytest.mark.parametrize(("status", "detail"), [
    ("failed", {"reason": "断言失败"}), ("not_run", {"reason": "缺少服务", "retry": "启动服务后运行 pytest"}),
    ("not_applicable", {"reason": "无前端"}), ("no_changes", {"reason": "差异为空"}), ("passed", {}),
    ("passed", {"evidence": "未存档"}),
])
def test_no_false_pass(tmp_path, capsys, status, detail):
    data = sample()
    data["checks"] = [{"id": "tests", "status": status, **detail}]
    data["checks"].append({"id": "other", "status": "passed", "evidence": "ok"})
    assert "tests" in check(tmp_path, capsys, data, 1)


def test_optional_missing_method_and_missing_required(tmp_path, capsys):
    data = sample()
    data["required"].append("lint")
    data["checks"].append({"id": "db", "status": "not_run"})
    out = check(tmp_path, capsys, data, 1)
    assert "lint" in out and "原因" in out and "补跑" in out
    data["checks"][-1].update(reason="无服务", retry="启动服务后再试")
    data["required"].remove("lint")
    assert "未执行" in check(tmp_path, capsys, data, 0)


def test_no_actual_execution(tmp_path, capsys):
    data = sample()
    data.update(required=[], checks=[{"id": "diff", "status": "no_changes", "reason": "空"}])
    assert "无检查对象" in check(tmp_path, capsys, data, 1)


def test_before_count_and_retest(tmp_path, capsys):
    data = sample()
    rows = [{"id": str(i), "reason": "预期拒绝却通过", "rerun": "passed", "evidence": "复跑通过"} for i in range(3)]
    data["before"] = {"count": 5, "failures": rows}
    out = check(tmp_path, capsys, data, 1)
    assert "5" in out and "3" in out and "未存档" in out
    data["before"]["count"] = 3
    assert "预期拒绝却通过" in check(tmp_path, capsys, data, 0, markdown=True)
    rows[0]["rerun"] = "failed"
    check(tmp_path, capsys, data, 1)
    del rows[0]["rerun"]
    assert "复跑" in check(tmp_path, capsys, data, 1)
    rows[0]["rerun"] = "passed"
    rows[2]["id"] = "0"
    check(tmp_path, capsys, data, 2)


@pytest.mark.parametrize("patch", [{"schema": 2}, {"schema": True}, {"checks": "passed"},
                                   {"required": ["tests", "tests"]}, {"checks": sample()["checks"] * 2}])
def test_bad_shape(tmp_path, capsys, patch):
    check(tmp_path, capsys, sample() | patch, 2)


@pytest.mark.parametrize("field", ["scope", "before"])
def test_omitted_scope_and_before(tmp_path, capsys, field):
    data = sample()
    del data[field]
    out = check(tmp_path, capsys, data, 1)
    assert "未存档" in out and ("范围" if field == "scope" else "改前") in out


@pytest.mark.parametrize(("name", "count"), [
    ("inspect-ci-execution-steps", 10), ("verify-cleanup-history-and-counts", 13),
    ("compare-archive-requirement-warnings", 12),
])
def test_archived_headings_are_not_evidence(tmp_path, capsys, name, count):
    root = Path(__file__).resolve().parents[1]
    file = root / f"openspec/changes/archive/2026-12-31-{name}/verification.md"
    assert re.search(rf"{count} (?:项失败|个反例失败)", file.read_text(encoding="utf-8"))
    with pytest.raises(SystemExit) as exc:
        main(["result-check", "--file", str(file), "--preset", "verification-walkthrough.strict"])
    assert exc.value.code == 0
    capsys.readouterr()
    data = sample()
    data["before"] = {"count": count, "failures": []}
    assert "未存档" in check(tmp_path, capsys, data, 1)


def test_deep_input(tmp_path, capsys):
    path = tmp_path / "deep.json"
    path.write_text("[" * 30000 + "]" * 30000, encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(["result-check", "--record", str(path), "--preset", "verification-evidence", "--json"])
    assert exc.value.code == 2
    assert json.loads(capsys.readouterr().out)["input_errors"]


def test_terminal_controls(tmp_path, capsys):
    data = sample()
    data["checks"][0]["evidence"] = "pytest\x1b[2J"
    assert "\x1b" not in check(tmp_path, capsys, data, 0, markdown=True)


@pytest.mark.parametrize("field", ["reason", "evidence"])
def test_missing_rerun_details(tmp_path, capsys, field):
    row = {"id": "one", "reason": "原结果错误", "rerun": "passed", "evidence": "1 passed"}
    del row[field]
    assert "未存档" in check(tmp_path, capsys, sample() | {"before": {"count": 1, "failures": [row]}}, 1)


@pytest.mark.parametrize("field", ["scope", "evidence", "reason", "retry"])
def test_invisible_content_is_missing(tmp_path, capsys, field):
    data = sample()
    data["checks"].append({"id": "more", "status": "not_run", "reason": "offline", "retry": "rerun"})
    row = data if field == "scope" else data["checks"][int(field != "evidence")]
    row[field] = " \u200b\x00\ufeff "
    assert "未存档" in check(tmp_path, capsys, data, 1)


def test_explicit_zero_before_failures(tmp_path, capsys):
    data = sample() | {"before": {"count": 0, "failures": []}}
    assert "改前失败 0 项" in check(tmp_path, capsys, data, 0)
    data["before"]["count"] = 1
    assert "未存档" in check(tmp_path, capsys, data, 1)
