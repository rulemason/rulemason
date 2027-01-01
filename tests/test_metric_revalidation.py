"""隔离 Ruff 的跨提交复核与失效原因。"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import commit, git, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_metric_coverage import persist
from test_metric_scope import project_metrics as project_metrics
from test_metric_scope import record_side, report

APP = "src/app.py"


def verified(packet, binary):
    repo, root, base = packet
    return inspect(repo, "stats", "--verify-ruff", binary, base, "src", "--complexity", root)


def measure(packet, side, binary, bad=False):
    repo, root, base = packet
    command = [binary, "check", "--no-cache", "--isolated"]
    show = subprocess.check_output([*command, "--show-files", "--", APP], cwd=repo)
    raw = subprocess.run([*command, "--ignore-noqa", "--select", "C901", "--config",
                          "lint.mccabe.max-complexity=0", "--output-format", "json", "--", APP],
                         capture_output=True, cwd=repo)
    assert raw.returncode in (0, 1) and not raw.stderr
    path = root / "complexity.json"
    record = json.loads(path.read_text()) if path.exists() else {"schema": 1}
    record[side] = {
        "root": str(repo.resolve()), "files": [APP], "tool": "ruff", "limit": 10, "population": "production",
        "version": subprocess.check_output([binary, "--version"], text=True).split()[1], "probeMax": 0,
        "sha256": persist(root / f"{side}.json", b"[]" if bad else raw.stdout), "exit": 0 if bad else raw.returncode,
        "showSha256": persist(root / f"{side}.txt", show),
    }
    path.write_text(json.dumps(record))
    snapshot = inspect(repo, "metric-snapshot", "--verify-ruff", binary, base, side,
                       "complexity", root, "src", fail=bad)
    if not bad:
        (root / f"{side}.snapshot.json").write_text(json.dumps(snapshot))


@pytest.fixture
def binary():
    return str(Path(shutil.which("ruff")).resolve())


def test_commit_and_target_diagnostics(project_metrics):
    repo, _, _ = project_metrics
    for side in ("before", "after"):
        record_side(project_metrics, side, [APP], population="production")
    write(repo, "README.md", "doc")
    commit(repo)
    assert not report(project_metrics)["usable"]
    write(repo, APP, "new")
    (repo / APP).chmod(0o755)
    write(repo, "src/b.py", "new")
    result = report(project_metrics)
    binding = result["binding"]
    assert not result["usable"] and binding["changed"] == [APP, "src/b.py"]
    assert "head" in str(binding["reasons"])
    assert binding["differences"]["after"] == {"content": [APP], "mode": [APP], "added": ["src/b.py"], "removed": []}


@pytest.mark.parametrize("case", ["docs", "source", "config"])
def test_revalidate(project_metrics, binary, case):
    repo, _, base = project_metrics
    measure(project_metrics, "before", binary)
    if case == "source":
        write(repo, APP, "def run(): return 1")
    measure(project_metrics, "after", binary)
    if case == "docs":
        write(repo, "README.md", "doc")
    if case == "config":
        write(repo, "ruff.toml", 'exclude = ["src"]')
    commit(repo)
    result = verified(project_metrics, binary)
    assert result["productionUsable"] and result["usable"]
    assert result["binding"]["revalidated"] == {"from": base, "to": git(repo, "rev-parse", "HEAD").strip()}
    assert not report(project_metrics)["usable"]


def change_record(root, case):
    if case in ("parameters", "before", "unavailable"):
        f = root / ("before.snapshot.json" if case == "before" else "after.snapshot.json")
        snapshot = json.loads(f.read_text())
        if case == "parameters":
            snapshot["isolatedRuff"]["args"] = ["--fix"]
        if case == "before":
            del snapshot["isolatedRuff"]
        if case == "unavailable":
            snapshot["head"] = "0" * 40
        f.write_text(json.dumps(snapshot))
    if case == "input":
        f = root / "complexity.json"
        data = json.loads(f.read_text())
        data["after"]["version"] = "0.0.0"
        f.write_text(json.dumps(data))


@pytest.mark.parametrize("case", ["branch", "unavailable", "dependency", "parameters", "before", "input",
                                  "content", "deleted", "mode", "added", "base"])
def test_stale(project_metrics, binary, case):
    repo, root, base = project_metrics
    measure(project_metrics, "before", binary)
    write(repo, "README.md", "first")
    commit(repo)
    measure(project_metrics, "after", binary)
    if case == "branch":
        git(repo, "checkout", "-qb", "other", base)
    write(repo, "docs.md", "second")
    commit(repo)
    change_record(root, case)
    if case in ("content", "dependency"):
        write(repo, APP, "later")
    if case == "mode":
        (repo / APP).chmod(0o755)
    if case == "deleted":
        (repo / APP).unlink()
    if case == "added":
        write(repo, "src/b.py", "new")
    if case == "base":
        project_metrics = repo, root, git(repo, "rev-parse", "HEAD~1").strip()
    result = verified(project_metrics, sys.executable if case == "dependency" else binary)
    assert not result["usable"] and not result["binding"].get("revalidated")
    assert result["binding"]["reasons"]
    if case in ("content", "mode", "deleted", "dependency"):
        assert APP in result["binding"]["changed"]
    if case == "dependency":
        assert "Ruff" in str(result["binding"]["reasons"])
    if case == "added":
        assert result["binding"]["changed"] == ["src/b.py"]


def test_verified_capture_checks_raw_output(project_metrics, binary):
    write(project_metrics[0], APP, "def run(): return 1")
    measure(project_metrics, "after", binary, bad=True)


def test_no_late_baseline(project_metrics):
    write(project_metrics[0], "README.md", "doc")
    commit(project_metrics[0])
    record_side(project_metrics, "before", [APP], population="production", fail=True)


def test_snapshot_head_cannot_be_reassigned(project_metrics, binary):
    repo, root, base = project_metrics
    measure(project_metrics, "before", binary)
    write(repo, "a.md", "one")
    commit(repo)
    measure(project_metrics, "after", binary)
    write(repo, "a.md", "two")
    commit(repo)
    f = root / "after.snapshot.json"
    snapshot = json.loads(f.read_text())
    snapshot["head"] = base
    f.write_text(json.dumps(snapshot))
    assert not verified(project_metrics, binary)["usable"]


def test_failed_side_preserves_other_diagnostics(project_metrics):
    repo, root, _ = project_metrics
    for side in ("before", "after"):
        record_side(project_metrics, side, [APP], population="production")
    path = root / "complexity.json"
    meta = json.loads(path.read_text())
    meta["before"] = {"exit": 2}
    path.write_text(json.dumps(meta))
    write(repo, "README.md", "doc")
    commit(repo)
    write(repo, APP, "changed")
    result = report(project_metrics)
    assert not result["usable"] and result["measurement"]["status"] == "failed"
    assert result["binding"]["changed"] == [APP]
    assert "after head" in str(result["binding"]["reasons"])
    assert result["binding"]["differences"]["after"]["content"] == [APP]
