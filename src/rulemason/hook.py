"""跨 AI 工具与 Git Hook 共用的单文件快检入口（本地、确定性、不调模型）。"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from rulemason import cjk_typography, prose_hygiene, result_check

HOOK_COMMAND = "rulemason hook --stdin"
MARKDOWN_SUFFIXES = frozenset({".md", ".mdx"})
PYTHON_SUFFIXES = frozenset({".py"})
JS_TS_SUFFIXES = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs"})
EXTERNAL_TIMEOUT = 30


def _check_markdown(path: Path) -> tuple[str, str, int]:
    try:
        record = result_check.load_text_record(path)
    except FileNotFoundError as exc:
        return "", f"rulemason hook：文件不存在：{exc.filename or path}", result_check.EXIT_INPUT_ERROR
    except UnicodeDecodeError as exc:
        return "", f"rulemason hook：文件不是有效 UTF-8：{path}（{exc}）", result_check.EXIT_INPUT_ERROR
    except OSError as exc:
        return "", f"rulemason hook：无法读取文件：{path}（{exc}）", result_check.EXIT_INPUT_ERROR

    requirements = {
        "schema": result_check.SCHEMA,
        "scope": "hook 单文件快检（Markdown）",
        "checks": [
            {
                "id": "cjk-typography",
                "type": result_check.CHECK_CJK_TYPOGRAPHY,
                "rules": sorted(cjk_typography.KNOWN_RULES),
            },
            {
                "id": "prose-hygiene",
                "type": result_check.CHECK_PROSE_HYGIENE,
                "rules": list(prose_hygiene.RECOMMENDED_RULES),
                "severity": prose_hygiene.SEVERITY_HINT,
            },
        ],
    }
    report = result_check.run_check(record, requirements)
    text = (
        result_check.render_human(report)
        if any(it.status != result_check.STATUS_PASS for it in report.items)
        else ""
    )
    return text, "", report.exit_code


def _run_external(binary: str, args: list[str]) -> tuple[str, str, int]:
    exe = shutil.which(binary)
    if exe is None:
        return "", "", result_check.EXIT_OK
    try:
        proc = subprocess.run(
            [exe, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=EXTERNAL_TIMEOUT,
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return "", f"rulemason hook：跳过 {binary}（{exc}）", result_check.EXIT_OK
    if proc.returncode != 0:
        output = ((proc.stdout or "") + (proc.stderr or "")).rstrip()
        return output, "", proc.returncode
    return "", "", result_check.EXIT_OK


def run(path: Path) -> tuple[str, str, int]:
    """按文件后缀路由单文件快检；返回 (stdout, stderr, exit_code)。"""
    if not path.is_file():
        return "", f"rulemason hook：文件不存在：{path}", result_check.EXIT_INPUT_ERROR
    suffix = path.suffix.lower()
    if suffix in MARKDOWN_SUFFIXES:
        return _check_markdown(path)
    if suffix in PYTHON_SUFFIXES:
        return _run_external("ruff", ["check", str(path)])
    if suffix in JS_TS_SUFFIXES:
        return _run_external("eslint", [str(path)])
    return "", "", result_check.EXIT_OK


def extract_file_path(payload: Any) -> str | None:
    """从各 AI 工具的写后 Hook JSON 载荷提取文件路径；找不到返回 None。"""
    if not isinstance(payload, dict):
        return None
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict) and isinstance(tool_input.get("file_path"), str):
        return tool_input["file_path"]
    if isinstance(payload.get("file_path"), str):
        return payload["file_path"]
    args = payload.get("args")
    if isinstance(args, dict) and isinstance(args.get("file_path"), str):
        return args["file_path"]
    if isinstance(payload.get("path"), str):
        return payload["path"]
    return None


def run_stdin(raw: str) -> tuple[str, str, int]:
    """解析 stdin 中的 JSON 载荷并执行单文件快检；空/坏载荷或无路径时静默返回 0。"""
    if not raw.strip():
        return "", "", result_check.EXIT_OK
    try:
        payload = json.loads(raw)
    except ValueError:
        return "", "", result_check.EXIT_OK
    file_path = extract_file_path(payload)
    if not file_path or not file_path.strip():
        return "", "", result_check.EXIT_OK
    return run(Path(file_path))
