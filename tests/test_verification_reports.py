"""验证预设、最近归档和文字兼容模式的可观察结果。"""
import json

import pytest
from test_check import LATEST, _archived_change, bare, joined  # noqa: F401
from test_verification_evidence import check, sample

from rulemason import check as inspection


@pytest.fixture
def project(request):
    return request.getfixturevalue("joined")


KEY = "最近归档的检查点记录"
EMPTY = {"id": "tests", "status": "no_changes", "reason": "差异为空"}
REVIEW = {"id": "review", "status": "passed", "evidence": "审查完成"}


@pytest.mark.parametrize(("patch", "code", "result"), [
    ({}, 0, "passed"),
    ({"checks": [EMPTY]}, 1, "no_changes"),
    ({"checks": [EMPTY], "scope": ""}, 1, "incomplete"),
    ({"checks": [EMPTY], "required": ["tests", "build"]}, 1, "incomplete"),
    ({"checks": [EMPTY | {"reason": ""}]}, 1, "incomplete"),
    ({"checks": [EMPTY], "before": {"count": 2, "failures": []}}, 1, "incomplete"),
    ({"checks": [EMPTY | {"status": "not_applicable"}]}, 1, "incomplete"),
    ({"checks": [EMPTY | {"status": "failed"}]}, 1, "failed"),
    ({"checks": [EMPTY | {"status": "bogus"}]}, 2, "invalid"),
])
def test_outcome(tmp_path, capsys, patch, code, result):
    assert json.loads(check(tmp_path, capsys, sample() | patch, code))["outcome"] == result


def test_incomplete_counts(tmp_path, capsys):
    data = sample()
    data["required"].append("lint")
    data["checks"].extend([{"id": "build", "status": "passed"}, EMPTY | {"id": "diff"},
                           {"id": "web", "status": "not_applicable", "reason": "无前端"}])
    report = json.loads(check(tmp_path, capsys, data, 1))
    assert report["outcome"] == "incomplete"
    assert report["counts"] == dict(passed=1, failed=0, not_run=0, no_changes=1,
                                    not_applicable=1, unverified=1, missing=1)


def test_failure_first_preserves_skips(tmp_path, capsys):
    data = sample()
    data["checks"].append({"id": "api", "status": "not_run", "reason": "服务离线", "retry": "run api"})
    data["before"] = {"count": 2, "failures": [
        {"id": "api", "reason": "无响应", "rerun": "not_run", "retry": "run again"},
        {"id": "broken", "reason": "数量不符", "rerun": "failed", "evidence": "1 failed"}]}
    report = json.loads(check(tmp_path, capsys, data, 1))
    assert report["outcome"] == "failed"
    assert report["retry"] == [{"source": "checks", "id": "api", "retry": "run api"},
                               {"source": "before", "id": "api", "retry": "run again"}]
    assert report["counts"]["not_run"] == 1 and report["counts"]["failed"] == 0
    out = check(tmp_path, capsys, data, 1, markdown=True)
    assert out.index("改前/broken") < out.index("pytest 8 passed")
    for word in ("failed", "改前失败 2 项", "未执行 1", "服务离线", "run api", "run again", "数量不符"):
        assert word in out


def test_optional_skip_visible(tmp_path, capsys):
    data = sample()
    data["checks"].append({"id": "api", "status": "not_run", "reason": "离线", "retry": "test api"})
    report = json.loads(check(tmp_path, capsys, data, 0))
    assert report["outcome"] == "passed" and report["counts"]["not_run"] == 1
    assert "test api" in check(tmp_path, capsys, data, 0, markdown=True)


@pytest.mark.parametrize(("body", "expected"), [
    ("{", "invalid"), (b"\xff", "invalid"), ('{"outcome":"passed"}', "invalid"),
    (json.dumps(sample()), "review"),
    (json.dumps(sample() | {"checks": [REVIEW], "required": []}), "tests"),
    (json.dumps(sample() | {"checks": [EMPTY, REVIEW], "required": []}), "tests"),
    (json.dumps(sample() | {"checks": [EMPTY]}), "no_changes"),
    (json.dumps(sample() | {"checks": [EMPTY | {"status": "failed", "reason": "PRIVATE"}]}), "failed"),
    (json.dumps(sample() | {"before": {"count": 1, "failures": []}}), "incomplete"),
])
def test_structured_overrides_headings(project, body, expected):
    _archived_change(project, LATEST, "审查与测试全部通过")
    path = project / "openspec/changes/archive" / LATEST / "verification.json"
    path.write_bytes(body if isinstance(body, bytes) else body.encode())
    text, code = inspection.run(project, as_json=True)
    report = json.loads(text)
    assert code == 0 and report["next"]["code"] == "none"
    assert expected in " ".join(report["findings"][KEY]) and "PRIVATE" not in text


def test_structured_complete_and_missing_markdown(tmp_path):
    data = sample()
    data["checks"].append(REVIEW)
    (tmp_path / "verification.json").write_text(json.dumps(data))
    dated = [("2026-01-01", tmp_path)]
    assert "没有 verification.md" in inspection.gate_records(dated)[0]
    (tmp_path / "verification.md").write_text("汇报")
    assert inspection.gate_records(dated) == []


@pytest.mark.parametrize("kind", ["symlink", "directory"])
def test_unsafe_record(tmp_path, kind):
    (tmp_path / "verification.md").write_text("审查和测试通过")
    path = tmp_path / "verification.json"
    if kind == "symlink":
        path.symlink_to("missing")
    else:
        path.mkdir()
    assert "invalid" in " ".join(inspection.gate_records([("2026-01-01", tmp_path)]))


def test_legacy_counts(project):
    _archived_change(project, LATEST, "首轮审查。全量 943 项通过，无跳过。")
    report, nxt = inspection.collect(project)
    assert dict(report.findings)[KEY] == []
    assert "仅核对文字" in inspection.render(project, report, nxt)
    _archived_change(project, LATEST, "首轮审查。943 项通过。")
    assert "没有写到测试" in " ".join(dict(inspection.collect(project)[0].findings)[KEY])


def test_mixed_archive_keeps_legacy_limits(project):
    _archived_change(project, LATEST, "首轮审查。全量 943 项通过，无跳过。")
    other = "2026-11-01-second"
    _archived_change(project, other, "审查和测试通过")
    (project / "openspec/changes/archive" / other / "verification.json").write_text("{")
    text, code = inspection.run(project, as_json=False)
    assert code == 0 and other in text and "invalid" in text
    assert "仅核对文字" in text and f"{KEY}：一致" not in text
