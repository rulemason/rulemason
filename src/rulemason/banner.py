"""启动画面：交互运行 init 或不带参数运行 rulemason 时，显示像素图标、产品名、口号与命令或本次说明。"""
from __future__ import annotations

import re
import shutil
import sys
import unicodedata

from rulemason import __version__
from rulemason.shared import (
    BOLD,
    DIM,
    SKY,
    SKY_BOLD,
    SKY_NUM,
    color_enabled,
    legacy_console,
    paint,
)

MIN_WIDTH = 60      # 窄于这个宽度不画图标，避免折行
ICON_COLS = 26
_PAD = 1            # 圆角框内左右各空一列
_ICON_GAP = 2       # 图标与右侧文字之间
_LABEL_GAP = 2      # 最短的说明与命令之间
# 配色仿 openspec：一个强调色（天空蓝）点产品名、命令与最后的提示；正文默认色，版本号与 init 说明用暗色。颜色常量在 shared
_ANSI = re.compile(r"\033\[[\d;]+m")

# 像素图标：一匹向右奔跑的马，背上骑着一只兔，26 列 × 20 行像素，每两行像素合成一行字符
# t 马身、b 鬃尾、d 蹄与眼、w 兔、g 兔的阴影、h 眼睛镂空、. 空
ICON = (
    ".............ww...........",
    "........ww..wgw...........",
    ".........wwwwgw....t.t....",
    ".........wwwww.....tbt....",
    "........wwwwwww.b.btttt...",
    "........whwwwhw.bbbttdtttt",
    "........wwwgwwwbbbtttttttt",
    ".........wwwww.bbbtttttttt",
    "b...bbb.wwwwwww.bbtttt....",
    "bb.bbbbbwwwwwwwbbbttt.....",
    ".bbbbb.bbggtggttttttt.....",
    "..bbb...ttttttttttttt.....",
    "........ttttttttttttt.....",
    "........tttttttttttttd....",
    "........tttttttttttttdd...",
    ".........tt.ttttttttt..d..",
    "........ttt........tt..d..",
    "........t.d..........t.d..",
    "........tt.d.........t....",
    "..........t........tt.....",
)
# 像素字母到 256 色号：马身天空蓝，鬃尾深一档，蹄与眼暗灰，兔身樱粉，兔的阴影深一档；不在表里的字母不画
ICON_COLORS = {"t": SKY_NUM, "b": "74", "d": "245", "w": "211", "g": "168"}
SLOGAN = "让 AI 写的代码，读起来像人写的。"
# 结尾两种：每行是若干 (文字, 颜色) 段，颜色为 None 表示默认色。init 第一句在逗号处断开，好放进文字栏
INIT_FOOTER = (
    (("这次会选工具，放好规则和入口，", DIM),),
    (("补齐 lint 与方案写法。", DIM),),
    (("先列出计划，你确认后才写入。", SKY),),
)
COMMANDS = (
    ("rulemason init", "接入项目"),
    ("rulemason check", "只检查，不改文件"),
    ("rulemason update", "同步新版规则"),
    ("rulemason result-check", "检查运行记录"),
    ("rulemason key", "配置本机 Jev 密钥"),
    ("rulemason --help", "查看全部命令"),
)
COMMANDS_FOOTER = tuple(((label, None), (cmd, SKY)) for cmd, label in COMMANDS)


def _cols(text: str) -> int:
    """终端显示宽度：全角字与全角标点占两列，颜色转义不计。"""
    plain = _ANSI.sub("", text)
    return sum(2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1 for char in plain)


def _text_width(version: str) -> int:
    """右侧文字栏宽度，按产品名、口号和命令行里最宽的一行。"""
    labels = max(_cols(label) for _, label in COMMANDS)
    commands = max(_cols(cmd) for cmd, _ in COMMANDS)
    return max(_cols(f"rulemason  {version}"), _cols(SLOGAN), labels + _LABEL_GAP + commands)


def card_columns(version: str) -> int:
    """整张卡占的列数，含边框与内边距。"""
    return 2 + _PAD + ICON_COLS + _ICON_GAP + _text_width(version) + _PAD


def _cell(top: str | None, bottom: str | None, color: bool) -> str:
    """上下两个像素合成一个字符：上有下无 ▀、上无下有 ▄、都有 █；两种颜色时上像素做前景、下像素做背景。"""
    if top is None and bottom is None:
        return " "
    if bottom is None:
        return paint("▀", f"38;5;{top}", color)
    if top is None:
        return paint("▄", f"38;5;{bottom}", color)
    if top == bottom or not color:
        return paint("█", f"38;5;{top}", color)
    return paint("▀", f"38;5;{top};48;5;{bottom}", color)


def _icon_lines(color: bool) -> list[str]:
    """把 20 行像素合成 10 行字符，去掉行尾空格。"""
    return [
        "".join(_cell(ICON_COLORS.get(t), ICON_COLORS.get(b), color) for t, b in zip(top, bottom, strict=True)).rstrip()
        for top, bottom in zip(ICON[::2], ICON[1::2], strict=True)
    ]


def _pad(line: str, width: int) -> str:
    return line + " " * (width - _cols(line))


def _command_rows(footer: tuple) -> list[tuple[str, str]] | None:
    """命令行是 (说明, 默认色) 加 (命令, 天空蓝)；不是这种结尾就返回 None。"""
    rows = []
    for line in footer:
        if len(line) != 2 or line[0][1] is not None or line[1][1] != SKY:
            return None
        rows.append((line[0][0], line[1][0]))
    return rows


def _footer_lines(footer: tuple, color: bool) -> list[str]:
    """命令行把说明补到同一列再写命令；其余结尾按各段上色。"""
    rows = _command_rows(footer)
    if not rows:
        return ["".join(paint(text, code, color) for text, code in line) for line in footer]
    label_width = max(_cols(label) for label, _ in rows)
    return [
        label + " " * (label_width - _cols(label) + _LABEL_GAP) + paint(cmd, SKY, color)
        for label, cmd in rows
    ]


def _text_block(version: str, footer: tuple, color: bool) -> list[str]:
    name = paint("rulemason", SKY_BOLD, color) + "  " + paint(version, DIM, color)
    return [name, "", paint(SLOGAN, BOLD, color), "", *_footer_lines(footer, color)]


def _card(icon: list[str], text: list[str], text_width: int, color: bool) -> list[str]:
    """左图标、右文字，外围一圈静态圆角框。文字比图标长时，下面几行左侧留空。"""
    rows = max(len(icon), len(text))
    inner = _PAD + ICON_COLS + _ICON_GAP + text_width + _PAD
    blank = " " * inner

    def row(index: int) -> str:
        left = _pad(icon[index], ICON_COLS) if index < len(icon) else " " * ICON_COLS
        right = _pad(text[index], text_width) if index < len(text) else " " * text_width
        return " " * _PAD + left + " " * _ICON_GAP + right + " " * _PAD

    body = [paint("│", DIM, color) + row(i) + paint("│", DIM, color) for i in range(rows)]
    top = paint("╭" + "─" * inner + "╮", DIM, color)
    bottom = paint("╰" + "─" * inner + "╯", DIM, color)
    edge = paint("│", DIM, color)
    return [top, edge + blank + edge, *body, edge + blank + edge, bottom]


def render(version: str, footer: tuple, width: int, color: bool, unicode_ok: bool, box_ok: bool) -> str:
    """拼出整屏文字。放得下整张卡且写得出圆角时左图标右文字；不够宽、或写不出圆角、但不少于 60 列且写得出块字符时图标在上；再窄或写不出块字符时换成一行「rulemason 版本」。"""
    # 1. 产品名、口号、命令或本次说明
    text = _text_block(version, footer, color)
    # 2. 窄于 60 列或写不出块字符时只留一行；够宽时能画框就出卡片，否则图标在上
    if not unicode_ok or width < MIN_WIDTH:
        name = paint("rulemason", SKY_BOLD, color) + " " + paint(version, DIM, color)
        return "\n".join([name, *text[1:]])
    if box_ok and width >= card_columns(version):
        return "\n".join(_card(_icon_lines(color), text, _text_width(version), color))
    return "\n".join([*_icon_lines(color), "", *text])


def interactive() -> bool:
    """标准输入与输出都是终端；输出被管道接走时不显示，免得颜色转义进日志。"""
    return sys.stdin.isatty() and sys.stdout.isatty()


def _can_encode(text: str) -> bool:
    """标准输出编码写不出这些字符时返回 False，免得打印时抛错或打出问号。"""
    try:
        text.encode(sys.stdout.encoding or "ascii")
    except UnicodeEncodeError:
        return False
    return True


def _can_draw_blocks() -> bool:
    """能画块字符：Windows 旧控制台缺字形、又按两格宽画，不画；其余只看标准输出编码能否写出方块。"""
    if legacy_console():
        return False
    return _can_encode("█▀▄")


def _can_draw_box() -> bool:
    """圆角框用的字符。写不出时仍可画图标，只是不画框。"""
    return _can_encode("╭╮╰╯─│")


def show(footer: tuple) -> None:
    """按当前终端的颜色、宽度与编码打印启动画面。"""
    color = color_enabled()
    width = shutil.get_terminal_size().columns
    blocks = _can_draw_blocks()
    print("\n" + render(__version__, footer, width, color, blocks, _can_draw_box()) + "\n")     # 上下各留一行，和提示符隔开
