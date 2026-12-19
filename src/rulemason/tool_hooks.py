"""5 个 AI 工具（Claude Code / Cursor / Codex / Antigravity / OpenCode）的项目级写后 Hook 合并与卸载。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rulemason.hook import HOOK_COMMAND

CLAUDE_SETTINGS = ".claude/settings.json"
CURSOR_HOOKS = ".cursor/hooks.json"
CODEX_HOOKS = ".codex/hooks.json"
ANTIGRAVITY_HOOKS = ".agents/hooks.json"
OPENCODE_PLUGIN = ".opencode/plugins/rulemason-hook.ts"

CODEX_TRUST_TIP = "Codex 首次启用项目 Hook 须在终端 /hooks 中手动审核并信任（.codex/hooks.json）"

OPENCODE_PLUGIN_TEMPLATE = """\
// 由 rulemason 生成：文件修改后调用本地单文件快检（rulemason hook --file）
const EDIT_TOOLS = new Set(["write", "edit", "apply_patch"]);

function pickFilePath(args: unknown): string | undefined {
  if (!args || typeof args !== "object") return undefined;
  const record = args as Record<string, unknown>;
  const raw = record.filePath ?? record.file_path ?? record.path;
  return typeof raw === "string" && raw.trim() ? raw : undefined;
}

export const RulemasonHookPlugin = async ({ $ }: { $: (...args: unknown[]) => unknown }) => ({
  "tool.execute.after": async (input: { tool?: string; args?: unknown }) => {
    if (!input.tool || !EDIT_TOOLS.has(input.tool)) return;
    const filePath = pickFilePath(input.args);
    if (!filePath) return;
    try {
      await $`rulemason hook --file ${filePath}`;
    } catch {
      // 快检命令本身非零退出或缺失时不中断会话
    }
  },
});

export default RulemasonHookPlugin;
"""


def _read_json_dict(root: Path, rel: str, plan: Any) -> dict[str, Any] | None:
    """读取并解析 JSON 对象；不存在返回 {}，损坏或非对象返回 None（不覆盖）。"""
    if rel in plan.writes:
        raw = plan.writes[rel]
    elif (root / rel).is_file():
        raw = (root / rel).read_text(encoding="utf-8")
    else:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        plan.notes.append(f"{rel} 不是合法 JSON：未修改，请手工检查后重试")
        return None
    if not isinstance(data, dict):
        plan.notes.append(f"{rel} 顶层不是 JSON 对象：未修改，请手工检查后重试")
        return None
    return data


def _dump_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _is_ours_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    if entry.get("command") == HOOK_COMMAND:
        return True
    inner = entry.get("hooks")
    return isinstance(inner, list) and any(
        isinstance(h, dict) and h.get("command") == HOOK_COMMAND for h in inner
    )


def _strip_ours_from_list(items: Any) -> tuple[list[Any], bool]:
    if not isinstance(items, list):
        return items, False
    kept = []
    changed = False
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("hooks"), list):
            inner_kept = [
                h for h in item["hooks"]
                if not (isinstance(h, dict) and h.get("command") == HOOK_COMMAND)
            ]
            if len(inner_kept) != len(item["hooks"]):
                changed = True
                if inner_kept:
                    kept.append({**item, "hooks": inner_kept})
                continue
        if _is_ours_entry(item):
            changed = True
            continue
        kept.append(item)
    return kept, changed


def _merge_matcher_hook(data: dict[str, Any], container_key: str, event: str, matcher: str) -> bool:
    container = data.setdefault(container_key, {})
    if not isinstance(container, dict):
        return False
    events = container.setdefault(event, [])
    if not isinstance(events, list):
        return False
    if any(_is_ours_entry(item) for item in events):
        return False
    events.append({
        "matcher": matcher,
        "hooks": [{"type": "command", "command": HOOK_COMMAND}],
    })
    return True


def _merge_cursor(data: dict[str, Any]) -> bool:
    data.setdefault("version", 1)
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        return False
    after = hooks.setdefault("afterFileEdit", [])
    if not isinstance(after, list):
        return False
    if any(_is_ours_entry(item) for item in after):
        return False
    after.append({"command": HOOK_COMMAND})
    return True


def _remove_matcher_hook(root: Path, rel: str, container_key: str, event: str, plan: Any, *, drop_version: bool = False) -> None:
    if not (root / rel).is_file() and rel not in plan.writes:
        return
    data = _read_json_dict(root, rel, plan)
    if data is None:
        return
    container = data.get(container_key)
    if not isinstance(container, dict) or event not in container:
        return
    kept, changed = _strip_ours_from_list(container[event])
    if not changed:
        return
    if kept:
        container[event] = kept
    else:
        del container[event]
    if not container:
        del data[container_key]
    if drop_version and not (set(data) - {"version"}):
        plan.deletes.append(rel)
    elif not data:
        plan.deletes.append(rel)
    else:
        plan.writes[rel] = _dump_json(data)


_MATCHER_SPECS = (
    ("claude", CLAUDE_SETTINGS, "hooks", "PostToolUse", "Edit|Write"),
    ("codex", CODEX_HOOKS, "hooks", "PostToolUse", "apply_patch|write_file"),
    ("antigravity", ANTIGRAVITY_HOOKS, "rulemason", "PostToolUse", "file_write"),
)


def plan_install(root: Path, tools: list[str], plan: Any) -> None:
    """为已选工具生成或合并项目级写后 Hook 配置（幂等、不覆盖用户已有条目）。"""
    for tool_id, rel, container_key, event, matcher in _MATCHER_SPECS:
        if tool_id not in tools:
            continue
        data = _read_json_dict(root, rel, plan)
        if data is not None and _merge_matcher_hook(data, container_key, event, matcher):
            plan.writes[rel] = _dump_json(data)
    if "codex" in tools and CODEX_TRUST_TIP not in plan.tips:
        plan.tips.append(CODEX_TRUST_TIP)
    if "cursor" in tools:
        data = _read_json_dict(root, CURSOR_HOOKS, plan)
        if data is not None and _merge_cursor(data):
            plan.writes[CURSOR_HOOKS] = _dump_json(data)
    if "opencode" in tools and not (root / OPENCODE_PLUGIN).exists() and OPENCODE_PLUGIN not in plan.writes:
        plan.writes[OPENCODE_PLUGIN] = OPENCODE_PLUGIN_TEMPLATE


def plan_remove_tools(root: Path, tools: list[str], plan: Any) -> None:
    """撤回指定工具的 rulemason 项目级 Hook 条目（变空则删文件，OpenCode 插件未改才删）。"""
    for tool_id, rel, container_key, event, _matcher in _MATCHER_SPECS:
        if tool_id in tools:
            _remove_matcher_hook(root, rel, container_key, event, plan)
    if "cursor" in tools:
        _remove_matcher_hook(root, CURSOR_HOOKS, "hooks", "afterFileEdit", plan, drop_version=True)
    if "opencode" in tools and (root / OPENCODE_PLUGIN).is_file():
        if (root / OPENCODE_PLUGIN).read_text(encoding="utf-8") == OPENCODE_PLUGIN_TEMPLATE:
            plan.deletes.append(OPENCODE_PLUGIN)
        else:
            plan.notes.append(f"{OPENCODE_PLUGIN} 已修改，保留未删；请自行检查或移除")
