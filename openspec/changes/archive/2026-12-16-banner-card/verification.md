# 完成汇报

## 判断

方案写完后 `rulemason judge --change banner-card`：pass 1（`proposal-states-non-goals`）/ review 0 / block 0。没有 design，跳过 `lint/design`。`openspec validate banner-card --strict`：valid。

## 自动精简

行为保持的整理：命令行从结尾数据里读出说明和命令，不再靠对象身份特判；存放顺序改成先说明、后命令；`render` 的 `box_ok` 改为必填，避免调用方没检查编码时默认画出圆角框。

## 独立审查

两轮，审查者只看消息里的材料。[审查](2acf994d-e71b-4d4b-b96f-44ca55234539)。

第一轮后修了：宽屏与窄屏断言没有「常用命令」；窄屏仍含口号和 init 三段，标题只出现一次；写不出圆角字符时图标在上、不画框。

第二轮只剩 review，修了 `box_ok` 必填，以及命令行元组顺序。不再审第三轮。留下的一项：场景名「图标在字标上方」因增量不能删已有场景而保留，proposal 已写明，规格 THEN 已是左图标右文字。`legacy_console` 只在 Windows 且没有 `WT_SESSION`、`TERM_PROGRAM` 时为真，既有测试覆盖旧控制台，未改。

## 检查

- ruff：`uv run ruff check .` 通过。
- 测试：图标改成小矩阵后 `uv run pytest` 807 passed。少的 7 条是删掉的半格合成用例。
- 前端 lint：无前端，跳过。
- 文案检查：命令表写明无界面文案，跳过。
- 额外步骤：未改 `rules/` 或 `lint/`，跳过。
- 行数对照：最小 change，没有 design，跳过。

## 改过的既有断言

- 「只管三件事」改为口号「让 AI 写的代码，读起来像人写的。」，并断言画面里没有「只管三件事」和「常用命令」。
- 块字母字标与「先列计划，你确认后才写入。」改为圆角框、图标在左，以及「先列出计划，你确认后才写入。」
- 命令行从命令在左、说明在右，改为说明在左、命令在右，两条命令的起始显示列相同。
- `rulemason key` 的说明从「配置判断用的 Jev key（本机一次）」改为「配置本机 Jev 密钥」。

## 图标尺寸

小矩阵和 6 行 × 18 列都被退回。版式保持图标在左、文字在右。图标回到原来的 10 行、26 列。

## 未做

不改 README 的 banner.gif，不发版，不归档。
