# Tasks

## 1. 同步 README 文档

- [x] 1.1 更新 `README.md`：补齐 `Antigravity`、写后 Hook 快检流程与 5 工具 Hook 文件/信任提示、`rulemason hook` 与 `result-check --file` 命令表、`prose-hygiene` 写作原则说明、合并/卸载与离线边界
- [x] 1.2 同步更新 `README.en.md`，确保「Common commands」与中文命令表完全一致

## 2. 同步 `website/` 与 `pyproject.toml`

- [x] 2.1 更新 `website/index.html` 与 `website/en/index.html`：补齐 `Antigravity`、统一 OpenSpec 2.0 命令名、拆分 `result-check`/`hook` 与 Jev 文案检查、替换为 `v0.8.54` 真实 `rulemason init --tools cursor --yes` 输出、补齐 Hook 安全/卸载说明与 `result-check --file` / `hook`
- [x] 2.2 更新 `pyproject.toml` 的 `description` 与 `keywords`，补齐 `Antigravity` / `antigravity`

## 3. 验证与收尾

- [x] 3.1 运行 `uv run pytest tests/test_templates.py tests/test_repo_cjk_typography_ci.py`、`uv run ruff check .` 与 `openspec validate sync-docs-and-website-v0854 --strict`
- [x] 3.2 写入 `verification.md` 记录结果
