# Design

## Context

- `src/rulemason/cli.py:78`：`result-check` 当前 `--record` 为 `required=True`，调用 `result_check.run_files` 或 `run_check(load_json(record_path), ...)`（`src/rulemason/cli.py:141-160`）。
- `src/rulemason/prose_hygiene.py:26-30`：已有 `RECOMMENDED_RULES = ("chatbot_closer", "signpost_opener", "not_just_contrast")`。
- `src/rulemason/cjk_typography.py`：已有 `KNOWN_RULES` 与 `preprocess`、`find_hits`，`result_check.py` 已内置 `cjk_typography` 与 `prose_hygiene` 两种检查类型。
- 5 个 AI 工具（`opencode`、`claude`、`cursor`、`codex`、`antigravity`）当前 Hook 配置文件格式与项目级支持边界**未核实**，因此拆为 Phase 2 独立 change，本 change 只交付与工具无关的 CLI 入口。

## Goals / Non-Goals

- Goals：一行命令直检 Markdown/文本文件；一个跨工具共用的 `rulemason hook --file <path>` 快检调度器；全离线、确定性、可单测。
- Non-Goals：不自动写各工具 Hook 配置；不做 `--fix`；不调用 Jev 网络接口；不跑全量测试。

## Decisions

1. **`result-check` 采用 `--record` 与 `--file` 互斥二选一**
   - 否决：把文件路径也塞进 `--record` 按扩展名猜——会让 JSON 解析错误与文本直检语义混淆，不利于脚本显式表达意图。
   - 否决：新增独立的 `md-check` 子命令——与既有 `result-check` 预设和报告 schema 重复。
2. **`--file` 构造的记录固定为 `{"text": <content>, "source": {"kind": "file", "id": <path>}}`**
   - 否决：额外引入新报告 schema——复用现有 `CheckReport` 与退出码（0 通过含提示 / 1 失败或无法判断 / 2 输入错误），下游工具零适配成本。
3. **新增独立模块 `src/rulemason/hook.py` 承担后缀路由与外部命令调用**
   - 否决：把路由逻辑堆进 `cli.py`——`cli.py` 只负责参数解析与分发（`src/rulemason/cli.py:1`），抽模块保持单文件小而清晰。
4. **外部 linter（`ruff` / `eslint`）缺失时静默降级返回 0**
   - 否决：缺失时返回非零退出——会让未装 Python/Node lint 的项目或纯文档环境在 Hook 中反复报错打断工作流。

## Risks / Trade-offs

- [`.py`/`.js` 存量项目未建基线时 Hook 报大量旧错] → 对策：后续接入项目时配合基线配置，或按需提供 `--only-diff`（本期先按单文件执行，避免复杂度膨胀）。
- [`--file` 遇到二进制文件或非 UTF-8 编码] → 对策：捕获 `UnicodeDecodeError` / `OSError`，归一为 exit 2 输入错误并输出可读说明。
- [外部 linter 执行超时或不存在] → 对策：用 `shutil.which` 预检，子进程加 `timeout=30`，缺失时输出简短提示或静默跳过并返回 0。

## Migration Plan

- 上线顺序：纯新增能力（`--file` 与 `hook` 子命令），不影响任何既有命令或副本；合并发版后各项目即可在脚本、Git Hook 或 CI 中按需调用。
- 回滚方式：移除 `hook` 子命令与 `--file` 参数即可；既有 `--record`、`init`、`update`、`check` 无任何改动。

## Estimated Files

- 修改 `src/rulemason/cli.py`（约 +35 行）
- 修改 `src/rulemason/result_check.py`（约 +25 行，增加 `load_text_record` / 文件读取辅助）
- 新增 `src/rulemason/hook.py`（约 +110 行）
- 修改 `tests/test_result_check.py`（约 +55 行）
- 新增 `tests/test_hook.py`（约 +120 行）
