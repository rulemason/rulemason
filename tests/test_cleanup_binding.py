"""只读内容绑定。验证完成后故意改变真实仓库，不更新早期证据。"""
import json

import pytest
from conftest import git, write
from test_cleanup_draft import draft, setup_draft
from test_cleanup_evidence import packet as packet
from test_cleanup_evidence import save_packet
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


def capture(repo, packet):
    root, plan, runs = packet
    save_packet(root, plan, runs)
    snap = inspect(repo, "snapshot", root)
    for run in runs:
        run["snapshot"] = snap
    save_packet(root, plan, runs)
    return snap


def test_unbound_cannot_deliver(repo, packet):
    data = setup_draft(repo, packet)
    assert inspect(repo, "evidence", packet[0])["complete"]
    assert draft(repo, packet, data, ready=False, bind=False)["binding"]["rerun"] == packet[1]["required"]


@pytest.mark.parametrize("change", ["edit", "new", "delete", "rename", "external", "mode", "staged"])
def test_stale_inputs(repo, packet, change):
    data = setup_draft(repo, packet)
    packet[1]["outside"] = ["src-v2/tool"]
    snap = capture(repo, packet)
    assert "confidential" not in json.dumps(snap)
    assert draft(repo, packet, data, bind=False)["binding"]["valid"]
    if change == "delete":
        (repo / "src/lib/core").unlink()
    elif change == "rename":
        git(repo, "mv", "src/lib/core", "src/renamed")
    elif change == "mode":
        (repo / "src/lib/core").chmod(0o755)
    else:
        target = {"new": "src/new", "external": "src-v2/tool"}.get(change, "src/a b.py")
        write(repo, target, "confidential")
        if change == "staged":
            git(repo, "add", target)
    report = draft(repo, packet, data, bind=False, ready=False)
    assert report["binding"]["rerun"] == packet[1]["required"]
    assert report["binding"]["changed"]
    assert "confidential" not in json.dumps(report)
    assert not inspect(repo, "evidence", packet[0])["binding"]["valid"]


def test_index_is_an_explicit_target(repo, packet):
    data = setup_draft(repo, packet)
    write(repo, "src/new", "confidential")
    snap = capture(repo, packet)
    assert "confidential" not in json.dumps(snap)
    assert {r["path"] for r in snap["files"]} == {"src/new", "src/lib/core", "src/a b.py"}
    info = draft(repo, packet, data, bind=False)["binding"]
    assert info["target"] == "worktree" and sorted(info["indexDiff"]) == ["src/a b.py", "src/new"]
    assert draft(repo, packet, data, ready=False, bind=False, index=True)["gaps"]
    git(repo, "add", "src")
    assert draft(repo, packet, data, bind=False, index=True)["binding"]["target"] == "index"
    write(repo, "src/new", "changed")
    assert not draft(repo, packet, data, ready=False, bind=False, index=True)["binding"]["valid"]


def test_confirmed_dependencies_and_new_files(repo, packet):
    data = setup_draft(repo, packet)
    packet[1]["dependencies"] = {"scenario:s": ["src/lib/core"]}
    capture(repo, packet)
    write(repo, "src/a b.py", "modified")
    binding = draft(repo, packet, data, bind=False, ready=False)["binding"]
    assert binding["rerun"] == ["observation:o", "mutation:m"]
    write(repo, "src/new", "new")
    assert draft(repo, packet, data, bind=False, ready=False)["binding"]["rerun"] == packet[1]["required"]


def test_no_retroactive_narrowing(repo, packet):
    data = setup_draft(repo, packet)
    capture(repo, packet)
    packet[1]["dependencies"] = {"scenario:s": ["src/lib/core"]}
    write(repo, "src/a b.py", "modified")
    assert "scenario:s" in draft(repo, packet, data, bind=False, ready=False)["binding"]["rerun"]


def test_symlink_not_followed(repo, packet):
    setup_draft(repo, packet)
    assert capture(repo, packet)["files"]
    (repo / "src/link").symlink_to(packet[0] / "baseline/plan.json")
    inspect(repo, "snapshot", packet[0], fail=True)


def test_partial_rerun_only_refreshes_its_own_checks(repo, packet):
    root, plan, runs = packet
    data = setup_draft(repo, packet)
    capture(repo, packet)
    write(repo, "src/lib/core", "edited")
    plan["runs"].append({"file": "final/retry.json", "command": "recheck"})
    save_packet(root, plan, runs)
    snap = inspect(repo, "snapshot", root)
    runs.append(runs[-1] | {"command": "recheck", "snapshot": snap, "checks": runs[-1]["checks"][:1]})
    info = draft(repo, packet, data, bind=False, ready=False)["binding"]
    assert info["rerun"] == ["observation:o", "mutation:m"]
    runs[-1]["checks"] = runs[0]["checks"]
    assert draft(repo, packet, data, bind=False)["ready"]


def test_staged_content_only_diverges(repo, packet):
    data = setup_draft(repo, packet)
    capture(repo, packet)
    write(repo, "src/a b.py", "different")
    git(repo, "add", "src")
    write(repo, "src/a b.py", "edit")
    assert draft(repo, packet, data, bind=False)["binding"]["valid"]
    assert draft(repo, packet, data, bind=False, index=True, ready=False)["binding"]["indexDiff"] == ["src/a b.py"]


def test_intent_to_add_is_not_a_staged_empty_file(repo, packet):
    data = setup_draft(repo, packet)
    git(repo, "add", "src")
    write(repo, "src/new", "")
    git(repo, "add", "-N", "src/new")
    capture(repo, packet)
    assert git(repo, "diff", "--name-only", "--ita-invisible-in-index").strip() == "src/new"
    assert draft(repo, packet, data, bind=False, index=True, ready=False)["binding"]["indexDiff"] == ["src/new"]
    git(repo, "add", "src/new")
    assert draft(repo, packet, data, bind=False, index=True)["ready"]


def test_ignored_dangling_external_link(repo, packet):
    setup_draft(repo, packet)
    root, plan, runs = packet
    write(repo, ".git/info/exclude", "/gone\n")
    plan["outside"] = ["gone"]
    save_packet(root, plan, runs)
    (repo / "gone").symlink_to(root / "nonexistent")
    inspect(repo, "snapshot", root, fail=True)
