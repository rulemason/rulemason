"""核对清理统计的复杂度证据范围与真实零值。"""
import hashlib
import json

import pytest
from conftest import commit, git_init, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git_init(root)
    write(root, "src/file.py", "pass")
    write(root, "src/file.js", "let x = 1")
    commit(root)
    return root


def persist(path, data):
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def measurement(root, side, files=None, show=None, entries=None, tool="ruff", **options):
    if files is None:
        files = ["src/file.py" if tool == "ruff" else "src/file.js"]
    if entries is None:
        entries = []
    record = {"tool": tool, "version": "1.0.0", "probeMax": 0, "limit": 10, "root": "/repo",
              "files": files, "exit": 0, "sha256": persist(root / f"{side}.json", json.dumps(entries).encode())}
    if tool == "ruff":
        lines = "".join(f"/repo/{name}\n" for name in (files if show is None else show))
        record["showSha256"] = persist(root / f"{side}.txt", lines.encode())
    return record | options


def stats(repo, root, before, after):
    meta = {"schema": 1, "before": before, "after": after}
    (root / "complexity.json").write_text(json.dumps(meta))
    return inspect(repo, "stats", "HEAD", "src", "--complexity", root)


@pytest.fixture
def evidence(tmp_path):
    root = tmp_path / "records"
    root.mkdir()
    return root


def test_legacy_zero_has_no_coverage(repo, evidence):
    raw = evidence / "empty.json"
    raw.write_text("[]")
    result = inspect(repo, "stats", "HEAD", "src", "--complexity", "eslint", "15", repo, raw, repo, raw)
    assert result["complexity"] is None and result["gaps"]
    assert result["measurement"]["status"] == "unverified"


def test_ruff_actual_zero(repo, evidence):
    msg = {"filename": "/repo/src/file.py", "code": "C901", "location": {"row": 1, "column": 5},
           "message": "`run` is too complex (11 > 0)"}
    old = measurement(evidence, "before", entries=[msg], exit=1)
    new = measurement(evidence, "after")
    result = stats(repo, evidence, old, new)
    assert not result["gaps"] and "| 改前 | 11 | 1 |" in result["complexity"]
    assert result["measurement"]["after"]["over"] == 0


@pytest.mark.parametrize("case", ["empty", "missing", "extra", "duplicate", "version", "limit", "probe",
                                  "exit", "hash", "swap", "outside", "wrong_file", "not_run"])
def test_no_unverified_comparison(repo, evidence, case):
    old = measurement(evidence, "before")
    args = {
        "empty": {"files": []}, "missing": {"show": []}, "extra": {"show": ["src/file.py", "src/b.py"]},
        "duplicate": {"files": ["src/file.py", "./src/file.py"]}, "version": {"version": "2.0.0"},
        "limit": {"limit": 11}, "probe": {"probeMax": 1}, "exit": {"exit": 2},
        "hash": {"sha256": "0" * 64}, "swap": {"showSha256": "a" * 64}, "outside": {"files": ["src2/file.py"]},
        "wrong_file": {"files": ["src/app.js"]}, "not_run": {"exit": None},
    }[case]
    new = measurement(evidence, "after", **args)
    result = stats(repo, evidence, old, new)
    assert result["complexity"] is None and result["gaps"]
    status = {"empty": "not_applicable", "exit": "failed"}.get(case, "unverified")
    assert result["measurement"]["status"] == status
    assert result["measurement"]["before"]["over"] == 0


@pytest.mark.parametrize("case", ["ok", "ignored", "duplicate", "absent", "other", "suppressed"])
def test_eslint_coverage(repo, evidence, case):
    row = {"filePath": "/repo/src/file.js", "messages": [], "suppressedMessages": []}
    old = measurement(evidence, "before", entries=[row], tool="eslint")
    rows = [row]
    if case == "ignored":
        row["messages"].append({"message": "File ignored because no matching configuration was supplied."})
    if case == "duplicate":
        rows.append(row)
    if case == "absent":
        rows.clear()
    if case == "other":
        row["filePath"] = "/repo/src/other.js"
    if case == "suppressed":
        row["suppressedMessages"].append({"ruleId": "complexity", "line": 1,
                                          "message": "Arrow function has a complexity of 12. Maximum allowed is 0."})
    new = measurement(evidence, "after", entries=rows, tool="eslint")
    result = stats(repo, evidence, old, new)
    if case in ("ok", "suppressed"):
        assert result["measurement"]["after"]["over"] == int(case == "suppressed")
        assert result["complexity"] and not result["gaps"]
    else:
        assert result["measurement"]["after"]["over"] is None and result["gaps"]


def test_empty_scope(repo, evidence):
    old = measurement(evidence, "before", files=[])
    new = measurement(evidence, "after", files=[])
    result = stats(repo, evidence, old, new)
    assert result["measurement"]["status"] == "not_applicable" and not result["complexity"]
    assert result["measurement"]["before"]["over"] is None


@pytest.mark.parametrize("case", ["missing_rule", "contradiction", "failed_without_files"])
def test_diagnostic_failure(repo, evidence, case):
    row = {"filePath": "/repo/src/file.js", "suppressedMessages": [], "messages": [
        {"ruleId": "complexity", "severity": 2, "line": 1,
         "message": "Arrow function has a complexity of 12. Maximum allowed is 0."}]}
    old = measurement(evidence, "before", entries=[row], tool="eslint", exit=1)
    row.update(messages=[], errorCount=1)
    if case == "missing_rule":
        row["messages"].append({"ruleId": "complexitty", "severity": 2,
                                "message": "Definition for rule 'complexitty' was not found."})
    new = measurement(evidence, "after", entries=[row], tool="eslint", exit=int(case == "missing_rule"))
    if case == "failed_without_files":
        new = {"exit": 2}
    result = stats(repo, evidence, old, new)
    side = result["measurement"]["after"]
    assert side["status"] == ("failed" if new["exit"] == 2 else "unverified")
    assert not result["complexity"] and side["over"] is None
    assert ("2" if new["exit"] == 2 else "src/file.js") in side["reason"]


@pytest.mark.parametrize("tool", ["ruff", "eslint"])
def test_malformed_message(repo, evidence, tool):
    row = {"filePath": "/repo/src/file.js", "messages": [], "suppressedMessages": []}
    old = measurement(evidence, "before", tool=tool, entries=[row] if tool == "eslint" else [])
    row["messages"] = [None]
    warning = {"filename": "/repo/src/file.py", "code": "C901", "location": {"row": 1, "column": 5},
               "message": ["`run` is too complex (11 > 0)"]}
    new = measurement(evidence, "after", tool=tool, entries=[row if tool == "eslint" else warning],
                      exit=int(tool == "ruff"))
    result = stats(repo, evidence, old, new)
    assert result["measurement"]["before"]["over"] == 0
    assert not result["complexity"] and result["measurement"]["after"]["status"] == "unverified"
