## ADDED Requirements

### Requirement: result-check 支持 --file 直检文本文件
`rulemason result-check` SHALL 支持 `--file <path>` 与 `--record <path>` 互斥二选一输入。传入 `--file` 时 MUST 以 UTF-8 读取文件内容并构造 `{"text": <content>, "source": {"kind": "file", "id": <path>}}` 运行检查；报告格式、预设解析、`--json` 与退出码（0 通过或仅提示 / 1 失败或无法判断 / 2 输入错误）MUST 与 `--record` 保持一致。

#### Scenario: 直检 Markdown 文件命中提示仍为 exit 0
- **WHEN** 用户运行 `rulemason result-check --file doc.md --preset hint` 且 `doc.md` 命中推荐短名
- **THEN** 输出含状态「提示」的报告且退出码为 0

#### Scenario: 直检 Markdown 文件严格模式命中为 exit 1
- **WHEN** 用户运行 `rulemason result-check --file doc.md --preset strict` 且 `doc.md` 命中推荐短名
- **THEN** 输出含状态「失败」的报告且退出码为 1

#### Scenario: 同时传或都缺 --record 与 --file
- **WHEN** 用户同时提供 `--record` 与 `--file`，或两者都未提供
- **THEN** CLI 报错退出，不执行检查

#### Scenario: --file 文件缺失或无法按 UTF-8 解码
- **WHEN** `--file` 指向不存在的文件或非 UTF-8 二进制文件
- **THEN** 返回 exit 2 并给出可读错误说明
