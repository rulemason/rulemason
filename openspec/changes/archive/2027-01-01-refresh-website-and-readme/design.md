# Design

## Context

原 website/index.html 第 65～108 行混排接入计划和安装命令，第 98 行标为 0.8.54。README.md 第 347 行起才介绍诊断。website/js/site.js 的 playTerm 会反复清屏。发布版可用 rulemason --version 核对。

## Goals / Non-Goals

读者能选对入口、理解读数并直接复制所需命令。沿用像素标志和静态双语结构，不改产品行为和部署。

## Decisions

### 先展示用户任务

按接入、巡检、清理组织示例，分清运行位置和副作用。否决长输出自动轮播，因为读者会在读完前失去当前位置。

### 统一排版与动效

用共享样式变量、像素风景和原标志组织首屏，动效可停。否决视频背景，因为会增加加载成本并影响正文对比度。

### 逐步增强

保留原生链接和正文，脚本增强切换、复制、导航。否决单页应用重写，因为现有部署直接托管静态目录。

## Risks / Trade-offs

- [示例被误当实时结果] → 注明隔离样例、适用条件与历史案例版本。
- [动效影响阅读] → 提供暂停、减少动效和键盘操作，按需加载历史演示。
- [双语漂移] → 测试旧锚点、命令、版本链接和语言切换。

## Migration Plan

本地双语走查后交付预览。获准上线后整体更新 website，回滚时恢复整套静态文件和两份 README。

## 改动估计

README.md 和 README.en.md 各约 70 行，website/README.md 约 50 行，website/index.html 和 website/en/index.html 各约 470 行，website/css/site.css 约 1100 行，website/js/site.js 约 230 行，website/assets/landscape.svg 约 200 行，tests/test_public_site.py 约 110 行。OpenSpec 各文件约 60 行。
