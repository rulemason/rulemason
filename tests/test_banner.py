"""启动画面的测试：渲染与降级、显示条件、init 与不带参数运行时是否出现。"""
from __future__ import annotations

import io
import re
from types import SimpleNamespace

import pytest
from conftest import run_cli

from rulemason import banner, init, shared

LOGO_CHARS = set("█▀▄")
ICON_ROWS = 10                       # 20 行像素合成 10 行字符


def _render(width: int = 80, color: bool = True, unicode_ok: bool = True) -> str:
    return banner.render("9.9.9", banner.INIT_FOOTER, width, color, unicode_ok, unicode_ok)


def _visible(line: str) -> str:
    """去掉颜色转义后的文字。"""
    return re.sub(r"\033\[[\d;]+m", "", line)


# ---------- 1. 渲染与降级 ----------

def test_wide_card_puts_icon_left_of_slogan():
    text = _render(width=100)
    lines = text.splitlines()
    assert _visible(lines[0]).startswith("╭") and _visible(lines[-1]).startswith("╰")
    assert {banner._cols(_visible(line)) for line in lines} == {banner.card_columns("9.9.9")}
    slogan = next(_visible(line) for line in lines if banner.SLOGAN in line)
    plan = next(_visible(line) for line in lines if "先列出计划" in line)
    slogan_at = banner._cols(slogan[:slogan.index(banner.SLOGAN)])
    plan_at = banner._cols(plan[:plan.index("先列出计划")])
    assert slogan_at > banner.ICON_COLS and plan_at == slogan_at
    assert "█▀▀█ █  █ █    █▀▀▀" not in _visible(text)
    assert "只管三件事" not in text and "常用命令" not in text
    for word in ("这次会选工具，放好规则和入口", "补齐 lint 与方案写法。", "先列出计划，你确认后才写入。"):
        assert word in text


def test_icon_is_ten_rows_within_26_cols():
    assert len(banner.ICON) == ICON_ROWS * 2 and {len(row) for row in banner.ICON} == {banner.ICON_COLS}
    icon = banner._icon_lines(False)
    assert len(icon) == ICON_ROWS and max(len(s) for s in icon) <= banner.ICON_COLS
    assert not set("".join(icon)) - (LOGO_CHARS | {" "})


def test_icon_colors_horse_sky_and_rabbit_pink():
    rendered = _render(width=100)
    lines = banner._icon_lines(True)
    assert all(any(row in line for line in rendered.splitlines()) for row in lines)
    icon = "\n".join(lines)
    assert f"\033[{banner.SKY}m█" in icon                                   # 马身天空蓝
    colors = set(re.findall(r"[34]8;5;(\d+)", icon))
    assert "\033[38;5;211m█" in icon                                       # 兔身樱粉
    assert "168" in colors                                                 # 兔的阴影深一档
    assert "231" not in colors                                             # 白色在浅底终端上看不见
    assert f"48;5;{banner.SKY_NUM}" in icon                                 # 两种颜色叠在一个字符上：下像素做背景
    for line in lines:
        assert not set(re.sub(r"\033\[[\d;]+m.\033\[0m", "", line)) - {" "}     # 每个有像素的格子都带颜色


def test_accent_color_marks_name_commands_and_prompt():
    init_text = _render(width=100)
    assert f"\033[{banner.SKY_BOLD}mrulemason" in init_text
    assert f"\033[{banner.BOLD}m{banner.SLOGAN}" in init_text
    assert f"\033[{banner.DIM}m9.9.9" in init_text
    assert f"\033[{banner.SKY}m先列出计划，你确认后才写入。" in init_text
    commands = banner.render("9.9.9", banner.COMMANDS_FOOTER, 100, True, True, True)
    visible = _visible(commands)
    init_row = next(line for line in visible.splitlines() if "rulemason init" in line)
    check_row = next(line for line in visible.splitlines() if "rulemason result-check" in line)
    assert init_row.index("接入项目") < init_row.index("rulemason init")
    init_at = banner._cols(init_row[:init_row.index("rulemason init")])
    check_at = banner._cols(check_row[:check_row.index("rulemason result-check")])
    assert init_at == check_at
    assert f"\033[{banner.SKY}mrulemason init" in commands


def test_no_color_has_no_escape():
    text = _render(width=100, color=False)
    assert "\033" not in text
    icon = banner._icon_lines(False)
    assert all(any(row in line for line in text.splitlines()) for row in icon)     # 单色下图标仍在卡片里


@pytest.mark.parametrize(("width", "unicode_ok"), [(59, True), (80, False)])
def test_narrow_or_non_unicode_drops_logo(width, unicode_ok):
    text = _render(width, color=False, unicode_ok=unicode_ok)
    assert not LOGO_CHARS & set(text)
    assert "╭" not in text
    assert text.splitlines()[0] == "rulemason 9.9.9"
    assert text.count("rulemason 9.9.9") == 1
    for word in (banner.SLOGAN, "这次会选工具，放好规则和入口", "补齐 lint 与方案写法。", "先列出计划，你确认后才写入。"):
        assert word in text
    assert "常用命令" not in text


def test_wide_terminal_without_box_chars_stacks_icon():
    text = banner.render("9.9.9", banner.INIT_FOOTER, 100, False, True, False)
    assert text.splitlines()[:ICON_ROWS] == banner._icon_lines(False)
    assert "╭" not in text and banner.SLOGAN in text


def test_show_stacks_when_box_cannot_be_encoded(monkeypatch):
    out = _Tty(True)
    monkeypatch.setattr(banner.sys, "stdout", out)
    monkeypatch.setattr(banner, "_can_draw_blocks", lambda: True)
    monkeypatch.setattr(banner, "_can_draw_box", lambda: False)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("COLUMNS", "120")
    banner.show(banner.INIT_FOOTER)
    text = out.getvalue()
    assert "╭" not in text and banner._icon_lines(False)[0] in text


def test_narrow_commands_keep_labels():
    text = banner.render("9.9.9", banner.COMMANDS_FOOTER, 59, False, True, False)
    assert "常用命令" not in text and "╭" not in text
    for label in ("接入项目", "只检查，不改文件", "同步新版规则", "检查运行记录", "配置本机 Jev 密钥", "查看全部命令"):
        assert label in text


def test_medium_width_stacks_icon_without_box():
    assert banner.card_columns("9.9.9") > banner.MIN_WIDTH
    text = _render(width=banner.MIN_WIDTH, color=False)
    lines = text.splitlines()
    assert lines[:ICON_ROWS] == banner._icon_lines(False)
    assert "╭" not in text and banner.SLOGAN in text and "只管三件事" not in text


# ---------- 2. 显示条件 ----------

class _Tty(io.StringIO):
    def __init__(self, tty: bool, encoding: str = "utf-8"):
        super().__init__()
        self._tty = tty
        self._encoding = encoding

    def isatty(self) -> bool:
        return self._tty

    @property
    def encoding(self) -> str:
        return self._encoding


@pytest.mark.parametrize(("stdin", "stdout", "expected"), [(True, True, True), (True, False, False), (False, True, False)])
def test_interactive_needs_both_ends(monkeypatch, stdin, stdout, expected):
    monkeypatch.setattr(banner.sys, "stdin", _Tty(stdin))
    monkeypatch.setattr(banner.sys, "stdout", _Tty(stdout))
    assert banner.interactive() is expected


@pytest.mark.parametrize(("encoding", "columns"), [("ascii", "120"), ("utf-8", "50")])
def test_show_drops_logo_for_encoding_or_width(monkeypatch, encoding, columns):
    out = _Tty(True, encoding)
    monkeypatch.setattr(banner.sys, "stdout", out)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("COLUMNS", columns)
    banner.show(banner.INIT_FOOTER)
    text = out.getvalue()
    assert "\033" not in text and text.startswith("\nrulemason ")
    assert not LOGO_CHARS & set(text)


def test_show_draws_logo_in_wide_utf8_terminal(monkeypatch):
    out = _Tty(True)
    monkeypatch.setattr(banner.sys, "stdout", out)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("COLUMNS", "120")
    banner.show(banner.INIT_FOOTER)
    assert _visible(out.getvalue().splitlines()[1]).startswith("╭")          # 图标在卡片里，上方留一行空行


@pytest.mark.parametrize("ansi_ok", [True, False])
def test_windows_colors_only_when_console_parses_ansi(monkeypatch, ansi_ok):
    out = _Tty(True)
    monkeypatch.setattr(banner.sys, "stdout", out)
    monkeypatch.setattr(shared.sys, "platform", "win32")
    monkeypatch.setattr(shared, "windows_ansi", lambda: ansi_ok)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("COLUMNS", "120")
    banner.show(banner.INIT_FOOTER)
    assert ("\033[" in out.getvalue()) is ansi_ok                          # 旧版控制台打不开 ANSI：不出现 [38;5;…m
    assert ("\033[" in shared.paint("x", "1")) is ansi_ok


def test_windows_skips_console_api_when_not_a_terminal(monkeypatch):
    monkeypatch.setattr(shared.sys, "stdout", _Tty(False))
    monkeypatch.setattr(shared.sys, "platform", "win32")
    monkeypatch.setattr(shared, "windows_ansi", lambda: pytest.fail("输出不是终端时不应调 Windows 控制台接口"))
    monkeypatch.delenv("NO_COLOR", raising=False)
    assert shared.color_enabled() is False


class _Kernel32:
    """替身 Windows 控制台接口：console=False 表示标准输出不是控制台（GetConsoleMode 失败）。"""

    def __init__(self, console: bool, settable: bool):
        self.console, self.settable, self.modes, self.handles = console, settable, [], []

        def get_std_handle(which):
            self.handles.append(which)
            return 7

        self.GetStdHandle = get_std_handle                    # 普通函数而非方法：被测代码要给它设 restype

    def GetConsoleMode(self, handle, ref):
        ref._obj.value = 3
        return self.console

    def SetConsoleMode(self, handle, mode):
        self.modes.append(mode)
        return self.settable


def _windll(monkeypatch, kernel32: _Kernel32) -> None:
    import ctypes
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(kernel32=kernel32), raising=False)


@pytest.mark.parametrize(("console", "settable", "expected"), [(True, True, True), (True, False, False), (False, True, False)])
def test_windows_ansi_turns_on_virtual_terminal(monkeypatch, console, settable, expected):
    kernel32 = _Kernel32(console, settable)
    _windll(monkeypatch, kernel32)
    assert shared.windows_ansi.__wrapped__() is expected                 # 绕过缓存，每个参数各试一次
    assert kernel32.modes == ([3 | 0x0004] if console else [])           # 在原有模式上加 ENABLE_VIRTUAL_TERMINAL_PROCESSING


def test_windows_ansi_tries_only_once(monkeypatch):
    kernel32 = _Kernel32(True, True)
    _windll(monkeypatch, kernel32)
    shared.windows_ansi.cache_clear()
    try:
        assert shared.windows_ansi() and shared.windows_ansi()
    finally:
        shared.windows_ansi.cache_clear()                                # 不把替身的结果留给其他用例
    assert kernel32.handles == [-11]                                    # 第二次走缓存，没再调控制台接口


@pytest.mark.parametrize(("env", "draws_logo"), [({}, False), ({"WT_SESSION": "1"}, True), ({"TERM_PROGRAM": "vscode"}, True)])
def test_windows_draws_logo_only_in_modern_terminals(monkeypatch, env, draws_logo):
    """Windows 旧控制台缺半格字形、按两格宽画：没有 WT_SESSION 或 TERM_PROGRAM 时只显示一行版本号。"""
    out = _Tty(True)
    monkeypatch.setattr(banner.sys, "stdout", out)
    monkeypatch.setattr(banner.sys, "platform", "win32")
    monkeypatch.delenv("WT_SESSION", raising=False)
    monkeypatch.delenv("TERM_PROGRAM", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("COLUMNS", "120")
    banner.show(banner.INIT_FOOTER)
    text = out.getvalue()
    assert bool(LOGO_CHARS & set(text)) is draws_logo
    assert text.startswith("\nrulemason ") is not draws_logo


# ---------- 3. init 与不带参数 ----------

@pytest.fixture
def stop_after_banner(monkeypatch):
    """预检一开始就停下，只看启动画面是否出现。"""
    def stop(*_args):
        raise init.Stop("停在预检", 1)
    monkeypatch.setattr(init, "prepare", stop)
    monkeypatch.setattr(init, "interactive", lambda: True)
    monkeypatch.setattr(banner, "interactive", lambda: True)


def test_interactive_init_shows_banner_first(tmp_path, stop_after_banner, capsys):
    assert init.run(tmp_path, None, False) == 1
    out = capsys.readouterr().out
    assert banner.SLOGAN in out and out.index(banner.SLOGAN) < out.index("停在预检")
    assert "只管三件事" not in out


def test_init_with_piped_output_hides_banner(tmp_path, stop_after_banner, monkeypatch, capsys):
    monkeypatch.setattr(banner, "interactive", lambda: False)     # 标准输入是终端，输出被管道接走
    assert init.run(tmp_path, None, False) == 1
    assert banner.SLOGAN not in capsys.readouterr().out


@pytest.mark.parametrize(("yes", "plan_only"), [(True, False), (False, True)])
def test_init_with_yes_or_plan_hides_banner(tmp_path, stop_after_banner, capsys, yes, plan_only):
    assert init.run(tmp_path, "claude", yes, plan_only) == 1
    assert banner.SLOGAN not in capsys.readouterr().out


def test_bare_command_in_terminal_shows_commands(monkeypatch, capsys):
    monkeypatch.setattr(banner, "interactive", lambda: True)
    assert run_cli() == 0
    out = capsys.readouterr().out
    assert banner.SLOGAN in out and "rulemason init" in out and "rulemason --help" in out
    row = next(line for line in _visible(out).splitlines() if "rulemason init" in line)
    assert row.index("接入项目") < row.index("rulemason init")


def test_bare_command_in_script_keeps_usage_error(monkeypatch, capsys):
    monkeypatch.setattr(banner, "interactive", lambda: False)
    assert run_cli() == 2
    captured = capsys.readouterr()
    assert "required: command" in captured.err and captured.out == ""


def test_commands_footer_lists_key():
    assert ("rulemason key", "配置本机 Jev 密钥") in banner.COMMANDS
    assert "rulemason key" in banner.render("9.9.9", banner.COMMANDS_FOOTER, 80, False, True, True)
