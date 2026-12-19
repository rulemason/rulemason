# Tasks

## 1. 实现 `result-check --file`

- [x] 1.1 在 `src/rulemason/result_check.py` 新增 `load_text_record(path)`（UTF-8 读取并构造 `{"text", "source"}`，缺失或解码失败抛可读错误）；在 `src/rulemason/cli.py` 增加互斥 `--file` 参数与错误处理；验证 `uv run ruff check .` 无新增问题
- [x] 1.2 在 `tests/test_result_check.py` 补测 `--file` + `--preset hint|strict`、`--record`/`--file` 互斥校验、文件不存在与非 UTF-8 退出码 2；运行 `uv run pytest tests/test_result_check.py` 确认通过

## 2. 实现 `rulemason hook --file`

- [x] 2.1 新增 `src/rulemason/hook.py` 实现后缀路由（`.md`/`.mdx` 跑 `cjk_typography` strict + `prose_hygiene` hint；`.py` 调 `ruff check`；JS/TS 调 `eslint`；其他后缀跳过；外部 linter 缺失或超时安全降级）并在 `src/rulemason/cli.py` 注册 `hook` 子命令
- [x] 2.2 新增 `tests/test_hook.py` 覆盖 Markdown 排版失败、仅提示放行、不支持后缀跳过、外部 linter 缺失降级与 `ruff`/`eslint` 命中透传；运行 `uv run pytest tests/test_hook.py` 确认通过

## 3. 验证与收尾

- [x] 3.1 运行 `uv run ruff check .`、`uv run pytest` 与 `openspec validate result-check-file-and-hook --strict`，确认全绿
- [x] 3.2 写入本 change 的 `verification.md`，记录各命令结果与改动文件实际行数对照 `design.md`
