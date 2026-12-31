# 验证记录

## 可观察期望

只有证据完整且必需检查通过时返回 0。缺证返回 1，结构错误返回 2。

## 验证走查

- 方案后、实施前的 rulemason judge 各通过 3 项，无阻断和待审项。
- 新增验证入口前，19 项失败。共同首因为命令行尚不识别预设，格式错误用例还缺 JSON 报告。各项复跑如下。

| 用例 | 首因 | 复跑 |
|---|---|---|
| `test_complete_and_markdown` | 预设未注册 | 通过 |
| `test_no_false_pass[failed-detail0]` | 预设未注册 | 通过 |
| `test_no_false_pass[not_run-detail1]` | 预设未注册 | 通过 |
| `test_no_false_pass[not_applicable-detail2]` | 预设未注册 | 通过 |
| `test_no_false_pass[no_changes-detail3]` | 预设未注册 | 通过 |
| `test_no_false_pass[passed-detail4]` | 预设未注册 | 通过 |
| `test_no_false_pass[passed-detail5]` | 预设未注册 | 通过 |
| `test_optional_missing_method_and_missing_required` | 预设未注册 | 通过 |
| `test_no_actual_execution` | 预设未注册 | 通过 |
| `test_before_count_and_retest` | 预设未注册 | 通过 |
| `test_bad_shape[patch0]` | 预设未注册 | 通过 |
| `test_bad_shape[patch1]` | 预设未注册 | 通过 |
| `test_bad_shape[patch2]` | 预设未注册 | 通过 |
| `test_bad_shape[patch3]` | 预设未注册 | 通过 |
| `test_bad_shape[patch4]` | 预设未注册 | 通过 |
| `test_omitted_scope_and_before` | 预设未注册 | 通过 |
| `test_archived_headings_are_not_evidence[inspect-ci-execution-steps-10]` | 预设未注册 | 通过 |
| `test_archived_headings_are_not_evidence[verify-cleanup-history-and-counts-13]` | 预设未注册 | 通过 |
| `test_archived_headings_are_not_evidence[compare-archive-requirement-warnings-12]` | 预设未注册 | 通过 |

- 第十四至十六批历史文件原有标题检查通过。分别仅提供 10、13、12 的改前总数时，新入口均返回 1，没有复原历史明细。
- 自动精简复用原报告、退出码和输入错误处理。首轮审查后新增反例，终端转义字符原样输出，深层输入在 2000 层时未复现，在 30000 层时出现递归错误。转义不可打印字符，捕获过深输入后两项复测通过。调整帮助顺序，分别隔离必需项、范围、改前声明、首因与复跑依据，相关测试合计 59 项通过。
- 第二轮独立复核六项通过，全量 1015 项通过，零跳过。两个接入项目隔离副本预览、连续两次更新及巡检通过。
- Ruff、变更严格校验及差异空白检查通过。没有修改用户界面、判断规则或模型，前端应用、文案、判断回归专项不适用。各文件未超过设计估计两倍。
- 发布预检追加 5 项，改前均失败。范围、通过依据、阻塞原因、补跑方法分别只填不可见字符时，旧判断把非空串视为有依据。明确记录零失败与空明细时，旧判断误报缺证。按可见内容核对并单独表示零失败后，5 项均通过。

## 差距与待决

只检查声明的记录。无法恢复未留存的历史首因，无需重跑历史版本。副本 B 未配置工作流，未更改真实项目。

## 回滚

移除内置预设与模块，旧项目仍可照常核对标题。
