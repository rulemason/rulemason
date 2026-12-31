"""在独立 Git 仓库核对清理报告中的历史、变更来源和缺证。"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import commit, git, git_init, snapshot, write

NODE = shutil.which("node")
SCRIPT = Path(__file__).resolve().parents[1] / "skills/rulemason/cleanup-report.mjs"
pytestmark = pytest.mark.skipif(NODE is None, reason="清理报告需要 Node")


@pytest.fixture
def repo(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "src/a b.py", "a")
    write(tmp_path, "src/lib/core", "b")
    write(tmp_path, "src-v2/tool", "c")
    commit(tmp_path)
    return tmp_path


def inspect(repo, *args, fail=False):
    before = snapshot(repo), git(repo, "status", "--porcelain"), git(repo, "rev-parse", "HEAD")
    result = subprocess.run([NODE, str(SCRIPT), *args], cwd=repo, text=True, capture_output=True, timeout=20)
    assert before == (snapshot(repo), git(repo, "status", "--porcelain"), git(repo, "rev-parse", "HEAD"))
    if fail:
        assert result.returncode != 0 and not result.stdout and "无法核验" in result.stderr
        return None
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def history(repo, *paths):
    return {row["path"]: row for row in inspect(repo, "history", *paths)["paths"]}


@pytest.mark.parametrize("body", ['["src/a b.py", "暂留"]', '[\n  "src/a b.py",\n  "暂留"]'])
def test_scope_and_supersession(repo, body):
    commit(repo, "refactor(cleanup): src\n\nCleanup-Deferred: " + body)
    old = git(repo, "rev-parse", "HEAD").strip()
    write(repo, "src/later", "new")
    commit(repo)
    items = history(repo, "src", "src-v2")
    assert items["src/a b.py"]["records"] == [{"commit": old, "reasons": ["暂留"]}]
    assert items["src/a b.py"]["status"] == "已收尾，有暂缓"
    assert items["src/lib/core"]["status"] == "已完成"
    assert items["src/later"]["status"] == items["src-v2/tool"]["status"] == "未完成"
    commit(repo, "refactor(cleanup): src/a b.py")
    assert history(repo, "src/a b.py")["src/a b.py"]["status"] == "已完成"


@pytest.mark.parametrize("record", ['["src-v2/tool", "错"]', '["src/../src/lib", "错"]',
                                    '["src/a b.py", " "]', '[\n  "src/lib",\n缺少理由'])
def test_invalid_deferral_does_not_hide_files(repo, record):
    commit(repo, "refactor(cleanup): src\n\nCleanup-Deferred: " + record)
    assert history(repo, "src")["src/lib/core"]["status"] == "待确认"


def test_steps_only_and_ambiguous_title(repo):
    commit(repo, "refactor(cleanup-step): src/a b.py 第 2 步")
    step = git(repo, "rev-parse", "HEAD").strip()
    commit(repo, "docs\n\nrefactor(cleanup): src")
    item = history(repo, "src/a b.py")["src/a b.py"]
    assert item["steps"] == [step] and item["status"] == "分阶段进行中"
    assert "可能漏了完成标记" in item["notice"]
    commit(repo, "refactor(cleanup): src 剩余函数")
    assert history(repo, "src")["src/lib/core"]["status"] == "待确认"


def test_parallel_records(repo):
    git(repo, "switch", "-c", "other")
    commit(repo, 'refactor(cleanup): src\n\nCleanup-Deferred: ["src/lib", "暂留"]')
    git(repo, "switch", "main")
    commit(repo, "refactor(cleanup): src")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
        "merge", "--no-edit", "other")
    rows = history(repo, "src")
    assert rows["src/lib/core"]["status"] == "待确认"
    assert len(rows["src/lib/core"]["records"]) == 2
    assert rows["src/a b.py"]["status"] == "已完成"


def test_final_counts_and_sources(repo):
    base = git(repo, "rev-parse", "HEAD").strip()
    write(repo, "src/added", "1")
    write(repo, "src/lib/new", "changing")
    write(repo, "src-v2/excluded", "not counted")
    commit(repo)
    write(repo, "src/added", "2")
    git(repo, "add", "src/added")
    write(repo, "src/added", "3")
    write(repo, "src/lib/new", "done")
    write(repo, "src/new\nname", "4")
    git(repo, "mv", "src/a b.py", "src/renamed")
    (repo / "src/lib/core").unlink()
    report = inspect(repo, "stats", base, "src")
    assert report["counts"] == {"A": 3, "M": 0, "D": 1, "R": 1}
    rows = {row["path"]: row for row in report["files"]}
    assert rows["src/added"]["sources"] == ["已提交", "暂存", "未暂存"]
    assert rows["src/new\nname"]["sources"] == ["未跟踪"]
    assert rows["src/renamed"]["from"] == "src/a b.py"
    assert "src-v2/excluded" not in rows and report["complexity"] is None


def test_complexity_and_missing_evidence(repo):
    write(repo, "src/lib/core", "changed")
    write(repo, "src/before.json", "[]")
    write(repo, "src/after.json", json.dumps([{"filename": str(repo / "src/lib/core"), "code": "C901",
          "location": {"row": 1}, "message": "`demo` is too complex (12 > 0)"}]))
    args = ["stats", "HEAD", "src/lib", "--complexity", "ruff", "10", str(repo), "src/before.json", str(repo)]
    good = inspect(repo, *args, "src/after.json")
    assert "| 改后 | 12 | 1 | 0 | 11 |" in good["complexity"] and good["counts"]["M"] == 1
    bad = inspect(repo, *args, "absent.json")
    assert bad["complexity"] is None and bad["gaps"]


@pytest.mark.parametrize("args", [("history", "../outside"), ("stats", "--help", "src"), ("history", "/")])
def test_reject_invalid_input(repo, args):
    inspect(repo, *args, fail=True)


def test_root_summary_distinguishes_new_files_and_deferrals(repo):
    commit(repo, 'refactor(cleanup): src\n\nCleanup-Deferred: ["src/lib", "稍后"]')
    assert inspect(repo, "history", "src")["summaries"][0]["status"] == "已收尾，有暂缓"
    write(repo, "src/lib/new", "new")
    report = inspect(repo, "history", ".", "src")
    assert report["summaries"][1]["status"] == "未完成"
    assert {r["path"] for r in report["paths"] if r["status"] == "未完成"} == {"src/lib/new", "src-v2/tool"}


def test_indented_deferral_is_ambiguous(repo):
    commit(repo, 'refactor(cleanup): src\n\n Cleanup-Deferred: ["src/lib", "暂留"]')
    assert history(repo, "src")["src/lib/core"]["status"] == "待确认"


def test_recreation_outside_scope(repo):
    git(repo, "rm", "--cached", "src-v2/tool")
    assert inspect(repo, "stats", "HEAD", "src")["files"] == []
    inspect(repo, "stats", "HEAD", ".", fail=True)


def test_shallow_history(repo, tmp_path_factory):
    commit(repo, "refactor(cleanup): src")
    target = tmp_path_factory.mktemp("shallow")
    git(target, "clone", "--depth=1", repo.as_uri(), ".")
    result = inspect(target, "history", "src")
    assert result["gaps"] and all(r["status"] == "待确认" for r in result["paths"])


def test_file_replacing_a_directory_is_new(repo):
    commit(repo, "refactor(cleanup): src")
    git(repo, "rm", "-r", "src/lib")
    write(repo, "src/lib", "new file")
    commit(repo)
    assert history(repo, "src")["src/lib"]["status"] == "未完成"


def test_untracked_old_side_of_rename_is_not_new(repo):
    git(repo, "mv", "src/a b.py", "src/new")
    write(repo, "src/a b.py", "replacement")
    inspect(repo, "stats", "HEAD", "src", fail=True)


def test_sources_follow_staged_rename_after_addition(repo):
    base = git(repo, "rev-parse", "HEAD").strip()
    write(repo, "src/tmp", "new")
    commit(repo)
    git(repo, "mv", "src/tmp", "src/final")
    assert inspect(repo, "stats", base, "src")["files"] == [
        {"path": "src/final", "status": "A", "sources": ["已提交", "暂存"]},
    ]


def test_untracked_old_side_outside_scope_is_not_a_source(repo):
    git(repo, "mv", "src-v2/tool", "src/tool")
    write(repo, "src-v2/tool", "replacement")
    assert inspect(repo, "stats", "HEAD", "src")["files"] == [
        {"path": "src/tool", "status": "R", "from": "src-v2/tool", "sources": ["暂存"]},
    ]


def test_unrelated_cleanup_records_preserve_disputed_candidates(repo):
    commit(repo, "refactor(cleanup): src")
    git(repo, "switch", "--orphan", "parallel")
    write(repo, "src/lib/core", "b")
    commit(repo, 'refactor(cleanup): src\n\nCleanup-Deferred: ["src/lib", "待查"]')
    git(repo, "switch", "main")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
        "merge", "--allow-unrelated-histories", "--no-edit", "parallel")
    rows = history(repo, "src")
    assert rows["src/lib/core"]["status"] == "待确认"
    assert len(rows["src/lib/core"]["records"]) == 2
    assert rows["src/a b.py"]["status"] == "已完成"
