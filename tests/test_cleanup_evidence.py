"""清理证据只从显式列出的外部运行记录复算。"""
import json
import tempfile
from pathlib import Path

import pytest
from conftest import commit, git, snapshot, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


def save_packet(root, plan, runs):
    write(root, "baseline/plan.json", json.dumps(plan))
    for entry, run in zip(plan["runs"], runs, strict=False):
        write(root, entry["file"], json.dumps(run))


@pytest.fixture
def packet(repo):
    base = git(repo, "rev-parse", "HEAD").strip()
    shared = {"schema": 1, "base": base, "scope": "src"}
    ids = ["scenario:s", "observation:o", "mutation:m"]
    entries = [{"file": f"{step}/out.json", "command": f"probe {i} && touch UNSAFE"}
               for i, step in enumerate(["step 1", "final"])]
    plan = shared | {"required": ids, "runs": entries}
    runs = [shared | {"command": entry["command"], "checks": [
        {"id": name, "status": "passed", "evidence": "comparison matched" if i < 2 else "caught and restored"}
        for i, name in enumerate(ids)]} for entry in entries]
    with tempfile.TemporaryDirectory(dir=repo.parent) as temp:
        root = Path(temp)
        save_packet(root, plan, runs)
        yield root, plan, runs


def test_recompute_with_original_base(repo, packet):
    root, plan, _ = packet
    write(repo, "src/new", "x")
    commit(repo)
    write(repo, "src/new", "y")
    before = snapshot(root)
    data = inspect(repo, "evidence", root)
    assert data["complete"] and not data["gaps"]
    assert data["stats"]["base"] == plan["base"] and data["stats"]["counts"]["A"] == 1
    assert data["stats"]["complexity"] is None
    for group in ("scenario", "observation", "mutation"):
        counts = data["counts"][group]
        assert (counts["planned"], counts["executed"], counts["repeats"]) == (1, 1, 1)
    assert data["counts"]["mutation"]["captured"] == 1
    assert data["counts"]["mutation"]["missed"] == 0
    assert [(s["file"], s["command"]) for s in data["items"][0]["sources"]] == [
        (r["file"], r["command"]) for r in plan["runs"]]
    assert before == snapshot(root)


@pytest.mark.parametrize("case", ["missing", "unplanned", "skipped", "no_proof", "no_file", "partial"])
def test_incomplete_evidence(repo, packet, case):
    root, plan, runs = packet
    if case == "missing":
        plan["required"].append("scenario:absent")
    if case == "unplanned":
        runs[1]["checks"][0]["id"] = "scenario:unknown"
    if case == "skipped":
        for run in runs:
            run["checks"][0] = {"id": "scenario:s", "status": "not_run", "reason": "offline", "retry": "retry"}
    if case == "no_proof":
        del runs[0]["checks"][0]["evidence"]
    if case == "partial":
        runs[0]["checks"].clear()
    save_packet(root, plan, runs)
    if case == "no_file":
        (root / "final/out.json").unlink()
    report = inspect(repo, "evidence", root)
    assert report["gaps"] and not report["complete"]
    assert report["counts"]["scenario"]["executed"] is None


@pytest.mark.parametrize("conflict", [True, False])
def test_missed_mutation(repo, packet, conflict):
    root, plan, runs = packet
    for run in runs[int(conflict):]:
        run["checks"][2].update(status="failed", reason="not caught", evidence="exit 0")
    save_packet(root, plan, runs)
    report = inspect(repo, "evidence", root)
    assert not report["complete"] and report["counts"]["mutation"]["missed"] == 1
    assert report["counts"]["mutation"]["captured"] == 0
    assert report["items"][2]["conflict"] is conflict


@pytest.mark.parametrize("issue", ["base", "scope", "command", "duplicate", "duplicate_run",
                                    "outside", "link", "inside", "unknown", "status"])
def test_bad_packet(repo, packet, issue):
    root, plan, runs = packet
    assert inspect(repo, "evidence", root)["complete"]
    if issue in ("base", "scope", "command"):
        runs[0][issue] = "wrong"
    if issue == "duplicate":
        plan["required"].append("scenario:s")
    if issue == "duplicate_run":
        runs[0]["checks"].append(runs[0]["checks"][0])
    if issue == "unknown":
        plan["required"][0] = "unknown:s"
    if issue == "status":
        runs[0]["checks"][0]["status"] = True
    if issue == "inside":
        root = repo / "evidence"
    save_packet(root, plan, runs)
    if issue == "outside":
        plan["runs"][0]["file"] = "step 1/../final/out.json"
        save_packet(root, plan, [])
    if issue == "link":
        path = root / "step 1/out.json"
        path.rename(root / "copy")
        path.symlink_to(root / "copy")
    inspect(repo, "evidence", root, fail=True)


def test_no_false_item_pass(repo, packet):
    root, plan, runs = packet
    del runs[0]["checks"][0]["evidence"]
    save_packet(root, plan, runs)
    assert not inspect(repo, "evidence", root)["items"][0]["passed"]


def test_duplicate_status(repo, packet):
    root, _, _ = packet
    file = root / "final/out.json"
    file.write_text(file.read_text().replace('"status":', '"status":"failed","status":', 1))
    inspect(repo, "evidence", root, fail=True)


def test_base_must_be_commit(repo, packet):
    root, plan, runs = packet
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "tag", "-a", "start", "-m", "base")
    for item in [plan, *runs]:
        item["base"] = git(repo, "rev-parse", "refs/tags/start").strip()
    save_packet(root, plan, runs)
    inspect(repo, "evidence", root, fail=True)


@pytest.mark.parametrize("patch", [{"status": "failed"}, {"evidence": "\u200b"}])
def test_missing_proof_flags(repo, packet, patch):
    root, plan, runs = packet
    for run in runs:
        run["checks"][0].update(patch)
    save_packet(root, plan, runs)
    report = inspect(repo, "evidence", root)
    assert not report["complete"]
    assert not report["items"][0]["sources"][0]["verified"]
