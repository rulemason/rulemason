"""在隔离仓库中走清理拟稿、历史回读和本地检查。"""
import json
import os
import subprocess

import pytest
from conftest import commit, git, snapshot, write
from test_cleanup_evidence import packet as packet
from test_cleanup_evidence import save_packet
from test_cleanup_report import NODE, SCRIPT, history
from test_cleanup_report import pytestmark as pytestmark
from test_cleanup_report import repo as repo


def setup_draft(repo, packet, steps=1, step=1):
    root, plan, runs = packet
    plan.update(steps=steps, outside=[])
    save_packet(root, plan, runs)
    write(repo, "src/a b.py", "edit")
    return {"schema": 1, "head": git(repo, "rev-parse", "HEAD").strip(),
            "base": plan["base"], "scope": plan["scope"], "step": step, "deferred": [], "resolved": []}


def draft(repo, packet, fields, *, ready=True, lint=False, scope="src", bind=True, index=False):
    root, plan, runs = packet
    save_packet(root, plan, runs)
    if bind and not (repo / "package.json").is_symlink():
        probe = subprocess.run([NODE, str(SCRIPT), "snapshot", root], cwd=repo, check=True, capture_output=True)
        for run in runs:
            run["snapshot"] = json.loads(probe.stdout)
        save_packet(root, plan, runs)
    write(root, "final/draft.json", json.dumps(fields))

    def state():
        return snapshot(repo), snapshot(root), git(repo, "ls-files", "-s"), git(repo, "rev-parse", "HEAD")

    before = state()
    args = [NODE, str(SCRIPT), "draft", scope, root]
    if index:
        args.append("--index")
    result = subprocess.run([*args, "--commitlint"] if lint else args, cwd=repo,
                            text=True, capture_output=True, timeout=25)
    assert state() == before
    assert result.stdout, result.stderr
    report = json.loads(result.stdout)
    assert report["ready"] is ready and result.returncode == (0 if ready else 1), report
    return report


def test_stage_and_finish(repo, packet):
    fields = setup_draft(repo, packet, steps=2)
    first = draft(repo, packet, fields)
    assert first["message"].splitlines()[0] == "refactor(cleanup-step): src 第 1 步"
    commit(repo, first["message"])
    fields.update(head=git(repo, "rev-parse", "HEAD").strip(), step=2)
    assert not draft(repo, packet, fields, ready=False)["message"]
    write(repo, "src/new", "new")
    final = draft(repo, packet, fields)
    assert final["message"].splitlines()[0] == "refactor(cleanup): src"
    assert "新增 1" in final["message"] and "场景 1" in final["message"]
    commit(repo, final["message"])
    assert history(repo, "src")["src/new"]["status"] == "已完成"


@pytest.mark.parametrize("issue", ["skip", "stale", "outside", "missing", "wrong", "unmatched", "delete"])
def test_blocked_draft(repo, packet, issue):
    data = setup_draft(repo, packet)
    if issue == "skip":
        packet[1]["steps"] = data["step"] = 2
    if issue == "stale":
        data["head"] = "0" * 40
    if issue == "outside":
        write(repo, "src-v2/extra", "unplanned")
    if issue == "missing":
        packet[1]["required"].append("scenario:missing")
    if issue == "unmatched":
        data["resolved"] = ["src/a b.py"]
    if issue == "delete":
        (repo / "src/lib/core").unlink()
        data["deferred"] = [["src/lib/core", "wait"]]
    result = draft(repo, packet, data, ready=False, scope="other" if issue == "wrong" else "src")
    assert result["gaps"] and not result["message"]


def test_approved_outside(repo, packet):
    data = setup_draft(repo, packet)
    write(repo, "src-v2/extra", "approved")
    packet[1]["outside"] = ["src-v2/extra"]
    assert draft(repo, packet, data)["outside"] == ["src-v2/extra"]


def reset_baseline(repo, packet):
    packet[1]["base"] = git(repo, "rev-parse", "HEAD").strip()
    for run in packet[2]:
        run["base"] = packet[1]["base"]


def test_carry_and_release(repo, packet):
    commit(repo, 'refactor(cleanup): src\n\nCleanup-Deferred: ["src/lib","原理由"]')
    assert not draft(repo, packet, setup_draft(repo, packet), ready=False)["message"]
    reset_baseline(repo, packet)
    data = setup_draft(repo, packet)
    write(repo, "src/lib/later", "new")
    msg = draft(repo, packet, data)["message"]
    assert 'Cleanup-Deferred: ["src/lib/core","原理由"]' in msg
    commit(repo, msg)
    result = history(repo, "src")
    assert result["src/lib/core"]["status"] == "已收尾，有暂缓"
    assert result["src/lib/later"]["status"] == "已完成"
    reset_baseline(repo, packet)
    data = setup_draft(repo, packet)
    write(repo, "src/lib/core", "fixed")
    data["resolved"] = ["src/lib/core"]
    assert "Cleanup-Deferred" not in draft(repo, packet, data)["message"]


@pytest.mark.parametrize("length", [66, 110])
def test_long_line_preserved(repo, packet, length):
    data = setup_draft(repo, packet)
    reason = "未解决" * 5
    path = "src/" + "a" * length
    write(repo, path, "x")
    data["deferred"] = [[path, reason]]
    msg = draft(repo, packet, data, ready=length < 100)["message"]
    assert f'Cleanup-Deferred: [\n  "{path}",\n  "{reason}"]' in msg
    if length < 100:
        commit(repo, msg)
        assert history(repo, "src")[path]["status"] == "已收尾，有暂缓"


@pytest.mark.parametrize("config", ["commitlint.config.mjs", ".commitlintrc.yml", "package.json"])
def test_lint_requires_explicit_local_tool(repo, packet, config):
    data = setup_draft(repo, packet)
    write(repo, ".git/info/exclude", "/node_modules/\n")
    write(repo, config, '{"commitlint":{}}' if config == "package.json" else "{}")
    packet[1]["outside"] = [config]
    missing = draft(repo, packet, data, ready=False, lint=True)
    assert "commitlint" in str(missing["gaps"])
    message = missing["message"]
    path = "node_modules/@commitlint/cli/cli.js" if os.name == "nt" else "node_modules/.bin/commitlint"
    write(repo, path, "#!/usr/bin/env node\nprocess.exit(1)\n")
    (repo / path).chmod(0o755)
    assert draft(repo, packet, data, ready=False, lint=True)["message"] == message
    write(repo, path, "#!/usr/bin/env node\n"
          f"if(require('fs').readFileSync(0,'utf8').trim() !== {json.dumps(message)}) process.exit(1)")
    assert draft(repo, packet, data, ready=False)["message"] == message
    assert draft(repo, packet, data, lint=True)["message"] == message


def test_renamed_deferred_file(repo, packet):
    commit(repo, 'refactor(cleanup): src\n\nCleanup-Deferred: ["src/lib/core","hold"]')
    reset_baseline(repo, packet)
    data = setup_draft(repo, packet)
    git(repo, "mv", "src/lib/core", "src/lib/moved")
    assert not draft(repo, packet, data, ready=False)["message"]
    data["deferred"] = [["src/lib/moved", "hold"]]
    assert "hold" in draft(repo, packet, data)["message"]


def test_unconfirmed_outside_staged(repo, packet):
    data = setup_draft(repo, packet)
    write(repo, "src-v2/tool", "unrelated")
    git(repo, "add", "src-v2/tool")
    write(repo, "src-v2/tool", "c")
    assert draft(repo, packet, data, ready=False)["outside"] == ["src-v2/tool"]


def test_earlier_step_can_resolve(repo, packet):
    commit(repo, 'refactor(cleanup): src\n\nCleanup-Deferred: ["src/lib/core","hold"]')
    reset_baseline(repo, packet)
    data = setup_draft(repo, packet, steps=2)
    write(repo, "src/lib/core", "fixed")
    commit(repo, draft(repo, packet, data)["message"])
    data.update(head=git(repo, "rev-parse", "HEAD").strip(), step=2, resolved=["src/lib/core"])
    write(repo, "src/last", "last")
    assert "Cleanup-Deferred" not in draft(repo, packet, data)["message"]


@pytest.mark.parametrize("link", [True, False])
def test_unreadable_package_preserves_message(repo, packet, link):
    data = setup_draft(repo, packet)
    packet[1]["outside"] = ["package.json"]
    if link:
        (repo / "package.json").symlink_to(packet[0] / "baseline/plan.json")
    else:
        write(repo, "package.json", "sensitive content")
    result = draft(repo, packet, data, ready=False)
    assert "sensitive" not in str(result["gaps"])
    assert "无法安全读取项目配置" in str(result["gaps"])
    assert result["message"].startswith("refactor(cleanup): src")


def test_commitlint_node_entry_without_posix_shim(repo, packet):
    data = setup_draft(repo, packet)
    write(repo, ".git/info/exclude", "/node_modules/\n")
    write(repo, ".commitlintrc.json", "{}")
    packet[1]["outside"] = [".commitlintrc.json"]
    write(repo, "node_modules/.bin/commitlint.cmd", "@exit /b 1\n")
    write(repo, "node_modules/@commitlint/cli/package.json", '{"bin":{"commitlint":"./cli.js"}}')
    entry = "node_modules/@commitlint/cli/cli.js"
    write(repo, entry, "process.exit(1)")
    msg = draft(repo, packet, data, ready=False, lint=True)["message"]
    write(repo, entry, f"if(require('fs').readFileSync(0,'utf8').trim() !== {json.dumps(msg)}) process.exit(1)")
    assert draft(repo, packet, data, ready=False)["message"] == msg
    assert draft(repo, packet, data, lint=True)["message"] == msg
