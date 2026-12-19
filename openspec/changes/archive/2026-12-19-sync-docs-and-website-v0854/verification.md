# Verification

## 改动摘要

- [README.md](../../../README.md) 与 [README.en.md](../../../README.en.md)：补齐 `Antigravity`、写后 Hook 自动快检说明与流程图、5 工具 Hook 配置表（含 Codex `/hooks` 信任提示）、`rulemason hook --file` 与 `result-check --file` 常用命令、`prose-hygiene` 写作原则与对照说明、合并/卸载与离线运行边界。
- [website/index.html](../../../website/index.html) 与 [website/en/index.html](../../../website/en/index.html)：补齐 `Antigravity`、统一为 OpenSpec 2.0 命令名、拆分确定性 `result-check`/`hook` 与需判断层的 UI 长文案检查、用本机实测 `rulemason 0.8.54` 的 `rulemason init --tools cursor --yes` 输出替换模拟终端（18 个文件，含 `.cursor/hooks.json` 与 4 个 skill 文件）、补齐 Hook 合并/卸载安全说明。
- [pyproject.toml](../../../pyproject.toml)：在 `description` 与 `keywords` 中补齐 `Antigravity` / `antigravity`。

## 检查结果

| 检查项 | 命令 | 结果 |
|---|---|---|
| 模板与排版测试 | `uv run pytest tests/test_templates.py tests/test_repo_cjk_typography_ci.py` | 通过（55 passed in 0.96s；含中英文 README 命令表一致校验与中文排版校验） |
| ruff | `uv run ruff check .` | 通过（`All checks passed!`） |
| OpenSpec 校验 | `openspec validate sync-docs-and-website-v0854 --strict` | 通过（`skip_specs: true`） |
| 判断（Jev） | 无代码逻辑变更 | 跳过 |
| 前端 lint / 文案检查 | 无前端工程 / 无界面文案 | 跳过 |

## 备注

- 模拟终端输出取自本机 `rulemason 0.8.54` 在仅含 `main.py` 的新临时 Git 仓库中实跑 `rulemason init --tools cursor --yes` 的真实 stdout。
- 尚未提交与推送；`rulemason.com` 托管更新需提交推送到 `main` 后生效。
