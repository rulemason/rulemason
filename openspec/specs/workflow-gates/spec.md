# workflow-gates Specification

## Purpose
规定包住每个 OpenSpec change 的三个自动检查点（方案写完、写代码前、写完代码后）在本仓库只有一份，接入项目引用后只补自己的命令、红线规则清单与额外步骤。

## Requirements

### Requirement: 检查点正文只住本仓库

检查点的触发时机、步骤顺序、block 与 review 的处理方式 SHALL 在本仓库 `rules/workflow-gates.md` 只有一份可编辑正文。接入项目持有由 `rulemason init` / `rulemason update` 生成的只读副本 `.rulemason/rules/workflow-gates.md`；项目通用指令和已选工具入口 SHALL 引用或加载该副本，并写明改代码前（不论是否走 OpenSpec）读取它，MUST NOT 手改或另写一份。工具专属命令只负责调用映射，不承载检查点正文；运行 `openspec update` 后检查点仍须生效。

#### Scenario: 修改一个检查点
- **WHEN** 检查点的处理方式需要调整
- **THEN** 只改 rulemason 仓库的 `rules/workflow-gates.md` 并发布；接入项目运行 `rulemason update` 后，已选工具读到新正文

#### Scenario: openspec update 之后
- **WHEN** 在接入项目运行 `openspec update`
- **THEN** 检查点仍然生效，因为正文不在会被 openspec 重新生成的工具命令文件中

#### Scenario: 副本被手改
- **WHEN** 有人在项目里直接修改 `.rulemason/rules/workflow-gates.md`
- **THEN** `rulemason check` 报告该副本与记录不符并以非 0 退出

#### Scenario: 入口块覆盖直接改动
- **WHEN** 已接入项目运行 `rulemason update` 后查看 AGENTS.md 的 workflow-gates 标记块
- **THEN** 标记块写明开始 OpenSpec 方案、实现，以及不走 OpenSpec 改代码之前都读取检查点副本

### Requirement: 项目只补命令、红线清单与额外步骤

接入项目 SHALL 在加载共享检查点后，记录所选工具运行本项目命令的映射（判断、ruff、测试、前端 lint、文案检查）、实质类红线规则清单及额外步骤。红线规则清单那一行 SHALL 写作「判断用的红线规则」，与项目通用指令里「红线（不可违反）」一节区分；判断未启用时写「判断用的红线规则：暂无（判断未启用；项目红线见上文「红线」一节）」。工具间命令差异 SHALL 保留在项目配置或适配入口中，检查点正文 MUST NOT 因工具不同而分叉。额外步骤 SHALL 在「写完代码后」汇报之前执行并逐项报告。

#### Scenario: 不同的命令前缀
- **WHEN** 项目甲用 `cd api && uv run`，项目乙用 `cd backend && . .venv/bin/activate && PYTHONPATH=.`
- **THEN** 两边检查点正文相同，差异只存在于各自的命令映射

#### Scenario: 项目额外步骤
- **WHEN** 项目乙改了 `frontend/index.html`
- **THEN** 在汇报前运行它自己的前端交互回归，结果与其他检查一起逐项汇报

#### Scenario: 新接入项目的红线规则一行
- **WHEN** 对一个新项目运行 `rulemason init`
- **THEN** AGENTS.md 的命令表之后写「判断用的红线规则：暂无（判断未启用；项目红线见上文「红线」一节）」，「## 红线（不可违反）」一节仍写「暂无」

### Requirement: 方案写完立即检查

proposal 或 design 刚写完时（经任一已选工具的 OpenSpec 流程或 explore 模式手写），SHALL 立即运行项目命令映射中的判断检查。格式类 block（产物格式 lint，含决策缺否决理由、Risks 格式与缺回滚说明；以及写明不做什么）是起草失误，由 AI 自行修改后重跑；实质类 block 或 review（项目红线、过度设计）等于改方案，MUST 报告给用户决定。最终结果与改动 SHALL 附在方案汇报中。

#### Scenario: 格式类 block
- **WHEN** 新写的 design 有一个决策缺少被否决的备选方案，`lint/design` 报 block
- **THEN** AI 补上备选后重跑，汇报中写明补了什么

#### Scenario: 实质类 block
- **WHEN** 新写的 design 触犯项目红线
- **THEN** AI 不自行改方案，把规则与原文报告给用户，等用户决定

### Requirement: 写代码前再检查一次

apply 写任何代码之前 SHALL 再运行一次判断检查。任一 block MUST 停下，不碰代码，逐条报告规则与原文，等用户决定；只有 review 时用一小段列出后继续。此时不静默修改方案，因为用户已经看过方案。

#### Scenario: 用户改过方案后出现 block
- **WHEN** 用户手改 design 后开始 apply，检查出一条 block
- **THEN** AI 不写代码，报告该条 block 并等待

#### Scenario: 只有 review
- **WHEN** 检查结果只有 review
- **THEN** AI 列出 review 后继续写代码

### Requirement: 写完代码后按顺序检查并逐项汇报

apply 最后一个任务做完、汇报完成之前，SHALL 按顺序执行：1. 按「Apply 后行为保持的自动精简」requirement 精简本次 diff。2. 按「自动代码审查不等待人工确认」requirement 独立审查、自动修复并限轮复审。3. 运行 ruff，修复本次改动引入的问题（落在本次新增或修改的行上的问题、新加而未使用的 import，以及因本次改动在未改的行上新出现的问题）；改动前就存在的问题不修，汇报列出数量并建议运行 `/rulemason` 建立基线。4. 运行不联网测试；改判断规则或 `JEV_MODEL` 时加跑项目命令表的「判断回归」，命令表没有这一行时跳过并写明。5. 改前端时运行前端 lint，只修本次改动引入的问题，既有问题同第 3 步处理。6. 改界面文案时运行文案检查，修复 block 并列出 review。7. 运行项目额外步骤。完成汇报 MUST 逐项报告结果与跳过原因，写进 change 的 `verification.md`，并对照 design 中各文件的估计行数，超出一倍写明原因。

#### Scenario: 只改了后端
- **WHEN** 一次 apply 只改了 Python 文件
- **THEN** 汇报包含自动精简、自动代码审查、ruff、测试的结果，并写明前端 lint 与文案检查已跳过、原因是未改动前端与文案

#### Scenario: 改了判断规则
- **WHEN** 一次 apply 修改了 `judgments.yaml`
- **THEN** 测试一步加跑命令表的「判断回归」，汇报中写明回归结果

#### Scenario: ruff 报错
- **WHEN** ruff 报出本次改动引入的问题
- **THEN** 修掉后重跑直到这些问题消失，再进入下一步，汇报中写明修了什么

#### Scenario: 项目还没建立基线
- **WHEN** 改动前 ruff 就报出 2886 个问题，本次改动只新引入 1 个
- **THEN** 只修这 1 个，不改其余 2886 处涉及的代码；汇报写明「ruff 有 2886 个既有问题，未修，建议运行 /rulemason 建立基线」

#### Scenario: 对照行数估计
- **WHEN** apply 完成，design 估计某文件 +40 行，实际 +95 行
- **THEN** `verification.md` 列出该文件的估计与实际行数，并写明超出的原因

#### Scenario: 前端还没建立基线
- **WHEN** 改动前前端 lint 就报出 69 个基础规则问题，本次改动只新引入 1 个
- **THEN** 只修这 1 个，不改其余 69 处涉及的代码；汇报写明「前端 lint 有 69 个既有问题，未修，建议运行 /rulemason 建立 ESLint 基线」

### Requirement: 项目尚无判断层时只启用不依赖 Jev 的步骤

未装判断层的接入项目 SHALL 只执行「写完代码后」检查点中不依赖 Jev 的步骤（自动精简、自动代码审查、ruff、不联网测试、前端 lint、额外步骤）。文案检查依赖 Jev 时 MUST 跳过并汇报「判断层未装」；方案写完与写代码前两个检查点不执行判断。

#### Scenario: 新项目第一个 change
- **WHEN** 刚接入的项目完成第一个 apply
- **THEN** 汇报包含自动精简、自动代码审查、ruff、测试、前端 lint 与额外步骤的结果，并写明判断与文案检查因判断层未装而跳过

### Requirement: Apply 后行为保持的自动精简

实现者 SHALL 在独立只读审查前，对本次 diff 中的代码执行自动精简，重点消除重复、死代码、冗余抽象和过复杂逻辑；本次新增的函数 SHALL 先按名字在仓库里检索，已有同名或同用途的实现时改为复用。精简 MUST 保持需求、外部行为和 API 不变，MUST NOT 为减少行数而重写无关代码。已选工具 MAY 通过自己的入口（如 Claude Code 的 `CLAUDE.md` 标记块）把这一步映射到该工具的精简命令；映射只决定由谁执行，范围与约束仍以共享正文为准，共享正文 MUST NOT 写入某一工具的专属命令。

#### Scenario: 本次改动中有可安全消除的重复
- **WHEN** diff 中有重复逻辑，且合并不会改变需求、外部行为或 API
- **THEN** AI 自动精简该逻辑，再交独立只读审查并运行测试

#### Scenario: 精简可能改变行为或范围
- **WHEN** 某项精简会改变外部行为、API、规格或超出本次 diff
- **THEN** AI 不自动实施该精简，并在审查结果中说明原因

#### Scenario: Claude Code 用 /simplify 执行精简
- **WHEN** 选了 Claude Code 的项目在 apply 结束前，diff 改了代码逻辑
- **THEN** 用 `/simplify` 执行精简，只采纳行为保持的修改，之后照常做独立只读审查与测试

#### Scenario: 只改了文档或配置
- **WHEN** 本次 diff 只涉及文档、配置或生成副本
- **THEN** 不调用 `/simplify`，汇报中写明无代码改动、跳过精简

#### Scenario: 新函数在别处已有
- **WHEN** 本次 diff 新增了 `formatExpiresAt`，仓库另一个文件里已有同名、同用途的函数
- **THEN** 精简时改为调用已有的那个，删掉新加的这份

### Requirement: 自动代码审查不等待人工确认

自动代码审查 SHALL 由独立于实现者的审查者执行：有所有工具权限均拒绝的子代理时 MUST 使用该子代理；否则 MUST 使用独立的新会话、单独复审轮次或只能读一份文件的子代理，只允许读取实现者准备的那一份材料文件。审查者只分析实现者提供的材料，MUST NOT 读取仓库其他文件、运行命令、修改文件，也不接收密钥及无关用户内容。结果 SHALL 用 `pass`（通过且无发现）、`block`、`review` 表达。实现者 SHALL 复核阻断依据，自动修复确认的 block 与范围内可修的 review，并重新审查，最多两轮；第二轮只剩 review 时，修复后不再审第三轮。只有修复需要改变方案、规格或扩大范围时，才 MUST 停止并报告原因，MUST NOT 把逐条代码审核转交用户。

#### Scenario: 审查发现可修问题
- **WHEN** 独立审查者报告一个可修复的 block
- **THEN** 实现者核实后自动修复并重新审查，不等待用户逐条确认代码

#### Scenario: 没有可限制为只读的子代理
- **WHEN** 当前工具不提供所有工具权限均拒绝的审查子代理
- **THEN** 实现者把材料写成一份文件，审查者只读这份文件、不运行命令、不修改文件，按同一审查清单复审，AI 继续自动修复与验证

#### Scenario: 两轮后仍有 block
- **WHEN** 第二轮审查后仍有未消除的 block
- **THEN** AI 停止实现并报告未消除项与原因，不继续无限重审

#### Scenario: 修复会超出范围
- **WHEN** 消除 block 需要改变方案、规格或扩大范围
- **THEN** AI 停止实现，报告问题与原因，不擅自改方案，也不要求用户逐行审核代码

#### Scenario: 第二轮只剩 review
- **WHEN** 第二轮审查没有 block，只有几条范围内可修的 review
- **THEN** AI 修复后跑完 ruff 与测试即可，不再发起第三轮审查，修复内容写进汇报

### Requirement: OpenSpec operations 只放指向检查点的提示

本仓库 SHALL 维护一份 OpenSpec `operations` 基础版，`apply` 与 `archive` 的 `guidance` 各一到两条，只写「按检查点文件执行」或「归档前确认检查点已执行并写进汇报」这类指向。条目 MUST 引用检查点文件路径，MUST NOT 复制检查点正文、命令表或项目专属内容。检查点内容有冲突时 SHALL 以通用指令引入的检查点文件为准。

#### Scenario: AI 走 apply
- **WHEN** 已接入项目运行 `openspec instructions apply --change <name> --json`
- **THEN** `operationGuidance` 含指向 `.rulemason/rules/workflow-gates.md` 的提示，不含检查点的具体步骤

#### Scenario: 修改检查点
- **WHEN** 检查点正文新增或调整一步
- **THEN** 只改 `rules/workflow-gates.md`，`operations` 基础版不需要改

### Requirement: 提交信息格式

接入项目的提交信息 SHALL 写成「类型(范围): 中文说明（change 名）」，类型取 feat、fix、refactor、docs、chore 之一；归档提交写「chore: 归档 <change>，规格并入主 specs（…）」；与 change 无关的提交可以省略 change 名。项目有 commitlint 时 SHALL 按其配置换行与限长。提交 SHALL 只带本次计划内的文件；共享分支上 MUST NOT 用 `--amend`，补漏另开新提交；推送前 SHALL 单独列出待推送的提交核对，与推送分两步，列表与预期不符时停下说明；并行会话 SHALL 建议各用 `git worktree`。共享正文 MUST NOT 写具体的 git 子命令选项。

#### Scenario: 实现一个 change
- **WHEN** 提交 change `remove` 的实现
- **THEN** 提交信息形如「feat(rulemason): rulemason remove 卸载命令——…（remove）」

#### Scenario: 项目有 commitlint
- **WHEN** 项目配置了 commitlint，正文单行上限 100 字符，AI 要写一段较长的中文说明
- **THEN** AI 按 100 字符换行，提交不被 commitlint 拦下

#### Scenario: 漏了一个文件
- **WHEN** 推送后发现 `openspec/config.yaml` 没带上，而同一分支可能有别的会话在提交
- **THEN** AI 另开一个新提交补上，不用 `--amend`

#### Scenario: 推送前核对
- **WHEN** AI 准备推送，待推送列表里多出一个不是本次计划的提交
- **THEN** AI 停下说明多出的提交，不推送

### Requirement: 不走 OpenSpec 改代码前先读主规格

项目有 `openspec/specs/` 时，不走 OpenSpec 的代码改动开始前，AI SHALL 读取与改动相关的主规格：除按能力名筛选，还 SHALL 把本次要改的测试函数名、路由路径与被改函数名在 `openspec/specs/` 里检索，命中的 requirement 列进判路依据；改既有测试的断言或白名单前 MUST 先检索该测试名，命中主规格点名的测试时按「冲突」处理。然后按四条路处理：用户要的就是改变主规格已写的条目时，SHALL 代起最小 change（proposal、规格增量、一两条 tasks，不写 design），停一次等用户确认；用户要的是别的事、做法却会破坏主规格已写的条目时为冲突，MUST 停下问用户；主规格没写到或不改行为时 SHALL 直接改，MUST NOT 为此补写规格。汇报 SHALL 写明读了哪些主规格、检索命中了什么、判在哪条路。

#### Scenario: 动到已写的条目
- **WHEN** 用户让 AI 把登录失败的提示从「密码错误」改成「账号或密码错误」，主规格的一条 scenario 写着「提示密码错误」
- **THEN** AI 代起一个只改这条 scenario 的最小 change，用几句话说明要改哪条规格，等用户确认后才写代码

#### Scenario: 与主规格冲突
- **WHEN** 用户让 AI 加一个「一键导出全部」按钮，最省事的做法会跳过逐条确认，而主规格写着「导出 MUST 先确认」
- **THEN** AI 不改代码，指出会被破坏的 requirement，问用户换做法、改这条规格还是放弃

#### Scenario: 规格点名了要改的测试
- **WHEN** 用户让 AI 给一个后台操作补审计，做法要把几条 DELETE 路由加进测试 `test_admin_has_no_delete_routes` 的白名单，而一份名字与这个操作无关的主规格写着「管理端 MUST NOT 有 DELETE 路由」并点名了这个测试
- **THEN** AI 检索测试名命中这条 requirement，按「冲突」停下，指出改白名单会绕开规格，问用户换做法还是改规格

#### Scenario: 主规格没写到
- **WHEN** 用户让 AI 调整一个按钮的间距，相关主规格没有写到样式
- **THEN** AI 直接改，汇报写明读了哪条主规格、检索无命中、判为「主规格未覆盖」，不补写规格

#### Scenario: 修 bug 对齐规格
- **WHEN** 代码行为与主规格写的不一致，用户让 AI 修
- **THEN** AI 直接改，使行为符合主规格，汇报判为「不改行为」

### Requirement: 直接改动改完只跑 ruff 与测试

不起 change 的直接改动完成后，AI SHALL 运行命令表的 ruff 与测试（不联网部分），改了前端时加跑前端 lint，修掉本次改动引入的问题后重跑，直到这些问题消失；改动前就存在的 ruff 问题不修，汇报列出数量并建议运行 `/rulemason` 建立基线。MUST NOT 为此运行自动精简与独立审查。项目没有 `openspec/` 时，检查点只剩这一条。汇报 SHALL 写明各步结果。

#### Scenario: 改了一个后端函数
- **WHEN** AI 不起 change 直接改了一个 Python 函数
- **THEN** 改完运行 ruff 与测试并修到本次引入的问题消失，汇报写明结果，不调用精简与审查

#### Scenario: 没有 OpenSpec 的项目
- **WHEN** 只接入了规则层、没有 `openspec/` 的项目里，用户让 AI 改代码
- **THEN** AI 不找主规格，改完运行 ruff 与测试

#### Scenario: 改动所在文件带遗留豁免
- **WHEN** 直接改动碰到的文件在 `per-file-ignores` 里有「接入前遗留」豁免
- **THEN** AI 不强制清掉该文件的遗留豁免；汇报写明这个文件还有遗留豁免，可以顺手清掉

### Requirement: 归档自查后直接并入主规格

归档一个 change 时，AI SHALL 先自查：tasks 全部完成、`verification.md` 存在；通过后运行 `openspec archive <name> --yes` 把规格增量并入主规格，再运行 `openspec validate --specs --strict`。MUST NOT 就「是否同步主规格」询问用户。仅当前一步成功时 SHALL 进入下一步。自查不过、归档失败或校验失败时 SHALL 立即停止后续步骤，用一两句话说明原因与可选做法，不自行跳过。

#### Scenario: 正常归档
- **WHEN** 一个 change 的 tasks 全部完成、已有 `verification.md`
- **THEN** AI 运行 `openspec archive <name> --yes` 与 `openspec validate --specs --strict`，汇报归档位置与校验结果，过程中不问是否同步

#### Scenario: 合并后校验失败
- **WHEN** 归档后 `openspec validate --specs --strict` 报某条 requirement 正文超过 500 字
- **THEN** AI 不运行 `rulemason check`，说明变更已移动、主规格已合并，指出是哪条 requirement、为什么不合格，给出改法，等用户决定或按用户已授权的范围修正

#### Scenario: 授权修正后的重验
- **WHEN** 归档已成功，第一次严格校验失败后用户授权修正主规格
- **THEN** AI 修正后从严格校验恢复，不重复归档，重验失败仍停止，重验成功才巡检一次并按原条件转述提示

#### Scenario: 还有未完成的任务
- **WHEN** 要归档的 change 还有 2 条任务没勾
- **THEN** AI 不归档，说明还差哪两条

#### Scenario: 归档命令失败
- **WHEN** 归档命令以非零状态退出
- **THEN** AI 核对并报告当前文件状态和失败原因，不运行严格校验或巡检

### Requirement: 检查点以被改文件所属项目为准

共享检查点 SHALL 写明：检查点所说的「本项目」（命令表、红线规则、额外步骤、主规格）指被改文件往上最近的 `.rulemason.yaml` 所在目录，不是打开 AI 工具的目录。一次改动涉及多个接入项目时，AI SHALL 对每个项目各跑一遍检查点：命令在该项目根执行，diff、审查材料与提交按项目分开。只涉及一个项目时，检查点的行为 MUST NOT 改变。

#### Scenario: 在文件夹里打开工具改子项目
- **WHEN** 在文件夹 `A/` 打开 AI 工具，`A/` 与 `A/b/` 都已接入，`A/` 的命令表 ruff 写「无，跳过」，`A/b/` 的写 `uv run ruff check .`，这次只改了 `A/b/` 里的文件
- **THEN** AI 在 `A/b/` 运行 `uv run ruff check .`，不按 `A/` 的命令表跳过

#### Scenario: 一次改动涉及两个项目
- **WHEN** 在 `b/` 打开 AI 工具并挂上 `../c`，一次不走 OpenSpec 的改动同时改了 `b/` 与 `c/` 的文件
- **THEN** AI 在 `b/` 与 `c/` 各自的根目录按各自命令表跑 ruff 与测试，汇报按项目分开写结果

### Requirement: 改既有测试时保持源码文本断言等价

共享检查点 SHALL 有「改既有测试时」一节，写明：读源码再断言原文的测试，改代码时只允许把断言改成新写法下的等价内容，MUST NOT 删除或放宽断言，汇报 SHALL 逐条列出改了哪些断言；走 OpenSpec 的 apply 与不走 OpenSpec 的直接改动两条路都 SHALL 引用这一节。

#### Scenario: 清理嵌套三元碰到文本断言
- **WHEN** 一条测试读源码文件并断言里面有一段嵌套三元的原文，AI 按规矩把这段改成提前返回
- **THEN** AI 把断言改成新写法的对应原文，不删这条测试，汇报列出这条断言的改前改后

#### Scenario: 删掉断言
- **WHEN** AI 发现删掉这条文本断言最省事
- **THEN** 检查点不允许，AI 保留断言并改成等价内容；确实无法等价时停下说明，由用户决定

### Requirement: 归档后提示一次启用判断

归档流程中，AI SHALL 仅在归档和主规格严格校验均成功后运行 `rulemason check`；报告第一行之后有启用判断的提示时，AI SHALL 在汇报末尾原样转述一次。提示何时出现、写什么由 `check` 决定（见 `rulekit-cli`「check 在判断条件刚满足时提示启用」），检查点正文 MUST NOT 另写这些条件。AI MUST NOT 代为配置 key 或启用判断；`check` 没有给出提示时 MUST NOT 自己提示。

#### Scenario: 第 3 个归档且没有 key
- **WHEN** 项目归档第 3 个 change，没有 `openspec/judgments.yaml`，本机未配置 key
- **THEN** 汇报末尾有一句配置 key 的提示与申请地址，附判断覆盖范围

#### Scenario: 接入后第一次归档且已有 key
- **WHEN** 接入时已归档 60 个 change，接入后归档第 1 个，没有 `openspec/judgments.yaml`，本机已有 key
- **THEN** 汇报末尾提示在 AI 工具中运行 `/rulemason` 并说明要启用判断，附判断覆盖范围

#### Scenario: 之后的归档
- **WHEN** 同一项目接入后归档第 2 个 change，仍未启用判断
- **THEN** 汇报不再提示

#### Scenario: 判断已启用
- **WHEN** 项目有 `openspec/judgments.yaml`，接入后归档第 1 个 change
- **THEN** 汇报不提示

### Requirement: 敏感区域的直接改动先走 OpenSpec

项目指令写有「先走 OpenSpec 的区域」（列出路径或主题）时，不走 OpenSpec 的代码改动落在其中任一区域，AI SHALL 按「改契约」起最小 change（proposal、规格增量或写明不改规格、一两条 tasks），按「方案刚写完时」跑判断后停下等用户确认，即使主规格没写到这次要改的行为。项目没写这一项时 SHALL 跳过这一步。这一步 MUST NOT 依赖判断层。

#### Scenario: 改到迁移目录
- **WHEN** 项目写明「先走 OpenSpec 的区域：数据库迁移（`migrations/`）、部署脚本」，用户让 AI 直接加一个迁移
- **THEN** AI 不直接改，起最小 change，跑判断后说明要做什么，等用户确认

#### Scenario: 没写敏感区域
- **WHEN** 项目指令没有「先走 OpenSpec 的区域」
- **THEN** 判路照旧，不因这一步起 change

### Requirement: 直接改动说明交判断

判断已启用（命令表「判断」一行不是「可选，未启用」）且本次直接改动改了代码逻辑时，AI SHALL 在动手前把判路依据写成直接改动说明：要做什么、改哪些文件、读了哪些主规格与检索命中、判在哪条路及理由，MUST NOT 贴代码；说明存在仓库外的临时文件，运行 `rulemason judge --direct <文件>`。block SHALL 按「冲突」停下问用户；review SHALL 在汇报里列出后继续。只改文档、配置或样式时 SHALL 跳过；判断未启用时 SHALL 跳过并照旧只跑 ruff 与测试。

#### Scenario: 判断给出 review
- **WHEN** 判断已启用，用户让 AI 改一个后端函数，说明交判断后 `direct-route-respects-specs` 给出 review
- **THEN** AI 在汇报里列出这条 review 与原因，然后继续改，改完跑 ruff 与测试

#### Scenario: 红线规则给出 block
- **WHEN** 项目有一条 `target: direct` 的红线规则「这次改动：新增商务咨询表单以外的数据提交入口」，说明里写着要加一个订阅表单，判断给出 block
- **THEN** AI 不改代码，按「冲突」指出碰到的红线，问用户换做法、改规矩还是放弃

#### Scenario: 只改样式
- **WHEN** 判断已启用，这次直接改动只调了按钮间距
- **THEN** 不写说明、不调用判断

### Requirement: 合并上游后先检查再提交

合并上游分支后、提交合并之前，AI SHALL 运行命令表的 ruff、测试，改了前端时加跑前端 lint。合并造成的断裂（如一侧删掉的 import 被另一侧的新代码用到）MUST 在合并提交里修好；上游带来的其他违规 SHALL 另开提交处理。提交钩子拦下合并提交时，MUST 经用户同意才能跳过钩子，汇报写明后续怎么清理。

#### Scenario: git 不报的语义冲突
- **WHEN** 本分支删掉了未用的 `import uuid`，上游新代码用到了 `uuid`，git 自动合并没有报冲突
- **THEN** 合并后运行 ruff 报出 F821，AI 在合并提交里补回 import 再提交

#### Scenario: 上游带进来的违规
- **WHEN** 合并后前端 lint 报出 30 个上游代码的基础规则违规，提交钩子因此拦下合并提交
- **THEN** AI 先问用户是否跳过钩子提交合并，这 30 个违规另开提交处理，汇报写明清理计划

### Requirement: 测试失败先归因再处理

检查点要求区分本次引入与既有问题时，分不清某个测试失败是否本次引入，AI SHALL 在改前的提交上运行同一份测试来判断。时有时无的失败，MUST NOT 把单次通过当作结论，要找出让它必然失败的条件后再下结论。

#### Scenario: 分不清的失败
- **WHEN** 改动后有 3 个测试失败，看不出与本次改动有没有关系
- **THEN** AI 在改前提交上跑这 3 个测试：改前也失败的按既有问题汇报，改前通过的按本次引入修

#### Scenario: 换个时区就通过
- **WHEN** 一个失败的测试在设置 `TZ=UTC` 后通过了一次
- **THEN** AI 不把「设置时区就能通过」写成结论，继续找出它必然失败的时间条件

### Requirement: 验证汇报区分实际覆盖并保留改前证据

完成汇报 SHALL 在 verification.md 逐项记通过、失败、未执行、不适用或无检查对象及依据。失败优先，必需项未执行不得报全过。测试先行时 MUST 记改前失败数、各失败首条原因和改后复跑结果，缺失标未存档，不自动恢复旧代码。

#### Scenario: 成功退出仍有跳过
- **WHEN** 命令返回零但因依赖缺失跳过检查
- **THEN** 单列未执行的项目、原因和脱敏补跑方法，说明是否必需

#### Scenario: 失败与缺项并存
- **WHEN** 一项失败，另一项因权限不足未运行
- **THEN** 先报失败并保留未执行项，未涉及的前端检查另标不适用

#### Scenario: 比较范围为空
- **WHEN** 差异范围没有目标
- **THEN** 标明无检查对象和比较范围，继续项目必需检查

#### Scenario: 改前证据缺失
- **WHEN** 复跑通过但未保存改前失败
- **THEN** 改前写未存档，不补造证据或自动切回旧代码

### Requirement: 阻断结论有可核实的依据

实现者 SHALL 随材料交付审查要求。审查者只读材料，行为问题给输入、预期和实际或推演，需求遗漏指向规格或任务，安全问题给风险路径、成立条件及影响。实现者 MUST 安全核实，行为问题修前复现、修后复测。只有普通问题有反证时才可记录尝试和结果后降为建议。

#### Scenario: 错误可复现
- **WHEN** 出现行为阻断
- **THEN** 实现者按给定输入验证，修正后复跑同一场景

#### Scenario: 安全或条件不全
- **WHEN** 安全问题无法安全触发，或环境不足妨碍复现
- **THEN** 不因未复现而降级，记录缺失依据，禁止危险操作

#### Scenario: 普通问题有反证
- **WHEN** 同等条件验证推翻原判断
- **THEN** 记录尝试与结果后可转为建议

### Requirement: 审查测试有效性并复核重复失败

审查者 SHALL 判断新增和修改的测试是否能发现行为错误并允许等价重构，保留文本契约。实现者在同一检查连续两次失败时 MUST 记录共同假设并用反例验证，不得突破两轮上限。

#### Scenario: 测试只依赖实现
- **WHEN** 期望由被测实现计算或只检查非契约的内部调用
- **THEN** 指明会漏掉的行为错误或误拦的等价改写

#### Scenario: 两轮仍有阻断
- **WHEN** 同一检查连续失败且第二轮仍有阻断
- **THEN** 记录共同假设和安全反例的验证结果或验证限制，停止实现，不发起第三轮

### Requirement: 验证命令被拒后的处理

组合验证命令被拒后，执行者 MUST 核实是否已有操作发生。只有明确未执行且独立原命令已获准并只读，才 SHALL 单独执行一次。不得拆分以绕过授权。

#### Scenario: 具备单项许可
- **WHEN** 组合命令在执行前被拒，原只读检查明确可独立执行
- **THEN** 单独执行一次，按真实结果汇报

#### Scenario: 无许可或执行状态不明
- **WHEN** 权限不足、可能已执行或涉及副作用
- **THEN** 不重试，记录原因与缺口

### Requirement: 归档问题诊断边界

归档问题对照 MUST NOT 代替规定的严格校验、自动执行归档或巡检。归档后严格校验失败 SHALL 立即停止，历史问题不例外。

#### Scenario: 仅有旧问题
- **WHEN** 在隔离副本确认只有原有告警且严格校验仍然失败
- **THEN** 报告数量并保留停止条件，不继续巡检或重新归档
