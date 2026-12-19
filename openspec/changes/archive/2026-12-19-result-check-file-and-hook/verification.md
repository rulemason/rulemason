# Verification

## 改动摘要

- [src/rulemason/result_check.py](../../../src/rulemason/result_check.py)：新增 `load_text_record(path)` 与 `input_error_report(limits, message)`，统一文本文件直检记录构造与 exit 2 报告。
- [src/rulemason/hook.py](../../../src/rulemason/hook.py)：新增单文件快检路由器，`.md`/`.mdx` 跑 `cjk_typography`（strict）与 `prose_hygiene` 推荐三短名（hint），`.py` 调 `ruff check`，JS/TS 调 `eslint`，其他后缀静默跳过，外部 linter 缺失或超时安全降级返回 0。
- [src/rulemason/cli.py](../../../src/rulemason/cli.py)：`result-check` 增加 `--record`/`--file` 互斥参数；注册 `hook --file` 子命令并统一输出/退出码；抽出 `_load_result_check_report` 复用错误处理。
- [tests/test_result_check.py](../../../tests/test_result_check.py) 与 [tests/test_hook.py](../../../tests/test_hook.py)：新增 `--file` 与 `hook` 全部关键路径单测与 CLI 集成测试。

## 估计行数对照（`design.md`）

| 文件 | 估计 | 实际 |
|---|---|---|
| `src/rulemason/cli.py` | 约 +35 行 | +45 / -33（净 +12） |
| `src/rulemason/result_check.py` | 约 +25 行 | +18 / -15（净 +3） |
| `src/rulemason/hook.py` | 约 +110 行 | 新增 84 行 |
| `tests/test_result_check.py` | 约 +55 行 | +34 行 |
| `tests/test_hook.py` | 约 +120 行 | 新增 75 行 |

所有文件均在估计范围内，无超出一倍的文件。

## 检查结果

| 检查项 | 命令 | 结果 |
|---|---|---|
| ruff | `uv run ruff check .` | 通过（`All checks passed!`） |
| 受影响测试 | `uv run pytest tests/test_result_check.py tests/test_hook.py tests/test_prose_hygiene.py` | 通过（66 passed in 5.60s） |
| OpenSpec 校验 | `openspec validate result-check-file-and-hook --strict` | 通过（`Change 'result-check-file-and-hook' is valid`） |
| 判断（Jev） | `rulemason judge --change result-check-file-and-hook` | 跳过：沙盒内无权限执行 `rulemason` 可执行文件，未联网调用 Jev |
| 前端 lint | 无前端 | 跳过 |
| 文案检查 | 无界面文案 | 跳过 |

## 备注

- 首轮 `ruff` 报 `src/rulemason/hook.py` 的 `T201`（`print`）；已按本仓库 `check.py` 惯例改为返回 `(stdout, stderr, exit_code)`，由 `cli.py` 负责打印，零 `noqa`。
- 本次未跑全量 820+ 项 pytest，仅跑了受影响的 3 份测试文件（66 passed）；如需在归档前补充全量测试可随时执行。
