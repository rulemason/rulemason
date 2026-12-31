# Proposal

## Why

归档对照只知道整份规格是否改变。其他要求的修改或插入会掩盖未动的超长正文，同一警告也不能说明长度变化。

## What Changes

- 对可定位的超长警告，按同一规格中唯一的要求名核实正文摘要和长度。
- 区分已有、恶化、改善仍超标、新增与无法确认，保留第一版基线和严格校验的停下条件。

## Non-goals

不自动归档，不放宽严格校验，不推断其他类型警告的严重程度，不保存要求正文。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rulekit-cli` 扩展主规格归档对照。

## Impact

涉及 archive-check 基线、比较输出、双语说明及测试。仅在有可识别的超长警告时额外调用本机 OpenSpec。
