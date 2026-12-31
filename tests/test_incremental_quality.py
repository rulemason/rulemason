"""在临时 Git 仓库中验证增量提醒，输入均由实际工具测量。"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import commit, git, git_init, snapshot, write

NODE = shutil.which("node")
SCRIPT = Path(__file__).resolve().parents[1] / "skills/rulemason/complexity-report.mjs"
pytestmark = pytest.mark.skipif(NODE is None, reason="增量报告需要 Node")


def review(root, *exempt, baseline="HEAD", tool="ruff", env=None):
    args = [NODE, str(SCRIPT), "--changes", tool, "10" if tool == "ruff" else "15", baseline, *exempt]
    result = subprocess.run(args, env=env, cwd=root, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


def function(name, score):
    return f"def {name}(x):  # noqa: C901\n" + "    if x: return 0\n" * (score - 1) + "    return x\n"


def test_exempt_regression_and_improvement(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "ruff.toml", '[lint.per-file-ignores]\n"old.py" = ["C901", "ARG"]\n')

    def source(scores):
        return "".join(function(n, s) for n, s in zip(("down", "up", "same", "edge"), scores, strict=True))

    write(tmp_path, "old.py", source([20, 11, 12, 10]))
    commit(tmp_path)
    write(tmp_path, "old.py", source([8, 13, 12, 11]) + function("extra", 15))
    git(tmp_path, "add", "old.py")
    write(tmp_path, "new file.py", function("created", 11))
    before = snapshot(tmp_path)
    index = git(tmp_path, "diff", "--cached")
    result = review(tmp_path, "old.py")
    assert "| old.py | 豁免文件，重点复核 |" in result
    assert "| down | 改善 | 1 | 20 | 1 | 8 |" in result
    assert "| up | 继续恶化 | 22 | 11 | 10 | 13 |" in result
    assert "| edge | 新超标 |" in result and "| same |" not in result
    assert "| extra | 新增超标 |" in result and "new file.py | created | 新增超标" in result
    assert snapshot(tmp_path) == before and git(tmp_path, "diff", "--cached") == index


def test_unknown_moves_and_duplicate_names(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "old.py", function("moved", 11))
    commit(tmp_path)
    (tmp_path / "old.py").rename(tmp_path / "new.py")
    write(tmp_path, "same.py", function("dup", 11) * 2)
    result = review(tmp_path)
    assert "| new.py | moved | 无法确认（超标，复核移动或改名） | — | — | 1 | 11 |" in result
    assert result.count("| dup |") == 2 and "新增超标" not in result


def test_argument_candidates_compare_functions(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "callback.py", "def old(event): return 1\ndef new(event): return event\n")
    commit(tmp_path)
    write(tmp_path, "callback.py", "\ndef old(event): return event\ndef new(event): return 0\n")
    result = review(tmp_path)
    assert "| callback.py | — | 未用参数候选 event，先核对回调或接口 | — | — | 3 | — |" in result
    write(tmp_path, "callback.py", "\ndef old(event): return 1\ndef new(event): return event\n")
    assert "未用参数" not in review(tmp_path)


def test_missing_baseline_and_bad_input_are_not_empty(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "demo.py", "pass\n")
    commit(tmp_path)
    assert "无检查对象" in review(tmp_path)
    assert "未测" in review(tmp_path, baseline="unknown")
    write(tmp_path, "demo.py", "def invalid(\n")
    write(tmp_path, "ok.py", function("ok", 12))
    (tmp_path / "link.py").symlink_to(tmp_path / "ok.py")
    result = review(tmp_path)
    assert "| demo.py | — | 未测" in result
    assert "| link.py | — | 未测" in result and "链接" in result
    assert "ok.py" in result and "| ok |" in result


def test_missing_ruff(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "demo.py", "pass\n")
    commit(tmp_path)
    write(tmp_path, "demo.py", "other = 2\n")
    (tmp_path / "git").symlink_to(shutil.which("git"))
    result = review(tmp_path, env={**os.environ, "PATH": str(tmp_path)})
    assert "未测" in result and "ruff" in result


def test_sibling_calls_are_opt_in(tmp_path):
    git_init(tmp_path)
    fn = "function grow(x) {\n" + "if (x) return x;\n" * 14
    write(tmp_path, "grow.js", fn + "}")
    old = "function old() { a(); b(); }\n"
    write(tmp_path, "demo.js", old)
    commit(tmp_path)
    write(tmp_path, "demo.js", "\n" + old + "const fn = () => { return 1; };\n")
    result = review(tmp_path, tool="eslint")
    if "未测" in result and not os.environ.get("RULEMASON_CI_ESLINT") and "Cannot find module 'eslint'" in result:
        pytest.skip("未安装 ESLint")
    assert "未测" not in result and "同行" not in result
    write(tmp_path, "grow.js", fn + "if (x) return x;\n}")
    write(tmp_path, "other.js", "const run = () => { a(); b(); c(); };\n")
    result = review(tmp_path, tool="eslint")
    assert "| grow.js | grow | 新超标 | 1 | 15 | 1 | 16 |" in result
    assert result.count("同行") == 1 and "| other.js | — | 同行连续调用（试验）" in result

    write(tmp_path, "broken.js", "function broken(\n")
    write(tmp_path, "nested.js", "items.map(() => { return 1; });\n")
    result = review(tmp_path, tool="eslint")
    assert "| broken.js | — | 未测" in result and "匿名" not in result


def test_six_parameters_and_ignored_files(tmp_path):
    git_init(tmp_path)
    write(tmp_path, ".gitignore", "ignored.py\n")
    commit(tmp_path)
    write(tmp_path, "ignored.py", function("ignored", 14))
    write(tmp_path, "changed.py", "def callback(a, b, c, d, e, f): return 1\n")
    result = review(tmp_path)
    assert result.count("未用参数候选") == 6 and "ignored" not in result


def test_incremental_request_stays_read_only_before_dispatch():
    body = SCRIPT.with_name("SKILL.md").read_text(encoding="utf-8")
    entry = body.split("## 1. 识别")[1].split("| `next.code` |")[0]
    assert "增量审查" in entry and "不进入下表" in entry and "只读" in entry
    assert "fill_project_info" in entry and "manual_lint" in entry
