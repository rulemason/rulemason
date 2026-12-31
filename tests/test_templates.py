"""模板与 skill 测试：init 用的包内模板、skill 正文与阶段三模板、共享 workflow-gates 与 OpenCode 审查子代理。"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from conftest import write

from rulemason import check, init, prose_hygiene, shared

ROOT = shared.SOURCE_ROOT
TEMPLATES = shared.TEMPLATES
SKILL = ROOT / "skills/rulemason"


def _frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    head, body = text.removeprefix("---\n").split("\n---\n", 1)
    return yaml.safe_load(head), body


def _effect(meta: dict, action: str, resource: str) -> str | None:
    """按 OpenCode 的 last-match 规则求值；这里静态模拟 Wildcard.match，不含运行时默认规则。"""
    effect = None
    for rule in meta["permissions"]:
        if fnmatch.fnmatchcase(action, rule["action"]) and fnmatch.fnmatchcase(resource, rule["resource"]):
            effect = rule["effect"]
    return effect


# ---------- 1. init 用的包内模板 ----------

def test_no_template_references_sibling_rulemason():
    for path in [*TEMPLATES.iterdir(), *SKILL.rglob("*")]:
        if path.is_file() and not path.name.startswith("."):      # 跳过 .DS_Store 等本机文件
            assert "../rulekit/" not in path.read_text(encoding="utf-8"), path


def test_skill_is_body_files_and_templates_ship_with_engine():
    listed = sorted(p.name for p in SKILL.iterdir() if not p.name.startswith("."))
    assert listed == sorted(shared.SKILL_FILES) == [
        "SKILL.md", "cleanup-report.mjs", "cleanup.md", "complexity-probe.mjs", "complexity-report.mjs",
    ]
    engine_templates = ROOT / "src/rulemason/judge/templates"
    assert sorted(p.name for p in engine_templates.iterdir()) == ["judge.yaml", "judge_cases.yaml", "judgments.yaml"]


def test_agents_template_has_headings_blocks_and_pending_marks():
    text = (TEMPLATES / "AGENTS.md.tmpl").read_text(encoding="utf-8")

    for heading, name in (("Code style", "code-style"), ("Workflow gates", "workflow-gates")):
        assert f"## {heading}\n\n<!-- rulemason:{name} -->\n<!-- /rulemason:{name} -->" in text
    assert "## 红线（不可违反）" in text and "待 /rulemason 补充" in text
    assert "每个文件第一行用一句话写它是干什么的" not in text            # 不展开共享正文


def test_blocks_reference_generated_copies():
    code_style = (TEMPLATES / "code-style.block.md").read_text(encoding="utf-8")
    gates = (TEMPLATES / "workflow-gates.block.md").read_text(encoding="utf-8")

    assert ".rulemason/rules/code-style.md" in code_style and ".rulemason/rules/python.md" in code_style
    assert ".rulemason/rules/workflow-gates.md" in gates
    entries = (TEMPLATES / "claude.block.md").read_text(encoding="utf-8") + (TEMPLATES / "opencode.jsonc.tmpl").read_text(encoding="utf-8")
    for rel in init.ON_DEMAND_RULES:                               # 写作类规则不导入入口，只在 Code style 块写明何时读
        assert f".rulemason/{rel}" in code_style and rel not in entries, rel
    assert "--preset" not in code_style and "只分发不扫仓" not in code_style   # 这一块每次会话都读，只写阅读场合


def test_claude_block_imports_rules_and_maps_simplify_step():
    claude = (TEMPLATES / "claude.block.md").read_text(encoding="utf-8")
    imports, mapping = claude.split("\n\n", 1)

    assert imports.splitlines() == [
        "@AGENTS.md",
        "@.rulemason/rules/code-style.md",
        "@.rulemason/rules/python.md",
        "@.rulemason/rules/react.md",
        "@.rulemason/rules/agent-coding-caution.md",
        "@.rulemason/rules/workflow-gates.md",
    ]
    assert "/simplify" in mapping and "代码逻辑" in mapping and "行为保持" in mapping
    assert ".rulemason/rules/workflow-gates.md" in mapping           # 不可用时的退路指向项目内副本
    assert "rules/python.md" not in mapping and "rules/react.md" not in mapping   # 没有该语言的项目会删掉含这些路径的行
    # 本仓库的 CLAUDE.md 手写：模板按本仓库的语言（有 Python、没有 React）过滤，直接引用 rules/
    own = check.for_languages(claude, ROOT, shared.list_files(ROOT))
    assert (ROOT / "CLAUDE.md").read_text(encoding="utf-8") == own.replace(".rulemason/", "")
    # 其余模板（其他工具的入口、共用标记块）都不出现 /simplify；共享正文的同类检查在 test_workflow_gate_uses_automatic_review_not_simplify
    for path in TEMPLATES.iterdir():
        if path.is_file() and path.name != "claude.block.md" and not path.name.startswith("."):  # 跳过目录与 .DS_Store
            assert "/simplify" not in path.read_text(encoding="utf-8"), path.name


def test_opencode_and_ruff_templates_point_to_copies():
    opencode = json.loads((TEMPLATES / "opencode.jsonc.tmpl").read_text(encoding="utf-8"))
    ruff = (TEMPLATES / "ruff.toml.tmpl").read_text(encoding="utf-8")

    assert opencode["instructions"] == [
        ".rulemason/rules/code-style.md",
        ".rulemason/rules/python.md",
        ".rulemason/rules/react.md",
        ".rulemason/rules/agent-coding-caution.md",
        ".rulemason/rules/workflow-gates.md",
    ]
    assert 'extend = "$extend"' in ruff and "select" not in ruff


def test_workflow_spec_template_is_project_specific_and_references_copy():
    text = (TEMPLATES / "workflow-gates-spec.md.tmpl").read_text(encoding="utf-8")

    assert text.startswith("# workflow-gates Specification")
    assert "## Purpose" in text
    assert "### Requirement: Apply 后自动精简并审查" in text
    assert ".rulemason/rules/workflow-gates.md" in text
    assert "MUST NOT 复制共享检查点正文" in text
    assert "## 自动精简与代码审查（apply 后）" not in text


# ---------- 2. skill 正文 ----------

def test_skill_reads_check_json_and_lists_every_code():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    assert "运行 `rulemason check --json`" in skill and "`next.code`" in skill and "`text`" in skill
    table = skill[skill.index("## 1. 识别"):skill.index("## 2. 补项目信息")]
    for code in ("fix_manifest", "init", "fix_gitignore", "update", "fill_project_info", "upgrade_machine", "manual_lint", "none"):
        assert f"`{code}`" in table, code
    assert "rulemason init --plan" in skill and "rulemason --version" in skill
    assert "uv tool install rulemason" in skill and "github.com" not in skill
    assert "check.py" not in skill and "configure.py" not in skill


def test_skill_stage_order_and_guards():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    order = [skill.index(title) for title in ("## 2. 补项目信息", "## 3. 日常巡检", "## 4. 启用判断（可选", "## 5. 建立 ruff 基线", "## 6. 建立 ESLint 基线", "## 7. 存量清理（可选", "## 8. 汇报")]
    assert order == sorted(order)
    assert "不改 rulemason 标记块" in skill
    assert "项目没有 git 时，说明判断层需要 git" in skill
    assert "去掉「自动识别，请确认」" in skill
    assert "MUST NOT 复制共享检查点正文" in skill and "语义等价的 requirement" in skill
    assert "只读，不改文件（例外见「不可违反」）" in skill and "唯一的例外是用户确认的 ruff 基线计划" in skill and "不代填 key" in skill
    assert "rulemason judge --template judgments" in skill and "rulemason key" in skill
    assert "templates/judgments.yaml" not in skill                       # 模板不再随 skill 复制


def test_skill_ruff_baseline_section():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    section = skill[skill.index("## 5. 建立 ruff 基线"):skill.index("## 6. 建立 ESLint 基线")]

    assert "转到「5. 建立 ruff 基线」" in skill
    for text in ("--select I001,F401 --extend-exclude __init__.py --force-exclude --fix", "extend-immutable-calls", '"scripts/**" = ["T201"]',
                 "# 接入前遗留，改到该文件时清掉", "用户确认后才运行", "ruff 通过，无需建立基线"):
        assert text in section, text
    for name in ("fastapi.Depends", "fastapi.Query", "fastapi.Security", "typer.Option", "typer.Argument"):
        assert f'"{name}"' in section, name
    assert "不加 `--unsafe-fixes`" in section and "不用 `# noqa`" in section and "`--diff`" in section
    assert "「判断用的红线规则」一行（旧写法「红线规则：…」一行同理）改为列出用户确认的规则 id" in skill


def test_skill_eslint_baseline_section():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    section = skill[skill.index("## 6. 建立 ESLint 基线"):skill.index("## 7. 存量清理")]

    assert "转到「6. 建立 ESLint 基线」" in skill
    for step in ("**统计**", "**列给用户确认**", "**确认后照做**"):            # 与 ruff 基线同样的步骤
        assert step in section, step
    for text in ("--format json", "// 接入前遗留，改到该文件时清掉", "不提高全局复杂度上限", "不整条关规则",
                 "`--rule` 会盖过配置里按文件写的豁免", "**旧口径的全局放宽**", "基础规则没有报错，无需建立 ESLint 基线", "参数前加 `--`"):
        assert text in section, text


def test_skill_asks_once_about_judgment_when_conditions_met():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    step = next(line for line in skill.splitlines() if line.startswith("8. **问一次判断层**"))
    assert "只问不做，本次不进入第 4 节" in step and "判断审 OpenSpec 方案、界面文案与直接改动的说明" in step and "直接改动的判断仍会用到" in step
    assert "说明启用条件与覆盖范围" in skill


def test_skill_sensitive_areas_and_direct_rules():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "**先走 OpenSpec 的区域**" in skill and "先走 OpenSpec 的区域：暂无" in skill and "检查点会让 AI 先起一个最小 OpenSpec change" in skill
    assert "`target: direct`" in skill and "`direct-` 前缀" in skill and "block 阈值起始为 0" in skill
    assert "没有「先走 OpenSpec 的区域」一行时，提一句可以补" in skill

def test_skill_legacy_cleanup_section():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    entry = skill[skill.index("## 7. 存量清理（可选，用户提出时才做）"):skill.index("## 8. 汇报")]
    assert "`cleanup.md`" in entry and "没读到就停下" in entry
    assert entry.index("第 1 节") < entry.index("`cleanup.md`")                  # 先过入口闸门，再读清理正文
    assert "**先存证据**" not in entry and "refactor(cleanup):" not in entry      # 清理正文只住 cleanup.md
    section = (SKILL / "cleanup.md").read_text(encoding="utf-8")
    plan_steps = section[section.index("1. **规划**"):section.index("2. **先存证据**")]
    assert "最后一个有实际改动的步骤" in plan_steps and "同一文件跨步" in plan_steps
    assert "随计划确认" in plan_steps and "仓库外的固定目录" in plan_steps
    evidence = section[section.index("2. **先存证据**"):section.index("3. **代理指令**")]
    for text in ("范围、对应提交号", "`baseline`", "`step N`", "`final`"):
        assert text in evidence, text
    resume = section[section.index("4. **恢复**"):section.index("5. **主会话复核**")]
    assert 'git diff --stat <提交号> HEAD -- ":(literal)$path"' in resume
    assert "git status --short" in resume and "git diff --cached" in resume
    assert "补测" in resume and "保留原始基线" in resume
    finish = section[section.index("6. **收尾**"):]
    assert "证据目录" in finish and "用户明确同意删除" in finish
    assert "refactor(cleanup-step): <模块> 第 N 步" in finish and "每步各提交一次" in finish
    assert "还有实改没做完时" in finish and "收尾到此为止" in finish
    assert "不是这里 1–6 的流程编号" in finish and "实改全部做完后" in finish
    assert "refactor(cleanup): <仓库相对路径>" in finish and "不补空提交" in finish
    assert "每次以目录名收尾时" in finish
    assert "本轮未解除的暂缓路径和原理由" in finish and "逐文件列出仍暂缓的项" in finish
    history = section[section.index("**按提交判定范围**"):section.index("**诊断**")]
    for text in ("HEAD", "%s", "%b", ":(literal)", "完整路径", "空格", "该次提交树",
                 "文件只覆盖自身", "src/api-v2", "后来新增", "无法定位", "提交号", "保留候选"):
        assert text in history, text
    assert 'Cleanup-Deferred: ["src/api/old client.py", "等待上游稳定"]' in history
    for text in ("严格后代", "非空理由", "单列", "后续完成", "越界", "并行"):
        assert text in history, text

    assert len(section.strip().splitlines()) <= 70
    for step in ("**规划**", "**先存证据**", "**代理指令**", "**恢复**", "**主会话复核**", "**收尾**"):
        assert step in section, step
    for text in ("共用模块", "不要为了缩小改动面要求「不新建文件」", "git worktree add --detach", "不要把改前代码经 stdin 交给 lint",
                 "git diff --stat", "不重做已完成的部分", "「改既有测试时」", "「重构等价性」", "本 skill 不提交",
                 "用户确认后再做", "临时目录放在仓库外", "git worktree remove --force", "先用本机缓存离线安装", "有未提交改动时先剔除",
                 "不改任何文件", "接入前遗留", "ARG,ERA,BLE,S110,T201", "npx --yes jscpd@5.4.2", "uvx pylint@4.1.3",
                 "不改项目的 lint 配置", "空出这一列", "2 到 3 个", "高、中、低", "最多 5 个", "最多 3 个",
                 "没有子代理就串行", "通读该模块", "不把诊断或进度写入 `.rulemason/`", "refactor(cleanup):",
                 "不带模块名时只输出诊断", "再按模块拆开计数", "仓库外临时目录", "用完删掉", "命令失败",
                 "说要做存量清理", "离线", "下载失败", "由用户提交", "--output-format json",
                 "不把队列写入文件", "工作区干净的排在有未提交改动的前面", "模块路径字典序",
                 "高、中、低只标在行旁", "这次不做", "要先提交的路径", "不进入该模块",
                 "仍算未完成", "先取暂缓例外，再判其余路径完成", "下次独立诊断按 Git 重算", "不再抽样", "不改下一个模块的文件",
                 "行数从多到少", "先排除刚收尾的范围", "这次没有要做的模块", "不决定先后",
                 "有未提交文件的模块里", "也不看高、中、低", "排序后第一条",
                 "这次要做的事", "不算这次要清的内容", "同一次诊断",
                 "不写入文件", "也不是用户确认", "具体改哪些等进入该模块后的计划",
                 "这两种都不写这次要做的事", "哪一类软指标不算这次要清的内容",
                 "不写具体改哪些",
                 "`init`、`fix_manifest`、`upgrade_machine`、`update` 时按第 1 节停下",
                 "为 `fill_project_info`、`manual_lint`、`fix_gitignore`、`none` 时继续",
                 "缺首行注释单列", "抽样所见，至少", "被读源码断言钉住", "与第一个调用方放在同一步", "直接在当前工作区",
                 "不改任何文件，也不创建证据目录", "lint 忽略、不入库的目录", "冻结时钟", "`eslint-disable` 增减",
                 "每个 `export` 都要有外部引用", "对照当前提交核对清单", "实测超标个数与最高值",
                 "`complexity-probe.mjs`", "PROBE_ROOT", "项目 lint 实际检查过的", "不在 worktree 里装依赖", "低于 9"):
        assert text in section, text
    principles = section[:section.index("**入口**")]                   # 原则在入口之前，统领后文的做法
    for text in ("别处按名字或原文依赖的东西不动", "先植入一处改动看它失败", "指标是手段", "放弃这处重构，不去满足 lint",
                 "行为差异逐项写进汇报", "笔记写明提交号", "同一组参数"):
        assert text in principles, text
    plan = section[section.index("**修一个模块**"):section.index("1. **规划**")]
    for text in ("拆到下一档以内", "当前上限留余量", "不承诺减行", "过期锚点", "改写成渲染断言", "由主会话统一跑"):
        assert text in plan, text
    agent = section[section.index("3. **代理指令**"):section.index("4. **恢复**")]    # 这一段原样交给每个代理，写到别处代理收不到
    for text in ("附上本文开头的七条原则", "交主会话", "拆函数按计划选定的复杂度目标", "不补首行注释", "透传大量参数",
                 "等价性自查表", "「被测试钉住」的结论附测试文件与行号", "「没被钉住」的结论附检索用的命令",
                 "影响重构取舍的判断", "源码文件与行号或可复算的比对命令"):
        assert text in agent, text
    gate = skill[skill.index("## 1. 识别"):skill.index("## 2. 补项目信息")]
    assert "`next.code` 只作第 7 节的入口闸门" in gate and "说要做存量清理" in gate
    assert "巡检与这次清理开始时相同" in gate and "不把上次巡检写入文件" in gate
    assert "不贴识别表" in gate and "不列写着「齐全」的行" in gate and "不诊断也不改文件" in gate
    assert "按这次对话的第一次清理处理" in gate
    assert "可以继续时的展示按第 1 节" in section
    report = skill[skill.index("## 8. 汇报"):]
    assert "收尾不以全文开头" in report and "要停下时仍贴全文并停下" in report
    description = next(line for line in skill.splitlines() if line.startswith("description:"))
    assert "存量清理" in description


def test_cleanup_diagnostic_priority():
    body = (SKILL / "cleanup.md").read_text(encoding="utf-8")
    queue = body[body.index("**只诊断**"):body.index("**按提交判定范围**")]
    keys = ("工作区干净", "超标函数数", "软指标条数", "行数从多到少", "模块路径字典序")
    positions = [queue.index(key) for key in keys]
    assert positions == sorted(positions)
    for text in ("测试文件默认单列", "有超标、未测、确认零超标", "只合抽过样的", "不编造例子"):
        assert text in queue
    history = body[body.index("**按提交判定范围**"):body.index("**诊断**")]
    assert "可能漏了完成标记" in history and "阶段提交号" in history
    metrics = body[body.index("**诊断**"):body.index("**复杂度探针**")]
    assert "--min-lines 5 --min-tokens 50" in metrics and "检测下限" in metrics
    assert "只传 Python 生产文件" in metrics and "退出码 8 且仅报 R0801" in metrics
    assert "--ignore-noqa" in metrics and "未测" in metrics
    assert "--show-files -- <文件清单>" in metrics and "--select C901,E902" in metrics
    probe = body[body.index("**复杂度探针**"):body.index("**逐函数复杂度报告**")]
    assert "--no-inline-config" in probe and "filePath" in probe
    assert "前端生产文件" in probe and "统一为仓库相对路径" in probe
    assert "合并去重" in probe and "保留其他目录" in probe
    assert probe.index("旧路径") < probe.index("按目录分组")
    assert "下一候选目录" in probe and "上级目录的依赖" in probe
    assert "收尾" in probe and "git ls-files" in probe and "禁止换目录" in probe
    finish = body[body.index("6. **收尾**"):]
    assert "按「只诊断」的范围与排序重算" in finish and "不再抽样" in finish


def test_cleanup_impact_analysis():
    body = (SKILL / "cleanup.md").read_text(encoding="utf-8")
    plan = body[body.index("**修一个模块**"):body.index("用户确认后再做")]
    for text in ("文件内生产调用", "文件外生产调用", "仅测试引用", "实际调用点", "动态分派",
                 "刻意保留", "检索命令与范围", "模块外路径及所属模块", "变更参数前", "实参求值", "副作用和异常"):
        assert text in plan, text
    assert plan.index("删除候选") < plan.index("再安排重构")
    review = body[body.index("5. **主会话复核**"):body.index("6. **收尾**")]
    for text in ("实际差异与清单", "删除前", "全仓", "动态拼接", "按键汇总", "不自动删除"):
        assert text in review, text


def test_cleanup_evidence_integrity():
    body = (SKILL / "cleanup.md").read_text(encoding="utf-8")
    history = body[body.index("**按提交判定范围**"):body.index("**诊断**")]
    assert "两行各缩进两个空格" in history and "不吞下一条" in history
    records = re.findall(r"`Cleanup-Deferred: (\[.+?\])`", history)
    assert len(records) == 2
    assert "\\n" not in records[0] and records[1].count("\\n  ") == 2
    for record in records:
        assert json.loads(record.replace("\\n", "\n")) == ["src/api/old client.py", "等待上游稳定"]
    evidence = body[body.index("2. **先存证据**"):body.index("3. **代理指令**")]
    for text in ("git check-ignore", "实际排除", "失败数", "未存档", "植入差异"):
        assert text in evidence, text
    finish = body[body.index("6. **收尾**"):]
    for text in ("原始起点", "git diff -M --name-status -z", "git ls-files --others --exclude-standard",
                 "合并 A 项与未跟踪项", "R 项按旧、新路径另列", "场景、观测项和植入分别按唯一标识去重",
                 "完整拟稿", "commitlint", "不截断", "移走", "完整 lint"):
        assert text in finish, text


def test_cleanup_equivalence_evidence():
    section = (SKILL / "cleanup.md").read_text(encoding="utf-8")
    principles = section[:section.index("**入口**")]
    assert re.findall(r"^(\d+)\. ", principles, re.MULTILINE) == list("1234567")
    equivalence = principles.split("2. ", 1)[1].splitlines()[0]
    for text in ("改前提交", "共用文件", "执行到目标行为", "观测项", "实际执行者的最终汇总"):
        assert text in equivalence, text
    review = section[section.index("5. **主会话复核**"):section.index("6. **收尾**")]
    for text in ("调用链或实际数据", "保留原行为", "未覆盖项", "未完成", "复跑受影响的场景"):
        assert text in review, text


def test_cleanup_branch_triage_wording():
    section = (SKILL / "cleanup.md").read_text(encoding="utf-8")
    agent = section[section.index("3. **代理指令**"):section.index("4. **恢复**")]
    for text in ("拆函数之前先给分支归类", "提前返回", "映射表或派生表", "同一判断出现在多处的合并", "三类都不是才拆", "保留 `if` 是正常结果",
                 "不为减少分支引入只有一个实现的策略或多态", "要改数据形状才能消掉的分支", "「建议另起 change」",
                 "对映射表键的限制", "不改数据形状", "并附文件、行号与建议的改法"):
        assert text in agent, text
    report = section[section.index("**逐函数复杂度报告**"):section.index("**修一个模块**")]
    for text in ("分支合计只用来观察", "各函数复杂度减 1 后相加", "不当作要达到的目标", "Python 的嵌套函数", "嵌套函数移到外层"):
        assert text in report, text


def test_gates_simplify_checks_new_functions_by_name():
    gates = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")
    simplify = next(line for line in gates.splitlines() if line.startswith("**自动精简**"))
    assert "本次新增的函数先按名字在仓库里检索" in simplify and "改为复用" in simplify


def test_skill_common_red_line_candidates():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    step = skill[skill.index("2. **红线候选**"):skill.index("3. **样板与豁免**")]

    for trigger in ("有数据库访问", "有部署脚本或 CI 发布流程", "有区分生产环境的配置"):
        assert trigger in step, trigger
    for candidate in ("「线上数据库只读，迁移与改数据由人执行」", "「不代为发布到生产，发布由人触发」", "「生产凭据只给人用，AI 会话不使用生产写权限」"):
        assert candidate in step, candidate
    for text in ("「rulemason 常见红线（触发文件）」", "没有对应的东西就不提", "逐条请用户确认", "`.env.production`"):
        assert text in step, text
    assert "或「rulemason 常见红线」及触发它的文件" in skill


def test_skill_treats_fill_plan_as_part_of_the_upgrade():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for text in ("在终端里运行会询问是否补齐，由用户答 y；非交互环境（包括你代为运行）才加 `--yes`",
                 "补齐计划写进项目文件的内容", "不是项目自己加的规则", "升级产出，提交时与副本一起带上", "本 skill 不提交",
                 "补齐写进项目文件的内容属于这次升级，提交时与副本一起带上", "*_shared/openspec-base/*.yaml", "以 `rulemason update --dry-run` 列出的补齐计划为准",
                 "只查基础条目有没有缺，不能用来认定新增条目是基础版"):
        assert text in skill, text


# ---------- 2.1 复杂度探针 ----------

NODE = shutil.which("node")
# 加载探针配置，只输出各配置块的形状：规则、是否带解析器、插件名
PROBE_DUMP = ("const c = (await import(process.argv[1])).default;"
              "console.log(JSON.stringify(c.map((b) => ({rules: b.rules ?? null,"
              " parser: Boolean(b.languageOptions?.parser), plugins: Object.keys(b.plugins ?? {})}))));")


def _load_probe(env: dict[str, str]) -> subprocess.CompletedProcess:
    probe = (SKILL / "complexity-probe.mjs").as_uri()
    return subprocess.run([NODE, "--input-type=module", "-e", PROBE_DUMP, probe],
                          env={**os.environ, **env}, capture_output=True, text=True, encoding="utf-8", timeout=60)


def _fake_package(root: Path, name: str, body: str) -> None:
    write(root, f"node_modules/{name}/package.json", json.dumps({"name": name, "main": "index.js"}))
    write(root, f"node_modules/{name}/index.js", body)


@pytest.mark.skipif(NODE is None, reason="本机没有 Node，探针由接入项目的 ESLint 加载")
def test_complexity_probe_turns_on_complexity_only(tmp_path, monkeypatch):
    monkeypatch.delenv("PROBE_MAX", raising=False)
    env = {"PROBE_ROOT": str(tmp_path), "PROBE_MAX": "12"}
    bare = _load_probe(env)
    assert bare.returncode == 0, bare.stderr
    blocks = json.loads(bare.stdout)
    assert [b["rules"] for b in blocks if b["rules"]] == [{"complexity": ["error", 12]}]      # 规则只有 complexity
    assert not any(b["parser"] or b["plugins"] for b in blocks)                               # 没装的包不引入
    assert "TS 未测" in bare.stderr and "HTML 未测" in bare.stderr

    _fake_package(tmp_path, "typescript-eslint", "module.exports = { parser: { meta: { name: 'fake' } } };")
    _fake_package(tmp_path, "eslint-plugin-html", "module.exports = {};")
    full = _load_probe(env)
    blocks = json.loads(full.stdout)
    assert [b["rules"] for b in blocks if b["rules"]] == [{"complexity": ["error", 12]}]
    assert any(b["parser"] for b in blocks) and any(b["plugins"] == ["html"] for b in blocks)  # 从 PROBE_ROOT 解析到
    assert "未测" not in full.stderr

    relative = _load_probe({"PROBE_ROOT": ".", "PROBE_MAX": "12"})                           # 相对路径按当前目录展开
    assert relative.returncode == 0, relative.stderr
    missing_root = _load_probe({"PROBE_ROOT": "", "PROBE_MAX": "12"})
    assert missing_root.returncode != 0 and "PROBE_ROOT" in missing_root.stderr
    for value in ("0", "15"):
        result = _load_probe({"PROBE_ROOT": str(tmp_path), "PROBE_MAX": value})
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)[0]["rules"]["complexity"] == ["error", int(value)]
    for bad in ("", "  ", "abc", "-1", "12.5"):
        failed = _load_probe({"PROBE_ROOT": str(tmp_path), "PROBE_MAX": bad})
        assert failed.returncode != 0 and "PROBE_MAX 须为非负整数" in failed.stderr, bad
    assert _load_probe({"PROBE_ROOT": str(tmp_path)}).returncode != 0


@pytest.mark.skipif(NODE is None, reason="本机没有 Node，探针由接入项目的 ESLint 加载")
def test_complexity_probe_does_not_hide_broken_packages(tmp_path):
    """装了却加载失败的包照常报错；只有包本身没装才算「未测」。"""
    _fake_package(tmp_path, "typescript-eslint", "require('missing-inner-dep');")
    failed = _load_probe({"PROBE_ROOT": str(tmp_path), "PROBE_MAX": "12"})
    assert failed.returncode != 0 and "missing-inner-dep" in failed.stderr and "TS 未测" not in failed.stderr


def test_complexity_probe_avoids_console():
    """探针随 skill 放进项目，项目用 eslint . 时会扫到它：不能用 rulemason 基础规则禁用的 console。"""
    assert "console." not in (SKILL / "complexity-probe.mjs").read_text(encoding="utf-8")


# ---------- 3. 共享 workflow-gates 与审查子代理 ----------

def test_workflow_gates_fix_only_problems_this_change_introduced():
    text = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")

    assert "「红线规则」指命令表之后列出、供判断使用的实质类规则" in text
    assert "直到通过" not in text
    assert text.count("建议运行 `/rulemason` 建立基线") == 1                # 定义一次，下面三步引用它
    for step in ("2. 运行命令表的「ruff」", "4. 改了前端时", "4. **直接改完只跑 ruff 与测试**"):
        assert "按「只修本次引入」处理" in _line(text, step), step
    assert text.count("修掉本次改动引入的问题") == 1 and "改动前就有的问题不修" in text


def test_workflow_gate_uses_automatic_review_not_simplify():
    text = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")

    assert "自动代码审查" in text
    assert "自动精简与代码审查" in text
    assert "行为保持的自动精简" in text
    assert "先对本次 diff 执行行为保持的自动精简，再执行独立代码审查" in text
    assert "只处理本次变更中的重复、死代码、冗余抽象或过复杂逻辑" in text
    assert "必须保持需求、外部可观察行为与 API 不变" in text
    assert "不得为减少行数重写无关代码" in text
    assert "MUST" not in text                                            # 规矩正文用中文的「必须 / 不得」
    # 接入项目的 operations 提示与 rulemason remove 按原文引用这个小节标题
    assert "\n## apply 最后一个任务做完、汇报完成之前\n" in text
    assert "/simplify" not in text
    assert "简化检查" not in text
    assert "不等待人工逐条审核" in text
    phrases = (
        "独立于实现者",
        "所有工具权限均拒绝的审查子代理",
        "单独复审轮次",
        "只分析实现者提供的材料",
        "不读仓库其他文件、不运行命令",
        "最多两轮",
        "第二轮后仍有 block",
        "不再审第三轮",
        "verification.md",
        "估计行数",
        "判断回归",
        "停止实现",
        "block",
        "review",
        "pass",
        "自动修复",
        "新增行为有覆盖",
        "改变方案、规格或扩大范围",
        "不把逐条代码审核转交用户",
    )
    for phrase in phrases:
        assert phrase in text
    no_judge_steps = text.split("\n## 没有判断层的项目\n", 1)[1].split("\n## ", 1)[0]
    assert "自动精简" in no_judge_steps
    assert "自动代码审查" in no_judge_steps
    assert "文案检查依赖 Jev" in no_judge_steps
    assert "并跳过" in no_judge_steps


def test_opencode_reviewer_is_read_only_and_uses_max_variant():
    meta, body = _frontmatter(ROOT / ".opencode/agents/code-reviewer.md")

    assert meta["mode"] == "subagent"
    assert meta["model"] == "opencode-go/deepseek-v4.1-flash#max"
    assert "只读代码审查者" in body
    assert "没有任何工具权限" in body
    assert "本次 diff" in body
    assert "只凭任务消息提供的内容审查" in body
    assert "不调用任何工具" in body


def test_opencode_reviewer_permissions_deny_writes_shell_and_secrets():
    meta, _ = _frontmatter(ROOT / ".opencode/agents/code-reviewer.md")

    assert meta["permissions"] == [{"action": "*", "resource": "*", "effect": "deny"}]
    denied_actions = (
        ("edit", "rules/workflow-gates.md"),
        ("shell", "git diff --output=/tmp/review.diff"),
        ("bash", "git diff --output=/tmp/review.diff"),
        ("read", "rules/workflow-gates.md"),
        ("webfetch", "https://example.com"),
        ("websearch", "search"),
        ("question", "需要人工确认吗"),
        ("subagent", "*"),
        ("task", "*"),
        ("execute", "*"),
        ("skill", "*"),
        ("glob", "*"),
        ("grep", "*"),
        ("list", "*"),
        ("external_directory", "*"),
    )
    for action, resource in denied_actions:
        assert _effect(meta, action, resource) == "deny"

    secrets = (
        ".env", "app/.env", ".env.local", "app/.env.local", "prod.env", "secrets.env", ".envrc",
        "server.key", "certs/server.key", "id_rsa", "id_ed25519", "~/.ssh/id_rsa", ".npmrc", "app/.npmrc",
        ".netrc", ".pypirc", ".git/config", "nested/.git/config", "~/.config/jev-judge/env", "~/.config/rulemason/env",
        "~/.aws/credentials", "~/.docker/config.json", "~/.kube/config", "~/.config/opencode/auth.json",
        "~/.config/gh/hosts.yml", "~/.azure/token.json", "~/.config/gcloud/credentials.db",
        "credentials.json", "service-account-prod.json", "cert.p12", "cert.jks", "cert.keystore",
        ".git-credentials", "server.pem",
    )
    for secret in secrets:
        assert _effect(meta, "read", secret) == "deny"

    for example in (".env.example", "app/.env.example", ".env.sample", ".env.template"):
        assert _effect(meta, "read", example) == "deny"


# ---------- 4. 旧名不留遗漏 ----------

OLD_NAMES = ("rulekit", "jev-judge", "jev_judge")
OLD_KEY_PATH = ".config/jev-judge"                              # 唯一允许出现旧名的地方：judge 读旧 key 位置的兜底
TEXT_SUFFIXES = (".md", ".mjs", ".py", ".tmpl", ".toml", ".yaml")


def test_no_old_names_outside_judge_key_fallback():
    leftovers = []
    for top in ("src", "skills", "rules", "lint", "openspec-base"):
        for path in sorted((ROOT / top).rglob("*")):
            if path.suffix not in TEXT_SUFFIXES or "__pycache__" in path.parts:
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if any(name in line.replace(OLD_KEY_PATH, "") for name in OLD_NAMES):
                    leftovers.append(f"{path.relative_to(ROOT).as_posix()}:{n}")
    assert leftovers == []


def test_skill_handles_check_failure():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "命令以非 0 退出且输出不是 JSON 时" in skill and "原样转述这条提示" in skill


def test_react_rules_are_shared_and_project_neutral():
    text = (ROOT / "rules/react.md").read_text(encoding="utf-8")
    assert text.startswith("<!-- ") and "**React / TSX：**" in text
    for word in ("Next", "next-intl", "notFound", "gallery", "src/lib"):     # 项目名由 pre-commit 按本机私有词表拦截
        assert word not in text, word
    assert "react-hooks/exhaustive-deps" in text and "eslint-disable" in text
    ninth = _line(text, "9. ")
    assert "只有一处使用" in ninth and "包装组件" in ninth


def test_rules_wording_key_sections():
    code_style = (ROOT / "rules/code-style.md").read_text(encoding="utf-8")
    assert "\n## 九条之外\n" in code_style and "不提交密钥、凭证与本机绝对路径" in code_style
    assert [line[:2] for line in code_style.splitlines() if line[:1].isdigit()] == [f"{n}." for n in range(1, 10)]
    gates = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")
    assert "只能读一份文件的子代理" in gates and "命令表没有这一行时跳过" in gates
    assert "\n## 提交与推送\n" in gates and "类型(范围): 中文说明（change 名）" in gates
    commit = _section(gates, "提交与推送")
    assert "commitlint" in commit and "不用 amend" in commit and "推送前单独列出" in commit
    assert "--only" not in commit and "--pathspec-from-file" not in commit       # 共享正文只写原则，不写具体选项
    tests = _section(gates, "改既有测试时")
    assert "不删除、不放宽" in tests and gates.count("按「改既有测试时」一节处理") == 2
    assert "只带本次计划内的文件" in commit and "git worktree" in commit
    front = _line(gates, "4. 改了前端时")
    assert "按「只修本次引入」处理" in front and "建立基线（前端是 ESLint 基线）" in _line(gates, "「只修本次引入」指")   # 与 ruff 一步对称，不要求修既有问题
    python = (ROOT / "rules/python.md").read_text(encoding="utf-8")
    assert "logging" in python and "encoding=\"utf-8\"" in python
    boundary = _line(python, "- 新代码里要读字段的外部输入")
    assert "在入口解析成数据类或校验模型" in boundary and "内部函数靠类型，可空字段照判，不再逐层判空、判类型" in boundary
    ruff_line = _line(python, "- 机械部分由 ruff 检查")
    assert "继承共享的基础配置" in ruff_line and "注明原因" in ruff_line and "不逐行加 `noqa`" in ruff_line
    for path in ROOT.glob("rules/*.md"):
        assert "不把正文抄进项目指令，不手改副本" in path.read_text(encoding="utf-8").splitlines()[0], path.name


def test_code_style_external_operations_and_secrets():
    code_style = (ROOT / "rules/code-style.md").read_text(encoding="utf-8")
    section = code_style[code_style.index("\n## 外部操作与凭据\n"):]

    assert code_style.index("\n## 九条之外\n") < code_style.index("\n## 外部操作与凭据\n")
    assert len(section.strip().splitlines()) <= 15
    for text in ("项目指令对某类操作另有写明的从项目指令", "有写权限不等于可以写",
                 "**读**（不含密钥值与个人数据）：直接做",
                 "**写**", "发布、发送消息、推送 tag", "等用户同意", "同意只管这一次",
                 "**删除或作废**", "强推覆盖共享分支", "说不清会不会销毁的也算", "不执行，给出操作入口"):
        assert text in section, text
    for text in ("不让用户把密钥值贴进对话", "确认不会被提交", "只引用变量名", "不把密钥值打印到命令输出", "只检查是否存在",
                 "按泄露处理", "一个用途一把", "预发与生产分开"):
        assert text in section, text
    eighth = _line(code_style, "8. ")
    for text in ("静默改走另一条路径", "上游已保证的条件再加判断或包 `try`", "调用链里看得到", "看不出保证时不删检查"):
        assert text in eighth, text
    ninth = _line(code_style, "9. ")
    for text in ("不加、不留", "函数和文件", "直接内联", "带有自己逻辑的辅助函数不算"):
        assert text in ninth, text


def test_copy_voice_levels_unchanged():
    """项目判断规则照抄这三行，改一个字各项目就对不上。"""
    text = (ROOT / "rules/copy-voice.md").read_text(encoding="utf-8")
    levels = [line for line in text.splitlines() if line.startswith(("- 0 档", "- 1 档", "- 2 档"))]
    assert levels == [
        "- 0 档：模板：英文报错、占位符、翻译腔、框架自带没改过的文案，读者需要猜它在说什么",
        "- 1 档：生硬或做作：意思对，但有开发术语、公文腔、省略成分、标签式缩略；或者反过来文气、做作、堆修辞，不像平时说话",
        "- 2 档：自然：用词日常，直接说清楚发生了什么或要用户做什么，一遍读懂；正常的中文状态短句（加载中、提交失败请稍后再试）也算这一档；可以有本站固定用语，但不为了文气加字",
    ]


def test_artifact_base_limits():
    base = yaml.safe_load((ROOT / "openspec-base/artifact-rules.yaml").read_text(encoding="utf-8"))["rules"]
    assert any("60 行以内" in item for item in base["proposal"])
    assert any("500 个字符" in item for item in base["specs"])
    assert "Context 里的关键事实注明出处（文件与行，或可复现的命令），没有核实的标「未核实」" in base["design"]


def test_design_evidence_scope_and_distribution():
    design = check.base_artifact_rules()["design"]
    evidence = [item for item in design if "高风险决策" in item]
    assert len(evidence) == 1
    for phrase in ("仅对高风险决策", "关键事实", "代码位置", "推演", "实测结果",
                   "安全且低成本", "优先实测", "未核实", "独立审查"):
        assert phrase in evidence[0]
    assert check.project_artifact_rules(ROOT)["design"].count(evidence[0]) == 1


def test_design_evidence_upgrade_preserves_custom_config(tmp_path):
    path = "openspec/config.yaml"
    base = check.base_artifact_rules()
    base["design"] = [s for s in base["design"] if "高风险决策" not in s] + ["项目追加的约定"]
    original = {"context": "项目说明", "rules": base, "operations": {"apply": {"guidance": ["项目提示"]}}}
    text = yaml.safe_dump(original, allow_unicode=True, sort_keys=False, width=10000)
    text = text.replace("项目追加的约定", "项目追加的约定  # 保留原因")
    write(tmp_path, path, text)
    assert any("高风险决策" in item for item in check.artifact_rules_diff(tmp_path))

    plan = init.Plan()
    init.plan_artifact_rules(tmp_path, plan)
    assert (tmp_path / path).read_text(encoding="utf-8") == text
    updated = plan.writes[path]
    added = [line for line in updated.splitlines(keepends=True) if "高风险决策" in line]
    assert len(added) == 1
    assert updated.replace(added[0], "") == text
    assert updated.index("项目追加的约定") < updated.index(added[0])
    write(tmp_path, path, updated)
    assert not check.artifact_rules_diff(tmp_path)
    repeat = init.Plan()
    init.plan_artifact_rules(tmp_path, repeat)
    assert not repeat.writes


def test_design_evidence_preserves_unsupported_inline_list(tmp_path):
    path = "openspec/config.yaml"
    original = "rules:\n  design: [保留项目规则]\n"
    write(tmp_path, path, original)
    plan = init.Plan()
    init.plan_artifact_rules(tmp_path, plan)
    assert path not in plan.writes
    assert (tmp_path / path).read_text(encoding="utf-8") == original
    assert any("无法安全合并" in note for note in plan.notes)


def test_eslint_wording_per_file_and_react_equivalence():
    base = (ROOT / "lint/eslint-base.mjs").read_text(encoding="utf-8")
    assert "最复杂函数" not in base and "按文件追加条目" in base and "不提高全局上限" in base   # 旧口径教人全局取最大值
    react = (ROOT / "rules/react.md").read_text(encoding="utf-8")
    start = react.index("重构等价性")
    section = react[start:react.index("机械部分", start)]
    assert section.count("\n- ") == 8
    for text in ("`Map`", "`useState(() => …)`", "`react-hooks/exhaustive-deps`", "不改依赖数组", "重挂载"):
        assert text in section, text
    for name in ("antd", "Ant Design", "Space", "MUI", "Chakra"):          # 共享正文不写 UI 库名
        assert name not in section, name


RESIDENT_RULES = ("code-style.md", "python.md", "react.md", "agent-coding-caution.md", "workflow-gates.md")


def test_resident_rules_stay_within_budget():
    """每次会话常驻加载的正文有字数上限：要加一句，先合并或删掉一句（AGENTS.md「改共享规则」）。"""
    total = sum(len((ROOT / "rules" / name).read_text(encoding="utf-8")) for name in RESIDENT_RULES)
    assert total <= 10100, total


def test_rules_refactor_lessons_and_comment_defaults():
    code_style = (ROOT / "rules/code-style.md").read_text(encoding="utf-8")
    beyond = _section(code_style, "九条之外")
    for text in ("打桩", "保留原名转调", "对外接口文档", "日志原文"):
        assert text in beyond, text
    fifth = _line(code_style, "5. ")
    assert "默认不写注释" in fifth and "改动经过" in fifth
    react = (ROOT / "rules/react.md").read_text(encoding="utf-8")
    assert "超过三条语句" not in react
    assert "原因看不出时" in _line(react, "3. ") and "if (!item) return null" not in react
    gates = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")
    merge = _section(gates, "合并上游时")
    for text in ("在合并提交里修好", "另开提交", "经用户同意才跳过钩子"):
        assert text in merge, text
    assert gates.index("\n## 合并上游时\n") < gates.index("\n## 提交与推送\n")
    assert "在改前的提交上跑同一份测试" in gates and "单次通过不算结论" in gates
    assert "Notion" not in gates
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    commands = skill[skill.index("4. **命令表**"):skill.index("5. **项目工作流规格**")]
    assert "不抄共享规则里的口径" in commands


# ---------- 不走 OpenSpec 的改动与归档（spec-guard） ----------

def _section(text: str, heading: str) -> str:
    start = text.index(f"## {heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start:end if end != -1 else len(text)]


def _line(text: str, prefix: str) -> str:
    return next(line for line in text.splitlines() if line.startswith(prefix))


def test_skill_confirms_project_test_conditions():
    setup = _section((SKILL / "SKILL.md").read_text(encoding="utf-8"), "2. 补项目信息")
    conditions = _line(setup, "   **测试前提**")
    for phrase in ("确认", "命令表", "服务", "工具版本", "非敏感开关", "CI", "可选", "脱敏补跑方法",
                   "不记录凭据", "保留原命令", "不自动切换环境"):
        assert phrase in conditions


@pytest.fixture
def completion_report():
    text = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")
    return _section(text, "apply 最后一个任务做完、汇报完成之前")


def test_completion_reports_actual_coverage(completion_report):
    for phrase in ("verification.md", "失败优先", "未执行", "是否必需", "脱敏补跑方法",
                   "不适用", "无检查对象",
                   "比较范围", "仍跑必需检查", "不得报全过", "跳过", "原因"):
        assert phrase in completion_report


def test_completion_preserves_first_failure_evidence(completion_report):
    for phrase in ("改前失败数", "各失败首条原因", "改后复跑结果", "未存档", "不自动恢复旧代码"):
        assert phrase in completion_report


@pytest.fixture
def review_gate():
    text = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")
    return _section(text, "自动精简与代码审查（apply 后）")


def test_review_gate_requires_block_evidence(review_gate):
    for phrase in ("审查要求", "输入、预期、实际或推演", "规格或任务", "风险路径、条件和影响",
                   "实现者安全复核", "修前复现", "修后复测", "有反证", "记录尝试和结果",
                   "安全问题或缺条件时不得降级", "无法安全验证时立即记录缺失依据"):
        assert phrase in review_gate


def test_review_gate_checks_test_behavior(review_gate):
    tests = _line(review_gate, "- **测试**")
    for phrase in ("新增行为有覆盖", "行为出错时能否失败", "等价重构后能否通过",
                   "被测实现计算期望", "只查内部调用", "原文契约"):
        assert phrase in tests


def test_review_gate_limits_repeat_failures(review_gate):
    for phrase in ("同一检查连续失败两次", "共同假设", "用反例验证并记录结果或限制",
                   "第二轮后仍有 block",
                   "停止实现", "不再审第三轮"):
        assert phrase in review_gate


def test_gates_cover_direct_edits_with_four_paths():
    text = (ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8")
    assert "包住每一次改代码" in text
    direct = _section(text, "不走 OpenSpec 改代码时")
    for path in ("**改契约**", "**冲突**", "**未覆盖**", "**不改行为**"):
        assert path in direct, path
    assert "停下等用户确认" in direct and "不写 design" in direct and "不补写规格" in direct
    assert "用户要的就是改变主规格" in direct and "选改规格就按「改契约」走" in direct
    assert "openspec list --specs" in direct and "--no-scenarios" in direct
    assert "在 `openspec/specs/` 里检索" in direct and "命中主规格点名的测试按「冲突」处理" in direct
    assert "不跑自动精简与独立审查" in direct and "只做第 4 步" in direct
    assert "「先走 OpenSpec 的区域」" in direct and "项目没写这一项就跳过这条" in direct
    assert "rulemason judge --direct <文件>" in direct and "不贴代码" in direct and "判断未启用就跳过这一步" in direct
    for title in ("## 要做什么", "## 改哪些文件", "## 主规格与检索命中", "## 判路与理由"):           # 与引擎 DIRECT_SECTIONS 一致
        assert title in direct, title
    assert direct.index("rulemason judge --direct") < direct.index("4. **直接改完只跑 ruff 与测试**")      # 说明并进第 3 步，第 4 步编号不动


def test_gates_archive_merges_without_asking_and_hints_key_once():
    archive = _section((ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8"), "归档")
    chain = "`openspec archive <change 名> --yes && openspec validate --specs --strict && rulemason check`"
    assert chain in archive and archive.count("rulemason check") == 1
    assert "不就「是否同步主规格」询问用户" in archive and "verification.md" in archive
    assert "原样转述一次" in archive and "不代用户配置 key" in archive
    assert "正好是 3" not in archive                                # 提示条件只在 check 里算（test_check 的 judge_onboarding_hint 系列）


def test_archive_stops_before_check_on_failure():
    archive = _section((ROOT / "rules/workflow-gates.md").read_text(encoding="utf-8"), "归档")
    assert "退出码为 0 才执行下一步" in archive
    rejected = _line(archive, "- **归档失败**")
    assert "不校验、不巡检" in rejected and "说明文件状态" in rejected
    failed = _line(archive, "- **归档成功但校验失败**")
    assert "不运行巡检" in failed and "不重复归档" in failed
    assert "主规格已合并" in failed and "等用户决定" in failed and "已授权" in failed
    assert "只重跑后两步" in failed and "重验通过才巡检一次" in failed


def test_entry_blocks_say_read_before_direct_edits():
    gates = (TEMPLATES / "workflow-gates.block.md").read_text(encoding="utf-8")
    no_openspec = (TEMPLATES / "workflow-gates-no-openspec.block.md").read_text(encoding="utf-8")
    assert "不走 OpenSpec 改代码之前" in gates and "归档" in gates
    assert "ruff 与测试" in no_openspec and "改代码前读取该文件" in no_openspec


# ---------- 英文简版 README（docs-en） ----------

README_EN_URL = "https://github.com/rulemason/rulemason/blob/main/README.en.md"


def readme_commands(text: str, heading: str) -> list[str]:
    """README 命令表（heading 到下一个二级标题之间）里反引号中的命令；占位参数（「功能名」「<change-name>」）去掉，只留前面的部分。"""
    table = text[text.index(f"## {heading}\n"):]
    table = table[:table.index("\n## ", 1)]
    commands = re.findall(r"`([^`]+)`", table)
    return [re.split(r"\s+(?:[一-鿿]|<)", cmd)[0] for cmd in commands]


def test_english_readme_lists_every_common_command():
    zh = readme_commands((ROOT / "README.md").read_text(encoding="utf-8"), "常用命令")
    en = readme_commands((ROOT / "README.en.md").read_text(encoding="utf-8"), "Common commands")
    assert "rulemason init" in zh and "/rulemason" in zh and "rulemason judge --change" in zh
    missing = [cmd for cmd in zh if cmd not in en]                    # 比的是两张命令表，正文和网址里出现过不算
    extra = [cmd for cmd in en if cmd not in zh]                      # 中文删了命令、英文忘了删
    assert missing == [] and extra == [], f"README.en.md 的命令表缺少：{missing}，多出：{extra}"


def test_readme_links_use_full_urls_and_english_says_ui_is_chinese():
    zh = (ROOT / "README.md").read_text(encoding="utf-8")
    en = (ROOT / "README.en.md").read_text(encoding="utf-8")
    assert f"[English]({README_EN_URL})" in zh.split("\n## ", 1)[0]
    head = en.split("\n## ", 1)[0]
    assert "written in Chinese" in head and "(https://github.com/rulemason/rulemason/blob/main/README.md)" in head


def test_skill_and_readmes_cover_ci_gate_verification_and_fill():
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "补齐 CI 工作流计划" in skill
    fill_info = skill[skill.index("## 2. 补项目信息"):skill.index("## 3. 日常巡检")]
    assert "核对与补齐 CI" in fill_info and "读工作流原文" in fill_info
    assert "findings" not in fill_info
    audit = skill[skill.index("## 3. 日常巡检"):skill.index("## 4. 启用判断")]
    for text in ("**核对与补齐 CI**", "continue-on-error: true", "先在本地跑通", ".rulemason.yaml", "分支保护", "不代改仓库设置"):
        assert text in audit, text

    snippet = 'uv tool install "rulemason==$(sed -n \'s/^rulemason: *//p\' .rulemason.yaml)"'
    for name in ("README.md", "README.en.md"):
        doc = (ROOT / name).read_text(encoding="utf-8")
        assert snippet in doc and "uv run ruff check ." in doc and "uv run pytest" in doc, name
        assert "rulemason==<版本>" not in doc and "rulemason==<version>" not in doc, name


def test_prose_hygiene_rule_doc_covers_known_rules_and_passes_self_check():
    doc = (ROOT / "rules/prose-hygiene.md").read_text(encoding="utf-8")
    for rule in sorted(prose_hygiene.KNOWN_RULES):
        assert f"`{rule}`" in doc, rule
    assert prose_hygiene.find_hits(doc, list(prose_hygiene.RECOMMENDED_RULES)) == []


def test_cleanup_guidance_revisions_wording():
    section = (SKILL / "cleanup.md").read_text(encoding="utf-8")
    for text in (
        "只抽队列前 5 个未完成模块",
        "未抽样",
        "只合抽过样的",
        "被权限拒绝时先请用户放行这一条",
        "Python 写明新函数复杂度不超过多少",
        "状态载体",
        "对照项目「红线」一节写明碰到哪几条",
        "rulemason judge --direct <文件>",
        "分步不每步重跑，计划变了才重跑",
        "当前提交已变",
        "以重测数作改前数字",
        "只读审查",
        "整个 lint 范围量一遍",
        "改前数字取自笔记哪一份",
    ):
        assert text in section, text


def test_verification_denial_respects_existing_permission(completion_report):
    for phrase in ("组合命令被拒", "确认未执行", "独立的只读原命令", "明确获准", "单独执行一次",
                   "不拆分绕权", "状态不明", "未获准或有副作用时不重试"):
        assert phrase in completion_report
