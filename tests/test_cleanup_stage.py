"""阶段拟稿只选用当前步骤的验证，最终交付核对已声明的阶段责任。"""
from copy import deepcopy

import pytest
from conftest import commit, git, write
from test_cleanup_binding import capture
from test_cleanup_draft import draft, setup_draft
from test_cleanup_evidence import packet as packet
from test_cleanup_evidence import save_packet
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


def advance(repo, fields):
    commit(repo, "refactor(cleanup-step): src 第 1 步")
    write(repo, "src/lib/core", "second")
    fields.update(head=git(repo, "rev-parse", "HEAD").strip(), step=2)


def test_future_only(repo, packet):
    fields = setup_draft(repo, packet, steps=2)
    packet[1]["runs"][0]["file"] = "step 2/out.json"
    report = draft(repo, packet, fields, ready=False)
    assert report["report"]["acceptance"]["covered"] == 0


def test_previous_only(repo, packet):
    fields = setup_draft(repo, packet, steps=3)
    advance(repo, fields)
    assert not draft(repo, packet, fields, ready=False)["message"]


def test_pre_registered_future(repo, packet):
    _, plan, _ = packet
    fields = setup_draft(repo, packet, steps=3)
    plan["runs"].append({"file": "step 2/future.json", "command": "later"})
    report = draft(repo, packet, fields)["report"]
    assert report["acceptance"]["executions"] == 3
    assert all(item["executions"] == 1 for item in report["items"])
    advance(repo, fields)
    assert not draft(repo, packet, fields, ready=False)["message"]


@pytest.mark.parametrize("spec", [None, [], {"1": []}, {"2": ["scenario:s"]}, {"01": ["scenario:s"]},
                                  {"1": ["scenario:extra"]}, {"1": ["mutation:m", "mutation:m"]}])
def test_invalid_step_plan(repo, packet, spec):
    root, plan, runs = packet
    setup_draft(repo, packet, steps=2)
    plan["stepRequired"] = spec
    save_packet(root, plan, runs)
    inspect(repo, "snapshot", root, fail=True)


def test_step_number_over_total(repo, packet):
    root, plan, runs = packet
    setup_draft(repo, packet, steps=2)
    plan["runs"][0]["file"] = "step 9/out.json"
    save_packet(root, plan, runs)
    inspect(repo, "evidence", root, fail=True)


def test_stage_subset_then_final(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet, steps=2)
    plan["stepRequired"] = {"1": ["scenario:s"]}
    runs[0]["checks"] = runs[0]["checks"][:1]
    first = draft(repo, packet, fields)
    assert first["report"]["acceptance"]["planned"] == 1
    assert "场景 1" in first["message"] and "植入" not in first["message"]
    initial = runs[0]["snapshot"]
    advance(repo, fields)
    capture(repo, packet)
    runs[0]["snapshot"] = initial
    assert draft(repo, packet, fields, bind=False)["report"]["acceptance"]["passed"] == 3
    runs[0]["checks"] = runs[1]["checks"][1:]
    assert not draft(repo, packet, fields, ready=False)["message"]


def test_step_scope_change_requires_fresh_evidence(repo, packet):
    _, plan, _ = packet
    fields = setup_draft(repo, packet, steps=2)
    capture(repo, packet)
    plan["stepRequired"] = {"1": ["scenario:s"]}
    result = draft(repo, packet, fields, bind=False, ready=False)
    assert result["binding"]["rerun"] == ["scenario:s"]


def test_future_failure_retained(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet, steps=3)
    plan["stepRequired"] = {"1": ["scenario:s"]}
    plan["runs"][1]["file"] = "step 2/out.json"
    runs[1]["checks"][1].update(status="failed", reason="regression")
    report = draft(repo, packet, fields, ready=False)["report"]
    assert report["acceptance"]["historicalFailures"] == 1


def test_latest_step_skipped(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet, steps=2)
    plan["runs"].append({"file": "step 1/more.json", "command": runs[0]["command"]})
    runs.append(deepcopy(runs[0]))
    runs[-1]["checks"][0].update(status="not_run", reason="offline", retry="retry")
    assert not draft(repo, packet, fields, ready=False)["message"]


def test_prior_declared_stage_needs_binding(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet, steps=2)
    plan["stepRequired"] = {"1": ["scenario:s"]}
    advance(repo, fields)
    capture(repo, packet)
    del runs[0]["snapshot"]
    result = draft(repo, packet, fields, bind=False, ready=False)
    assert "第 1 步" in result["gaps"][0]


def test_implicit_middle_stage(repo, packet):
    _, plan, _ = packet
    fields = setup_draft(repo, packet, steps=3)
    plan["stepRequired"] = {"1": ["scenario:s"]}
    advance(repo, fields)
    commit(repo, "refactor(cleanup-step): src 第 2 步")
    write(repo, "src/lib/core", "third")
    fields.update(head=git(repo, "rev-parse", "HEAD").strip(), step=3)
    report = draft(repo, packet, fields, ready=False)
    assert "第 2 步" in " ".join(report["gaps"])


@pytest.mark.parametrize("field,value", [("schema", 9), ("files", [{}])])
def test_invalid_prior_snapshot(repo, packet, field, value):
    _, plan, runs = packet
    fields = setup_draft(repo, packet, steps=2)
    plan["stepRequired"] = {"1": ["scenario:s"]}
    capture(repo, packet)
    first = deepcopy(runs[0]["snapshot"])
    advance(repo, fields)
    capture(repo, packet)
    runs[0]["snapshot"] = first
    assert draft(repo, packet, fields, bind=False)["ready"]
    first[field] = value
    result = draft(repo, packet, fields, ready=False, bind=False)
    assert "第 1 步" in result["gaps"][0]


def test_legacy_final_only(repo, packet):
    _, plan, runs = packet
    fields = setup_draft(repo, packet, steps=2)
    advance(repo, fields)
    plan["runs"].pop(0)
    runs.pop(0)
    assert draft(repo, packet, fields)["ready"]
