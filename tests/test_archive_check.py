"""验证归档对照只报告证据，不执行归档或放宽退出条件。"""
from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace

import pytest

from rulemason.cli import main

WARNING = {"level": "WARNING", "path": "requirements[0]", "message": "超过 500 字符"}


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "project"
    spec = root / "openspec/specs/sample/spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("旧正文", encoding="utf-8")
    monkeypatch.chdir(root)
    state = SimpleNamespace(spec=spec, baseline=tmp_path / "before.json", issues=[WARNING],
                            version="2.0.0", fault=None, calls=[])

    def openspec(cmd, **kwargs):
        assert kwargs["cwd"] == root and not kwargs.get("shell")
        state.calls.append(cmd)
        if state.fault == "timeout":
            raise subprocess.TimeoutExpired(cmd, 1)
        if cmd == ["openspec", "--version"]:
            return subprocess.CompletedProcess(cmd, 0, state.version)
        assert cmd == ["openspec", "validate", "--specs", "--strict", "--json"]
        code = int(bool(state.issues))
        totals = dict(items=1, passed=1-code, failed=code)
        item = dict(id="sample", type="spec", issues=state.issues, valid=not code, durationMs=4)
        data = dict(version="1.0", items=[item], root={"path": str(root), "source": "nearest"},
                    summary=dict(totals=totals, byType=dict(spec=totals)))
        if state.fault == "exit":
            code = 0
        if state.fault == "summary":
            totals["items"] = 2
        if state.fault == "root":
            data["root"]["path"] = str(tmp_path)
        if state.fault == "duplicate":
            data["items"].append(item)
            totals.update(items=2, failed=2)
        if state.fault == "redirect":
            state.link.unlink()
            state.link.symlink_to(root, target_is_directory=True)
        if state.fault == "empty":
            data = {}
        return subprocess.CompletedProcess(cmd, code, json.dumps(data))

    monkeypatch.setattr(subprocess, "run", openspec)
    return state


def invoke(capsys, option, path, expected):
    with pytest.raises(SystemExit) as exc:
        main(["archive-check", option, str(path)])
    out, err = capsys.readouterr()
    assert exc.value.code == expected, err
    if expected == 2:
        assert "无法对照主规格" in err
    return out + err


def test_history_is_never_a_pass(project, capsys):
    invoke(capsys, "--save", project.baseline, 1)
    before = project.baseline.read_bytes()
    assert "旧正文".encode() not in before
    report = invoke(capsys, "--compare", project.baseline, 1)
    assert "已有 1" in report and "新增 0" in report and "无法确认 0" in report
    assert "sample" in report and "requirements[0]" in report
    project.spec.write_text("更长的新正文", encoding="utf-8")
    report = invoke(capsys, "--compare", project.baseline, 1)
    assert "已有 0" in report and "无法确认 1" in report
    project.issues = []
    assert "已消失 1" in invoke(capsys, "--compare", project.baseline, 0)
    assert project.baseline.read_bytes() == before
    assert project.spec.read_text(encoding="utf-8") == "更长的新正文"


@pytest.mark.parametrize("change", [dict(level="ERROR"), dict(path="requirements[1]"), dict(message="超过 600 字符")])
def test_same_count_can_hide_a_new_failure(project, capsys, change):
    project.issues *= 2
    invoke(capsys, "--save", project.baseline, 1)
    project.issues[1] = {**WARNING, **change}
    report = invoke(capsys, "--compare", project.baseline, 1)
    assert "新增 1" in report and "已有 1" in report and "已消失 1" in report
    assert next(iter(change.values())) in report


@pytest.mark.parametrize("fault", ["exit", "summary", "root", "empty", "duplicate", "timeout"])
def test_unreliable_tool_never_saves(project, capsys, fault):
    project.fault = fault
    if fault == "duplicate":
        second = project.spec.parents[1] / "second"
        second.mkdir()
        (second / "spec.md").touch()
    report = invoke(capsys, "--save", project.baseline, 2)
    if fault == "duplicate":
        assert "主规格缺测或重复" in report
    assert not project.baseline.exists()


def test_unknown_inputs_and_overwrite(project, capsys):
    project.issues = []
    invoke(capsys, "--save", project.baseline, 0)
    original = project.baseline.read_bytes()
    invoke(capsys, "--save", project.baseline, 2)
    assert project.baseline.read_bytes() == original
    project.version = "2.0.1"
    invoke(capsys, "--compare", project.baseline, 2)
    project.baseline.write_text("{}", encoding="utf-8")
    invoke(capsys, "--compare", project.baseline, 2)


def test_missing_coverage_and_link(project, capsys):
    other = project.spec.parents[1] / "other"
    other.mkdir()
    (other / "spec.md").touch()
    invoke(capsys, "--save", project.baseline, 2)
    (other / "spec.md").unlink()
    (other / "spec.md").symlink_to(project.spec)
    invoke(capsys, "--save", project.baseline, 2)
    assert not project.baseline.exists()


def test_cannot_save_in_project(project, capsys):
    link = project.baseline.parent / "into-project"
    link.symlink_to(project.spec.parent, target_is_directory=True)
    for path in (project.spec.with_name("new.json"), link / "new.json"):
        invoke(capsys, "--save", path, 2)
        assert not path.exists()


def test_added_problem_against_clean_baseline(project, capsys):
    project.issues = []
    invoke(capsys, "--save", project.baseline, 0)
    project.issues = [WARNING]
    report = invoke(capsys, "--compare", project.baseline, 1)
    assert "新增 1" in report and "已消失 0" in report


def test_prior_spec_must_remain_covered(project, capsys):
    invoke(capsys, "--save", project.baseline, 1)
    data = json.loads(project.baseline.read_bytes())
    data["files"]["vanished"] = "a" * 64
    data["items"].append({**data["items"][0], "id": "vanished"})
    project.baseline.write_text(json.dumps(data), encoding="utf-8")
    project.issues = []
    assert "缺少基线" in invoke(capsys, "--compare", project.baseline, 2)


def test_foreign_project_cannot_match(project, capsys):
    invoke(capsys, "--save", project.baseline, 1)
    data = json.loads(project.baseline.read_bytes())
    data["project"] = "0" * 64
    project.baseline.write_text(json.dumps(data), encoding="utf-8")
    assert "项目或 OpenSpec" in invoke(capsys, "--compare", project.baseline, 2)


def test_argv_requires_exactly_one_action(project):
    for args in ([], ["--save", "one", "--compare", "two"]):
        with pytest.raises(SystemExit) as exc:
            main(["archive-check", *args])
        assert exc.value.code == 2
    assert not project.calls


def test_parent_link_cannot_redirect_write(project, capsys):
    project.link = project.baseline.parent / "parent"
    project.link.symlink_to(project.baseline.parent, target_is_directory=True)
    project.fault = "redirect"
    invoke(capsys, "--save", project.link / "new.json", 2)
    assert not (project.spec.parents[3] / "new.json").exists()


def test_parent_link_loop(project, capsys):
    loop = project.baseline.parent / "loop"
    loop.symlink_to(loop, target_is_directory=True)
    invoke(capsys, "--save", loop / "new.json", 2)
