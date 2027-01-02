"""离线识别 GitHub Actions 中检查命令的静态执行位置，不执行任何项目内容。"""
from __future__ import annotations

import posixpath
import re
import shlex
from collections import defaultdict
from dataclasses import dataclass, replace
from enum import Enum, IntEnum
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator


class State(IntEnum):
    MISSING = 0
    DISABLED = 1
    UNKNOWN = 2
    PRESENT = 3


def _literal(value: str | bool) -> str:
    text = str(value).strip().lower()
    if text.startswith("${{") and text.endswith("}}"):
        return text[3:-2].strip()
    return text


class PytestEnv(Enum):
    CLEAR = ""
    QUERY = "只收集或查询"
    UNCERTAIN = "测试范围无法确认"


class Step(BaseModel):
    condition: bool | str = Field(True, alias="if")
    allow_failure: bool | str = Field(False, alias="continue-on-error")
    run: str = ""
    shell: str = ""
    uses: str = ""
    directory: str = Field("", alias="working-directory")
    pytest_env: PytestEnv | None = Field(None, alias="env")

    @field_validator("pytest_env", mode="before")
    @classmethod
    def classify_env(cls, env: Any) -> PytestEnv | None:
        """仅保留范围类别。未设置时继承，显式空字符串覆盖上层。"""
        if not isinstance(env, dict):
            return PytestEnv.UNCERTAIN
        if "PYTEST_ADDOPTS" not in env:
            return None
        value = env["PYTEST_ADDOPTS"]
        if not isinstance(value, str) or "$" in value:
            return PytestEnv.UNCERTAIN
        try:
            args = _pytest_selection(tuple(shlex.split(value)))
        except ValueError:
            return PytestEnv.UNCERTAIN
        if not args:
            return PytestEnv.CLEAR
        return PytestEnv.QUERY if _INFO_ONLY.intersection(args) else PytestEnv.UNCERTAIN

    def state(self, parent: State) -> State:
        value = _literal(self.condition)
        if value == "false":
            return State.DISABLED
        return parent if value == "true" else min(parent, State.UNKNOWN)


class Job(Step):
    runner: Any = Field(None, alias="runs-on")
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
    location: str = ""
    warning: str = ""
    filtered: bool = False
    pytest_env: PytestEnv | None = None


def _load_workflow(root: Path, path: Path) -> Workflow:
    # 仓库内的组合动作也可以含链接，不跟随到项目外。
    if not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
        raise ValueError("工作流或动作路径无效")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and True in data:
        data["on"] = data.pop(True)  # YAML 1.1 把 on 识别为布尔值。
    return Workflow.model_validate(data)


@dataclass(frozen=True)
class Scope:
    event: str
    target: str = ""
    uncertain: bool = False

    def includes(self, other: Scope) -> bool:
        if self.event == "推送" and not self.target and other.event == "发布标签":
            return True
        if self.event != other.event or self.uncertain:
            return False
        if not self.target:
            return True
        # GitHub 的单星号不跨目录。无法确定的过滤条件不参与前缀推断。
        prefix = self.target.removesuffix("*")
        return (self.target.endswith("*") and not other.uncertain
                and other.target.startswith(prefix) and "/" not in other.target[len(prefix):])

    @property
    def label(self) -> str:
        return f"{self.event}（{self.target}）" if self.target else self.event


def _targets(event: str, filters: dict[str, Any], key: str, file: str) -> list[Scope]:
    values = filters.get(key, [])
    # 简单前缀作为一个整体保留，复杂通配及排除条件不能用来补足别的工作流。
    if (filters.keys() - {"branches", "tags"} or not isinstance(values, list)
            or any(not isinstance(v, str) or not re.fullmatch(r"[\w./-]+\*?", v) for v in values)):
        return [Scope(event, file, True)]
    return [Scope(event, v) for v in values] or [Scope(event)]


def _events(flow: Workflow, file: str) -> set[Scope]:
    events = flow.events
    if not events:
        return {Scope("")}
    if isinstance(events, str):
        events = [events]
    groups = set()
    labels = {"pull_request": "PR", "pull_request_target": "PR 目标", "release": "发布", "push": "推送"}
    for key, label in labels.items():
        if key not in events:
            continue
        value = events[key] if isinstance(events, dict) else None
        filters = value if isinstance(value, dict) else {}
        if key == "push" and filters.keys() & {"tags", "tags-ignore"}:
            groups.update(_targets("发布标签", filters, "tags", file))
            if not filters.keys() & {"branches", "branches-ignore"}:
                continue
        groups.update(_targets(label, filters, "branches", file))
    return groups


def _pytest_entry(tokens: tuple[str, ...]) -> bool:
    return tokens[:1] == ("pytest",) or tokens == ("make", "test")


@dataclass(frozen=True)
class _Segment:
    words: list[str]
    op: str
    override: PytestEnv | None


def _segment(words: list[str], op: str) -> _Segment:
    """去掉行内赋值，保留实际命令以区分 shell 内置命令与模块调用。"""
    override = None
    while words and re.match(r"^[A-Za-z_]\w*=", words[0]):
        if words[0].startswith("PYTEST_ADDOPTS="):
            override = PytestEnv.CLEAR if words[0] == "PYTEST_ADDOPTS=" else PytestEnv.UNCERTAIN
        words = words[1:]
        if not words:
            return _Segment([":"], op, None)  # 单独赋值也结束一条命令，不能让短路状态延续到下一行。
    return _Segment(words, op, override)


def _tokens(part: _Segment) -> tuple[tuple[str, ...], PytestEnv | None]:
    """返回去包装的命令与行内环境类别，未赋值或非 pytest 时类别为空。"""
    words = part.words
    if words[:2] == ["uv", "run"]:
        words = words[2:]
        # 只跳过不带值且不切换工作目录的执行选项，保留命令自身参数。
        while words and words[0] in {"--frozen", "--locked", "--offline", "--no-sync", "--isolated"}:
            words = words[1:]
        if words[:1] == ["--"]:
            words = words[1:]
    if words[:2] in (["python", "-m"], ["python3", "-m"]):
        words = words[2:]
    tokens = tuple(words)
    return tokens, part.override if _pytest_entry(tokens) else None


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


def _substitution(text: str) -> list[str]:
    # 仅简单命令可定位到特定检查。复杂替换不向外层泄漏运算符或改变工作目录。
    if any(op for _, _, op in _shell_marks(text)):
        return []
    return shlex.split(text)


def _segments(line: str):
    start = 0
    parts = []
    for left, right, op in _shell_marks(line):
        parts.append(line[start:left])
        if op == "substitution":
            yield _substitution(line[left + 2:right - 1]), op
            parts.append("$unknown")
        else:
            yield shlex.split("".join(parts)), op
            parts.clear()
        start = right


def _cd(directory: str, target: str, active: State) -> str:
    if active == State.DISABLED:
        return directory
    if active == State.UNKNOWN:
        return "$unknown"
    return posixpath.normpath(posixpath.join(directory, target))


def _shell_pipefail(shell: str) -> bool | None:
    """显式 bash 默认开启，简单模板按参数识别，未知外壳返回 None。"""
    if shell == "bash":
        return True
    if shell == "sh":
        return False
    match = re.fullmatch(r"(?:/[^ ]*/)?(?:bash|sh)(?: --noprofile| --norc| -[eux]+)*(?: -[eux]*o (pipefail))? \{0\}", shell)
    return bool(match[1]) if match else None


def _exit_status(words: list[str], previous_ok: bool | None) -> bool | None:
    """沿用上次状态或取 Bash 有符号十进制退出码的低八位，动态参数返回 None。"""
    if words[1:] in ([], ["$?"], ["${?}"]):
        return previous_ok
    status = words[1]
    if not re.fullmatch(r"[+-]?[0-9]+", status):
        return None
    digits = status.lstrip("+-").lstrip("0") or "0"
    if len(digits) > 19:
        return False
    limit = 2**63 if status.startswith("-") else 2**63 - 1
    value = int(digits)
    return value <= limit and value % 256 == 0


_SUCCESS_COMMANDS = {"true", ":", "echo", "printf"}


def _fallback_reason(words: list[str]) -> str:
    """只报告直接回退，空串表示未识别。"""
    if words[:1] == ["exit"]:
        return "|| exit 0" if words == ["exit", "0"] else "需核实回退退出状态"
    if words[0] in _SUCCESS_COMMANDS:
        return "|| " + words[0]
    return ""


def _command_status(words: list[str], previous_ok: bool | None) -> bool | None:
    """简单命令的成功状态，未知命令保留两条路径。"""
    if words[0] == "exit":
        return _exit_status(words, previous_ok)
    if words[0] in _SUCCESS_COMMANDS:
        return True
    if words[0] == "false":
        return False
    return None


@dataclass(frozen=True)
class _Pipeline:
    indices: list[int]
    first: list[str]
    op: str
    pipefail: bool | None
    success: bool | None
    first_ok: bool | None

    def exits_shell(self) -> bool:
        return len(self.indices) == 1 and self.op != "&" and self.first[0] == "exit"

    def exit_path(self, previous_ok: bool) -> bool | None:
        """直接退出时返回成功可能，None 表示需要上一个实际管道的首段状态。"""
        if self.first == ["exit", "${PIPESTATUS[0]}"]:
            return None
        return _exit_status(self.first, previous_ok) is not False

    def chain_result(self, passed: bool | None, failed: bool | None, previous_ok: bool) -> bool | None:
        """判断执行本管道后能否成功结束。路径为 None 时回传最后实际执行的管道首段状态。"""
        if self.exits_shell():
            return self.exit_path(previous_ok)
        if passed is None:
            passed = self.first_ok is not False
        if failed is None:
            failed = len(self.indices) > 1 and self.first_ok is not False
        # -e 下末段实际执行失败会结束步骤。短路跳过末段时则可以继续到分号后的退出。
        if self.op not in ("&&", "||"):
            failed = False
        if self.success is None:
            return passed or failed
        return passed if self.success else failed


def _pipeline_status(statuses: list[bool | None], pipefail: bool | None) -> bool | None:
    """末段失败必定失败。其余按可见的 pipefail 设置判断，无法确定时返回 None。"""
    if pipefail is False or statuses[-1] is False:
        return statuses[-1]
    if pipefail and False in statuses:
        return False
    return True if all(statuses) else None


def _pipelines(segments: list[_Segment], pipefail: bool | None) -> list[_Pipeline]:
    # 1. 命令替换不改变外层命令链。用原位置关联检查与提示。
    result = []
    indices = []
    statuses = []
    previous = ""
    for i, part in enumerate(segments):
        if part.op == "substitution":
            continue
        indices.append(i)
        # 管道右段的 $? 不能用上游检查或外层短路条件的状态代替。
        previous_ok = previous == "&&" if len(indices) == 1 else None
        success = _command_status(part.words, previous_ok)
        if len(indices) > 1 and part.words[0] in ("cat", "tee"):
            success = True  # 按收集输出成功的场景判断上游失败是否丢失。
        statuses.append(success)
        if part.op == "|":
            continue

        # 2. 只有当前 shell 的设置能传到后续管道。
        if len(indices) == 1 and part.op != "&" and part.words[0] == "set" and "pipefail" in part.words:
            pipefail = _set_pipefail(part, previous)
        status = _pipeline_status(statuses, pipefail)
        result.append(_Pipeline(indices, segments[indices[0]].words, part.op, pipefail, status, statuses[0]))
        previous = part.op
        indices = []
        statuses = []
    return result


def _upstream_reason(pipe: _Pipeline, passed: bool | None, reason: str, first: bool) -> str:
    """管道成功时可能丢失上游失败，管道失败时才进入直接回退。"""
    if pipe.pipefail is True or pipe.success is False:
        return reason
    if passed is None:
        passed = not first and pipe.first_ok is not False
    if passed:
        return "未开启 pipefail" if pipe.pipefail is False else "需核实 pipefail 设置"
    if pipe.pipefail is None or pipe.success is None:
        return reason
    return ""


def _pipeline_reasons(segments: list[_Segment], pipefail: bool | None) -> list[str]:
    reasons = [""] * len(segments)
    passed, failed = True, False
    following = None
    for pipe in reversed(_pipelines(segments, pipefail)):
        # 1. 从右向左推算本管道成功或失败时整条链能否成功。短路时保留原状态对应的路径。
        reason = ""
        if following and pipe.op == "&&":
            passed = following.chain_result(passed, failed, previous_ok=True)
        elif following and pipe.op == "||":
            failed = following.chain_result(passed, failed, previous_ok=False)
            if failed is not False:
                reason = _fallback_reason(following.first)
        elif following and pipe.op == ";" and following.exits_shell():
            passed = following.exit_path(True)
            failed = following.exit_path(False)
        else:
            passed, failed = True, False

        # 2. 两条路径分别判断是否回传首段。执行过回退命令会更新 PIPESTATUS。
        for i in pipe.indices:
            first = i == pipe.indices[0]
            fallback = reason
            if failed is None and (first or pipe.first_ok is False):
                fallback = ""
            if i == pipe.indices[-1]:
                reasons[i] = fallback
            else:
                reasons[i] = _upstream_reason(pipe, passed, fallback, first)
        following = pipe
    return reasons


def _set_pipefail(part: _Segment, previous: str) -> bool | None:
    """静态识别独立设置，条件或复合设置返回 None。"""
    if previous in ("&&", "||", "|"):
        return None
    if len(part.words) == 3 and part.words[2] == "pipefail" and re.fullmatch(r"[-+][eux]*o", part.words[1]):
        return part.words[1].startswith("-")
    return None


def _commands(script: str, directory: str, state: State, shell: str = "") -> list[Command]:
    # 1. 只解释简单命令链，复杂控制流单列。
    if "<<" in script or '`' in script or re.search(r"(?m)^\s*(if|for|while|case|exit|return)\b", script):
        return [Command((), directory, min(state, State.UNKNOWN))]
    result = []
    active = state
    segments = [_segment(words, op) for line in script.replace("\\\n", " ").splitlines()
                for words, op in _segments(line) if words or op == "substitution"]
    reasons = _pipeline_reasons(segments, _shell_pipefail(shell))
    for part, warning in zip(segments, reasons, strict=True):
        words, override = _tokens(part)
        op = part.op
        if op == "substitution":
            result.append(replace(_invocation(words, directory, min(active, State.UNKNOWN)), pytest_env=override))
            continue
        if words[:1] == ("cd",) and len(words) == 2:
            directory = _cd(directory, words[1], active)
        else:
            if words[:2] == ("ruff", "check") and "--exit-zero" in words:
                warning = "、".join(filter(None, (warning, "--exit-zero")))
            result.append(replace(_invocation(words, directory, active), warning=warning, pytest_env=override))
        if op == "&&" and words == ("false",):
            active = State.DISABLED
        elif op == "||":
            active = min(state, State.UNKNOWN)
        elif op != "&&":
            active = state
    return result


def _allow_reason(step: Step) -> str:
    """返回允许失败或动态条件的提示，空串表示未开启。"""
    value = _literal(step.allow_failure)
    if value == "false":
        return ""
    return "continue-on-error" if value == "true" else "continue-on-error 无法确认"


def _steps(root: Path, job: Job, parent: State, directory: str, stack: tuple[Path, ...],
           inherited: PytestEnv | None, default_shell: str = "") -> list[Command]:
    # 1. 合并工作流、任务和单步默认目录及条件。
    state = job.state(parent)
    shell = job.defaults.get("run", {}).get("shell", default_shell)
    if not shell and isinstance(job.runner, str) and job.runner.startswith(("ubuntu-", "macos-")):
        shell = "bash -e {0}"
    cwd = job.defaults.get("run", {}).get("working-directory", directory)
    commands = []
    if job.uses:
        return [Command((), cwd, min(state, State.UNKNOWN))]
    for index, step in enumerate(job.steps, 1):
        active = step.state(state)
        env = step.pytest_env or job.pytest_env or inherited
        path = posixpath.normpath(step.directory or cwd)
        location = f"步骤 {index}"
        try:
            if step.uses.startswith("./"):
                location += f" {step.uses}"
                items = _local_action(root, step.uses, active, stack, env)
            elif step.run:
                items = _commands(step.run, path, active, step.shell or shell)
            else:
                continue
            for item in items:
                if _pytest_entry(item.tokens):
                    options = item.pytest_env or env
                    # 不读取 Makefile，不能确定包装命令是否把变量传给 pytest。
                    if item.tokens == ("make", "test") and options == PytestEnv.QUERY:
                        options = PytestEnv.UNCERTAIN
                    item = replace(item, pytest_env=options)
                reasons = (item.warning, _allow_reason(step), _allow_reason(job))
                reason = "、".join(dict.fromkeys(r for r in reasons if r))
                commands.append(replace(item, warning=reason, location=f"{location} {item.location}".strip()))
        except (OSError, ValueError, RuntimeError, yaml.YAMLError):
            # 单步无法解析不影响同一触发器内其他步骤已提供的证据。
            commands.append(Command((), path, min(active, State.UNKNOWN)))
    return commands


def _local_action(root: Path, ref: str, state: State, stack: tuple[Path, ...],
                  env: PytestEnv | None) -> list[Command]:
    # 只展开可核实的本地组合动作，未知的封装保留为待核实。
    folder = (root / ref).resolve()
    if folder.is_relative_to(root) and folder not in stack and len(stack) < 6:
        for suffix in ("yml", "yaml"):
            path = folder / f"action.{suffix}"
            if path.is_file():
                action = _load_workflow(root, path).runs
                if action and action.using == "composite":
                    return _steps(root, action, state, ".", (*stack, folder), env)
                break
    return [Command((), ".", min(state, State.UNKNOWN))]


def _scopes(root: Path, files: list[str]) -> dict[str, list[Command]]:
    # 1. 只展开已声明的日常事件，保留工作流和任务位置。
    groups = defaultdict(list)
    for file in sorted(files):
        try:
            flow = _load_workflow(root, root / file)
            defaults = flow.defaults.get("run", {})
            commands = [
                replace(c, location=f"{file} {name} {c.location}")
                for name, job in (flow.jobs or {"": flow}).items()
                for c in _steps(root, job, State.PRESENT, defaults.get("working-directory", "."), (),
                                flow.pytest_env, defaults.get("shell", ""))
            ]
            for scope in sorted(_events(flow, file), key=lambda s: s.label):
                groups[scope].extend(commands)
        except (OSError, ValueError, RuntimeError, yaml.YAMLError):
            groups[Scope(file)].append(Command((), ".", State.UNKNOWN))

    # 2. 同一事件的无限制步骤适用于每个具体目标，反向不能成立。
    result = {}
    for scope, commands in groups.items():
        if scope.uncertain:
            commands = [replace(c, filtered=True) for c in commands]
            commands.append(Command((), ".", State.UNKNOWN))
        if scope.target:
            commands = commands + [c for other, items in groups.items()
                                   if other != scope and other.includes(scope) for c in items]
        result[scope.label] = commands
    return result or {"日常": []}


_INFO_ONLY = {
    "--collect-only", "--collectonly", "--co", "--version", "-V", "--help", "-h",
    "--fixtures", "--funcargs", "--fixtures-per-test", "--markers", "--setup-plan",
}


def _pytest_selection(args: tuple[str, ...]) -> tuple[str, ...]:
    # 仅消去确定不会改变测试选择的展示选项，未知插件参数保留原样。
    return tuple(arg for arg in args if not re.fullmatch(
        r"-(?:[qv]+|r[fEsxXwpaAP]+)|--(?:quiet|verbose|disable-warnings|color=(?:yes|no|auto))", arg
    ))


def _node_covers(parent: str, child: str) -> bool:
    # 参数标识中也可能出现双冒号，参数化节点本身只与完整名称匹配。
    if not parent or parent == child:
        return True
    if "[" in parent:
        return False
    return child.startswith(parent + "::") or (child.startswith(parent + "[") and child.endswith("]"))


def _pytest_target_scope(actual: str, required: str) -> State:
    # 按路径和节点边界比较，避免把相似目录名或类名当成父级。
    path, _, node = actual.partition("::")
    expected, _, case = required.partition("::")
    if any(not p or p.startswith(("-", "@")) or re.search(r"[$*?\[]", p) for p in (path, expected)):
        return State.UNKNOWN
    source, target = PurePosixPath(path), PurePosixPath(expected)
    if ".." in source.parts or ".." in target.parts or source.is_absolute() != target.is_absolute():
        return State.UNKNOWN
    if source == target:
        if _node_covers(node, case):
            return State.PRESENT
        return State.UNKNOWN if _node_covers(case, node) else State.MISSING
    if not node and target.is_relative_to(source):
        return State.PRESENT
    return State.UNKNOWN if source.is_relative_to(target) else State.MISSING


def _test_match(command: Command, expected: Command) -> State:
    words, target = command.tokens, expected.tokens
    if words == target == ("make", "test"):
        return State.UNKNOWN if PytestEnv.UNCERTAIN in (command.pytest_env, expected.pytest_env) else State.PRESENT
    if words[0] != "pytest" or not _pytest_entry(target):
        if words[:len(target)] != target:
            return State.MISSING
        return State.PRESENT if words == target else State.UNKNOWN

    # 1. 查询和收集不执行测试。仅 make test 沿用无筛选的 pytest 别名。
    if command.pytest_env == PytestEnv.QUERY or _INFO_ONLY.intersection(words[1:]):
        return State.MISSING
    if PytestEnv.UNCERTAIN in (command.pytest_env, expected.pytest_env):
        # 环境可追加其他测试目录，不能只用命令行位置参数断定缺少。
        return State.UNKNOWN
    actual = _pytest_selection(words[1:])
    required = () if target == ("make", "test") else _pytest_selection(target[1:])
    if any("$" in arg for arg in actual):
        return State.UNKNOWN
    if actual == required:
        return State.PRESENT
    # 2. 仅单个静态目标可比较包含关系，多目标和额外筛选保留待核实。
    if len(actual) == len(required) == 1:
        return _pytest_target_scope(actual[0], required[0])
    return State.UNKNOWN


_RUFF_FORMATS = {"full", "concise", "json", "json-lines", "github", "gitlab",
                 "junit", "grouped", "pylint", "azure", "rdjson", "sarif"}
_RUFF_DISPLAY = {"--statistics", "--show-fixes", "--no-cache", "-n", "--exit-zero",
                 "--quiet", "-q", "--verbose", "-v", "--silent", "-s"}
_RUFF_DISPLAY.update(f"--output-format={value}" for value in _RUFF_FORMATS)


def _ruff_scope(args: tuple[str, ...]) -> tuple[str, ...]:
    """返回仍影响范围或含义未知的参数，保留选项顺序。"""
    scope = []
    index = 0
    while index < len(args):
        arg = args[index]
        index += 1
        if arg == "--":
            scope.extend(args[index - 1:])
            break
        if arg in _RUFF_DISPLAY:
            continue
        if arg == "--output-format" and index < len(args) and args[index] in _RUFF_FORMATS:
            index += 1
            continue
        scope.append(arg)
    return tuple(scope)


def _ruff_match(args: tuple[str, ...], required: tuple[str, ...]) -> State:
    # 只有简单位置参数可以按路径集合比较，不把选项的值误作额外目录。
    actual = _ruff_scope(args) or (".",)
    expected = _ruff_scope(required) or (".",)
    if actual == expected:
        return State.PRESENT
    if any(arg.startswith("-") or not re.fullmatch(r"[\w./-]+", arg) for arg in (*actual, *expected)):
        return State.UNKNOWN
    paths = set(map(PurePosixPath, actual))
    targets = set(map(PurePosixPath, expected))
    if targets <= paths:
        return State.PRESENT
    return State.UNKNOWN if paths & targets else State.MISSING


def _check_match(words: tuple[str, ...], target: tuple[str, ...]) -> State:
    # 1. 其他工具仍按命令表前缀识别，不解析第三方脚本。
    prefix = target[:2]
    if prefix not in (("ruff", "check"), ("rulemason", "check")):
        return State.PRESENT if words[:len(target)] == target else State.MISSING
    if words[:2] != prefix:
        return State.MISSING
    args = words[2:]
    # 只剥离末尾的简单报告重定向，不展开变量或解释其他 shell 语法。
    if len(args) >= 2 and args[-2] in (">", ">>") and re.fullmatch(r"[\w./-]+", args[-1]):
        args = args[:-2]
    if {"--help", "-h"}.intersection(args):
        return State.MISSING
    if prefix[0] == "rulemason":
        return State.PRESENT if args in ((), ("--json",)) else State.UNKNOWN
    if {"--show-files", "--show-settings"}.intersection(args):
        return State.MISSING

    # 2. 命令表未指定路径时也接受明确的当前目录。
    return _ruff_match(args, target[2:])


def _match(actual: Command, expected: Command, is_test: bool, fragment: bool) -> State:
    words = actual.tokens
    if not words or ((words[0].startswith(("$", "./")) or words[0] in ("make", "bash", "sh", "zsh", "pwsh")) and words != expected.tokens):
        return min(actual.state, State.UNKNOWN)
    target = expected.tokens
    if not target:
        return State.UNKNOWN
    match = _test_match(actual, expected) if is_test else _check_match(words, target)
    if match == State.MISSING:
        return State.MISSING
    if "$" in actual.directory:
        return min(actual.state, State.UNKNOWN)
    if actual.directory != expected.directory and not (fragment and actual.directory == "."):
        return State.MISSING
    return min(actual.state, match)


def _command_state(commands: list[Command], cmd: str, name: str, event: str, directory: str,
                   notices: list[str]) -> State:
    try:
        expected = _commands(cmd, posixpath.normpath(directory), State.PRESENT)
    except ValueError:
        return State.UNKNOWN
    states = []
    for part in expected:
        best = State.MISSING
        for command in commands:
            state = _match(command, part, name == "测试", not event)
            best = max(best, min(state, State.UNKNOWN) if command.filtered else state)
            if command.warning and (state == State.PRESENT or (
                    state == State.UNKNOWN and command.state == State.PRESENT
                    and name == "ruff" and command.tokens[:2] == ("ruff", "check"))):
                notices.append(f"{event or '片段'} {command.location}：{name} 失败可能不阻断（{command.warning}）")
        states.append(best)
    return min(states, default=State.UNKNOWN)


def missing_gates(root: Path, files: list[str], table: dict[str, list[str]], fallback: bool, directory: str,
                  notices: list[str] | None = None, environments: list[str] | None = None) -> list[str]:
    # 1. 同一触发范围内逐条核对，命令表的测试包装保留 pytest 别名。
    if notices is None:
        notices = []
    findings = []
    labels = {State.MISSING: "缺少", State.DISABLED: "未启用", State.UNKNOWN: "无法确认"}
    for event, commands in _scopes(root.resolve(), files).items():
        if environments is not None and table.get("测试"):
            for command in commands:
                if command.state != State.DISABLED and command.pytest_env and command.pytest_env.value:
                    environments.append(f"{event or '片段'} {command.location}：PYTEST_ADDOPTS {command.pytest_env.value}")
        for name in ("ruff", "前端 lint", "测试", "rulemason check"):
            expected = table.get(name, [])
            gaps = defaultdict(list)
            for cmd in expected:
                cwd = "." if name == "rulemason check" else directory
                state = _command_state(commands, cmd, name, event, cwd, notices)
                if state != State.PRESENT:
                    gaps[state].append(cmd)
            # 2. 只列缺口，不把配置当成实际检查结果。
            for state, cmds in gaps.items():
                prefix = f"{event}：" if event else ""
                detail = "" if fallback or name == "rulemason check" else f"（命令表：{'；'.join(cmds)}）"
                space = " " if name.isascii() else ""
                findings.append(f"{prefix}{labels[state]}{space}{name}{detail}")
    return findings
