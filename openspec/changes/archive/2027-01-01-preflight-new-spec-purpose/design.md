# Design

## Context

src/rulemason/check.py 第 395～444 行未读规格增量。第 1242 行起已有主规格用途判断。归档的 refresh-website-and-readme 可复现缺失用途。

## Goals / Non-Goals

归档前逐项检查首次创建的能力用途，在写规格时给出提示。

不改现有主规格用途，不替代严格校验，不自动归档。

## Decisions

### 区分新建和修改

按能力相对路径查主规格。只对尚无主规格且有新增要求的增量复用用途判定。跳过代码围栏与注释里的示例。否决对增量套用全部主规格规则，因为两者的要求标题不同。

### 保持只读

逐层排除符号链接和异常输入，不运行外部命令。否决先在工作区试归档，因为会移动目录。

## Risks / Trade-offs

- [示例冒充用途] → 只认实际章节，验证围栏、占位、长度和混合批次。
- [旧项目被误拦] → 已有主规格不要求重复声明用途，无增量时维持原结果。

## Migration Plan

先在隔离副本验证，再随常规升级分发。回滚时恢复上一版实现、模板和说明，保留已有记录。

## 改动估计

src/rulemason/check.py 约 120 行，src/rulemason/cli.py 约 3 行，tests/test_archive_preflight.py 约 95 行，openspec/config.yaml 和 openspec-base/artifact-rules.yaml 各约 2 行，README.md 和 README.en.md 各约 4 行。本次 OpenSpec 文档各约 60 行。
