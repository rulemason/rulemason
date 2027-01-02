"""用基础配置实测常驻规则的命中与漏检，项目豁免只放在临时样例里。"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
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


def _missing_probe(reason):
    if os.environ.get("RULEMASON_CI_ESLINT"):
        pytest.fail(reason)
    pytest.skip(reason)


def test_eslint_base():
    if not shutil.which("node"):
        _missing_probe("缺少 Node，安装 Node 后再测 ESLint")
    command = ["node", str(Path(__file__).with_name("lint-coverage.mjs"))]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode == 77:
        version = os.environ.get("RULEMASON_CI_ESLINT") or "9 或更高版本"
        _missing_probe(f"未测 ESLint，请将 NODE_PATH 指向已安装 ESLint {version} 的 node_modules 再运行")
    assert result.returncode == 0, result.stderr

    for name, tool in (("RULEMASON_CI_NODE", "Node"), ("RULEMASON_CI_ESLINT", "ESLint")):
        mismatch = subprocess.run(command, env={**os.environ, name: "0.0.0"}, capture_output=True, text=True)
        assert mismatch.returncode == 1 and f"{tool} 版本与必需检查不符" in mismatch.stderr


@pytest.mark.parametrize("required", [True, False])
@pytest.mark.parametrize("missing", ["Node", "ESLint"])
def test_missing_probe_dependency(monkeypatch, required, missing):
    if required:
        monkeypatch.setenv("RULEMASON_CI_ESLINT", "10.17.0")
    else:
        monkeypatch.delenv("RULEMASON_CI_ESLINT", raising=False)
    monkeypatch.setattr(shutil, "which", lambda _: None if missing == "Node" else "node")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a, 77))
    expected = pytest.fail.Exception if required else pytest.skip.Exception
    with pytest.raises((pytest.fail.Exception, pytest.skip.Exception), match=missing) as error:
        test_eslint_base()
    assert error.type is expected


def test_ci_and_publish_share_required_checks():
    for workflow, job in (("ci", "test"), ("publish", "build")):
        path = SOURCE_ROOT / f".github/workflows/{workflow}.yml"
        steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"][job]["steps"]
        setup = next(i for i, step in enumerate(steps) if step.get("uses") == "./.github/actions/verify")
        commands = [step.get("run") for step in steps[setup + 1:]]
        assert commands[:2] == ["uv run ruff check .", "uv run pytest -rs"]
    action = SOURCE_ROOT / ".github/actions/verify/action.yml"
    steps = yaml.safe_load(action.read_text(encoding="utf-8"))["runs"]["steps"]
    node = next(step for step in steps if step.get("uses", "").startswith("actions/setup-node@"))
    run = next(step for step in steps if "RULEMASON_CI_ESLINT" in step.get("env", {}))
    assert run["env"]["RULEMASON_CI_NODE"] == node["with"]["node-version"]
    assert run["env"]["RULEMASON_CI_ESLINT"]
    for key in ("NODE_PATH", "RULEMASON_CI_NODE", "RULEMASON_CI_ESLINT"):
        assert any(line.startswith(f'echo "{key}=') and '>> "$GITHUB_ENV"' in line for line in run["run"].splitlines())


@pytest.mark.parametrize("workflow,job", [("ci", "test"), ("publish", "build")])
def test_offline_regression_step(workflow, job):
    path = SOURCE_ROOT / f".github/workflows/{workflow}.yml"
    task = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"][job]
    steps = task["steps"]
    default = next(i for i, step in enumerate(steps) if step.get("run") == "uv run pytest -rs")
    offline = [step for step in steps[default + 1:] if "evaluations/" in step.get("run", "")]
    assert len(offline) == 1
    step = offline[0]
    assert not task.get("continue-on-error") and not step.get("continue-on-error") and "if" not in step
    words = step["run"].split()
    assert words[:4] == ["uv", "run", "pytest", "-q"]
    assert sorted(words[4:]) == ["evaluations/test_removed_page_keys.py", "evaluations/test_verification_rounds.py"]
    if workflow == "publish":
        assert steps.index(step) < next(i for i, item in enumerate(steps) if item.get("run") == "uv build")
