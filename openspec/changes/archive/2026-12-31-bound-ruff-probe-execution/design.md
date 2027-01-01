# Design

## Context

skills/rulemason/complexity-report.mjs 第 157、216、369、421 行显示队列的两次测量与增量审查共用同步进程接口，标准输入写入完整源码，缺少等待上限。Node 22.22.2 上曾观察到 Ruff 在处理 check.py 时停滞，确切触发条件未确定。

## Goals / Non-Goals

让每个无响应的 Ruff 调用可结束且不误报成功。不改变指标、Git 读取、ESLint 或安装行为。

## Decisions

### 进程与输入输出

Ruff 使用异步进程，直接传参数，同时读取输出并关闭标准输入。每次限时 10 秒，超时强制结束进程，沿用输出容量限制。否决仅增加同步等待时间，因为仍会阻塞大输入和输出的处理。

### 失败与证据

超时、信号、输入中断和输出截断都按未测处理。只接受正常退出的版本查询和正常或带诊断退出的检查。否决超时返回空数组，因为会把缺测写成确认无超标。

## Risks / Trade-offs

- [慢机器触发时限] → 保留缺口和已知硬指标，大文件双向传输及真实工具重复验证。
- [进程不响应或提前关闭输入] → 临时工具模拟忽略终止、提前输出及管道异常，验证不会挂起或误报通过。

## Migration Plan

更新技能后直接重算。回滚脚本和说明，恢复旧版时对外层命令另设时限。

## 改动估计

complexity-report.mjs 约 95 行，tests/test_ruff_probe.py 约 145 行，README.md 和 README.en.md 各约 4 行。proposal、design、tasks、verification.md、verification.json 及每份规格各约 45 行。
