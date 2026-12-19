"""5 个 AI 工具的项目级 Hook 合并、幂等、损坏 JSON 保护与卸载测试。"""
from __future__ import annotations

import json

from rulemason import init, tool_hooks
from rulemason.hook import HOOK_COMMAND


def test_install_all_five_tools_and_idempotent(tmp_path):
    tools = ["claude", "cursor", "codex", "antigravity", "opencode"]
    plan = init.Plan()
    tool_hooks.plan_install(tmp_path, tools, plan)

    claude = json.loads(plan.writes[tool_hooks.CLAUDE_SETTINGS])
    assert claude["hooks"]["PostToolUse"] == [{
        "matcher": "Edit|Write",
        "hooks": [{"type": "command", "command": HOOK_COMMAND}],
    }]

    cursor = json.loads(plan.writes[tool_hooks.CURSOR_HOOKS])
    assert cursor == {"version": 1, "hooks": {"afterFileEdit": [{"command": HOOK_COMMAND}]}}

    codex = json.loads(plan.writes[tool_hooks.CODEX_HOOKS])
    assert codex["hooks"]["PostToolUse"][0]["matcher"] == "apply_patch|write_file"
    assert tool_hooks.CODEX_TRUST_TIP in plan.tips

    agy = json.loads(plan.writes[tool_hooks.ANTIGRAVITY_HOOKS])
    assert agy["rulemason"]["PostToolUse"] == [{
        "matcher": "file_write",
        "hooks": [{"type": "command", "command": HOOK_COMMAND}],
    }]

    assert plan.writes[tool_hooks.OPENCODE_PLUGIN] == tool_hooks.OPENCODE_PLUGIN_TEMPLATE

    # 写盘后再跑一次应完全幂等（无新写入）
    for rel, content in plan.writes.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    second = init.Plan()
    tool_hooks.plan_install(tmp_path, tools, second)
    assert second.writes == {}


def test_install_preserves_existing_user_hooks(tmp_path):
    cfg = tmp_path / tool_hooks.CLAUDE_SETTINGS
    cfg.parent.mkdir(parents=True)
    user_data = {
        "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo guard"}]}],
            "PostToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo log"}]}],
        },
        "customKey": True,
    }
    cfg.write_text(json.dumps(user_data, indent=2), encoding="utf-8")

    plan = init.Plan()
    tool_hooks.plan_install(tmp_path, ["claude"], plan)
    merged = json.loads(plan.writes[tool_hooks.CLAUDE_SETTINGS])
    assert merged["customKey"] is True
    assert merged["hooks"]["PreToolUse"] == user_data["hooks"]["PreToolUse"]
    assert len(merged["hooks"]["PostToolUse"]) == 2
    assert merged["hooks"]["PostToolUse"][0]["hooks"][0]["command"] == "echo log"
    assert merged["hooks"]["PostToolUse"][1]["hooks"][0]["command"] == HOOK_COMMAND


def test_malformed_json_is_not_overwritten(tmp_path):
    cfg = tmp_path / tool_hooks.CURSOR_HOOKS
    cfg.parent.mkdir(parents=True)
    cfg.write_text("{broken json", encoding="utf-8")

    plan = init.Plan()
    tool_hooks.plan_install(tmp_path, ["cursor"], plan)
    assert tool_hooks.CURSOR_HOOKS not in plan.writes
    assert any("不是合法 JSON" in n for n in plan.notes)


def test_remove_preserves_user_hooks_and_deletes_empty_files(tmp_path):
    # Claude 同时含用户 hook 与 rulemason hook → 只删 rulemason 条目
    claude_cfg = tmp_path / tool_hooks.CLAUDE_SETTINGS
    claude_cfg.parent.mkdir(parents=True)
    claude_cfg.write_text(json.dumps({
        "hooks": {
            "PostToolUse": [
                {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo keep"}]},
                {"matcher": "Edit|Write", "hooks": [{"type": "command", "command": HOOK_COMMAND}]},
            ],
        },
    }), encoding="utf-8")

    # Cursor 仅含 rulemason hook → 删除整个文件
    cursor_cfg = tmp_path / tool_hooks.CURSOR_HOOKS
    cursor_cfg.parent.mkdir(parents=True)
    cursor_cfg.write_text(json.dumps({
        "version": 1,
        "hooks": {"afterFileEdit": [{"command": HOOK_COMMAND}]},
    }), encoding="utf-8")

    # OpenCode 插件未改 → 删除
    plugin = tmp_path / tool_hooks.OPENCODE_PLUGIN
    plugin.parent.mkdir(parents=True)
    plugin.write_text(tool_hooks.OPENCODE_PLUGIN_TEMPLATE, encoding="utf-8")

    plan = init.Plan()
    tool_hooks.plan_remove_tools(tmp_path, ["claude", "cursor", "opencode"], plan)

    assert tool_hooks.CURSOR_HOOKS in plan.deletes
    assert tool_hooks.OPENCODE_PLUGIN in plan.deletes
    assert tool_hooks.CLAUDE_SETTINGS not in plan.deletes
    updated_claude = json.loads(plan.writes[tool_hooks.CLAUDE_SETTINGS])
    assert updated_claude["hooks"]["PostToolUse"] == [
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo keep"}]},
    ]


def test_remove_keeps_modified_opencode_plugin(tmp_path):
    plugin = tmp_path / tool_hooks.OPENCODE_PLUGIN
    plugin.parent.mkdir(parents=True)
    plugin.write_text("// user edited\n", encoding="utf-8")

    plan = init.Plan()
    tool_hooks.plan_remove_tools(tmp_path, ["opencode"], plan)
    assert tool_hooks.OPENCODE_PLUGIN not in plan.deletes
    assert any("已修改，保留未删" in n for n in plan.notes)
