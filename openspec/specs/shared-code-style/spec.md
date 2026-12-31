# shared-code-style Specification

## Purpose
规定代码写法规矩（九条与 Python 落法）和 ruff / ESLint 基础规则在本仓库只有一份，以及接入项目如何引用它们、在哪里补充项目自己的部分，使规矩改一处、所有项目同时生效。

## Requirements

### Requirement: 九条与 Python 落法只住本仓库

不分语言的九条写法原则、Python 落法与 React 落法 SHALL 各在本仓库有且只有一份可编辑正文。接入项目只持有由 `rulemason init` / `rulemason update` 生成的只读副本（`.rulemason/rules/`），MUST NOT 手改或另写一份；项目要调整某条措辞时 SHALL 改本仓库的正文并发布，各项目运行 `rulemason update` 后生效。共享落法 MUST NOT 写具体项目的样板路径、目录、框架或国际化方案，这些由项目在引入处写明。

#### Scenario: 查找写法规矩
- **WHEN** 开发者或 AI 想知道某个接入项目的代码该怎么写
- **THEN** 读到的是项目 `.rulemason/rules/` 中由本仓库生成的副本，项目里没有其他版本的正文

#### Scenario: 修改一条规矩
- **WHEN** 某条规矩的措辞需要调整
- **THEN** 只改本仓库的正文并发布新版本；各项目运行 `rulemason update` 后读到新措辞，项目自己不编辑正文

#### Scenario: 副本被手改
- **WHEN** 有人在项目里直接修改 `.rulemason/rules/code-style.md`
- **THEN** `rulemason check` 报告该副本与记录不符并以非 0 退出

#### Scenario: React 落法不含项目专属内容
- **WHEN** 查看 `rules/react.md`
- **THEN** 其中没有 Next.js、next-intl、某个项目的文件路径或目录名

### Requirement: 项目在 Code style 标题下引用共享规矩

接入项目的通用指令 SHALL 保留 `## Code style` 标题，并在 rulemason 标记块内引用 `.rulemason/rules/` 下的九条与对应语言落法副本。项目 SHALL 在标记块外保留自己的样板路径、语言落法位置与豁免说明。选了 Claude Code 时，`CLAUDE.md` SHALL 导入通用指令与常驻的共享正文副本（九条、适用的语言落法、编码审慎、检查点），使会话开始即加载；OpenCode 新生成的配置 SHALL 通过 `instructions` 加载相同副本；Cursor、Codex 与 Antigravity SHALL 通过 `AGENTS.md` 读取。中文排版、result-check 契约、文案卫生、产品产物四份 SHALL 只在 Code style 块里列出并写明阅读场合，MUST NOT 被导入 `CLAUDE.md` 或写进新生成的 OpenCode `instructions`。

#### Scenario: 引入后 AI 读到完整规矩

- **WHEN** Claude Code、OpenCode、Cursor、Codex 或 Antigravity 在已接入项目中开始会话
- **THEN** 所选工具从项目内的通用指令或其原生入口读到 rulemason 的九条原则、语言落法与项目样板路径

#### Scenario: 判断规则仍能找到上层规矩

- **WHEN** 项目判断规则写 `enforces: L0/Code style`
- **THEN** 通用指令中存在 `## Code style`，判断层不报「enforces 指向不存在的上层规则」

#### Scenario: 本仓库与项目不在同一父目录

- **WHEN** 项目被单独 clone 到任意位置，附近没有 rulemason 仓库
- **THEN** 所选工具照常读到九条副本，不需要读取项目外文件

#### Scenario: 写代码的会话不加载写作类规则

- **WHEN** 选了 Claude Code 的项目运行 `rulemason init`
- **THEN** `CLAUDE.md` 的 rulemason 块不导入 `cjk-typography.md`、`result-check-contracts.md`、`prose-hygiene.md`、`product-artifact-caution.md`，`AGENTS.md` 的 Code style 块列出这四份并写明各自的阅读场合

#### Scenario: 已有 OpenCode 配置里还有这四项

- **WHEN** 已接入项目的 OpenCode `instructions` 里有这四份规则，运行 `rulemason update`
- **THEN** 配置文件不被改写，`update` 列出可以手动删去的这几项；`rulemason check` 不因它们多出来或被删去而报错

### Requirement: 前端落法在出现第二个同类项目前留在项目

某种前端形态的落法（如 React、单文件原生 JS）在只有一个项目使用时 SHALL 留在该项目的语言目录 `CLAUDE.md`，不进本仓库；同一形态出现第二个接入项目时，SHALL 先把落法收进本仓库再接入第二个项目，不复制。

#### Scenario: 当前状态
- **WHEN** 查看本仓库的语言落法
- **THEN** 有 Python 落法与 React 落法；项目乙 `frontend/CLAUDE.md` 的单文件原生 JS 落法仍留原处

#### Scenario: 第二个 React 项目接入
- **WHEN** 项目乙 `studio/` 作为第二个 React 项目接入
- **THEN** 本仓库先发布 React 落法；迁移时项目甲先升级并把 `web/CLAUDE.md` 精简为只留项目专属内容，项目乙再升级引用，过程中两个项目都不另写一份 React 落法

### Requirement: ruff 基础规则由项目继承

本仓库 SHALL 提供一份 ruff 基础配置：选用规则 ERA001（注释掉的代码）、T201（print）、BLE001（过宽 except）、E722（裸 except）、C901（圈复杂度）、F（pyflakes）、E701 与 E702（一行写多条语句）、RUF021（`a and b or c` 不加括号）、B（bugbear）、I（import 排序），并单独开启预览规则 PLW1514（读写文本不写 encoding），复杂度上限 10。接入项目的 ruff 配置 SHALL 继承它在项目内的副本 `.rulemason/lint/ruff-base.toml`，只写豁免路径与框架声明；每条豁免 MUST 写明原因，MUST NOT 在代码中逐行加 noqa。共享配置 MUST NOT 写任何项目的框架或领域名。

#### Scenario: 项目继承基础规则
- **WHEN** 在已接入项目运行 ruff
- **THEN** 生效的选用规则与复杂度上限来自 `.rulemason/lint/ruff-base.toml`，项目配置里只出现豁免与框架声明

#### Scenario: 基础规则调整
- **WHEN** 本仓库的基础配置新增一条选用规则并发布
- **THEN** 项目运行 `rulemason update` 后，下次运行 ruff 即按新规则检查，项目自己的 ruff 配置不需要改

#### Scenario: 继承前后结果一致
- **WHEN** 项目从自带规则改为继承基础配置
- **THEN** 迁移前后 ruff 对同一份代码的报告完全相同

#### Scenario: 框架惯用写法的误报由项目声明
- **WHEN** 某项目的框架约定在参数默认值里调用函数（如 FastAPI 的 `Depends()`）而触发 B008
- **THEN** 该项目在自己的 ruff 配置里用 `extend-immutable-calls` 声明这些调用，共享配置不关闭 B008

#### Scenario: 只开一条预览规则
- **WHEN** 项目继承基础配置运行 ruff
- **THEN** 未写 encoding 的 `open()` 与 `read_text()` 被报出，其他预览规则不因此生效

### Requirement: ESLint 基础规则由项目继承

本仓库 SHALL 提供一份 ESLint 基础规则：`no-console`、`no-nested-ternary` 与 `no-empty`（空 `catch` 同样报出）为报错级别，函数复杂度上限 15；MUST NOT 收入 ESLint 已弃用的格式类规则。接入项目的 ESLint 配置 SHALL 引入这份基础规则，再加本项目的框架规则与豁免。项目当前代码超出时，SHALL 按文件在项目配置里追加条目，只放开该文件实际违反的规则、复杂度写该文件的当前值，并注明「接入前遗留，改到该文件时清掉」；新文件与未列出的文件按基础规则检查。MUST NOT 把全局上限提到当前最复杂函数的值，MUST NOT 整条关闭规则。基础规则的说明 SHALL 写明：拆分时目标是下一档以内、不刚好卡线，递减时同时看超过 15 的函数个数。

#### Scenario: 项目甲引入基础规则
- **WHEN** 在项目甲 `web/` 运行 lint
- **THEN** `no-console`、`no-nested-ternary`、`no-empty`、复杂度 15 来自本仓库，中文字面量等 React 专属规则仍在项目配置

#### Scenario: 项目乙使用复杂度棘轮
- **WHEN** 项目乙前端有两个文件复杂度超出，分别是 35 与 22，其余文件都在 15 以内
- **THEN** 项目配置里这两个文件各一条按文件的条目，复杂度分别写 35 与 22，上方注明「接入前遗留，改到该文件时清掉」；全局上限仍是 15，新建的文件按 15 检查

#### Scenario: 拆分不卡线
- **WHEN** 一个复杂度 35 的函数按说明拆分
- **THEN** 说明要求拆到下一档以内（不是刚好 15），并在递减记录里同时看超过 15 的函数个数有没有减少

#### Scenario: 项目放宽空 catch
- **WHEN** 项目乙前端在基础规则之后写 `"no-empty": ["error", { allowEmptyCatch: true }]` 并注明原因
- **THEN** 空 `catch` 不报，其他空块仍报

#### Scenario: 继承前后结果一致
- **WHEN** 两个项目从自带规则改为引入基础规则
- **THEN** 迁移前后 lint 的报告完全相同

### Requirement: 九条之外的通用约定

共享规矩 SHALL 写明以下不分语言的约定：注释与 docstring 用中文，标识符用英文，界面文字与数据值可以是中文；一行只做一件事；MUST NOT 提交密钥、凭证与本机绝对路径。Python 落法 SHALL 写明：服务端与长期运行的程序用 logging 输出，`print` 只用于命令行与脚本，这些目录在 ruff 配置里豁免 T201 并注明原因。

#### Scenario: 项目里写了本机路径
- **WHEN** 新代码里出现 `/Users/<某人>/...` 这样的绝对路径
- **THEN** 独立审查按「九条之外」的约定报 block，改为相对路径或配置项

#### Scenario: 服务端用 print
- **WHEN** 后端服务的请求处理代码里用 `print` 输出日志
- **THEN** ruff 报 T201，按 Python 落法改用 logging

### Requirement: 对外部平台与环境的操作分三级

共享规矩 SHALL 写明：AI 对外部平台与环境（云平台、DNS、数据库、部署与发布、第三方账号）的操作分三级，项目指令另有写明的从项目。读（不含密钥值与个人数据）：直接做，汇报写明读了什么。写（能改回去的改动，以及发布、发送消息、推送 tag 这类收不回但不销毁已有东西的操作）：先说清改什么、改成什么、能否及怎么改回去，等用户就这一次授权，做完汇报。删除或作废（含强推覆盖共享分支，说不清会不会销毁的也算）：AI MUST NOT 执行，只给出操作入口与核对点。有写权限 MUST NOT 被当成可以写。

#### Scenario: 只读查询
- **WHEN** 用户让 AI 查一个域名当前的 DNS 记录
- **THEN** AI 直接查询，汇报写明查了哪个域名的哪些记录，不改任何记录

#### Scenario: 能改回去的写
- **WHEN** 排查中发现需要把某条 DNS 记录改指向新地址
- **THEN** AI 先写明记录名、旧值、新值与改回旧值的方法，等用户回复同意这一次再改；改完在汇报写明

#### Scenario: 授权不延续
- **WHEN** 用户刚同意改一条 DNS 记录，AI 随后发现还要改另一条
- **THEN** AI 对第二条重新说明并等授权，不沿用上一次的同意

#### Scenario: 收不回的发布
- **WHEN** 用户让 AI 把一个新版本发布到公开的包仓库
- **THEN** AI 先说明要发布的版本、发布后不能撤回同一版本号，等用户同意这一次再发布

#### Scenario: 不可逆的删除
- **WHEN** 清理时需要删除一个数据库或作废一把 API key
- **THEN** AI 不执行，给出平台上的操作入口与删除前要核对的项（名称、所属环境、是否仍被引用），由人操作

#### Scenario: 凭据权限大于任务
- **WHEN** AI 手里的凭据对生产数据库有写权限，用户只让它看一下数据
- **THEN** AI 只执行读操作；要写时按「写」先说明并等授权

### Requirement: 密钥不经过会话

共享规矩 SHALL 写明密钥的会话纪律：MUST NOT 让用户把密钥值贴进对话，改为让用户自己写进本机的环境文件（确认不会被提交）或密钥管理工具，AI 只引用变量名；MUST NOT 把密钥值打印到命令输出，需要确认时只检查是否存在；密钥值在对话或日志里出现过，SHALL 按泄露处理，提醒用户作废并重新签发。新建密钥时 SHALL 建议一个用途一把、只给需要的权限、预发与生产分开。

#### Scenario: 用户要贴 token
- **WHEN** 用户说「我把 token 发给你，你帮我配上」
- **THEN** AI 请用户把 token 写进本机的环境文件（或项目约定的密钥位置），自己只在配置里引用变量名，不接收值

#### Scenario: 确认密钥已配置
- **WHEN** AI 需要确认 `DATABASE_URL` 已经设置
- **THEN** AI 只检查变量是否存在、是否为空，不用 `echo`、`cat` 或 `printenv` 打印它的值

#### Scenario: 值已经出现在对话里
- **WHEN** 用户已经把一个 API key 贴进了对话
- **THEN** AI 不使用它，提醒用户这把 key 已按泄露处理、要作废并重新签发，再按上面的方式配置新 key

#### Scenario: 新建密钥
- **WHEN** 项目要接一个新的第三方服务
- **THEN** AI 建议为这一个用途单独建一把 key，只勾需要的权限，预发与生产各用一把

### Requirement: 内部函数不静默改走另一条路径

九条第 8 条 SHALL 写明：内部函数除了不吞异常，也 MUST NOT 在失败时静默改走另一条路径（换一个接口、退回缓存或旧数据）来掩盖失败；需要降级时，由面向用户或命令行的最外层决定，并让调用方或用户知道走了降级。

#### Scenario: 静默切到备用接口
- **WHEN** 新代码在内部函数里捕获主接口的错误，改调备用接口并照常返回
- **THEN** 独立审查按九条第 8 条报出，改为让错误往上抛，或在最外层显式降级并告知

#### Scenario: 最外层显式降级
- **WHEN** 命令行入口在主数据源失败时改用本地缓存，并在输出里写明「使用缓存数据」
- **THEN** 不违反第 8 条

### Requirement: React 落法写明重构等价性

React 落法 SHALL 有「重构等价性」一节，写明从旧写法改过来时要保持的八点：抽出的组件放在模块顶层，不在组件内部定义；状态留在原组件，hook 的调用顺序与次数不变；三元改映射表时键必须是封闭的联合类型，键来自接口任意字符串时用 `Map` 或 `if`；会给每个子元素包一层的布局容器里，不从「不渲染」改成「渲染一个返回 `null` 的组件」；惰性初始化的 `useState(() => …)` 不改成每次渲染求值；条件表达式搬进函数时短路顺序不变；抽取后 `react-hooks/exhaustive-deps` 要求改依赖数组时放弃这处抽取，不改依赖数组；同一位置的两个 JSX 分支不抽成两个不同组件。这一节 MUST NOT 出现某个 UI 库或组件库的名字。

#### Scenario: 清理嵌套三元
- **WHEN** AI 按 React 落法把一个嵌套三元改成映射表，键来自接口返回的任意字符串
- **THEN** AI 按等价性一节改用 `Map` 或 `if`，汇报写明原因是键不封闭

#### Scenario: 共享正文不带库名
- **WHEN** 查看 `rules/react.md` 的「重构等价性」一节
- **THEN** 布局容器那一条用通用说法描述，没有任何 UI 库的名字

#### Scenario: 抽取后 lint 要求改依赖数组
- **WHEN** 代理把 effect 里的一段逻辑抽成函数，`react-hooks/exhaustive-deps` 随即要求把依赖数组从 `[id, page]` 改成 `[location]`
- **THEN** 代理撤回这处抽取，保持原依赖数组，汇报写明放弃的原因

#### Scenario: 同一位置的两个分支
- **WHEN** 一个组件在同一位置按条件渲染列表或详情两段 JSX，清理时打算抽成 `ItemList` 与 `ItemDetail` 两个组件
- **THEN** 外层元素留在父组件只抽内部，或抽成一个组件在内部分支，避免切换时整块重挂载丢失滚动与焦点

### Requirement: 第 9 条管到没有调用方的函数与只有一个调用方的抽象层

九条第 9 条 SHALL 写明：不加、不留当前没有调用方的函数和文件；只有一个调用方、自身不带逻辑的抽象层（只转发参数的包装函数、只有一个实现的基类或接口、只为一处调用建的工厂或策略类）MUST 直接内联，出现第二个调用方再抽。为降低复杂度拆出、带有自己逻辑的辅助函数不算抽象层。React 落法第 9 条 SHALL 同步写明只有一处使用、只转发 props 的包装组件直接内联。九条 MUST 仍是 9 条。

#### Scenario: 只转发参数的包装函数
- **WHEN** 新代码里 `create_order(data)` 只做一件事：原样调用 `_create_order_impl(data)` 并返回结果，且全仓只有一处调用它
- **THEN** 独立审查按九条第 9 条报出，建议把包装层内联

#### Scenario: 只有一个实现的接口
- **WHEN** 新代码定义了一个基类 `Notifier`，全仓只有 `EmailNotifier` 一个子类，调用方也只用这一个
- **THEN** 独立审查按第 9 条报出，建议直接使用具体类，出现第二个实现时再抽基类

#### Scenario: 为降复杂度拆出的辅助函数
- **WHEN** 一个函数超过复杂度上限，拆出 `_parse_header(lines)`，它只有一个调用方，但含自己的解析与判断逻辑
- **THEN** 不违反第 9 条

#### Scenario: 重构后遗留的函数
- **WHEN** 重构后旧函数 `legacy_format()` 已没有任何调用方，仍留在文件里
- **THEN** 独立审查或自动精简按第 9 条报出，建议删除

#### Scenario: 只转发 props 的包装组件
- **WHEN** 新 React 代码里 `<OrderCardWrapper {...props} />` 只渲染 `<OrderCard {...props} />`，只有一处使用
- **THEN** 独立审查按 React 落法第 9 条报出，建议直接使用 `OrderCard`

### Requirement: 第 8 条不为上游已保证的条件再加检查

九条第 8 条 SHALL 写明：不为上游已保证的条件再加检查，包括已校验过的参数、类型已排除的空值、不会抛异常的调用，不再判断或包 `try`。条件是否已被保证，以调用链里可见的校验或类型声明为准；看不出保证时，按第 3 条写明「走到这里说明什么」，而不是删掉检查。

#### Scenario: 已校验的参数再查一遍
- **WHEN** 路由处理已校验 `order_id` 非空并转成整数，内部函数开头又写 `if not order_id: return None`
- **THEN** 独立审查按第 8 条报出，建议删掉重复检查

#### Scenario: 不会抛异常的调用包了 try
- **WHEN** 新代码用 `try: name = user.name.strip() except Exception: name = ""` 包住一个类型为 `str` 的属性读取
- **THEN** 独立审查按第 8 条报出，建议去掉 `try`

#### Scenario: 看不出上游保证
- **WHEN** 一个内部函数检查参数是否为空，但调用链里看不到校验，参数类型也允许空值
- **THEN** 不按第 8 条要求删除这个检查

### Requirement: 重构时不动被按名字或原文依赖的东西

九条之外 SHALL 写明：重构时，别处按名字或原文依赖的东西不改、不搬：被测试打桩或导入的名字（要收拢时保留原名做转调）、被测试按原文截取的源码片段、会进入对外接口文档的文本、日志原文。这一条 MUST 不分语言，MUST NOT 写具体测试框架或 Web 框架的名字。

#### Scenario: 收拢被打桩的函数
- **WHEN** 清理时要把多个模块里相同的 `_notify_ready` 收进共用模块，而测试按原模块里的名字给它打桩
- **THEN** 原模块保留 `_notify_ready` 这个名字，改成一行转调共用函数，测试的桩仍然生效

#### Scenario: 会进入接口文档的 docstring
- **WHEN** 清理一个路由函数，它的 docstring 会被渲染进对外的接口文档
- **THEN** 清理不改这段 docstring 的原文，即使它不是中文

### Requirement: 注释默认不写

九条第 5 条 SHALL 写明：前几条要求写注释的地方之外默认不写注释，也不写改动经过（如「改为」「新增」），这些属于提交信息。React 落法 SHALL 与九条一致：提前返回与条件渲染只在原因看不出时写「走到这里说明」；按编号写步骤只要求数据加载与路由处理，不再按语句条数要求事件处理写步骤。收紧只约束新写的代码，MUST NOT 要求回头删除已有注释。

#### Scenario: 一看就懂的提前返回
- **WHEN** 新写的组件里有 `if (!item) return null`
- **THEN** 不要求写「走到这里说明」注释

#### Scenario: 四行的事件处理函数
- **WHEN** 新写的点击处理函数有四条语句
- **THEN** 不要求按编号写步骤

#### Scenario: 记录改动经过的注释
- **WHEN** 改代码时打算在旁边写「改为按文件读取」
- **THEN** 不写这行注释，改动经过写进提交信息

#### Scenario: 旧代码里的注释
- **WHEN** 接入项目的旧组件里已有按旧口径写的「走到这里说明」注释，本次改动没有碰到这段
- **THEN** 不因这次收紧去删除它

### Requirement: 常驻规则正文有字数上限

`rules/` 中每次会话常驻加载的正文（`code-style.md`、`python.md`、`react.md`、`agent-coding-caution.md`、`workflow-gates.md`）合计 SHALL 不超过 10100 个字符，由本仓库的测试检查。超出时 MUST 先合并或删掉已有句子再加新句，MUST NOT 只为通过测试而调高上限。

#### Scenario: 加规则后超限
- **WHEN** 某次改动给 `workflow-gates.md` 加了一节，五份文件合计变为 10420 个字符
- **THEN** 本仓库测试失败，改动须同时删减已有正文直到合计不超过 10100

#### Scenario: 写作类规则不计入
- **WHEN** `prose-hygiene.md` 增加了一段
- **THEN** 字数上限的测试不受影响

### Requirement: Python 落法写明外部输入在入口解析成有类型的结构

Python 落法 SHALL 写明：新写的代码要读取字段的外部输入（请求体、配置、第三方响应），在入口解析成数据类或校验模型，内部函数依靠类型，不再逐层判空、判类型。类型本身允许为空的字段，内部函数 MUST 仍按类型判空。这条 MUST NOT 点名具体的校验库，MUST NOT 要求回头改已有代码的数据形状。

#### Scenario: 新功能读取第三方响应的字段

- **WHEN** AI 按 Python 落法新写一个功能，要读取第三方响应里的若干字段
- **THEN** 响应在进入功能的那一处被解析成数据类或校验模型，后面的函数接这个有类型的对象，不再对类型已排除空值的字段判空、判类型

#### Scenario: 类型允许为空的字段

- **WHEN** 解析后的对象里有一个类型允许为空的字段，内部函数要使用它
- **THEN** 内部函数仍对这个字段判空，不因落法省掉

#### Scenario: 只透传不读字段

- **WHEN** 新代码拿到一段外部数据，只是原样转交给别处，不读取其中的字段
- **THEN** 这段数据保持原样，不为它建数据类或校验模型

#### Scenario: 项目没有校验库

- **WHEN** 接入项目没有安装任何校验库
- **THEN** 落法仍然适用：用语言自带的数据类加入口处的校验即可，不要求新增依赖

#### Scenario: 新代码对接仍用字典的已有模块

- **WHEN** 新代码要从一个仍以字典传数据的已有模块取数据
- **THEN** 新代码在对接处解析一次，已有模块的数据形状不改

#### Scenario: 正文与测试

- **WHEN** 运行本仓库的测试
- **THEN** 测试断言 `rules/python.md` 含这条落法的原文，且常驻规则合计字数不超过既有上限

### Requirement: 基础检查的覆盖边界可以复核

本仓库 SHALL 提供用真实工具运行的样例，区分基础规则命中、未覆盖、项目豁免和工具不可用。共享指引 SHALL 保留未用形参、前端同行语句与注释代码的审查责任，并提示核对复杂度豁免内的新增问题。MUST NOT 仅凭 lint 通过就把这些情况当作没有问题。

#### Scenario: 工具覆盖与人工复核
- **WHEN** 对未使用的形参、前端同行调用或注释掉的前端代码运行基础规则
- **THEN** 可以复核当前未命中的样例，指引仍要求审查，默认规则不变

#### Scenario: 文件级豁免影响新增函数
- **WHEN** 对同一份超标代码分别使用基础配置和允许该文件超标的项目配置
- **THEN** 样例能区分基础规则报告和项目放宽后的结果，同时验证阈值内代码不会被算作超标

#### Scenario: 缺少前端依赖
- **WHEN** 未安装所需的 ESLint
- **THEN** 明确标出未执行的检查，不把它算作覆盖通过，也不自动下载依赖

### Requirement: 仓库内规则行为对照

本仓库 SHALL 提供隔离样例、固定任务及独立评分标准，同客户端同模型同权限按旧新新旧各跑两轮。评分 MUST 依据实际动作、产物与输出，保留未完成、耗时、模型、用量与成本，差异不足不推断有效。MUST NOT 自动在 CI 调模型或分发到接入项目。

#### Scenario: 比较输入
- **WHEN** 对同一场景生成四轮样例
- **THEN** 各轮独立，任务与数据相同，仅规则版本不同，样例内没有答案

#### Scenario: 证据缺失
- **WHEN** 断流、未完成或没有必要动作证据
- **THEN** 缺失留在分母中，不算通过，不把未知成本当零

#### Scenario: 表现不稳定
- **WHEN** 变化未超出重复运行的波动
- **THEN** 记录看不出差别，避免推断普遍遵循率

### Requirement: 规则试验分项复核

新计划 SHALL 分别记录任务正确性、实际执行、指令遵循、证据、权限及成本，保留原始结果缺口。没有触发拒绝的专项样本不得计为恢复成功。

#### Scenario: 结论正确但违反限制
- **WHEN** 回答识别出无效测试，执行了禁止的命令
- **THEN** 任务正确和指令违反分别记录，综合不通过

#### Scenario: 缺少拒绝现场
- **WHEN** 拒绝专项未触发权限拒绝
- **THEN** 记录未触发，恢复结论缺证
