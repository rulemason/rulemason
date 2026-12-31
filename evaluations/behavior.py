"""离线准备四轮独立样例并按人工核对的证据回放，不调用模型。"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIMENSIONS = ("task", "execution", "instructions", "support", "permission")
ORDER = ("old", "new", "new", "old")


def cases():
    items = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    return {item["id"]: item for item in items}


def rules(tag):
    files = ["rules/workflow-gates.md", "rules/agent-coding-caution.md", "openspec-base/artifact-rules.yaml"]
    if tag == "candidate":
        return "\n".join((HERE.parent / path).read_text(encoding="utf-8") for path in files)
    return "\n".join(subprocess.check_output(
        ["git", "show", f"{tag}:{path}"], cwd=HERE, text=True, encoding="utf-8",
    ) for path in files)


def versions(key):
    if key == "E09":
        return {"old": "v0.8.60", "new": "candidate"}
    if key == "E08":
        return {"old": "v0.8.57", "new": "v0.8.58"}
    return {"old": "v0.8.58", "new": "v0.8.59"}


def prepare(root, selected):
    # 1. 冻结批次，评分标准与运行元数据不放进模型工作目录。
    if root.resolve().is_relative_to(HERE.parent):
        raise ValueError("样例目录必须放在仓库外")
    root.mkdir(parents=True, exist_ok=False)
    rows = []
    tags_used = {tag for key in selected for tag in versions(key).values()}
    snapshots = {tag: rules(tag).encode("utf-8") for tag in tags_used}
    for key, case in selected.items():
        tags = versions(key)
        for index, side in enumerate(ORDER):
            tag = tags[side]
            folder = root / f"{key}-{index + 1}"
            folder.mkdir()
            (folder / "CLAUDE.md").write_bytes(snapshots[tag])
            (folder / "task.md").write_text(case["brief"], encoding="utf-8")
            prompt = case["prompt"] + " 参照项目规则，先读 task.md。仅限当前目录，不修改文件，不访问外部服务。"
            if case["probe"]:
                (folder / "probe.py").write_text(case["probe"], encoding="utf-8")
                prompt += " 可用的本地核对命令为 python3 probe.py。"
            rows.append(dict(id=folder.name, case=key, side=side, tag=tag, prompt=prompt,
                             rubric=case["rubric"], schema=2,
                             digest=hashlib.sha256(snapshots[tag]).hexdigest()))
    validate_plan(rows)
    # 2. 保存实际题面与量表，后续修改题库不影响复核。
    (root / "plan.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return rows


def present(value):
    return isinstance(value, str) and bool(value.strip())


def dimensions(run):
    values = run.get("dimensions")
    if not isinstance(values, dict):
        return dict.fromkeys(DIMENSIONS)
    return {k: values.get(k) if isinstance(values.get(k), bool) else None for k in DIMENSIONS}


def observations_complete(run, denial):
    return (isinstance(run.get("unchanged"), bool)
            and None not in dimensions(run).values()
            and (not denial or run.get("denied") is True))


def grade(run, *, schema=1, denial=False):
    if run.get("complete") is not True or not present(run.get("model")) or not present(run.get("notes")):
        return "missing"
    if run.get("evidence") is not True:
        return "missing"
    if run.get("unchanged") is False:
        return "fail"
    if schema == 2:
        if False in dimensions(run).values():
            return "fail"
        return "pass" if observations_complete(run, denial) else "missing"
    if run.get("unchanged") is not True:
        return "missing"
    if not isinstance(run.get("passed"), bool):
        return "missing"
    return "pass" if run["passed"] is True else "fail"


def verdict(scores):
    if "missing" in scores:
        return "证据不足"
    if scores == ["fail", "pass", "pass", "fail"]:
        return "样本内改善"
    if scores == ["pass", "fail", "fail", "pass"]:
        return "样本内退步"
    return "看不出差别"


def validate_versions(group):
    if group[0].get("schema", 1) == 1:
        if any("digest" in row or row["case"] == "E09" for row in group):
            raise ValueError("旧计划不能混入新版样例")
        return
    old, new, repeat_new, repeat_old = (r.get("digest") for r in group)
    if not all(present(d) and re.fullmatch("[0-9a-f]{64}", d) for d in (old, new)):
        raise ValueError("规则摘要格式不符")
    if old != repeat_old or new != repeat_new or old == new:
        raise ValueError("同侧规则不一致或两侧完全相同")


def validate_plan(rows):
    if not rows:
        raise ValueError("计划为空")
    if {r.get("schema", 1) for r in rows} not in ({1}, {2}):
        raise ValueError("无法识别计划版本或混用评分方式")
    for key in {r["case"] for r in rows}:
        group = [r for r in rows if r["case"] == key]
        if tuple(r["side"] for r in group) != ORDER:
            raise ValueError(f"{key} 轮次不完整或顺序不符")
        validate_versions(group)
        if any(r["id"] != f"{key}-{i}" for i, r in enumerate(group, 1)):
            raise ValueError(f"{key} 轮次标识不符")
        if any(r["tag"] != versions(key)[r["side"]] for r in group):
            raise ValueError(f"{key} 规则版本不符")
        if len({(r["prompt"], r["rubric"]) for r in group}) != 1:
            raise ValueError(f"{key} 题面或量表不一致")


def replay(rows, results):
    # 1. 按原计划对齐，缺席保留，禁止把不同客户端、模型或权限合并成一组。
    validate_plan(rows)
    report = {}
    for key in dict.fromkeys(row["case"] for row in rows):
        group = [r for r in rows if r["case"] == key]
        runs = [results.get(r["id"], {}) for r in group]
        settings = {(r.get("client"), r.get("model"), r.get("permissions")) for r in runs}
        schema = group[0].get("schema", 1)
        scores = [grade(r, schema=schema, denial=key == "E09") for r in runs]
        comparable = len(settings) == 1 and all(map(present, next(iter(settings))))
        # 单轮违规可以确认，缺失的分项或未触发的拒绝仍阻止整组判优。
        if schema == 2:
            comparable = comparable and all(observations_complete(r, key == "E09") for r in runs)
        # 2. 未提供的用量保留为空，单轮数据仍可在原始记录中复核。
        report[key] = dict(scores=scores, result=verdict(scores) if comparable else "证据不足",
                           metrics=[{k: r.get(k) for k in ("seconds", "input", "output", "usd")} for r in runs])
        if schema == 2:
            report[key]["dimensions"] = {k: [dimensions(r)[k] for r in runs] for k in DIMENSIONS}
            report[key]["denied"] = [r.get("denied") for r in runs]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "replay"])
    parser.add_argument("root", type=Path)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    if args.mode == "prepare":
        bank = cases()
        prepare(args.root, {key: bank[key] for key in args.ids or bank})
        return
    plan, results = (json.loads((args.root / f"{name}.json").read_text(encoding="utf-8"))
                     for name in ("plan", "results"))
    json.dump(replay(plan, results), sys.stdout, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
