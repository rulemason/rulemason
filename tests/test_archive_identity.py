"""同一份验证记录移动前后，命令行与巡检一致判断归属。"""
import json
from pathlib import Path

import pytest
from test_archive_preflight import invoke, prepare, record
from test_check import bare, joined  # noqa: F401

from rulemason import check

ARCHIVE = Path("openspec/changes/archive")


def archived(root, folder, data):
    parent = root / ARCHIVE / folder
    parent.mkdir(parents=True)
    (parent / "verification.md").write_text("测试和审查通过", encoding="utf-8")
    path = parent / "verification.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def result(capsys, path, code):
    return json.loads(invoke(capsys, code, "result-check", "--record", str(path),
                             "--preset", "archive-evidence", "--json"))


@pytest.mark.parametrize("name", ["feature", "2025-03-20-feature"])
def test_before_and_after(tmp_path, monkeypatch, capsys, name):
    monkeypatch.chdir(tmp_path)
    active = prepare(name)
    path = active / "verification.json"
    before = path.read_bytes()
    assert result(capsys, path, 0)["overall_pass"]
    ARCHIVE.mkdir()
    moved = active.rename(ARCHIVE / ("2026-01-31-" + name)) / path.name
    assert result(capsys, moved, 0)["overall_pass"]
    assert moved.read_bytes() == before


@pytest.mark.parametrize(("folder", "name", "code"), [
    ("2026-01-10-work", "2026-01-10-work", 0),
    ("2026-01-10-work", "other", 1),
    ("2026-01-10-2025-12-25-work", "work", 1),
    ("2026-02-30-work", "work", 1),
    ("2026-01-10-work", None, 1),
    ("2026-01-10-work", "work", 0),
])
def test_archive_name(tmp_path, capsys, folder, name, code):
    path = archived(tmp_path, folder, record(name))
    assert result(capsys, path, code)["overall_pass"] == (code == 0)
    findings = check.gate_records([("2026-01-10", path.parent)])
    assert bool(findings) == (code != 0)


@pytest.mark.parametrize("parent", ["openspec/changes", "other/archive", "changes/archive"])
def test_no_prefix_removal_elsewhere(tmp_path, capsys, parent):
    path = tmp_path / parent / "2026-01-10-work" / "verification.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(record("work")), encoding="utf-8")
    assert not result(capsys, path, 1)["overall_pass"]


def test_legacy_without_identity(tmp_path, capsys):
    data = record("old")
    del data["change"]
    data["required"] = ["tests"]
    path = archived(tmp_path, "2026-01-10-old", data)
    report = result(capsys, path, 0)
    assert "无法确认归属" in json.dumps(report, ensure_ascii=False)
    data["checks"].pop()
    path.write_text(json.dumps(data), encoding="utf-8")
    assert not result(capsys, path, 1)["overall_pass"]
    assert check.gate_records([("2026-01-10", path.parent)])


def test_mixed_inspection(request):
    root = request.getfixturevalue("joined")
    old = record("old")
    del old["change"]
    archived(root, "2026-11-01-old", old)
    archived(root, "2026-11-01-foreign", record("other"))
    archived(root, "2026-11-01-normal", record("normal"))
    optional = record("optional")
    optional["required"].pop()
    archived(root, "2026-11-01-optional", optional)
    md = root / ARCHIVE / "2026-11-01-text"
    md.mkdir()
    (md / "verification.md").write_text("review tests", encoding="utf-8")
    raw, code = check.run(root, as_json=True)
    data = json.loads(raw)
    assert code == 0 and data["next"]["code"] == "none"
    issues = " ".join(data["findings"][check.GATE_LABEL])
    assert "foreign：verification.json 变更名称与归档目录不符" in issues
    assert "optional：verification.json review 未声明" in issues and "normal" not in issues
    assert "无法确认归属" in raw and "仅核对文字" in raw and "PRIVATE" not in raw


def test_archive_link(tmp_path, capsys):
    path = archived(tmp_path, "2026-01-10-task", record("task"))
    original = path.rename(path.with_suffix(".saved"))
    path.symlink_to(original)
    assert result(capsys, path, 2)["outcome"] == "invalid"
    assert "invalid" in " ".join(check.gate_records([("2026-01-10", path.parent)]))


def test_bad_date_cannot_claim_legacy(tmp_path, capsys):
    data = record("task")
    del data["change"]
    path = archived(tmp_path, "2026-02-30-task", data)
    assert not result(capsys, path, 1)["overall_pass"]
    findings = check.gate_records(check.dated_archives(tmp_path, None))
    assert "变更名称" in " ".join(findings)


def test_declared_required_even_with_passing_results(tmp_path):
    data = record("work")
    data["required"].pop()
    path = archived(tmp_path, "2026-01-10-work", data)
    findings = check.gate_records([("2026-01-10", path.parent)])
    assert "review 未声明" in " ".join(findings)
