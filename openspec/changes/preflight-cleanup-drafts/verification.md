# 验证记录

## 可观察期望

按起点和阶段历史拟稿。缺证或空差异不能交付，长行与校验失败不截断原文。

## 验证走查

- 方案后、实施前的 rulemason judge 各通过 3 项，无阻断和待审项。
- 改前 15 项失败。命令行缺拟稿模式，无结构化输出。

| 用例 | 首因 | 复跑 |
|---|---|---|
| `test_stage_and_finish` | 无拟稿入口 | 通过 |
| `test_blocked_draft[skip]` | 无拟稿入口 | 通过 |
| `test_blocked_draft[stale]` | 无拟稿入口 | 通过 |
| `test_blocked_draft[outside]` | 无拟稿入口 | 通过 |
| `test_blocked_draft[missing]` | 无拟稿入口 | 通过 |
| `test_blocked_draft[wrong]` | 无拟稿入口 | 通过 |
| `test_blocked_draft[unmatched]` | 无拟稿入口 | 通过 |
| `test_blocked_draft[delete]` | 无拟稿入口 | 通过 |
| `test_approved_outside` | 无拟稿入口 | 通过 |
| `test_carry_and_release` | 无拟稿入口 | 通过 |
| `test_long_line_preserved[66]` | 无拟稿入口 | 通过 |
| `test_long_line_preserved[110]` | 无拟稿入口 | 通过 |
| `test_lint_requires_explicit_local_tool[commitlint.config.mjs]` | 无拟稿入口 | 通过 |
| `test_lint_requires_explicit_local_tool[.commitlintrc.yml]` | 无拟稿入口 | 通过 |
| `test_lint_requires_explicit_local_tool[package.json]` | 无拟稿入口 | 通过 |

- 首轮实现后 test_carry_and_release 的起点早于上一次完成提交，工具正确阻止重复收尾。保留反例并将新轮次起点放到前次完成后，回读通过。
- test_renamed_deferred_file 揭示已暂存改名可能丢失原理由。补查旧路径和新路径，缺确认阻塞，带原理由后通过。另验暂存后撤回工作区的范围外文件仍可见。
- 自动精简复用证据汇总、历史和暂缓解析。独立审查后复现 test_earlier_step_can_resolve 仅看当前步造成误拦截，改用整轮差异。test_unreadable_package_preserves_message 的链接用例误通过、损坏用例原文丢失。校验普通文件并安全报告错误后三例通过。第二轮复核六项通过。
- 离线构建并核对源包与安装包，隔离安装后检查新预设。初次模拟把工具目录链接列为范围外文件，修正样例忽略规则。本机已有 commitlint 19.8.1 在隔离仓库中按 100 字符与 8 字符标题上限分别通过与拒绝，拒绝前后原文一致。
- 全量 1059 项通过，零跳过。离线评估 18 项通过。两份接入项目隔离副本预览、连续更新和巡检通过。
- Ruff、变更严格校验及差异空白检查通过。没有修改用户界面、判断规则或模型，前端应用、文案、判断回归专项不适用。各文件未超过设计估计两倍。
- 发布预检追加 1 项，只有命令脚本和本地 Node 入口时，旧实现查找无扩展名的程序失败。显式启用校验后改用本地 Node 入口，拒绝和通过两种结果均符合预期。使用隔离目录模拟，未在 Windows 真机运行。

## 差距与待决

外部校验只覆盖受信任的本地工具，未运行真实接入项目的提交钩子。工作区归属需人工确认。隔离副本 B 未配置工作流。

## 回滚

停用 draft，继续按原有清理步骤人工核验。
