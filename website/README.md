# rulemason.com 落地页

`website/` 是 rulemason 的静态落地页，中文在 `/`，英文在 `/en/`。页面是普通 HTML、CSS 和少量 JS，构建结果就是这些文件本身，可以放到 Cloudflare Pages、Vercel 或 GitHub Pages。

不进 Python 发行包。根目录 `pyproject.toml` 的 wheel 只收 `src/rulemason`，sdist 的 `only-include` 没有 `website/`。

## 内容与设计

- 修改首页时同步更新两种语言和根目录的两份 README。CLI 输出保留原文，英文页另给说明。旧链接 `#read`、`#keep`、`#check` 仍指向工作流程，直接访问 `#task-2` 或 `#metric-3` 可打开对应示例。
- 排版、颜色、圆角和间距由 `css/site.css` 的 `:root` 控制。深蓝用于标题，蓝色用于操作和当前选项，粉色用于点缀。用 `.wrap` 约束正文宽度，表格在容器内横向滚动。屏宽不超过 860 px 时导航折叠。
- 首屏使用 `assets/landscape.svg` 和原有像素标志。默认展示静帧，脚本根据系统动效偏好、页面可见性和播放按钮切换动画。历史 GIF 只在读者点开时加载。换演示时核对 `docs/assets/` 和 `website/assets/` 的同名文件。
- 快速上手和清理报告使用同一套切换逻辑。选项的 `data-panel` 指向正文 ID，复制按钮的 `data-for` 指向不带提示符的命令。禁用脚本时所有面板展开，按钮隐藏。

## 更新演示

在隔离目录放一个 `main.py`，使用对应发布版依次运行 `rulemason init --tools cursor --yes`、`rulemason check`、`rulemason update --dry-run`。核对版本、文件数和下一步，注明输出有节选。不要在已有项目里用该演示跳过确认。

清理示例分开统计生产和测试的超限函数。用只改测试、纯改名、删除文件与跨提交复核四组样例更新，两端计数必须使用同一范围。跨提交复核仅展示显式验证隔离 Ruff 的情形。保留历史案例自己的版本号。

## 本地预览

在 `website/` 目录里起一个静态服务。页面用的是以 `/` 开头的路径，所以站点根必须是这个目录，不能是仓库根。

```bash
cd website
python3 -m http.server 4173 --bind 127.0.0.1
```

- 中文：<http://127.0.0.1:4173/>
- 英文：<http://127.0.0.1:4173/en/>

从仓库根目录运行 `uv run pytest -q tests/test_public_site.py`。再用两种语言检查窄屏和桌面，在键盘上试方向键、Home、End、Esc，分别测试允许与拒绝复制、减少动效和禁用脚本。

以下为可选的静态托管方式。本地预览无需更改托管设置或 DNS。

## 部署到 Cloudflare Pages

1. Cloudflare 控制台打开 Workers & Pages，Create，选 Pages，Connect to Git。
2. 选仓库 `rulemason/rulemason`。
3. Framework preset 选 None。Build command 留空。Build output directory 填 `website`。
4. 保存并部署。预览地址出来之后，打开首页和 `/en/` 看一遍。
5. 项目里 Custom domains，添加 `rulemason.com`。如果还要 `www`，按页面提示再加一条。

DNS 由你在域名那边改，本仓库不改：

- 域名已经在这个 Cloudflare 账号里时，Pages 会提示把根域名指到这个项目。根域名用 CNAME 时由 Cloudflare 做展平。
- 域名还在别的注册商时，按 Pages 给出的记录去改，或把 nameserver 交给 Cloudflare。改之前核对记录名、目标和原有邮件记录，避免把邮箱解析一起换掉。

## 部署到 Vercel

1. Add New，Project，Import Git Repository，选 `rulemason/rulemason`。
2. Framework Preset 选 Other。Root Directory 填 `website`。
3. Build Command 留空。Output Directory 留空（根目录已经是 `website/`，输出就是当前目录）。
4. Deploy。打开预览地址的首页和 `/en/`。
5. Settings，Domains，添加 `rulemason.com`。

按 Vercel 给出的 A 记录或 CNAME 到注册商改解析。同样不在这个仓库里改 DNS。改之前核对会不会盖掉已有的邮件记录。

## 部署到 GitHub Pages

可以用 Actions 把 `website/` 作为产物发布。构建步骤留空，上传的目录是 `website`。仓库 Pages 设置里再填自定义域名 `rulemason.com`，并按 GitHub 当时给出的记录去改 DNS。
