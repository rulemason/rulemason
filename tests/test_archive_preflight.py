"""从命令行核对整批归档之前的只读检查及旧记录。"""
import json
from pathlib import Path

import pytest

from rulemason.cli import main


def record(name):
    return {"schema": 1, "change": name, "scope": "src", "before": None, "required": ["tests", "review"],
            "checks": [{"id": key, "status": "passed", "evidence": "PRIVATE"} for key in ["tests", "review"]]}


def prepare(name, legacy=False):
    root = Path("openspec/changes") / name
    root.mkdir(parents=True)
    for file, value in {".openspec.yaml": "schema: spec-driven", "tasks.md": "- [x] ok",
                        "verification.md": "测试和审查通过"}.items():
        (root / file).write_text(value, encoding="utf-8")
    if not legacy:
        (root / "verification.json").write_text(json.dumps(record(name)), encoding="utf-8")
    return root


def invoke(capsys, code, *args):
    with pytest.raises(SystemExit) as exc:
        main(list(args))
    out, err = capsys.readouterr()
    assert exc.value.code == code, err
    return out


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize("kind", ["omit", "optional", "foreign", "absent", "rerun", "skip", "wrong_scope"])
def test_archive_preset(capsys, kind):
    path = prepare("demo") / "verification.json"
    data = record("demo")
    if kind in ("omit", "optional"):
        data["required"].pop()
        if kind == "omit":
            data["checks"].pop()
    elif kind == "foreign":
        data["change"] = "other"
    elif kind == "absent":
        del data["change"]
    elif kind == "rerun":
        data["checks"] = [row for row in data["checks"] if row["id"] != "tests"]
        data["before"] = {"count": 1, "failures": [{"id": "case", "reason": "wrong", "rerun": "failed"}]}
    elif kind == "skip":
        data["checks"][1].update(status="not_run", reason="offline", retry="retry")
    else:
        del data["scope"]
    path.write_text(json.dumps(data), encoding="utf-8")
    args = ["result-check", "--record", str(path), "--json", "--preset"]
    report = json.loads(invoke(capsys, 1, *args, "archive-evidence"))
    assert report["outcome"] == ("failed" if kind == "rerun" else "incomplete")
    if kind == "rerun":
        assert any(row["id"] == "tests" and "未存档" in row["explanation"] for row in report["items"])
        assert report["counts"]["missing"] == 1
    if kind in ("omit", "optional", "foreign", "absent"):
        assert json.loads(invoke(capsys, 0, *args, "verification-evidence"))["overall_pass"]


def test_batch(capsys):
    a = prepare("one", legacy=True)
    b = prepare("two")
    c = prepare("three")
    args = ["archive-check", "--preflight", "one", "two", "three"]
    out = invoke(capsys, 0, *args)
    assert "仅核对文字" in out and "PRIVATE" not in out
    assert "通过" in invoke(capsys, 0, "result-check", "--record", str(b / "verification.json"),
                          "--preset", "archive-evidence")
    (c / "verification.json").write_text('{"schema":1,"schema":1}', encoding="utf-8")
    (b / "tasks.md").write_text("- [ ] pending", encoding="utf-8")
    out = invoke(capsys, 2, *args)
    assert all(x in out for x in ("one", "two", "three", "invalid", "任务"))
    assert a.is_dir() and b.is_dir() and c.is_dir() and not (a.parent / "archive").exists()


@pytest.mark.parametrize("kind", ["tasks", "markdown", "no_review", "foreign", "fail", "empty", "blank"])
def test_batch_blocks(capsys, kind):
    root = prepare("one", legacy=kind == "no_review")
    if kind == "tasks":
        (root / "tasks.md").write_text("no tasks", encoding="utf-8")
    elif kind == "markdown":
        (root / "verification.md").unlink()
    elif kind == "blank":
        (root / "verification.md").write_text("  ", encoding="utf-8")
    elif kind == "no_review":
        (root / "verification.md").write_text("pytest passed", encoding="utf-8")
    else:
        data = record("other" if kind == "foreign" else "one")
        if kind == "fail":
            data["checks"][0].update(status="failed", reason="PRIVATE")
        if kind == "empty":
            data["checks"].clear()
        (root / "verification.json").write_text(json.dumps(data), encoding="utf-8")
    out = invoke(capsys, 1, "archive-check", "--preflight", "one")
    assert "PRIVATE" not in out and "one" in out


@pytest.mark.parametrize("file", ["verification.json", "verification.md", "tasks.md", ".openspec.yaml"])
def test_link_rejected(capsys, file):
    root = prepare("one")
    original = root / file
    original.rename(root / "actual")
    original.symlink_to("actual")
    assert "invalid" in invoke(capsys, 2, "archive-check", "--preflight", "one")


@pytest.mark.parametrize("name", ["..", "../one", "archive", "/tmp", "a\\b"])
def test_bad_name(capsys, name):
    assert "invalid" in invoke(capsys, 2, "archive-check", "--preflight", name)
