"""用基础配置实测常驻规则的命中与漏检，项目豁免只放在临时样例里。"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import write

from rulemason.shared import SOURCE_ROOT

BASE = SOURCE_ROOT / "lint/ruff-base.toml"


def test_resident_review_boundaries():
    rules = SOURCE_ROOT / "rules"
    python = (rules / "python.md").read_text(encoding="utf-8")
    gates = (rules / "workflow-gates.md").read_text(encoding="utf-8")
    assert any("审查未用形参" in line and "回调签名" in line for line in python.splitlines())
    assert "同行语句" in gates and "注释代码" in gates
    assert "复杂度豁免" in gates and "新增超标" in gates


def _ruff(source, *options, config=BASE, filename="sample.py"):
    result = subprocess.run(
        ["ruff", "check", "--no-cache", "--config", str(config), "--output-format", "json",
         "--stdin-filename", filename, *options, "-"],
        cwd=config.parent, input=source, text=True, capture_output=True,
    )
    assert result.returncode in (0, 1), result.stderr
    diagnostics = json.loads(result.stdout)
    assert result.returncode == int(bool(diagnostics))
    return [(item["code"], item["location"]["row"]) for item in diagnostics]


@pytest.mark.parametrize(("source", "code", "line"), [
    ("print(1)", "T201", 1),
    ("if True: pass", "E701", 1),
    ("a = 1; b = 2", "E702", 1),
    ("# print('debug')", "ERA001", 1),
    ("try:\n    int('x')\nexcept Exception:\n    pass", "BLE001", 3),
    ("try:\n    int('x')\nexcept:\n    pass", "E722", 3),
    ("open('note.txt')", "PLW1514", 1),
    ("def f(a, b, c):\n    return a and b or c", "RUF021", 2),
    ("import math", "F401", 1),
    ("def f(items=[]):\n    return items", "B006", 1),
    ("import sys\nimport os\npaths = (sys.path, os.path)", "I001", 1),
])
def test_ruff_base(source, code, line):
    assert (code, line) in _ruff(source)


def test_ruff_review_gap():
    source = "def callback(event):\n    return 1"
    assert _ruff(source) == []
    assert _ruff(source, "--extend-select", "ARG") == [("ARG001", 1)]


def test_ruff_file_exemption(tmp_path):
    # 上限为 10。项目已有豁免会连同新加的函数一起放过。
    branch = "    if x:\n        return x\n"
    limit = "def f(x):\n" + branch * 9
    assert _ruff(limit) == []
    source = limit + branch
    write(tmp_path, "base.toml", BASE.read_text(encoding="utf-8"))
    write(tmp_path, "ruff.toml", 'extend = "base.toml"\n[lint.per-file-ignores]\n"legacy.py" = ["C901"]\n')
    config = tmp_path / "ruff.toml"
    assert _ruff(source, config=config, filename="legacy.py") == []
    assert _ruff(source, config=config, filename="new.py") == _ruff(source) == [("C901", 1)]


def test_eslint_base():
    if not shutil.which("node"):
        pytest.skip("缺少 Node，未测 ESLint")
    result = subprocess.run(
        ["node", str(Path(__file__).with_name("lint-coverage.mjs"))], capture_output=True, text=True,
    )
    if result.returncode == 77:
        pytest.skip("未测 ESLint，请将 NODE_PATH 指向已安装 ESLint 9 的 node_modules 再运行")
    assert result.returncode == 0, result.stderr
