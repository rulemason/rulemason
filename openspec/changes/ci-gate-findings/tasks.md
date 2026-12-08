# Tasks

## 1. check 识别按变量安装与两项 CI 巡检

- [x] 1.1 在 `src/rulemason/check.py` 扩展 `ci_refs` 与识别表 `CI` 行识别含 `$` 的按变量安装，实现「CI 钉的版本与记录不一致」巡检（去前导 `v` 比较、跳过按变量安装），并在 `tests/test_check.py` 增加对应单测；运行 `uv run pytest tests/test_check.py -k ci` 验证通过。
- [x] 1.2 在 `src/rulemason/check.py` 实现命令表确定性检查提取与「CI 缺少的检查」巡检（覆盖 `ruff`、`前端 lint`、`测试`、`rulemason check`、源码仓库豁免、无工作流与其他 CI 平台说明），并在 `tests/test_check.py` 补齐各场景单测；运行 `uv run pytest tests/test_check.py` 验证全部通过且退出码、`next.code` 不变。

## 2. update 完成后提示 CI 缺项

- [x] 2.1 在 `src/rulemason/update.py` 写入完成后检查两项 CI 巡检偏离，非空时在 `tips` 中提示运行 `/rulemason` 核对补齐，并在 `tests/test_update.py` 补齐有缺项提示、无偏离静默与无 OpenSpec 尾行保持不变的单测；运行 `uv run pytest tests/test_update.py` 验证通过。

## 3. /rulemason skill 与双语 README 更新

- [x] 3.1 更新 `skills/rulemason/SKILL.md`（例外条款、「2. 补项目信息」收尾衔接、「3. 日常巡检」核对与补齐 CI 小节）以及 `README.md`、`README.en.md` 的 CI 折叠块示例，同步更新 `tests/test_templates.py` 断言；运行 `uv run pytest tests/test_templates.py` 验证通过。

## 4. 全仓集成验证

- [x] 4.1 在本仓库根目录依次运行 `uv run ruff check .`、`uv run pytest` 与 `uv run rulemason check`，确认 lint 与全量测试通过，且本仓库两项新增 CI 巡检均为「一致」、退出码为 0。
