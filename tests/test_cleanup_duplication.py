"""留存的查重输出必须与声明对应，缺测不能报零。"""
import hashlib
import json

import pytest
from conftest import commit, git_init, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark


@pytest.fixture
def packet(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git_init(repo)
    write(repo, "src/a.py", "pass")
    write(repo, "src/b.py", "pass")
    commit(repo)
    root = tmp_path / "records"
    root.mkdir()
    return repo, root, {"schema": 1, "manual": ["两处结构相似"]}


def clones():
    pair = {"format": "python", "firstFile": {"name": "a.py", "start": 2, "end": 8},
            "secondFile": {"name": "b.py", "start": 1, "end": 7}, "lines": 7, "tokens": 64}
    total = {"clones": 1, "sources": 2, "duplicatedLines": 7, "duplicatedTokens": 64}
    return {"duplicates": [pair], "statistics": {"total": total, "formats": {"python": total.copy()}}}


def pylint():
    return [{"message-id": "R0801", "symbol": "duplicate-code", "type": "refactor", "path": "src/b.py",
             "message": "Similar lines in 2 files\n==a:[1:8]\n==b:[0:7]\n" + "    run()\n" * 7}]


def save(packet, side, report, tool="jscpd", **changes):
    _, root, meta = packet
    data = json.dumps(report).encode()
    (root / f"{side}.json").write_bytes(data)
    py = tool == "pylint"
    record = {"tool": tool, "version": "4.1.3" if py else "5.4.2",
              "params": {"minSimilarityLines": 5} if py else {"minLines": 5, "minTokens": 50},
              "files": ["./src/a.py", "./src/b.py"], "context": "default", "complete": True,
              "status": "measured", "exit": 8 if py and report else 0, "sha256": hashlib.sha256(data).hexdigest()}
    meta[side] = record | changes


def compare(packet):
    repo, root, meta = packet
    (root / "comparison.json").write_text(json.dumps(meta))
    before = {file: file.read_bytes() for file in root.iterdir()}
    report = inspect(repo, "duplicates", root)
    assert before == {file: file.read_bytes() for file in root.iterdir()}
    return report


def test_raw_pair_delta(packet):
    save(packet, "before", clones())
    total = {"clones": 0, "sources": 2, "duplicatedLines": 0, "duplicatedTokens": 0}
    zero = {"duplicates": [], "statistics": {"total": total, "formats": {"python": total}}}
    save(packet, "after", zero, files=["src/b.py", "src/a.py"])
    result = compare(packet)
    assert result["before"]["counts"] == {"pairs": 1, "lines": 7}
    assert result["after"]["counts"] == {"pairs": 0, "lines": 0}
    assert result["delta"] == {"pairs": -1, "lines": -7}
    assert result["lowerBound"] and result["manual"] == ["两处结构相似"]


def test_native_groups(packet):
    save(packet, "before", pylint(), "pylint")
    save(packet, "after", [], "pylint")
    result = compare(packet)
    assert result["before"]["counts"] == {"groups": 1}
    assert result["after"]["counts"] == {"groups": 0}
    assert result["delta"] == {"groups": -1}


@pytest.mark.parametrize("status", ["failed", "not_run"])
def test_missing_is_not_zero(packet, status):
    save(packet, "before", clones())
    packet[2]["after"] = {"status": status, "reason": "工具不可用"}
    result = compare(packet)
    assert result["after"]["status"] == status and result["after"]["reason"] == "工具不可用"
    assert result["after"]["counts"] is None and result["delta"] is None


@pytest.mark.parametrize("change", [
    {"version": "5.4.1"}, {"params": {"minLines": 5, "minTokens": 51}},
    {"params": {"minLines": 5, "minTokens": 50, "mode": "weak"}},
    {"files": ["tests/a.py", "src/b.py"]}, {"files": ["src/a.py", "./src/a.py"]},
    {"files": ["../a.py", "src/b.py"]}, {"files": []}, {"tests": ["src"]},
    {"complete": False}, {"exit": 1}, {"context": ""}, {"sha256": "0" * 64},
])
def test_invalid_run(packet, change):
    save(packet, "before", clones())
    save(packet, "after", clones(), **change)
    result = compare(packet)
    assert result["after"]["counts"] is None and result["after"]["reason"]
    assert result["delta"] is None


@pytest.mark.parametrize("field", ["sources", "lines", "file", "tokens", "total", "repeat", "missing", "link"])
def test_bad_report(packet, field):
    report = clones()
    pair = report["duplicates"][0]
    total = report["statistics"]["total"]
    if field == "sources":
        total["sources"] = 1
    if field == "lines":
        pair["firstFile"]["end"] = 9
    if field == "file":
        pair["firstFile"]["name"] = "stray.py"
    if field == "tokens":
        pair["tokens"] = 49
        total["duplicatedTokens"] = 49
    if field == "total":
        total["duplicatedLines"] = 0
    if field == "repeat":
        report["duplicates"].append(pair)
        total.update(clones=2, duplicatedLines=14, duplicatedTokens=128)
    if field in ("tokens", "repeat", "sources"):
        report["statistics"]["formats"]["python"] = total.copy()
    save(packet, "before", report)
    save(packet, "after", clones())
    file = packet[1] / "before.json"
    if field in ("missing", "link"):
        file.unlink()
    if field == "link":
        file.symlink_to("after.json")
    result = compare(packet)
    assert result["before"]["counts"] is None and result["before"]["reason"] and result["delta"] is None


@pytest.mark.parametrize("case", ["tool", "context", "files"])
def test_no_comparison(packet, case):
    save(packet, "before", clones())
    save(packet, "after", clones())
    if case == "tool":
        save(packet, "after", pylint(), "pylint")
    if case == "context":
        packet[2]["after"]["context"] = "other"
    if case == "files":
        packet[2]["after"]["files"] = ["lib/a.py", "lib/b.py"]
    result = compare(packet)
    assert result["before"]["counts"] and result["after"]["counts"]
    assert result["delta"] is None and result["reason"]


@pytest.mark.parametrize("case", ["other", "message", "outside", "exit", "empty"])
def test_invalid_pylint(packet, case):
    rows = pylint()
    if case == "other":
        rows.append({"message-id": "E0001"})
    if case == "message":
        rows[0]["message"] = "Similar lines in 2 files"
    if case == "outside":
        rows[0]["message"] = rows[0]["message"].replace("==a:", "==outside:")
    save(packet, "before", rows, "pylint", exit=0 if case == "exit" else 8)
    save(packet, "after", [], "pylint", exit=8 if case == "empty" else 0)
    result = compare(packet)
    assert result["delta"] is None and result["reason"]


def test_manifest_path_and_duplicate_fields(packet):
    repo, root, _ = packet
    (root / "comparison.json").write_text('{"schema":1,"before":{},"before":{},"after":{}}')
    inspect(repo, "duplicates", root, fail=True)
    inspect(repo, "duplicates", repo, fail=True)


@pytest.mark.parametrize("case", ["alias", "second", "truncated", "tests"])
def test_uncertain_coverage(packet, case):
    save(packet, "before", clones())
    if case == "alias":
        data = clones()
        data["duplicates"][0]["firstFile"]["name"] = "src/a.py"
        data["statistics"]["total"]["sources"] = 3
        data["statistics"]["formats"]["python"]["sources"] = 3
        save(packet, "after", data, files=["src/a.py", "src/b.py", "src/src/a.py"])
    if case == "second":
        data = clones()
        data["duplicates"][0]["secondFile"]["end"] = 1
        save(packet, "after", data)
    if case == "truncated":
        rows = pylint()
        rows[0]["message"] = rows[0]["message"].split("run()")[0] + "run()"
        save(packet, "after", rows, "pylint")
    if case == "tests":
        save(packet, "after", clones(), files=["src/a.py", "src/b.test.js"])
    assert compare(packet)["after"]["counts"] is None


@pytest.mark.parametrize("case", ["formats", "tokens", "range", "short"])
def test_contradictory_native_details(packet, case):
    save(packet, "before", clones())
    if case in ("formats", "tokens"):
        data = clones()
        data["duplicates"].clear()
        total = data["statistics"]["total"]
        total.update(clones=0, duplicatedLines=0, duplicatedTokens=0)
        if case == "tokens":
            data["statistics"]["formats"]["python"] = total.copy()
            total["duplicatedTokens"] = 64
        save(packet, "after", data)
    else:
        rows = pylint()
        if case == "range":
            rows[0]["message"] = rows[0]["message"].replace("==b:[0:7]", "==b:[0:7]\n==outside:[1:8]")
        else:
            rows[0]["message"] = rows[0]["message"].replace("run()\n    run()\n    run()", "run()", 1)
        save(packet, "after", rows, "pylint")
    result = compare(packet)
    assert result["after"]["status"] == "incomplete" and result["after"]["reason"] and result["delta"] is None
