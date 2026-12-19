# Proposal

## Why

`v0.8.54` 已发布，新增了 `Antigravity` 支持、写后 Hook（5 工具自动合并）、`rulemason hook --file / --stdin` 与 `result-check --file`，且 `prose-hygiene.md` 已精炼为含 5 条原则与 3 组对照的写作指导。但 `README.md`、`README.en.md`、`website/index.html`、`website/en/index.html` 与 `pyproject.toml` 仍有过期信息（网站漏掉 `Antigravity`、保留旧 `/opsx:` 命令名、混淆 UI 文案检查与本地排版/套话检查、终端输出不含 `.cursor/hooks.json`）。

## What Changes

- 更新 `README.md` 与 `README.en.md`：补齐 `Antigravity`、写后 Hook 自动快检流程与 5 工具 Hook 配置说明、`rulemason hook` 与 `result-check --file` 常用命令（保持中英文命令表完全一致）、合并/卸载与离线边界说明。
- 更新 `website/index.html` 与 `website/en/index.html`：补齐 `Antigravity`、统一 OpenSpec 2.0 命令名、拆分 UI 文案检查与本地确定性 `result-check`/`hook`、用 `v0.8.54` 真实 `rulemason init --tools cursor --yes` 输出替换模拟终端。
- 更新 `pyproject.toml` 的 `description` 与 `keywords`，补齐 `Antigravity` / `antigravity`。
- **不做**：不修改任何运行时代码、规则正文、GIF/视频录制文件或 DNS/托管部署配置。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

无（纯文档与落地页同步，`.openspec.yaml` 标记 `skip_specs: true`）。

## Impact

- 影响文件：`README.md`、`README.en.md`、`website/index.html`、`website/en/index.html`、`pyproject.toml`。
