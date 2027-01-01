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


def _add_capability(change, body, name="pages/public-site"):
    path = change / "specs" / name / "spec.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body + "\n## ADDED Requirements\n\n### Requirement: demo\n", encoding="utf-8")
    return path


@pytest.mark.parametrize(("body", "reason"), [
    ("", "缺 Purpose"),
    ("## Purpose\nTODO " + "例" * 50, "Purpose 是占位"),
    ("## Purpose\n" + "例" * 49, "不足 50"),
    ("## Purpose example\n" + "例" * 50, "缺 Purpose"),
    ("<!--\n## Purpose\n" + "例" * 50 + "\n-->", "缺 Purpose"),
    ("~~~~md\n~~~\n## Purpose\n" + "例" * 50 + "\n~~~~", "缺 Purpose"),
    ("## Purpose\n```\n" + "例" * 50 + "\n```", "缺 Purpose"),
], ids=["missing", "todo", "short", "heading", "comment", "fence", "code-only"])
def test_preflight_new_purpose(capsys, body, reason):
    first = prepare("first")
    second = prepare("second")
    _add_capability(first, "## Purpose\n" + "例" * 50)
    path = _add_capability(second, body)
    before = path.read_bytes()
    out = invoke(capsys, 1, "archive-check", "--preflight", "first", "second")
    assert "first：通过" in out and "second" in out and reason in out
    assert "pages/public-site" in out and "PRIVATE" not in out
    assert first.exists() and path.read_bytes() == before and not Path("openspec/specs").exists()


def test_preflight_purpose_existing_and_new(capsys):
    old = prepare("old", legacy=True)
    _add_capability(old, "")
    _add_capability(Path("openspec"), "## Purpose\n原有说明")
    new = prepare("new")
    _add_capability(new, "## Purpose\n" + "例" * 50, "other/public-site")
    invoke(capsys, 0, "archive-check", "--preflight", "old", "new")


@pytest.mark.parametrize("node", ["specs", "specs/pages", "specs/pages/public-site/spec.md", "main"])
def test_preflight_purpose_link(capsys, node):
    change = prepare("one")
    _add_capability(change, "## Purpose\n" + "例" * 50)
    if node == "main":
        Path("openspec/specs").symlink_to((change / "specs").resolve(), target_is_directory=True)
    else:
        path = change / node
        target = path.rename("original")
        path.symlink_to(target.resolve(), target_is_directory=target.is_dir())
    assert "invalid" in invoke(capsys, 2, "archive-check", "--preflight", "one")


@pytest.mark.parametrize(("body", "reason"), [
    ("## Pur<!--x-->pose\n" + "例" * 50, "缺 Purpose"),
    ("~~~html\n<!--\n~~~", "缺 Purpose"),
    ("## Purpose\n" + "例" * 24 + "<!--x-->" + "例" * 25, "不足 50"),
], ids=["split-heading", "comment-in-code", "hidden-padding"])
def test_preflight_nested_prose(capsys, body, reason):
    _add_capability(Path("openspec"), "已有能力")
    _add_capability(prepare("one"), body, "other/public-site")
    out = invoke(capsys, 1, "archive-check", "--preflight", "one")
    assert reason in out and "other/public-site" in out


def test_preflight_existing_unreadable(capsys):
    _add_capability(Path("openspec"), "已有能力")
    _add_capability(prepare("one"), "").write_bytes(b"\xff")
    assert "invalid" in invoke(capsys, 2, "archive-check", "--preflight", "one")


def test_preflight_comment_as_heading_space(capsys):
    """OpenSpec 2.0 屏蔽标题间的注释后会沿用该用途。"""
    _add_capability(prepare("one"), "##<!--x-->Purpose\n" + "例" * 50)
    invoke(capsys, 0, "archive-check", "--preflight", "one")
