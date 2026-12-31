"""把验证时的计划与拟稿时的计划分开保存，避免事后覆盖原始快照。"""
import json

import pytest
from test_cleanup_binding import capture
from test_cleanup_draft import draft, setup_draft
from test_cleanup_evidence import packet as packet
from test_cleanup_evidence import save_packet
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


def retry(repo, packet, checks):
    root, plan, runs = packet
    plan["runs"].append({"file": "final/retest.json", "command": "again"})
    save_packet(root, plan, runs)
    runs.append(runs[-1] | {"command": "again", "checks": checks, "snapshot": inspect(repo, "snapshot", root)})


@pytest.mark.parametrize("kind", ["shrink", "expand", "steps", "order", "command", "required", "drop_run"])
def test_plan_drift(repo, packet, kind):
    _, plan, runs = packet
    fields = setup_draft(repo, packet)
    if kind == "expand":
        plan["finalRequired"] = plan["required"][1:]
    capture(repo, packet)
    if kind == "shrink":
        plan["finalRequired"] = plan["required"][1:]
    elif kind == "expand":
        del plan["finalRequired"]
    elif kind == "steps":
        plan["steps"] = 2
    elif kind == "order":
        plan["runs"].reverse()
        runs.reverse()
    elif kind == "command":
        plan["runs"][0]["command"] = runs[0]["command"] = "changed"
    elif kind == "drop_run":
        plan["runs"].pop(0)
        runs.pop(0)
    else:
        plan["required"].pop()
        for run in runs:
            run["checks"].pop()
    report = draft(repo, packet, fields, bind=False, ready=False)
    expected = ["scenario:s"] if kind in ("shrink", "expand") else plan["required"]
    assert report["binding"]["rerun"] == expected
    assert report["binding"]["planChanges"][0]["affected"] == expected


def test_append_and_notes(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet)
    before = capture(repo, packet)
    assert "UNSAFE" not in json.dumps(before)
    plan.update(note="new", width=120, finalRequired=list(reversed(plan["required"])))
    plan["required"].reverse()
    retry(repo, packet, runs[0]["checks"][:1])
    report = draft(repo, packet, fields, bind=False)
    assert report["binding"]["planChanges"] == []


def test_adjustment_and_partial_rerun(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet)
    before = capture(repo, packet)
    plan["finalRequired"] = plan["required"][1:]
    change = {"from": before["plan"]["digest"], "reason": "确认独立场景"}
    plan["adjustments"] = [change]
    assert draft(repo, packet, fields, bind=False, ready=False)["binding"]["rerun"] == ["scenario:s"]
    retry(repo, packet, runs[0]["checks"][:1])
    del plan["adjustments"]
    assert not draft(repo, packet, fields, bind=False, ready=False)["binding"]["valid"]
    plan["adjustments"] = [change]
    info = draft(repo, packet, fields, bind=False)["binding"]
    assert info["planChanges"] == [change | {"affected": ["scenario:s"]}]


@pytest.mark.parametrize("kind", ["legacy", "digest", "version", "unplanned"])
def test_obsolete_snapshot(repo, packet, kind):
    _, plan, runs = packet
    fields = setup_draft(repo, packet)
    old = capture(repo, packet)
    if kind == "legacy":
        old.pop("plan", None)
    elif kind == "unplanned":
        runs.append(runs[-1] | {"command": "extra"})
        plan["runs"].append({"file": "final/extra.json", "command": "extra"})
    else:
        old["plan"][kind] = 9
    report = draft(repo, packet, fields, bind=False, ready=False)
    assert report["report"]["complete"]
    assert report["binding"]["rerun"] == plan["required"]


def test_reordering_cannot_hide_last_skip(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet)
    plan["runs"].append({"file": "final/second.json", "command": "last"})
    runs.append(runs[-1] | {"command": "last", "checks": [
        {"id": "scenario:s", "status": "not_run", "reason": "offline", "retry": "probe"}]})
    capture(repo, packet)
    assert not draft(repo, packet, fields, bind=False, ready=False)["report"]["complete"]
    plan["runs"][1:] = reversed(plan["runs"][1:])
    runs[1:] = reversed(runs[1:])
    result = draft(repo, packet, fields, bind=False, ready=False)
    assert result["binding"]["rerun"] == plan["required"]


@pytest.mark.parametrize("reason", ["未存档", " ", "a\nb"])
def test_invalid_reason(repo, packet, reason):
    _, plan, runs = packet
    fields = setup_draft(repo, packet)
    old = capture(repo, packet)
    plan["finalRequired"] = []
    plan["adjustments"] = [{"from": old["plan"]["digest"], "reason": reason}]
    retry(repo, packet, runs[0]["checks"])
    assert not draft(repo, packet, fields, bind=False, ready=False)["binding"]["valid"]


@pytest.mark.parametrize("reserved", [False, True])
def test_reordered_retries_also_invalidate_earliest_prefix(repo, packet, reserved):
    root, plan, runs = packet
    fields = setup_draft(repo, packet)
    a = {"file": "final/a.json", "command": "a"}
    b = {"file": "final/b.json", "command": "b"}
    if reserved:
        plan["runs"].append(a)
    capture(repo, packet)
    plan["runs"][2:] = [b, a] if reserved else [a, b]
    save_packet(root, plan, runs)
    second = inspect(repo, "snapshot", root)
    for name in [entry["command"] for entry in plan["runs"][2:]]:
        runs.append(runs[0] | {"command": name, "snapshot": second, "checks": runs[0]["checks"][:1]})
    plan["runs"][2:] = reversed(plan["runs"][2:])
    runs[2:] = reversed(runs[2:])
    plan["adjustments"] = [{"from": second["plan"]["digest"], "reason": "复跑顺序已调整"}]
    retry(repo, packet, runs[0]["checks"][:1])
    report = draft(repo, packet, fields, bind=False, ready=False)
    assert report["binding"]["rerun"] == ["observation:o", "mutation:m"]
    runs[-1]["checks"] = runs[0]["checks"]
    assert draft(repo, packet, fields, bind=False)["ready"]
