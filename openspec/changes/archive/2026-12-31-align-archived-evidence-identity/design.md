# Design

## Context

verification_evidence.py 第 169 行只认父目录全名，check.py 第 333 行按普通预设加载。对已归档的第二十三至二十五批原件使用 archive-evidence 均报归属不符，互换两份输入的巡检却没有提示。

## Goals / Non-Goals

合法记录归档前后可复核，跨变更错放可识别，原始文件只读。非目标是证明执行真实性或自动修复历史。

## Decisions

### 限定归档身份

优先接受原始全名，仅对标准归档路径中的有效日期前缀额外尝试一次匹配。否决全局去前缀，避免误认活动目录或反复截短原名。

### 兼容旧数据

只对历史归档中没有 change 字段的记录保留旧检查并明确提示，显式空值和错名仍报缺口。否决批量补写旧记录，因为没有当时的归属依据。

## Risks / Trade-offs

- [历史记录冒充通过] → 提示局限且继续检查测试和审查依据。保留失败优先与无效输入拒绝。
- [错误归属] → 实测移动前后、日期原名、错放、非法日期和链接，巡检不回显内容。

## Migration Plan

先更新工具，再用原始记录复核，无需搬迁。回滚时还原命令和说明，手工核对变更名。

## 改动估计

verification_evidence.py 约 75 行，check.py 约 45 行，tests/test_archive_identity.py 约 130 行，README.md 和 README.en.md 各约 5 行。proposal、design、tasks、verification.md、verification.json 及每份规格各约 40 行。
