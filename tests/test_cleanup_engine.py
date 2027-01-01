"""按共享上限检查清理脚本，并验证报告在相同输入下保持一致。"""
import os
import subprocess

import pytest
from test_cleanup_draft import draft, setup_draft
from test_cleanup_evidence import packet as packet
from test_cleanup_report import NODE, SCRIPT, inspect
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


def test_cleanup_complexity():
    script = """
const { Linter } = require("eslint");
const source = require("node:fs").readFileSync(process.argv[1], "utf8");
const issues = new Linter().verify(source, {rules: {complexity: ["error", 15]}},
  {filename: "report.mjs", allowInlineConfig: false});
for (const issue of issues) process.stdout.write(issue.message + "\\n");
"""
    result = subprocess.run([NODE, "-e", script, SCRIPT], text=True, capture_output=True, timeout=20)
    if "Cannot find module 'eslint'" in result.stderr and not os.environ.get("RULEMASON_CI_ESLINT"):
        pytest.skip("需要本地 ESLint")
    assert result.returncode == 0, result.stderr
    assert not result.stdout, result.stdout


def test_draft_reuses_final_report(repo, packet):
    request = setup_draft(repo, packet)
    result = draft(repo, packet, request)
    assert result["report"] == inspect(repo, "evidence", packet[0])
    assert result["message"].splitlines() == [
        "refactor(cleanup): src", "", "范围内新增 0 个文件", "场景 1", "观测项 1", "植入 1，捕获 1",
    ]


def test_missing_records_keep_order(repo, packet):
    root, plan, _ = packet
    for entry in plan["runs"]:
        (root / entry["file"]).unlink()
    report = inspect(repo, "evidence", root)
    assert not report["complete"]
    assert [item["id"] for item in report["items"]] == ["scenario:s", "observation:o", "mutation:m"]
    assert report["gaps"][-3:] == [key + " 最终验证未通过 missing" for key in plan["required"]]
    assert report["acceptance"]["covered"] is None
