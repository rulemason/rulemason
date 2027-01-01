"""rulemason 命令行入口：解析参数，分发到 init / update / check / archive-check / remove / key / result-check；judge 的参数原样交给判断引擎。"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from rulemason import (
    __version__,
    banner,
    check,
    hook,
    init,
    key,
    remove,
    result_check,
    update,
    verification_evidence,
)
from rulemason.judge import judge
from rulemason.shared import find_root

_EVIDENCE_PRESETS = ("verification-evidence", "archive-evidence")
_RESULT_CHECK_EPILOG = """\
首个接入场景：产品解读结构化输出（调用方交已发生记录）。
离线可用 fixture 验收；fixture 不等于真实模型会话。
支持 field：一项一路径（. 分隔）；值类型用 value_type（可联合数组）；
optional、minimum/maximum、min_length/max_length（Unicode 码点）、enum、pattern、min_items/max_items。
数组可用 items 约束每个元素；对象元素用 fields（列出的键默认必填，可 optional: true）。
空数组 + items 真空通过；非空靠 min_items。失败解释含下标路径（如 待确认[1].怎么确认）。
支持 cjk_typography：可开关中文排版规则（全角数字/字母、叠标点、中英/中数空格、单位空格、
度百分号、全角标点旁空格、半角标点夹汉字、表意空格等）；检查前剥离围栏（含 ~~~）/缩进代码/
行内代码、链接目标与自动链接、引用式定义、裸 URL、行内 HTML；HTML 注释 rulemason-disable/
enable 可临时关闭规则；可选 allowlist、units、max_hits（默认 50，截断时标明总数）。
支持 prose_hygiene：推荐短名 chatbot_closer / signpost_opener / not_just_contrast；
em_dash 高级可选（默认关闭）。severity=hint（默认）命中为「提示」且单独不导致非零；
severity=strict 命中失败。提示不吞掉其他失败或输入错误。
must_contain / pattern 可选 severity：缺省 strict（缺失仍失败，与 0.8.34 前一致）；
显式 severity=hint 时缺失记「提示」且单独不导致非零。field / cjk 等不因本能力改语义。
--preset：hint|strict（及 prose-hygiene.*）仍为文案卫生预设；product-artifact.hint|
product-artifact.strict 为产物结构小节标题提示；verification-walkthrough.hint|
verification-walkthrough.strict 为验证走查小节标题提示（结构存在 ≠ 质量合格）。
verification-evidence 只核验 --record 的结构化验证证据，默认生成 Markdown。
其他预设项目 .rulemason/result-check 种子优先，否则包内模板。init/update 自动分发规则正文，
并仅在缺失时种入预设；不会自动扫仓或改 check 退出码，也不声称 init/update 检查文档。
父路径为 null 或键缺失时，子路径项记未检查/不适用。约束由调用方 requirements 提供。
旧 structured_keys 等类型语义不变。本期排除 Skill 出现检查。
模式核对信任调用方提供的模式（本地确定性，无超时沙箱）。
不改 check / update / judge 的既有语义。退出码：0 总体通过（可含提示）；1 失败或无法判断；2 输入错误。
"""


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="rulemason", description="在项目里接入、升级、检查 rulemason 共享规则，并判断方案与文案")
    ap.add_argument("--version", action="version", version=f"rulemason {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)
    p_init = sub.add_parser("init", help="在项目根接入 rulemason：选工具、生成 .rulemason/ 副本与入口")
    p_init.add_argument("path", nargs="?", help="项目根，默认当前目录")
    p_init.add_argument("--tools", help="逗号分隔的工具 id：opencode、claude、cursor、codex、antigravity；传了就不提问")
    p_init.add_argument("--yes", action="store_true", help="不确认，直接按计划写入")
    p_init.add_argument("--plan", action="store_true", help="只列文件计划，不写入、不提问、不运行 openspec init")
    p_init.add_argument("--json", action="store_true", help="配合 --plan 输出 JSON")
    p_update = sub.add_parser("update", help="刷新副本、skill 与标记块；缺的配置列出补齐计划，确认后写入")
    p_update.add_argument("--yes", action="store_true", help="补齐计划不确认，直接写入")
    p_update.add_argument("--dry-run", action="store_true", help="只列管理计划与补齐计划，不写入、不提问")
    p_update.add_argument("--json", action="store_true", help="配合 --dry-run 输出 JSON")
    p_check = sub.add_parser("check", help="只读检查，副本被改或入口缺失时以非 0 退出")
    p_check.add_argument("--json", action="store_true", help="输出 JSON（给 AI 与脚本读），退出码不变")
    archive = sub.add_parser("archive-check", help="只读预检归档证据或对照主规格校验，不归档、不巡检")
    mode = archive.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", nargs="+", metavar="CHANGE", help="移动前整批检查新能力用途、任务与验证证据")
    mode.add_argument("--save", type=Path, help="保存基线到项目外的新文件")
    mode.add_argument("--compare", type=Path, help="与同项目的可信基线比较，严格失败仍停止")
    p_remove = sub.add_parser("remove", help="从项目卸载 rulemason：删副本、清单与标记块，lint 继承改到项目 lint/；先列计划再确认")
    p_remove.add_argument("--plan", action="store_true", help="只列计划，不写入、不提问")
    p_remove.add_argument("--yes", action="store_true", help="不确认，直接按计划卸载")
    sub.add_parser("key", help="在终端里交互输入 Jev 的 key（不回显），写入 ~/.config/rulemason/env")
    # judge 的参数只在引擎里定义一处，这里不重复声明，原样转交
    sub.add_parser("judge", add_help=False, help="判断 change 产物或界面文案（rulemason judge --help 查看参数）")
    p_result = sub.add_parser(
        "result-check",
        help="对调用方提供的运行记录或文本文件做确定性检查（本地、不调模型）",
        epilog=_RESULT_CHECK_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    src_group = p_result.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--record", help="运行记录 JSON 路径（调用方提供）")
    src_group.add_argument("--file", help="直接检查的 UTF-8 文本或 Markdown 文件路径（与 --record 二选一）")
    p_result.add_argument("--requirements", help="检查要求 JSON 路径（与 --preset 二选一）")
    p_result.add_argument(
        "--preset",
        choices=(
            "hint",
            "strict",
            "prose-hygiene.hint",
            "prose-hygiene.strict",
            "product-artifact.hint",
            "product-artifact.strict",
            "verification-walkthrough.hint",
            "verification-walkthrough.strict",
            *_EVIDENCE_PRESETS,
        ),
        help=(
            "预设：hint|strict|prose-hygiene.* 为文案卫生；"
            "product-artifact.* 为产物结构小节提示；"
            "verification-walkthrough.* 为验证走查小节提示；verification-evidence 核对结构化证据，archive-evidence 另查归属和必需项；与 --requirements 二选一"
        ),
    )
    p_result.add_argument("--json", action="store_true", help="只输出机器可读 JSON（schema 自有，不改 check --json）")
    p_hook = sub.add_parser("hook", help="单文件写后快检入口（按后缀路由 ruff / eslint / 中文排版 / 文案卫生，本地不联网）")
    hook_src = p_hook.add_mutually_exclusive_group(required=True)
    hook_src.add_argument("--file", help="被修改的文件路径")
    hook_src.add_argument("--stdin", action="store_true", help="从 stdin 读取各 AI 工具写后 Hook 的 JSON 载荷")
    argv = sys.argv[1:] if argv is None else argv
    if not argv and banner.interactive():
        # 终端里不带参数：显示启动画面与常用命令；脚本里交给 argparse 照旧报用法错误
        banner.show(banner.COMMANDS_FOOTER)
        sys.exit(0)
    args, rest = ap.parse_known_args(argv)
    if args.command == "judge":
        judge.cli(rest)
    if rest:
        ap.error(f"无法识别的参数：{' '.join(rest)}")
    if args.command == "init" and args.json and not args.plan:
        # 走到这里说明调用方以为只看计划，实际会写入：直接报错，不碰文件
        ap.error("--json 只能配合 --plan 使用：rulemason init --plan --json")
    if args.command == "update" and args.json and not args.dry_run:
        ap.error("--json 只能配合 --dry-run 使用：rulemason update --dry-run --json")
    try:
        sys.exit(_dispatch(args))
    except (OSError, ValueError) as exc:
        # 命令行最外层：给出可读的错误，不打印 traceback
        sys.exit(f"rulemason {args.command} 失败：{exc}")


def _dispatch(args: argparse.Namespace) -> int:
    # 项目根：往上找最近的清单，找不到就用当前目录（与 openspec init 一致）；init 显式给出路径时以该路径为根
    cwd = Path.cwd().resolve()
    root = find_root(cwd) or cwd
    if args.command == "init":
        target = Path(args.path).resolve() if args.path else root
        return init.run(target, args.tools, args.yes, args.plan, args.json, at_cwd=target == cwd)
    if args.command == "remove":
        return remove.run(root, args.yes, args.plan)
    if args.command == "key":
        return key.run()
    if args.command == "update":
        return update.run(root, args.yes, args.dry_run, args.json)
    if args.command == "archive-check":
        return _run_archive_check(root, args)
    if args.command == "result-check":
        return _run_result_check(args)
    if args.command == "hook":
        out, err, code = hook.run_stdin(sys.stdin.read()) if args.stdin else hook.run(Path(args.file))
        if out:
            print(out)
        if err:
            print(err, file=sys.stderr)
        return code
    text, code = check.run(root, args.json)
    print(text)
    return code


def _run_archive_check(root: Path, args: argparse.Namespace) -> int:
    if args.preflight:
        report, code = check.archive_preflight(root, args.preflight)
        print(report)
        return code

    from rulemason import archive_check
    try:
        report, code = archive_check.run(root, args.save, args.compare)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"无法对照主规格，请停止并核实原因。{exc}", file=sys.stderr)
        return 2
    print(report)
    return code


def _load_result_check_report(args: argparse.Namespace) -> result_check.CheckReport:
    try:
        if args.preset in _EVIDENCE_PRESETS:
            if not args.record:
                raise ValueError(f"{args.preset} 需要 --record")
            return verification_evidence.load_evidence(Path(args.record), archive=args.preset == "archive-evidence")
        record = (
            result_check.load_text_record(Path(args.file))
            if args.file
            else result_check.load_json(Path(args.record))
        )
        if args.preset:
            from rulemason.shared import resolve_result_check_preset

            root = find_root(Path.cwd().resolve())
            resolved = resolve_result_check_preset(root, args.preset)
            requirements = (
                result_check.load_json(resolved)
                if isinstance(resolved, Path)
                else json.loads(resolved)
            )
        else:
            requirements = result_check.load_json(Path(args.requirements))
    except FileNotFoundError as exc:
        return result_check.input_error_report("输入文件缺失，未执行逐项检查", f"文件不存在：{exc.filename or exc}")
    except UnicodeDecodeError as exc:
        return result_check.input_error_report("输入文件不是有效 UTF-8，未执行逐项检查", str(exc))
    except OSError as exc:
        return result_check.input_error_report("输入文件不可读，未执行逐项检查", f"无法读取文件：{exc}")
    except ValueError as exc:
        return result_check.input_error_report("输入损坏，未执行逐项检查", str(exc))
    return result_check.run_check(record, requirements)


def _run_result_check(args: argparse.Namespace) -> int:
    if bool(args.requirements) == bool(args.preset):
        raise ValueError("result-check 须指定 --requirements 或 --preset 之一（不能同时、不能都缺）")
    report = _load_result_check_report(args)
    if args.preset in _EVIDENCE_PRESETS and report.input_errors:
        report = verification_evidence.VerificationReport(**vars(report))
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    elif args.preset in _EVIDENCE_PRESETS:
        print(verification_evidence.render_markdown(report))
    else:
        print(result_check.render_human(report))
    return report.exit_code
