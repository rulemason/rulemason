"""用两侧 lint 的 JSON 核对清理报告的数字、配对和失败处理。"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
SCRIPT = Path(__file__).resolve().parents[1] / "skills/rulemason/complexity-report.mjs"
pytestmark = pytest.mark.skipif(NODE is None, reason="生成报告需要 Node")


def ruff(root, name, score, line, file="demo.py"):
    return {"filename": str(root / file), "code": "C901", "location": {"row": line, "column": 5},
            "message": f"`{name}` is too complex ({score} > 0)"}


def js(label, score, line):
    return {"ruleId": "complexity", "line": line,
            "message": f"{label} has a complexity of {score}. Maximum allowed is 0."}


def report(tmp, tool, before, after):
    args = [NODE, str(SCRIPT), tool, "15"]
    for side, records in [("before", before), ("after", after)]:
        path = tmp / f"{side}.json"
        path.write_text(records if isinstance(records, str) else json.dumps(records), encoding="utf-8")
        args.extend([str(tmp / side), str(path)])
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=30)


def test_ruff_report_pairs_by_file_and_unique_name(tmp_path):
    old, new = tmp_path / "before", tmp_path / "after"
    before = [ruff(old, "parse", 19, 1), ruff(old, "method", 1, 8), ruff(old, "method", 2, 15),
              ruff(old, "moved", 3, 4, "old.py")]
    after = [ruff(new, "parse", 1, 4), ruff(new, "readPart", 7, 8), ruff(new, "method", 2, 19),
             ruff(new, "moved", 3, 4, "new.py")]
    result = report(tmp_path, "ruff", before, after)
    assert result.returncode == 0, result.stderr
    assert "| demo.py | parse | 配对 | 1 | 19 | 4 | 1 |" in result.stdout
    assert "| demo.py | readPart | 新增 | — | — | 8 | 7 |" in result.stdout
    assert result.stdout.count("| method | 无法配对 |") == 3
    assert "| old.py | moved | 消失 |" in result.stdout and "| new.py | moved | 新增 |" in result.stdout
    assert report(tmp_path, "ruff", before[::-1], after[::-1]).stdout == result.stdout


def test_eslint_suppressed_and_anonymous_at_threshold(tmp_path):
    result = report(tmp_path, "eslint", [], [{
        "filePath": str(tmp_path / "after/test.js"),
        "messages": [js("Arrow function", 14, 1), js("Constructor", 16, 3)],
        "suppressedMessages": [js("Method 'named'", 15, 2)],
    }])
    assert result.returncode == 0, result.stderr
    assert "| 改前 | 无 | 0 | 0 | 0 |" in result.stdout
    assert "| 改后 | 16 | 1 | 1 | 42 |" in result.stdout
    assert "| test.js | 匿名 | 无法配对 | — | — | 1 | 14 |" in result.stdout
    assert "| test.js | named | 新增 | — | — | 2 | 15 |" in result.stdout


def test_branch_total_ignores_how_many_functions(tmp_path):
    """分支合计是各函数复杂度减 1 后相加：只拆函数、没消掉分支时两侧相同。"""
    old, new = tmp_path / "before", tmp_path / "after"
    before = [ruff(old, "run", 21, 1)]
    after = [ruff(new, "run", 3, 1), ruff(new, "step_a", 8, 20), ruff(new, "step_b", 7, 40), ruff(new, "step_c", 6, 60)]
    result = report(tmp_path, "ruff", before, after)
    assert result.returncode == 0, result.stderr
    assert "| 侧 | 最高 | 超过阈值 | 等于阈值 | 分支合计 |" in result.stdout
    assert "| 改前 | 21 | 1 | 0 | 20 |" in result.stdout
    assert "| 改后 | 8 | 0 | 0 | 20 |" in result.stdout


@pytest.mark.parametrize(("tool", "bad"), [
    ("ruff", "{"), ("ruff", {}), ("ruff", [{"code": "invalid-syntax", "message": "expected expression"}]),
    ("ruff", [{"code": "C901", "message": "unknown format"}]),
    ("eslint", [{"messages": [{"fatal": True, "message": "Parsing error"}]}]),
    ("eslint", [{"messages": [], "filePath": "/elsewhere.js"}]),
])
def test_invalid_input_never_prints_a_partial_report(tmp_path, tool, bad):
    result = report(tmp_path, tool, [], bad)
    assert result.returncode != 0 and "改后" in result.stderr
    assert not result.stdout


@pytest.mark.parametrize("message", [
    {"ruleId": None, "fatal": True, "message": "Parsing error: unexpected token"},
    {"ruleId": None, "message": "File ignored because no matching configuration was supplied."},
    {"ruleId": "complexity", "line": 2, "message": "unrecognized complexity"},
    {"ruleId": "complexity", "line": 1, "message": "Function 'parse' has a complexity of 4. Maximum allowed is 3."},
])
def test_eslint_incomplete_measurements_identify_the_file(tmp_path, message):
    bad = [{"filePath": str(tmp_path / "after/demo.js"), "messages": [message], "suppressedMessages": []}]
    result = report(tmp_path, "eslint", [], bad)
    assert result.returncode != 0 and "demo.js" in result.stderr and not result.stdout


def test_eslint_requires_both_message_lists(tmp_path):
    bad = [{"filePath": str(tmp_path / "after/demo.js"), "messages": None, "suppressedMessages": []}]
    result = report(tmp_path, "eslint", [], bad)
    assert result.returncode != 0 and "缺少消息列表" in result.stderr and not result.stdout


def test_replay_saved_windows_paths_on_any_host(tmp_path):
    old_json = tmp_path / "old.json"
    new_json = tmp_path / "new.json"
    for dest, filename in [(old_json, r"C:\baseline\src\demo.py"), (new_json, r"D:\current\src\demo.py")]:
        row = ruff(tmp_path, "parse", 1, 2)
        row["filename"] = filename
        dest.write_text(json.dumps([row]), encoding="utf-8")
    result = subprocess.run([NODE, str(SCRIPT), "ruff", "15", r"C:\baseline", str(old_json),
                             r"D:\current", str(new_json)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert result.returncode == 0, result.stderr
    assert "| src/demo.py | parse | 配对 | 2 | 1 | 2 | 1 |" in result.stdout
