"""阶段执行不替代最终验收。"""
import copy

import pytest
from test_cleanup_draft import draft, setup_draft
from test_cleanup_evidence import packet as packet
from test_cleanup_evidence import save_packet
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


@pytest.mark.parametrize("issue", ["missing", "not_run", "no_proof", "last_skipped", "failed"])
def test_early_success_does_not_grant_final(repo, packet, issue):
    root, plan, runs = packet
    fields = setup_draft(repo, packet)
    if issue == "last_skipped":
        plan["runs"].append({"file": "final/later.json", "command": "last"})
        runs.append(copy.deepcopy(runs[-1]))
        runs[-1]["command"] = "last"
    row = runs[-1]["checks"][0]
    if issue == "missing":
        runs[-1]["checks"].remove(row)
    elif issue == "no_proof":
        del row["evidence"]
    elif issue == "failed":
        row.update(status="failed", reason="regression", evidence="bad result")
    else:
        row.update(status="not_run", reason="offline", retry="retry")
    save_packet(root, plan, runs)
    report = inspect(repo, "evidence", root)
    assert not report["complete"] and report["acceptance"]["passed"] == 2
    assert report["items"][0]["executions"] >= 1
    assert report["counts"]["mutation"]["captured"] == 1
    assert not draft(repo, packet, fields, ready=False)["message"]


def test_stage_then_explicit_subset(repo, packet):
    root, plan, runs = packet
    fields = setup_draft(repo, packet, steps=2)
    runs[1]["checks"].pop(0)
    assert draft(repo, packet, fields)["message"].startswith("refactor(cleanup-step)")
    assert not inspect(repo, "evidence", root)["complete"]
    plan["steps"] = 1
    plan["finalRequired"] = plan["required"][1:]
    report = draft(repo, packet, fields)["report"]
    assert report["acceptance"]["required"] == report["acceptance"]["passed"] == 2
    assert report["counts"]["scenario"]["executed"] == 1
    assert report["counts"]["scenario"]["repeats"] == 0


def test_prior_failure_retained(repo, packet):
    root, plan, runs = packet
    runs[0]["checks"][2].update(status="failed", reason="missed", evidence="exit 0")
    save_packet(root, plan, runs)
    data = inspect(repo, "evidence", root)
    assert not data["complete"] and data["acceptance"]["historicalFailures"] == 1
    assert data["acceptance"]["executions"] == 6 and data["acceptance"]["covered"] == 3
    assert data["items"][2]["conflict"]


@pytest.mark.parametrize("value", [None, ["scenario:x"], ["scenario:s"] * 2, "scenario:s"])
def test_final_subset_validation(repo, packet, value):
    root, plan, runs = packet
    plan["finalRequired"] = value
    save_packet(root, plan, runs)
    inspect(repo, "evidence", root, fail=True)


def test_future_final_report_does_not_prevent_stage(repo, packet):
    root, _, runs = packet
    fields = setup_draft(repo, packet, steps=2)
    runs.pop()
    (root / "final/out.json").unlink()
    assert draft(repo, packet, fields)["report"]["acceptance"]["phase"] == "step"
    report = inspect(repo, "evidence", root)
    assert not report["complete"] and not report["items"][0]["passed"]


def test_known_final_failure_is_not_hidden_in_stage(repo, packet):
    fields = setup_draft(repo, packet, steps=2)
    packet[2][-1]["checks"][0].update(status="failed", reason="regression", evidence="assertion")
    assert draft(repo, packet, fields, ready=False)["report"]["items"][0]["conflict"]


def test_unknown_missing_file_invalidates_summary(repo, packet):
    root, plan, runs = packet
    plan["runs"].append({"file": "final/later.json", "command": "last"})
    save_packet(root, plan, runs)
    report = inspect(repo, "evidence", root)
    for key in ("passed", "historicalFailures", "covered", "executions", "outstanding"):
        assert report["acceptance"][key] is None
    assert not report["complete"] and report["items"][0]["sources"]


def test_final_cannot_replace_missing_stage_item(repo, packet):
    fields = setup_draft(repo, packet, steps=2)
    packet[2][0]["checks"].pop(0)
    result = draft(repo, packet, fields, ready=False)
    assert result["gaps"] and result["report"]["acceptance"]["covered"] == 2
