"""用真实 Ruff 对照手工证据与分侧采集。"""
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import commit, git, write
from test_cleanup_report import NODE, SCRIPT, inspect
from test_cleanup_report import pytestmark as pytestmark
from test_metric_revalidation import APP, measure, verified
from test_metric_revalidation import binary as binary
from test_metric_scope import project_metrics as project_metrics


def capture(packet, binary, side, *args, scope="src", fail=False):
    """成功返回仓库、证据目录和基线，预期失败并核验后返回 None。"""
    repo, root, base = packet
    result = inspect(repo, "capture-ruff", "--verify-ruff", binary, base, side, root, scope, *args, fail=fail)
    if not fail:
        return repo, Path(result["directory"]), base


def test_manual_equivalence(project_metrics, binary):
    repo, root, base = project_metrics
    measure(project_metrics, "before", binary)
    before = capture(project_metrics, binary, "before")
    original = {p: p.read_bytes() for p in before[1].iterdir()}
    assert len(original) == 4
    write(repo, APP, "def run(): return 1")
    measure(project_metrics, "after", binary)
    pair = capture(before, binary, "after")
    assert len(list(pair[1].iterdir())) == 7
    assert verified(pair, binary) == verified((repo, root, base), binary)
    assert capture(before, binary, "after")[1] != pair[1]
    assert all(p.read_bytes() == data for p, data in original.items())


@pytest.mark.parametrize("case", ["rename", "added", "deleted", "empty", "tests"])
def test_population(project_metrics, binary, case):
    repo, _, base = project_metrics
    args = ["--with-tests"] if case == "tests" else []
    scope = "none" if case == "empty" else "src"
    before = capture(project_metrics, binary, "before", *args, scope=scope)
    if case == "rename":
        (repo / APP).rename(repo / "src/new.py")
        commit(repo)
    if case == "added":
        write(repo, "src/new.py", "pass")
    if case == "deleted":
        (repo / APP).unlink()
    _, root, _ = capture(before, binary, "after", *args, scope=scope)
    result = inspect(repo, "stats", base, scope, "--complexity", root)
    if case in ("empty", "deleted"):
        assert not result["usable"] and result["measurement"]["after"]["status"] == "not_applicable"
    else:
        result = verified((repo, root, base), binary)
        assert result["productionUsable"], result
        expected = {"tests": "src/test_app.py"}.get(case, "src/new.py")
        assert expected in result["measurement"]["after"]["files"]


def test_refuse_mismatch(project_metrics, binary):
    repo, root, base = project_metrics
    before = capture(project_metrics, binary, "before")
    capture(before, binary, "after", "--with-tests", fail=True)
    capture(before, binary, "after", scope=".", fail=True)
    (before[1] / "before.txt").write_text("")
    capture(before, binary, "after", fail=True)
    assert not list(root.rglob("after.snapshot.json"))
    capture((repo, repo, base), binary, "before", fail=True)
    capture((repo, root, "HEAD"), binary, "before", fail=True)
    capture(project_metrics, "ruff", "before", fail=True)
    write(repo, APP, "changed")
    capture(project_metrics, binary, "before", fail=True)


@pytest.mark.parametrize("case", ["stderr", "timeout", "target"])
def test_failed_process(project_metrics, binary, case):
    repo, root, base = project_metrics
    program = root / "tool"
    program.write_text(f"""#!{sys.executable}
import os, sys, time
if {case!r} == 'stderr': print('warning', file=sys.stderr)
if {case!r} == 'timeout': time.sleep(30)
if {case!r} == 'target' and '--show-files' in sys.argv: open('src/new.py','w').close()
os.execv({binary!r}, [{binary!r}, *sys.argv[1:]])
""")
    program.chmod(0o700)
    process = subprocess.run([NODE, SCRIPT, "capture-ruff", "--verify-ruff", program, base, "before", root, "src"],
                             capture_output=True, cwd=repo, timeout=20)
    assert process.returncode == 1 and not process.stdout and "无法核验" in process.stderr.decode()
    assert ("目标" if case == "target" else "执行失败") in process.stderr.decode()
    assert not list(root.rglob("*.snapshot.json"))


@pytest.mark.parametrize("added", [True, False])
def test_verified_empty_side(project_metrics, binary, added):
    repo, root, base = project_metrics
    if added:
        (repo / APP).unlink()
        commit(repo)
        base = git(repo, "rev-parse", "HEAD").strip()
    before = capture((repo, root, base), binary, "before")
    if added:
        write(repo, APP, "pass")
    else:
        (repo / APP).unlink()
    pair = capture(before, binary, "after")
    result = verified(pair, binary)
    assert not result["usable"] and result["measurement"]["status"] == "not_applicable"
    assert result["comparison"]["added" if added else "removed"] == [{"path": APP, "group": "production", "over": 0}]
    commit(repo)
    assert verified(pair, binary)["binding"]["status"] == "stale"
