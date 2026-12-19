## Purpose

提供跨 AI 工具与 Git Hook 共用的单文件写后快检入口 `rulemason hook --file <path>`，按后缀统一路由确定性检查并在缺失外部 linter 时安全降级。

## ADDED Requirements

### Requirement: hook 按文件后缀路由快检
CLI SHALL 提供 `rulemason hook --file <path>` 子命令，仅执行本地、确定性、无需联网的快检：`.md`/`.mdx` 运行 `cjk_typography`（`strict`）与 `prose_hygiene` 推荐三短名（`hint`）；`.py` 在可用时调用 `ruff check <file>`；`.js`/`.jsx`/`.ts`/`.tsx`/`.mjs` 在可用时调用 `eslint <file>`；其他后缀静默跳过并返回 0。MUST NOT 在 `hook` 中运行全量测试或调用 Jev。

#### Scenario: Markdown 文件运行排版与文案卫生检查
- **WHEN** 运行 `rulemason hook --file README.md` 且文件含 `fw_punct_space` 排版问题
- **THEN** 输出中文排版问题摘要并返回非 0 退出码

#### Scenario: Markdown 文件仅命中文案提示
- **WHEN** 运行 `rulemason hook --file note.md` 且文件无排版问题、仅命中 `prose_hygiene` 推荐短名
- **THEN** 输出提示信息且退出码为 0

#### Scenario: 不支持的后缀静默跳过
- **WHEN** 运行 `rulemason hook --file image.png`
- **THEN** 不报错且退出码为 0

### Requirement: 外部 linter 缺失时安全降级
当 `rulemason hook --file <path>` 处理 `.py` 或 JS/TS 文件而本机/项目未找到对应 linter（`ruff` 或 `eslint`）时，命令 SHALL 安全降级返回退出码 0，MUST NOT 报错卡死调用方。

#### Scenario: 未安装 ruff 时检查 Python 文件
- **WHEN** 运行 `rulemason hook --file app.py` 且 `PATH` 中不存在 `ruff`
- **THEN** 安全降级并返回退出码 0
