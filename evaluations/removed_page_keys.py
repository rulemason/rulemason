"""维护侧隔离试验，仅处理显式给出的逐行调用样例及扁平语言表。"""
import json
import re
from dataclasses import dataclass, field

_KEY = re.compile(r"[\w.-]+:[\w.-]+")
_CALL = re.compile(r"""t\(\s*(["'])([\w.-]+:[\w.-]*)\1\s*(\+\s*\w+)?\s*\);?""")


@dataclass
class KeyAudit:
    """suspected 为 None 表示范围不完整，空字典只表示无静态疑似项。"""

    suspected: dict[str, list[str]] | None = None
    pending: set[str] = field(default_factory=set)
    gaps: list[str] = field(default_factory=list)


def _catalog(after: dict[str, str], locales: dict[str, str], audit: KeyAudit) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    if not locales or len(set(locales.values())) != len(locales):
        audit.gaps.append("缺少语言映射或资源路径重复")
        return result
    for lang, path in sorted(locales.items()):
        try:
            data = json.loads(after.get(path, ""))
        except json.JSONDecodeError:
            audit.gaps.append(f"{path} 缺失或无法解析")
            continue
        if not isinstance(data, dict) or not all(_KEY.fullmatch(k) and isinstance(v, str) for k, v in data.items()):
            audit.gaps.append(f"{path} 需要命名空间和扁平字符串表")
            continue
        for key in data:
            result.setdefault(key, []).append(lang)
    return result


def _usage(path: str, text: str, audit: KeyAudit) -> tuple[set[str], set[str]]:
    """返回静态键集合与动态前缀集合，无法判断的行记录到缺口。"""
    keys, prefixes = set(), set()
    for line, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        call = _CALL.fullmatch(raw.strip())
        if call and call[3]:
            prefixes.add(call[2])
        elif call and _KEY.fullmatch(call[2]):
            keys.add(call[2])
        else:
            audit.gaps.append(f"{path}:{line} 需人工检查调用形式")
    return keys, prefixes


def audit_keys(page: str, before: dict[str, str], after: dict[str, str],
               locales: dict[str, str], *, complete: bool) -> KeyAudit:
    """只读核对一个已删除页面，调用方需明确样例是否覆盖整个目标。"""
    # 1. 限定候选来自删除前的页面。
    audit = KeyAudit()
    if not complete or page not in before or page in after:
        audit.gaps.append("需核实删除前页面、实际删除和完整目标范围")
        return audit
    candidates, dynamic = _usage(page, before[page], audit)
    if dynamic:
        audit.gaps.append("原页面存在动态键，无法穷举")

    # 2. 语言资源只提供定义，其他文件逐个核对剩余调用。
    catalog = _catalog(after, locales, audit)
    prefixes = set()
    for path in sorted(after.keys() - set(locales.values())):
        used, possible = _usage(path, after[path], audit)
        candidates -= used
        prefixes.update(possible)
    if audit.gaps:
        return audit

    # 3. 同一键按语言汇总，动态命中不能计入静态疑似项。
    remaining = candidates & catalog.keys()
    possible_prefixes = tuple(prefixes)
    audit.pending = {key for key in remaining if key.startswith(possible_prefixes)}
    audit.suspected = {key: catalog[key] for key in sorted(remaining - audit.pending)}
    return audit
