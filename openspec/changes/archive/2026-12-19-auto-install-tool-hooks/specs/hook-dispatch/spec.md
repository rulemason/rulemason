## ADDED Requirements

### Requirement: hook 支持 --stdin 解析各工具 JSON 载荷
`rulemason hook` SHALL 支持 `--stdin` 与 `--file <path>` 互斥二选一。传入 `--stdin` 时 MUST 使用标准库 JSON 解析输入并按 `tool_input.file_path`、`file_path`、`args.file_path`、`path` 顺序提取文件路径，随后复用 `--file` 相同的后缀路由与降级逻辑。输入为空、不是合法 JSON 或不包含文件路径时 MUST 静默返回退出码 0，不依赖 `jq` 等外部工具。

#### Scenario: Claude Code PostToolUse 载荷
- **WHEN** 向 `rulemason hook --stdin` 传入 `{"tool_input": {"file_path": "doc.md"}}` 且 `doc.md` 含 `fw_punct_space`
- **THEN** 执行 Markdown 快检并返回非 0 退出码

#### Scenario: Cursor afterFileEdit 载荷
- **WHEN** 向 `rulemason hook --stdin` 传入 `{"file_path": "clean.md"}`
- **THEN** 静默通过并返回退出码 0

#### Scenario: 空输入或无文件路径载荷
- **WHEN** 向 `rulemason hook --stdin` 传入 `{}` 或非 JSON 文本
- **THEN** 静默降级并返回退出码 0
