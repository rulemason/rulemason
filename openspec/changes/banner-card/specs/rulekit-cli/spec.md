## MODIFIED Requirements

### Requirement: 交互运行时显示启动画面

标准输入与标准输出都是终端时，`rulemason init`（未带 `--plan`、`--json`、`--yes`）SHALL 在预检之前显示启动画面。画面含半格像素图标（一匹奔马背上骑着一只兔，10 行、26 列）、一行产品名 `rulemason` 与版本号、口号「让 AI 写的代码，读起来像人写的。」，并说明本次会做什么、先列出计划确认后才写入。终端放得下整张卡时，图标 SHALL 在左、文字在右，并画静态圆角框。启动画面 MUST NOT 等待输入、MUST NOT 播放动画，MUST NOT 显示块字母字标与「只管三件事」；其余子命令与非交互运行 MUST NOT 显示。

#### Scenario: 交互运行 init

- **WHEN** 用户在终端运行 `rulemason init`
- **THEN** 先显示启动画面与本次说明，再进入预检与工具选择

#### Scenario: 图标在字标上方

- **WHEN** 用户在放得下整张卡的 UTF-8 终端运行 `rulemason init`
- **THEN** 启动画面有静态圆角框，图标在左侧且每行不超过 26 列，右侧是 `rulemason` 与版本号、口号和本次说明，含「让 AI 写的代码，读起来像人写的。」、「这次会选工具，放好规则和入口」、「补齐 lint 与方案写法。」与「先列出计划，你确认后才写入。」，没有块字母字标，没有「只管三件事」

#### Scenario: 带参数或非交互

- **WHEN** 运行 `rulemason init --plan`、`rulemason init --tools claude --yes`，或输出被重定向
- **THEN** 不显示启动画面，输出与改动前相同

### Requirement: 不带参数运行显示常用命令

在交互终端不带任何参数运行 `rulemason` SHALL 显示启动画面与常用命令（`init`、`check`、`update`、`result-check`、`key`、`--help`），每行中文说明在左、命令在右，以 0 退出。非交互环境不带参数运行 MUST 保持原有的用法报错与退出码 2。

#### Scenario: 终端里只敲 rulemason

- **WHEN** 用户在终端运行 `rulemason`
- **THEN** 显示启动画面与常用命令，说明「接入项目」在左、`rulemason init` 在右，其中有一行 `rulemason key` 与说明「配置本机 Jev 密钥」，退出码 0

#### Scenario: 脚本里不带参数

- **WHEN** 脚本以非交互方式运行 `rulemason`
- **THEN** 打印用法报错，退出码 2

### Requirement: 启动画面按终端能力降级与配色

设置了 `NO_COLOR` 时启动画面 MUST NOT 输出颜色转义，图标 SHALL 以单一前景色画出。终端宽度小于 60 列、标准输出的编码无法写出块字符，或在 Windows 上既不在 Windows Terminal（没有 `WT_SESSION`）也不在 VS Code 一类终端（没有 `TERM_PROGRAM`）时，MUST 不画图标与圆角框，改为一行「rulemason 版本号」，其余文字照常显示。宽度不小于 60 列且能画出块字符、但放不下整张卡时，图标 SHALL 在文字上方，MUST NOT 画圆角框与块字母字标。有颜色时，图标里的马 SHALL 用天空蓝系的 256 色，兔身 SHALL 用樱粉系的 256 色、兔的阴影深一档，使兔与马的色相分得开，兔身在暗底与浅底终端上都清楚。

#### Scenario: NO_COLOR

- **WHEN** 设置 `NO_COLOR=1` 后在终端运行 `rulemason init`
- **THEN** 启动画面不含 ANSI 颜色转义，图标仍以块字符画出

#### Scenario: 终端太窄

- **WHEN** 终端宽度为 50 列
- **THEN** 不显示图标与圆角框，只显示「rulemason 版本号」与口号及其余文字

#### Scenario: 中等宽度不画框

- **WHEN** 终端能写出块字符，宽度不小于 60 列，但放不下一整张卡
- **THEN** 图标在文字上方，不画圆角框，不画块字母字标，口号与其余文字照常显示

#### Scenario: Windows 旧控制台

- **WHEN** 在 Windows 的 cmd.exe 或 conhost 中的 PowerShell 运行 `rulemason`，没有 `WT_SESSION` 与 `TERM_PROGRAM`
- **THEN** 不画图标与圆角框，只显示「rulemason 版本号」与口号和常用命令

#### Scenario: Windows Terminal

- **WHEN** 在 Windows Terminal 运行 `rulemason`（有 `WT_SESSION`），宽度放得下整张卡
- **THEN** 画图标与圆角框，不画块字母字标

#### Scenario: 马蓝兔粉

- **WHEN** 未设置 `NO_COLOR`，在终端运行 `rulemason`
- **THEN** 马的像素带天空蓝系的 256 色转义，兔身的像素带樱粉系的 256 色转义；同一字符位上下两种颜色时，上像素做前景、下像素做背景画出
