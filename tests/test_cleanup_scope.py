"""从只读清理队列到真实快照和拟稿的范围约束。"""
import pytest
from conftest import commit, git, git_init, write
from test_cleanup_draft import draft, setup_draft
from test_cleanup_evidence import packet as packet
from test_cleanup_evidence import save_packet
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


def review(result, path):
    action = result["next"]
    assert action["code"] == "review" and action["path"] == path
    assert action["reason"] and "command" not in action


def test_root_to_draft(repo, packet):
    root = inspect(repo, "queue", ".")
    assert root == inspect(repo, "queue")
    action = root["next"]
    assert action == {"code": "cleanup", "path": "src", "command": "/rulemason cleanup src"}
    fields = setup_draft(repo, packet)
    report = draft(repo, packet, fields, scope=action["path"])
    assert report["message"].splitlines()[0] == "refactor(cleanup): src"


@pytest.mark.parametrize("file", ["入口 文件.py", ".hidden/one.py"])
def test_top_level(tmp_path, file):
    git_init(tmp_path)
    write(tmp_path, file, "pass")
    commit(tmp_path)
    action = inspect(tmp_path, "queue", ".")["next"]
    assert action["code"] == "cleanup" and action["path"] == file.split("/")[0]


@pytest.mark.parametrize("scope", [".", "src", ".hidden"])
def test_overlapping_root(repo, scope):
    inspect(repo, "queue", ".", scope, fail=True)


def test_invalid_module_in_plan(repo, packet):
    root, plan, runs = packet
    plan["scope"] = r"src\child"
    save_packet(root, plan, runs)
    for mode in ("snapshot", "evidence"):
        inspect(repo, mode, root, fail=True)
    inspect(repo, "queue", plan["scope"], fail=True)


def test_derived_scope_must_be_valid(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "bad /x.py", "x=1")
    commit(tmp_path)
    inspect(tmp_path, "queue", fail=True)


@pytest.mark.parametrize("args", [("missing",), ("src", "missing"), ("src-v2",), ("src", "src-v2")])
def test_incomplete_scope(repo, args):
    result = inspect(repo, "queue", *args)
    target = "missing" if "missing" in args else "src-v2"
    review(result, target)
    item = next(row for row in result["coverage"] if row["path"] == target)
    assert item["scanned"] == item["unsupported"] == int(target == "src-v2")
    assert item["supported"] == 0


def test_mixed_scope_and_low(repo):
    result = inspect(repo, "queue", "src")
    row, = result["coverage"]
    assert (row["scanned"], row["supported"], row["unsupported"]) == (2, 1, 1)
    assert result["next"]["code"] == "cleanup" and result["next"]["path"] == "src"
    low = inspect(repo, "queue", "src", "--low", "src")
    review(low, "src")
    assert low["skipped"][0]["path"] == "src"


def test_copies_and_tests(tmp_path):
    git_init(tmp_path)
    write(tmp_path, ".rulemason/tool.py", "pass")
    write(tmp_path, "tests/test_a.py", "pass")
    commit(tmp_path)
    report = inspect(tmp_path, "queue")
    item, = report["coverage"]
    assert item["copies"] == item["supported"] == 1
    assert report["tests"] == ["tests/test_a.py"] and report["next"] == {"code": "none"}
    assert inspect(tmp_path, "queue", "--include-tests")["next"]["code"] == "cleanup"


@pytest.mark.parametrize("flag", ["--low", "--after"])
def test_known_exclusions_do_not_persist(repo, flag):
    args = ("queue", "src/a b.py")
    result = inspect(repo, *args, flag, "src/a b.py")
    assert result["next"] == {"code": "none"}
    assert result["excluded" if flag == "--after" else "skipped"]
    assert inspect(repo, *args)["next"]["code"] == "cleanup"


@pytest.mark.parametrize("title", ["cleanup-step): src 第 1 步", "cleanup): src old title",
                                  "cleanup): src\n\nCleanup-Deferred: broken"])
def test_unresolved_history(repo, title):
    commit(repo, "refactor(" + title)
    result = inspect(repo, "queue", "src")
    review(result, "src")
    assert result["uncertain"] and result["queue"]


def test_shallow_queue(repo, tmp_path_factory):
    target = tmp_path_factory.mktemp("shallow")
    git(target, "clone", "--depth=1", repo.as_uri(), ".")
    result = inspect(target, "queue", "src")
    review(result, "src")
    assert result["gaps"]


def test_missing_metric_vs_pending(repo):
    write(repo, "web/ui.ts", "const x = 1")
    commit(repo)
    result = inspect(repo, "queue", "web")
    review(result, "web")
    assert result["queue"][0]["over"] is None
    write(repo, "web/ui.ts", "const x = 2")
    assert inspect(repo, "queue", "web")["next"] == {"code": "commit", "path": "web", "paths": ["web/ui.ts"]}


def test_after_excludes_step_history(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "lib/x.py", "pass")
    write(tmp_path, "other/x.py", "pass")
    commit(tmp_path, "refactor(cleanup-step): lib 第 1 步")
    result = inspect(tmp_path, "queue", "--after", "lib")
    assert result["next"] == {"code": "cleanup", "path": "other", "command": "/rulemason cleanup other"}
    assert result["uncertain"][0]["path"] == "lib/x.py"
    review(inspect(tmp_path, "queue"), "lib")


def test_dirty_step_needs_review(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "lib/x.py", "pass")
    commit(tmp_path, "refactor(cleanup-step): lib 第 1 步")
    write(tmp_path, "lib/x.py", "x=1")
    result = inspect(tmp_path, "queue", "lib")
    review(result, "lib")
    assert result["queue"][0]["pending"] == ["lib/x.py"]
    assert "分阶段进行中" in result["next"]["reason"]
