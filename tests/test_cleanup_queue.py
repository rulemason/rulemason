"""临时 Git 仓库里的真实队列排序、可见缺口与收尾推荐。"""
import os

import pytest
from conftest import commit, git, git_init, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark


@pytest.fixture
def project(tmp_path):
    git_init(tmp_path)
    return tmp_path


def complex_source(count, branches=10):
    body = "    if x:\n        return x\n" * branches
    return "".join(f"def check{i}(x):\n{body}    return 0\n" for i in range(count))


def test_real_priority_and_recompute(project):
    write(project, "hard/a.py", complex_source(9))
    write(project, "minor/a.py", "def f(x):\n    print(1)\n")
    write(project, "partial/view.ts", "export const x = 1")
    write(project, "dirty/a.py", complex_source(12))
    write(project, "tests/test_a.py", complex_source(15))
    commit(project)
    write(project, "dirty/note.txt", "untracked")
    args = ("queue", "--low", "hard", "--low", "partial")
    result = inspect(project, *args)
    assert result == inspect(project, *args)
    assert [row["path"] for row in result["queue"]] == ["hard", "partial", "minor", "dirty"]
    hard, missing, _, dirty = result["queue"]
    assert hard["over"] == 9 and missing["over"] is None and missing["gaps"]
    assert dirty["pending"] == ["dirty/note.txt"]
    assert result["tests"] == ["tests/test_a.py"]
    assert result["next"] == {"code": "cleanup", "path": "hard", "command": "/rulemason cleanup hard"}
    assert inspect(project, *args, "--after", "hard")["next"]["path"] == "partial"
    assert inspect(project, "queue", "--include-tests", "tests")["next"]["path"] == "tests"


def test_soft_then_lines_then_path(project):
    write(project, "a/a.py", "x=1\n")
    write(project, "b/a.py", "x=1\ny=2\n")
    write(project, "z/a.py", "print(1)\n")
    write(project, "c/a.py", "x=1\ny=2\n")
    commit(project)
    rows = inspect(project, "queue")["queue"]
    assert [row["path"] for row in rows] == ["z", "b", "c", "a"]
    assert rows[0]["soft"] == 1
    write(project, "unmeasured/a.py", "def broken(:")
    commit(project)
    rows = inspect(project, "queue")["queue"]
    assert [row["path"] for row in rows] == ["unmeasured", "b", "c", "a", "z"]


def test_threshold_partial_and_sample(project):
    write(project, "hard/a.py", complex_source(2))
    write(project, "hard/b.py", "def broken(:")
    write(project, "equal/a.py", complex_source(1, 9))
    write(project, "none/a.py", "x = 0")
    commit(project)
    report = inspect(project, "queue", "--low", "hard", "--low", "equal")
    assert [row["path"] for row in report["queue"]] == ["hard", "none"]
    row = report["queue"][0]
    assert row["over"] == 2 and row["lowerBound"] and row["gaps"]
    assert [row["path"] for row in report["skipped"]] == ["equal"]


def test_paths_and_dirty(project):
    write(project, "x y/z.py", "x=1")
    write(project, "x y/cases/z.py", complex_source(1))
    write(project, "x y/test_api.py", complex_source(2))
    commit(project)
    args = ("queue", "--tests", "x y/cases", "--production", "x y/test_api.py", "x y")
    result = inspect(project, *args)
    assert result["queue"][0]["over"] == 2 and result["tests"] == ["x y/cases/z.py"]
    assert result["next"]["command"] == "/rulemason cleanup x y"
    write(project, "x y/z.py", "x=2")
    git(project, "add", "x y/z.py")
    write(project, "x y/z.py", "x=1")
    info = inspect(project, *args, "--low", "x y")["next"]
    assert info == {"code": "commit", "path": "x y", "paths": ["x y/z.py"]}


def test_history_and_later_additions(project):
    write(project, "lib/first.py", "x=1")
    write(project, "lib/later.py", "x=2")
    commit(project, 'refactor(cleanup): lib\n\nCleanup-Deferred: ["lib/later.py", "hold"]')
    result = inspect(project, "queue")
    assert result["next"]["code"] == "none" and result["completed"] == ["lib/first.py"]
    assert result["deferred"][0]["reasons"] == ["hold"]
    write(project, "lib/new.py", complex_source(1))
    assert inspect(project, "queue")["next"]["paths"] == ["lib/new.py"]
    commit(project)
    assert inspect(project, "queue")["queue"][0]["files"] == ["lib/new.py"]


def test_links_and_deletion(project):
    write(project, "ok/a.py", "x=1")
    write(project, "gone/x.py", "x=2")
    (project / "ok/link.py").symlink_to("a.py")
    commit(project)
    git(project, "rm", "gone/x.py")
    result = inspect(project, "queue")
    assert result["queue"][0]["over"] is None and result["queue"][0]["gaps"]
    assert result["queue"][1]["pending"] == ["gone/x.py"]


def test_rename_and_finish(project):
    write(project, "old/original.py", "x=1")
    write(project, "still/a.py", "x=2")
    commit(project)
    git(project, "mv", "old", "new")
    result = inspect(project, "queue", "--after", "new", "--low", "still")
    assert result["next"]["path"] == "still" and result["excluded"] == ["new/original.py"]
    assert result["queue"][1]["pending"] == ["old/original.py"]
    assert inspect(project, "queue", "new")["next"]["paths"] == ["new/original.py"]


def test_copies_and_soft_exemptions(project):
    write(project, ".agents/skills/rulemason/cleanup-report.mjs", "let x = 1")
    write(project, ".rulemason/a.py", "x=1")
    write(project, "a/main.py", "print(1)  # noqa: T201")
    commit(project)
    rows = inspect(project, "queue")["queue"]
    assert [row["path"] for row in rows] == ["a"]
    assert rows[0]["soft"] == 0


def test_frontend_probe(project):
    write(project, "web/api.js", "function f(x) { " + "if(x) return 1; " * 15 + "}")
    commit(project)
    assert inspect(project, "queue")["queue"][0]["over"] is None
    row = inspect(project, "queue", "--frontend")["queue"][0]
    if row["gaps"] and row["gaps"][0]["reason"] == "缺少 ESLint" and not os.environ.get("RULEMASON_CI_ESLINT"):
        pytest.skip("需要本地 ESLint")
    assert row["over"] == 1 and not row["gaps"]


@pytest.mark.parametrize("args", [("../else",), ("a", "a/b"), ("--after", "../other"), ("--bogus",)])
def test_invalid_scope(project, args):
    write(project, "a/b/a.py", "x=1")
    commit(project)
    inspect(project, "queue", *args, fail=True)


def test_missing_lines_preserve_known_order(project):
    write(project, "a/short.py", "x=1\n")
    write(project, "b/long.py", "x=1\ny=2\n")
    write(project, "d/view.js", "let x=1")
    (project / "c").mkdir()
    (project / "c/link.py").symlink_to("../a/short.py")
    commit(project)
    rows = inspect(project, "queue")["queue"]
    assert [(r["path"], r["lines"]) for r in rows] == [("d", 1), ("c", None), ("b", 2), ("a", 1)]


def test_deferred_test_keeps_commit(project):
    write(project, "app/test_one.py", "x=1")
    commit(project, 'refactor(cleanup): app\n\nCleanup-Deferred: ["app/test_one.py", "later"]')
    result = inspect(project, "queue")
    assert result["tests"] == ["app/test_one.py"] and not result["queue"]
    record, = result["deferred"]
    assert record["path"] == "app/test_one.py" and record["reasons"] == ["later"]
    assert record["records"] == [{"commit": git(project, "rev-parse", "HEAD").strip(), "reasons": ["later"]}]


def test_invalid_soft_config_keeps_hard_result(project):
    write(project, "ruff.toml", "broken = [")
    write(project, "app/main.py", complex_source(2))
    commit(project)
    row, = inspect(project, "queue")["queue"]
    assert row["over"] == 2 and not row["lowerBound"] and not row["gaps"]
    assert row["soft"] is None and row["softGaps"][0]["file"] == "app/main.py"
    assert "Ruff" in row["softGaps"][0]["reason"]
