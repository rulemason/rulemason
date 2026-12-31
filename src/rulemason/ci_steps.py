"""离线识别 GitHub Actions 中检查命令的静态执行位置，不执行任何项目内容。"""
from __future__ import annotations

import posixpath
import re
import shlex
from collections import defaultdict
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class State(IntEnum):
    MISSING = 0
    DISABLED = 1
    UNKNOWN = 2
    PRESENT = 3


class Step(BaseModel):
    condition: bool | str = Field(True, alias="if")
    run: str = ""
    uses: str = ""
    directory: str = Field("", alias="working-directory")

    def state(self, parent: State) -> State:
        value = str(self.condition).lower().strip()
        if value.startswith("${{") and value.endswith("}}"):
            value = value[3:-2].strip()
        if value == "false":
            return State.DISABLED
        return parent if value == "true" else min(parent, State.UNKNOWN)


class Job(Step):
    steps: list[Step] = Field(default_factory=list)
    defaults: dict[str, dict[str, str]] = Field(default_factory=dict)
    using: str = ""


class Workflow(Job):
    jobs: dict[str, Job] = Field(default_factory=dict)
    runs: Job | None = None
    events: str | list[str] | dict[str, Any] = Field(default_factory=dict, alias="on")


@dataclass(frozen=True)
class Command:
    tokens: tuple[str, ...]
    directory: str
    state: State


def _load_workflow(root: Path, path: Path) -> Workflow:
    # 仓库内的组合动作也可以含链接，不跟随到项目外。
    if not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
        raise ValueError("工作流或动作路径无效")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and True in data:
        data["on"] = data.pop(True)  # YAML 1.1 把 on 识别为布尔值。
    return Workflow.model_validate(data)


def _events(flow: Workflow) -> set[str]:
    events = flow.events
    if isinstance(events, str):
        events = [events]
    groups = set()
    if "pull_request" in events or "pull_request_target" in events:
        groups.add("PR")
    if "release" in events:
        groups.add("发布")
    if "push" in events:
        push = events["push"] if isinstance(events, dict) else None
        filters = set(push) if isinstance(push, dict) else set()
        if filters & {"tags", "tags-ignore"}:
            groups.add("发布")
        if not filters & {"tags", "tags-ignore"} or filters & {"branches", "branches-ignore"}:
            groups.add("推送")
    return groups


def _tokens(words: list[str]) -> tuple[str, ...]:
    while words and re.match(r"^[A-Za-z_]\w*=", words[0]):
        words = words[1:]
        if not words:
            return (":",)  # 单独赋值也结束一条命令，不能让短路状态延续到下一行。
    if words[:2] == ["uv", "run"]:
        words = words[2:]
        # 只跳过不带值且不切换工作目录的执行选项，保留命令自身参数。
        while words and words[0] in {"--frozen", "--locked", "--offline", "--no-sync", "--isolated"}:
            words = words[1:]
        if words[:1] == ["--"]:
            words = words[1:]
    if words[:2] in (["python", "-m"], ["python3", "-m"]):
        words = words[2:]
    return tuple(words)


def _invocation(tokens: tuple[str, ...], cwd: str, state: State) -> Command:
    if len(tokens) > 3 and tokens[0] in ("npm", "pnpm") and tokens[1] in ("--prefix", "-C", "--dir"):
        cwd = posixpath.normpath(posixpath.join(cwd, tokens[2]))
        tokens = (tokens[0], *tokens[3:])
    return Command(tokens, cwd, state)


# 单引号和转义字符整体消费。双引号内仍可嵌套命令替换，每一层独立跟踪引号。
_PLAIN = re.compile(r"""'[^']*'|\\.|\$\(|&&|\|\||\s+|[^'"\\$;|&#()\s]+|.""")
_DOUBLE = re.compile(r'\\.|\$\(|[^"\\$]+|.')
_OPERATORS = {"&&", "||", ";", "|", "&"}


def _shell_marks(line: str):
    quoted = False
    outer = []
    boundary = True
    command_start = True
    pos = 0
    while pos < len(line):
        token = (_DOUBLE if quoted else _PLAIN).match(line, pos)
        raw = token.group()
        pos = token.end()
        if raw == '"':
            quoted = not quoted
        elif not quoted and command_start and raw == "case" and outer:
            # case 模式的右括号并不关闭替换。整步交由人工确认。
            raise ValueError("命令替换包含 case 分支")
        elif raw == "$(" or (not quoted and outer and raw == "("):
            outer.append((token.start(), quoted))
            quoted = False
        elif not quoted and outer and raw == ")":
            start, quoted = outer.pop()
            if not outer:
                yield start, pos, "substitution"
        elif not quoted and boundary and raw == "#":
            pos = token.start()
            break
        elif not quoted and not outer and raw in _OPERATORS:
            yield token.start(), pos, raw
        # 空格只开始新词。命令参数里的 case（如 grep case log）不引入分支。
        command_start = raw in _OPERATORS or raw in ("$(", "(") or (command_start and raw.isspace())
        boundary = raw.isspace() or command_start
    if outer or quoted:
        raise ValueError("命令替换或引号未闭合")
    yield pos, pos, ""


def _substitution(text: str) -> tuple[str, ...]:
    # 仅简单命令可定位到特定检查。复杂替换不向外层泄漏运算符或改变工作目录。
    if any(op for _, _, op in _shell_marks(text)):
        return ()
    return _tokens(shlex.split(text))


def _segments(line: str):
    start = 0
    parts = []
    for left, right, op in _shell_marks(line):
        parts.append(line[start:left])
        if op == "substitution":
            yield _substitution(line[left + 2:right - 1]), op
            parts.append("$unknown")
        else:
            yield _tokens(shlex.split("".join(parts))), op
            parts.clear()
        start = right


def _cd(directory: str, target: str, active: State) -> str:
    if active == State.DISABLED:
        return directory
    if active == State.UNKNOWN:
        return "$unknown"
    return posixpath.normpath(posixpath.join(directory, target))


def _commands(script: str, directory: str, state: State) -> list[Command]:
    # 1. 只解释简单命令链，复杂控制流单列。
    if "<<" in script or '`' in script or re.search(r"(?m)^\s*(if|for|while|case|exit|return)\b", script):
        return [Command((), directory, min(state, State.UNKNOWN))]
    result = []
    active = state
    for line in script.replace("\\\n", " ").splitlines():
        for words, op in _segments(line):
            if op == "substitution":
                result.append(_invocation(words, directory, min(active, State.UNKNOWN)))
                continue
            if not words:
                continue
            if words[:1] == ("cd",) and len(words) == 2:
                directory = _cd(directory, words[1], active)
            else:
                result.append(_invocation(words, directory, active))
            if op == "&&" and words == ("false",):
                active = State.DISABLED
            elif op == "||":
                active = min(state, State.UNKNOWN)
            elif op != "&&":
                active = state
    return result


def _steps(root: Path, job: Job, parent: State, directory: str, stack: tuple[Path, ...]) -> list[Command]:
    # 1. 合并工作流、任务和单步默认目录及条件。
    state = job.state(parent)
    cwd = job.defaults.get("run", {}).get("working-directory", directory)
    commands = []
    if job.uses:
        return [Command((), cwd, min(state, State.UNKNOWN))]
    for step in job.steps:
        active = step.state(state)
        path = posixpath.normpath(step.directory or cwd)
        try:
            if step.uses.startswith("./"):
                commands.extend(_local_action(root, step.uses, active, stack))
            elif step.run:
                commands.extend(_commands(step.run, path, active))
        except (OSError, ValueError, RuntimeError, yaml.YAMLError):
            # 单步无法解析不影响同一触发器内其他步骤已提供的证据。
            commands.append(Command((), path, min(active, State.UNKNOWN)))
    return commands


def _local_action(root: Path, ref: str, state: State, stack: tuple[Path, ...]) -> list[Command]:
    # 只展开可核实的本地组合动作，未知的封装保留为待核实。
    folder = (root / ref).resolve()
    if folder.is_relative_to(root) and folder not in stack and len(stack) < 6:
        for suffix in ("yml", "yaml"):
            path = folder / f"action.{suffix}"
            if path.is_file():
                action = _load_workflow(root, path).runs
                if action and action.using == "composite":
                    return _steps(root, action, state, ".", (*stack, folder))
                break
    return [Command((), ".", min(state, State.UNKNOWN))]


def _scopes(root: Path, files: list[str]) -> dict[str, list[Command]]:
    groups = defaultdict(list)
    for file in sorted(files):
        try:
            flow = _load_workflow(root, root / file)
            jobs = list(flow.jobs.values()) or [flow]
            default = flow.defaults.get("run", {}).get("working-directory", ".")
            commands = [c for job in jobs for c in _steps(root, job, State.PRESENT, default, ())]
            for event in sorted(_events(flow)) or [""]:
                # 无事件的旧步骤片段沿用原显示。仅手动及定时任务不能填补日常缺项。
                if event or not flow.events:
                    groups[event].extend(commands)
        except (OSError, ValueError, RuntimeError, yaml.YAMLError):
            groups[file].append(Command((), ".", State.UNKNOWN))
    return groups or {"日常": []}


def _match(actual: Command, expected: Command, pytest_alias: bool, fragment: bool) -> State:
    words = actual.tokens
    if not words or ((words[0].startswith(("$", "./")) or words[0] in ("make", "bash", "sh", "zsh", "pwsh")) and words != expected.tokens):
        return min(actual.state, State.UNKNOWN)
    target = expected.tokens
    if not target:
        return State.UNKNOWN
    if words[:1] == ("pytest",) and pytest_alias:
        target = ("pytest",)
    if words[:len(target)] != target:
        return State.MISSING
    if "$" in actual.directory:
        return min(actual.state, State.UNKNOWN)
    if actual.directory != expected.directory and not (fragment and actual.directory == "."):
        return State.MISSING
    return actual.state


def _command_state(commands: list[Command], cmd: str, pytest_alias: bool, fragment: bool, directory: str) -> State:
    try:
        expected = _commands(cmd, posixpath.normpath(directory), State.PRESENT)
    except ValueError:
        return State.UNKNOWN
    states = [max((_match(c, part, pytest_alias, fragment) for c in commands), default=State.MISSING)
              for part in expected]
    return min(states, default=State.UNKNOWN)


def missing_gates(root: Path, files: list[str], table: dict[str, list[str]], fallback: bool, directory: str) -> list[str]:
    # 1. 同一触发范围内逐条核对，命令表的测试包装保留 pytest 别名。
    findings = []
    labels = {State.MISSING: "缺少", State.DISABLED: "未启用", State.UNKNOWN: "无法确认"}
    for event, commands in _scopes(root.resolve(), files).items():
        for name in ("ruff", "前端 lint", "测试", "rulemason check"):
            expected = table.get(name, [])
            gaps = defaultdict(list)
            for cmd in expected:
                alias = name == "测试" and (len(expected) == 1 or "pytest" in cmd)
                cwd = "." if name == "rulemason check" else directory
                state = _command_state(commands, cmd, alias, not event, cwd)
                if state != State.PRESENT:
                    gaps[state].append(cmd)
            # 2. 只列缺口，不把配置当成实际检查结果。
            for state, cmds in gaps.items():
                prefix = f"{event}：" if event else ""
                detail = "" if fallback or name == "rulemason check" else f"（命令表：{'；'.join(cmds)}）"
                space = " " if name.isascii() else ""
                findings.append(f"{prefix}{labels[state]}{space}{name}{detail}")
    return findings
