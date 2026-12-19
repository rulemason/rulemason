"""rulemason hook：单文件写后快检路由与降级。"""
from __future__ import annotations

import subprocess

from conftest import run_cli

from rulemason import hook, result_check


def test_hook_markdown_clean_is_quiet_and_passes(tmp_path):
    doc = tmp_path / "clean.md"
    doc.write_text("该模块负责校验 YAML 配置。\n", encoding="utf-8")
    assert hook.run(doc) == ("", "", result_check.EXIT_OK)


def test_hook_markdown_cjk_error_fails(tmp_path):
    doc = tmp_path / "bad.md"
    doc.write_text("你好， 世界\n", encoding="utf-8")
    out, err, code = hook.run(doc)
    assert code == result_check.EXIT_NOT_PASS
    assert err == ""
    assert "cjk-typography" in out and "fw_punct_space" in out


def test_hook_markdown_prose_hint_does_not_block(tmp_path):
    doc = tmp_path / "hint.md"
    doc.write_text("整理完毕，希望对你有帮助。\n", encoding="utf-8")
    out, err, code = hook.run(doc)
    assert code == result_check.EXIT_OK
    assert err == ""
    assert "prose-hygiene" in out and "提示" in out


def test_hook_unsupported_suffix_skips_silently(tmp_path):
    img = tmp_path / "logo.png"
    img.write_bytes(b"\x89PNG")
    assert hook.run(img) == ("", "", result_check.EXIT_OK)


def test_hook_missing_file_returns_input_error(tmp_path):
    out, err, code = hook.run(tmp_path / "missing.md")
    assert code == result_check.EXIT_INPUT_ERROR
    assert out == "" and "文件不存在" in err


def test_hook_missing_external_linter_degrades_safely(tmp_path, monkeypatch):
    monkeypatch.setattr(hook.shutil, "which", lambda _name: None)
    py_file = tmp_path / "app.py"
    py_file.write_text("x = 1\n", encoding="utf-8")
    ts_file = tmp_path / "app.ts"
    ts_file.write_text("export const x = 1;\n", encoding="utf-8")
    assert hook.run(py_file) == ("", "", result_check.EXIT_OK)
    assert hook.run(ts_file) == ("", "", result_check.EXIT_OK)


def test_hook_external_linter_failure_propagates(tmp_path, monkeypatch):
    monkeypatch.setattr(hook.shutil, "which", lambda name: f"/usr/bin/{name}")

    def fake_run(cmd, **_kwargs):
        return subprocess.CompletedProcess(cmd, 1, stdout="lint error line 1\n", stderr="")

    monkeypatch.setattr(hook.subprocess, "run", fake_run)
    py_file = tmp_path / "bad.py"
    py_file.write_text("import os\n", encoding="utf-8")
    out, err, code = hook.run(py_file)
    assert code == 1 and err == ""
    assert "lint error line 1" in out


def test_hook_cli_entry(tmp_path, capsys):
    doc = tmp_path / "doc.md"
    doc.write_text("你好， 世界\n", encoding="utf-8")
    assert run_cli("hook", "--file", str(doc)) == result_check.EXIT_NOT_PASS
    assert "fw_punct_space" in capsys.readouterr().out


def test_hook_stdin_payload_variants(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text("你好， 世界\n", encoding="utf-8")
    clean = tmp_path / "clean.md"
    clean.write_text("正常说明文字。\n", encoding="utf-8")

    # Claude Code / Codex style
    out, _, code = hook.run_stdin(f'{{"tool_input": {{"file_path": "{bad}"}}}}')
    assert code == result_check.EXIT_NOT_PASS and "fw_punct_space" in out

    # Cursor style
    assert hook.run_stdin(f'{{"file_path": "{clean}"}}') == ("", "", result_check.EXIT_OK)

    # Generic args style
    assert hook.run_stdin(f'{{"args": {{"file_path": "{clean}"}}}}') == ("", "", result_check.EXIT_OK)

    # Empty, invalid JSON, or missing file_path degrade silently to 0
    assert hook.run_stdin("") == ("", "", result_check.EXIT_OK)
    assert hook.run_stdin("not json") == ("", "", result_check.EXIT_OK)
    assert hook.run_stdin("{}") == ("", "", result_check.EXIT_OK)

