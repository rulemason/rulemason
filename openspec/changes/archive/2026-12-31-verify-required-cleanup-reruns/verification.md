# 验证记录

## 可观察期望

阶段通过不能替代最终必需验收，缺证不覆盖可确认的其他项目。

## 验证走查

- 方案后、实施前的 rulemason judge 各通过 3 项，无阻断和待审项。
- 原实现 11 项失败，隔离仓库逐项复跑如下。

| 用例 | 首因 | 复跑 |
|---|---|---|
| `test_early_success_does_not_grant_final[missing]` | 早期记录替代最终验证 | 通过 |
| `test_early_success_does_not_grant_final[not_run]` | 早期记录替代最终验证 | 通过 |
| `test_early_success_does_not_grant_final[no_proof]` | 缺少验收统计 | 通过 |
| `test_early_success_does_not_grant_final[last_skipped]` | 早期记录替代最终验证 | 通过 |
| `test_early_success_does_not_grant_final[failed]` | 早期记录替代最终验证 | 通过 |
| `test_stage_then_explicit_subset` | 早期记录替代最终验证 | 通过 |
| `test_prior_failure_retained` | 缺少验收统计 | 通过 |
| `test_final_subset_validation[None]` | 非法子集被接受 | 通过 |
| `test_final_subset_validation[value1]` | 非法子集被接受 | 通过 |
| `test_final_subset_validation[value2]` | 非法子集被接受 | 通过 |
| `test_final_subset_validation[scenario:s]` | 非法子集被接受 | 通过 |

- 补查与独立审查发现 4 项边界。未生成的最终文件误拦中间步骤，忽略全部最终记录又吞掉已知失败。修复为仅容许未来文件缺席。另复现最终数据代替阶段覆盖、后续整份报告缺失却显示全部通过。独立核对阶段覆盖，未知汇总返回空值，四例复测通过。
- 自动精简复用标识校验和既有统计。第二轮复核无阻断，新增断言复现阶段覆盖 2 项误算 3 项。复用阶段覆盖判定后通过。全量 1080 项通过，零跳过。两份接入项目隔离副本预览、连续两次升级及巡检成功。
- Ruff、变更严格校验及差异空白检查通过。没有修改用户界面、判断规则或模型，前端应用、文案、判断回归专项不适用。各文件未超过设计估计两倍。

## 差距与待决

按清单顺序判定，不执行命令。副本 B 未配置工作流。

## 回滚

还原技能脚本和说明，手工核对最终验收。
