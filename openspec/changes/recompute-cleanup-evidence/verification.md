# 验证记录

## 可观察期望

复跑不增加唯一覆盖。漏捕、矛盾、计划缺项或证据缺失不可标为通过。缺证不补零。

## 验证走查

- 方案后、实施前的 rulemason judge 各通过 3 项，无阻断和待审项。
- 初测 9 项失败，10 项只因旧入口拒绝任何调用而通过。先要求合法输入成功后再破坏记录，重测 19 项均失败，修复后逐项如下。

| 用例 | 首因 | 复跑 |
|---|---|---|
| `test_recompute_with_original_base` | 无证据入口 | 通过 |
| `test_incomplete_evidence[missing]` | 无证据入口 | 通过 |
| `test_incomplete_evidence[unplanned]` | 无证据入口 | 通过 |
| `test_incomplete_evidence[skipped]` | 无证据入口 | 通过 |
| `test_incomplete_evidence[no_proof]` | 无证据入口 | 通过 |
| `test_incomplete_evidence[no_file]` | 无证据入口 | 通过 |
| `test_incomplete_evidence[partial]` | 无证据入口 | 通过 |
| `test_missed_mutation[True]` | 无证据入口 | 通过 |
| `test_missed_mutation[False]` | 无证据入口 | 通过 |
| `test_bad_packet[base]` | 无证据入口 | 通过 |
| `test_bad_packet[scope]` | 无证据入口 | 通过 |
| `test_bad_packet[command]` | 无证据入口 | 通过 |
| `test_bad_packet[duplicate]` | 无证据入口 | 通过 |
| `test_bad_packet[duplicate_run]` | 无证据入口 | 通过 |
| `test_bad_packet[outside]` | 无证据入口 | 通过 |
| `test_bad_packet[link]` | 无证据入口 | 通过 |
| `test_bad_packet[inside]` | 无证据入口 | 通过 |
| `test_bad_packet[unknown]` | 无证据入口 | 通过 |
| `test_bad_packet[status]` | 无证据入口 | 通过 |

- 补查两项失败。test_no_false_item_pass 中只拦截总报告而单项仍显示通过。test_duplicate_status 中后写状态覆盖先前失败。为单项核对依据并检查重复字段后两项通过。
- 自动精简复用原有 Git 取数、范围与路径检查。隔离样例确认已提交与未暂存的同一文件仅计一次，两处命令均未被执行，仓库和外部记录不变。
- 独立审查发现附注标签被当成起点、纯零宽字符被当成证据、失败缺原因仍标为已核对。三个反例复现后分别校验提交对象、可见内容及失败原因，复测通过。用 Node 的 win32 路径接口复现分隔符差异，改用系统相对路径双向判定，当前平台仓库内目录反例通过。第二轮复核六项通过。
- 全量 1039 项通过，零跳过，两份接入项目隔离副本预览、连续更新和巡检通过。
- Ruff、变更严格校验及差异空白检查通过。没有修改用户界面、判断规则或模型，前端应用、文案、判断回归专项不适用。各文件未超过设计估计两倍。

## 差距与待决

仅复算显式列出的记录。未在 Windows 真机执行。隔离副本 B 未配置工作流。

## 回滚

停用 evidence，继续使用原有 history 和 stats。
