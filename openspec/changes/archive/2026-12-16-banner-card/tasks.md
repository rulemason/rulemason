# Tasks

## 1. 启动画面

- [x] 1.1 改 `tests/test_banner.py`：宽终端断言圆角框、图标在左、口号「让 AI 写的代码，读起来像人写的。」、没有「只管三件事」和块字母字标；init 说明含断行后的两句与「先列出计划，你确认后才写入。」；不带参数时「接入项目」在左、`rulemason init` 在右。60 列有图标、无框。窄于 60 列、非 Unicode 与 Windows 旧控制台仍是一行版本号。验证：`uv run pytest tests/test_banner.py` 在实现前失败
- [x] 1.2 按上述断言改 `src/rulemason/banner.py`：口号、命令说明与 init 说明换成新文案；按终端宽度画卡片、堆叠或一行。验证：`uv run pytest tests/test_banner.py tests/test_result_check.py::test_banner_lists_result_check` 通过

## 2. 核对

- [x] 2.1 运行 `openspec validate banner-card --strict`；验证：valid
- [x] 2.2 运行 `uv run ruff check .` 与 `uv run pytest`；验证：两条命令都无失败
