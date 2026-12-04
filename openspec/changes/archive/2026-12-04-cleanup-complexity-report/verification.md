# 实施验证

## 安装与复算

2026-12-04，在仓库外分别从基线 `v0.8.42` 与本次工作区运行 `uv build --wheel`，在隔离环境用 `uv pip install` 安装。两份 wheel 沿用开发版本号。临时项目只含公开构造的样例。

| 入口与命令 | 实测结果 |
| --- | --- |
| 旧 wheel 接入两个工具，换装新 wheel，运行 `rulemason check --json`、`rulemason update --yes` | 更新前为 `next.code=update`，更新后该项消失。两个报告副本的 SHA-256 均与清单一致。 |
| 新 wheel 执行 `rulemason init --tools claude,codex --yes` | 两份脚本均已安装，校验值与升级所得相同。 |
| 在 Git 基线工作树和改后工作树按清理说明以 Ruff 0.17.3 和 ESLint 9.39.4 取数 | 同名样例 `parse` 为 19 → 1，新增 `readPart` 为 7。Python 的文件豁免和行内豁免均未遮住函数。 |
| 用 Node 22.22.2 调用安装副本的 `complexity-report.mjs`，传工具名、15、两侧物理根及对应 JSON | 两种语言的改后最高值均为 16，超过 15 与等于 15 的各 1 个。全空输入的数量均为 0，最高值为「无」。分别用首次接入和升级副本复算，`cmp` 逐字节一致。 |
| ESLint 以 `PROBE_MAX=0` 先保留行内抑制，再加 `--no-inline-config` 重测 | 普通及抑制列表合计的报告与关闭内联配置的报告逐字节一致。 |

前端实际样例使用 JavaScript，未安装 TypeScript 和 HTML 解析插件；纯 Python 环境缺 Node 时按清理说明保留 Ruff 输入。未执行包发布或项目部署。

## 审查与回归

实现前运行 `rulemason judge --change cleanup-complexity-report` 得到 3 pass、0 review、0 block。先观察到旧探针拒绝显式零阈值、缺少报告脚本和旧副本升级用例失败，再分别验证修正。探针与分发的既有断言有两处契约更新：

- 副本文件名从三项改为四项，仍逐项核对目录实物与 `SKILL_FILES`。
- 原先 0 属于无效阈值，现在分别验证 0 和正值生效；负数、小数、非数字、未传与空白仍拒绝，并核对新的报错文字。

对本次 diff 做行为保持复查，复用已有清单和升级逻辑。独立审查第一轮 0 block、2 review：修正测试以有效仓内路径覆盖消息列表缺失；按保存根路径解释 Windows 与 POSIX 报告，新增跨盘符复算回归。第二轮 0 block、0 review。最终脚本另用 ESLint 9.39.4 加本仓库的 `lint/eslint-base.mjs` 检查通过。没有界面文案或判断规则改动。

最终工作区运行 `uv run ruff check .` 无报错，`uv run pytest` 为 785 passed（172.90 秒），`openspec validate cleanup-complexity-report --strict` 通过。

## 设计估算对照

按新增行、修改前后行数较大的一侧计数。报告脚本 156 / 160 行（实际 / 估计），探针 2 / 6 行，清理说明 6 / 14 行，副本清单 1 / 1 行，模板测试 10 / 18 行，报告测试 102 / 135 行，升级测试 14 / 20 行。
