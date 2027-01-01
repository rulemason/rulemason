"""用合成页面和语言文件验证删除前后的文案键复核。"""
import json

import pytest
from removed_page_keys import audit_keys

PAGE = "views/old.tsx"
LOCALES = {"zh": "lang/zh.json", "en": "lang/en.json"}


def samples():
    """返回删除前快照和保留共享引用的目标快照。"""
    keys = [f"credits:k{i}" for i in range(13)]
    resource = json.dumps(dict.fromkeys([*keys, "other:k0", "common:shared", "other:unused"], "value"))
    target = dict.fromkeys(LOCALES.values(), resource)
    target["shared.tsx"] = "t('common:shared')\nt('other:k0')"
    calls = [f't("{key}")' for key in [*keys, keys[0], "common:shared", "gone:removed"]]
    return {**target, PAGE: "\n".join(calls)}, target


def test_two_languages():
    before, after = samples()
    original = (before.copy(), after.copy(), LOCALES.copy())
    report = audit_keys(PAGE, before, after, LOCALES, complete=True)
    assert report.suspected == {f"credits:k{i}": ["en", "zh"] for i in range(13)}
    assert not report.pending and not report.gaps
    assert (before, after, LOCALES) == original


def test_move_and_partial_translation():
    before, after = samples()
    after["views/new.tsx"] = before[PAGE]
    assert audit_keys(PAGE, before, after, LOCALES, complete=True).suspected == {}
    after["views/new.tsx"] = "t('credits:k0')"
    after["lang/en.json"] = "{}"
    report = audit_keys(PAGE, before, after, LOCALES, complete=True)
    assert report.suspected == {f"credits:k{i}": ["zh"] for i in range(1, 13)}


def test_dynamic_prefix():
    before, after = samples()
    after["other.ts"] = "t('credits:k1' + suffix)"
    result = audit_keys(PAGE, before, after, LOCALES, complete=True)
    assert result.pending == {"credits:k1", "credits:k10", "credits:k11", "credits:k12"}
    assert result.suspected == {f"credits:k{i}": ["en", "zh"] for i in range(10) if i != 1}


@pytest.mark.parametrize("path,text", [
    ("other.tsx", 'translate("credits:k1")'), ("other.tsx", "t(key)"),
    ("other.tsx", "export default () => <div>{t('credits:k1')}</div>"),
    ("lang/en.json", "{"), ("lang/en.json", '{"credits":{"k1":"x"}}'),
])
def test_unknown_call_or_resource(path, text):
    before, after = samples()
    after[path] = text
    report = audit_keys(PAGE, before, after, LOCALES, complete=True)
    assert report.gaps and report.suspected is None


@pytest.mark.parametrize("case", ["missing", "incomplete", "no_page", "retained", "no_languages",
                                  "duplicate_path", "dynamic_old"])
def test_unconfirmed_keys(case):
    before, after = samples()
    locales = LOCALES.copy()
    if case == "missing":
        del after["lang/en.json"]
    if case == "no_page":
        del before[PAGE]
    if case == "retained":
        after[PAGE] = before[PAGE]
    if case == "no_languages":
        locales.clear()
    if case == "duplicate_path":
        locales["zh"] = locales["en"]
    if case == "dynamic_old":
        before[PAGE] += "\nt('credits:' + id)"
    report = audit_keys(PAGE, before, after, locales, complete=case != "incomplete")
    assert report.gaps and report.suspected is None
