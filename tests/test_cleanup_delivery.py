"""通过真实 Git、Ruff 和原始运行记录核对交付摘要。"""
import json
import subprocess

import pytest
from conftest import commit, git, git_init, snapshot, write
from test_capture_ruff import capture
from test_cleanup_draft import draft, setup_draft
from test_cleanup_evidence import packet as packet
from test_cleanup_report import NODE, SCRIPT
from test_cleanup_report import pytestmark as pytestmark
from test_metric_revalidation import binary as binary

APP = "src/app.py"
TEST = "src/test_app.py"
HIGH = "def run(x):\n" + "".join(f"    if x == {i}: return x\n" for i in range(11))
LOW = "def run(x): return x\n"


@pytest.fixture
def repo(tmp_path, request):
    git_init(tmp_path)
    write(tmp_path, APP, HIGH if request.param in ("rename", "remove", "reuse") else LOW)
    write(tmp_path, TEST, HIGH)
    if request.param == "remove":
        write(tmp_path, "src/keep.py", LOW)
    commit(tmp_path)
    return tmp_path


def preview(repo, packet, binary=None, pair=None, *, index=False, lint=False, ready=True):
    root = packet[0]
    args = [NODE, SCRIPT, "delivery"]
    if binary:
        args.extend(["--verify-ruff", binary])
    args.extend(["src", root])
    if pair:
        args.extend(["--complexity", pair[1]])
    if index:
        args.append("--index")
    if lint:
        args.append("--commitlint")

    def state():
        return snapshot(repo), snapshot(root), git(repo, "ls-files", "-s"), git(repo, "rev-parse", "HEAD")

    before = state()
    result = subprocess.run(args, cwd=repo, text=True, capture_output=True, timeout=20)
    assert before == state()
    assert result.stdout, result.stderr
    report = json.loads(result.stdout)
    assert report["ready"] is ready and result.returncode == (0 if ready else 1), report
    return report


def start(repo, packet, binary, *args):
    """返回拟稿字段和改前证据，避免夹具修改进入基线。"""
    root, plan, _ = packet
    fields = setup_draft(repo, packet)
    (repo / "src/a b.py").unlink()
    return fields, capture((repo, root, plan["base"]), binary, "before", *args)


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_optional_metrics(repo, packet):
    fields = setup_draft(repo, packet)
    old = draft(repo, packet, fields)
    result = preview(repo, packet)
    assert result["message"] == old["message"]
    assert result["metrics"]["status"] == "not_requested"
    assert result["acceptance"]["passed"] == 3
    assert result["counts"]["mutation"]["captured"] == 1
    result = preview(repo, packet, pair=(repo, packet[0]), ready=False)
    assert result["metrics"]["reasons"] and not result["message"]


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_tests_only_and_index(repo, packet, binary):
    fields, before = start(repo, packet, binary, "--with-tests")
    write(repo, TEST, LOW)
    pair = capture(before, binary, "after", "--with-tests")
    draft(repo, packet, fields)
    result = preview(repo, packet, binary, pair, index=True, ready=False)
    assert result["binding"]["indexDiff"] == [TEST] and not result["metrics"]["groups"]
    git(repo, "add", TEST)
    result = preview(repo, packet, binary, pair, index=True)
    assert result["metrics"]["groups"] == {"production": {"before": 0, "after": 0}, "tests": {"before": 1, "after": 0}}
    assert result["target"] == "index"
    assert result["metrics"]["summary"] == ["生产超限 0 → 0", "测试超限 1 → 0"]
    (pair[1] / "after.json").write_text("[]")
    bad = preview(repo, packet, binary, pair, ready=False)
    assert not bad["metrics"]["groups"] and "摘要" in str(bad["metrics"]["reasons"])


@pytest.mark.parametrize("repo", ["rename", "remove"], indirect=True)
def test_composition(repo, packet, binary):
    fields, before = start(repo, packet, binary)
    rename = not (repo / "src/keep.py").exists()
    if rename:
        git(repo, "mv", APP, "src/new.py")
    else:
        (repo / APP).unlink()
    pair = capture(before, binary, "after")
    draft(repo, packet, fields)
    result = preview(repo, packet, binary, pair)["metrics"]
    count = int(rename)
    assert result["groups"]["production"] == {"before": count, "after": count}
    if rename:
        assert result["changes"]["renamed"] == [{"from": APP, "path": "src/new.py"}]
    else:
        assert result["changes"]["removed"] == [{"path": APP, "group": "production", "over": 1}]


def commit_note(repo, packet, fields):
    write(repo, "doc.md", "note")
    git(repo, "add", "doc.md")
    # 只提交文档，把待验证的源码留在工作区。
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit", "-qm", "docs")
    packet[1]["outside"] = ["doc.md"]
    fields["head"] = git(repo, "rev-parse", "HEAD").strip()


@pytest.mark.parametrize("repo", ["reuse"], indirect=True)
def test_commit_then_edit(repo, packet, binary):
    fields, before = start(repo, packet, binary)
    write(repo, APP, LOW)
    pair = capture(before, binary, "after")
    commit_note(repo, packet, fields)
    draft(repo, packet, fields)
    assert not preview(repo, packet, pair=pair, ready=False)["metrics"]["groups"]
    result = preview(repo, packet, binary, pair)["metrics"]
    assert result["binding"]["revalidated"]["to"] == fields["head"]
    assert result["groups"]["production"] == {"before": 1, "after": 0}
    write(repo, APP, LOW + "# changed\n")
    draft(repo, packet, fields)
    stale = preview(repo, packet, binary, pair, ready=False)["metrics"]
    assert not stale["groups"] and stale["retest"] == [APP] and stale["reasons"]


@pytest.mark.parametrize("repo", ["reuse"], indirect=True)
def test_failed_final(repo, packet, binary):
    fields, before = start(repo, packet, binary)
    write(repo, APP, LOW)
    pair = capture(before, binary, "after")
    commit_note(repo, packet, fields)
    packet[2][-1]["checks"][0]["status"] = "failed"
    draft(repo, packet, fields, ready=False)
    result = preview(repo, packet, binary, pair, ready=False)
    assert not result["message"] and result["acceptance"]["outstanding"] == ["scenario:s"]
    assert result["metrics"]["binding"]["revalidated"]["to"] == fields["head"]
    assert not result["metrics"]["groups"] and result["gaps"]


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_stage_is_not_final(repo, packet):
    fields = setup_draft(repo, packet, steps=2)
    draft(repo, packet, fields)
    result = preview(repo, packet, ready=False)
    assert not result["message"] and result["acceptance"]["phase"] == "step"


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_addition_reported_separately(repo, packet, binary):
    fields, before = start(repo, packet, binary)
    write(repo, "src/new.py", HIGH)
    pair = capture(before, binary, "after")
    draft(repo, packet, fields)
    result = preview(repo, packet, binary, pair)["metrics"]
    assert result["groups"]["production"] == {"before": 0, "after": 0}
    assert result["changes"]["added"] == [{"path": "src/new.py", "group": "production", "over": 1}]


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_external_filter(repo, packet):
    fields = setup_draft(repo, packet)
    (repo / "src/a b.py").unlink()
    marker = packet[0] / "ran"
    write(repo, ".git/info/attributes", "src/*.py filter=probe\n")
    git(repo, "mv", APP, "src/new.py")
    write(repo, "src/new.py", LOW + "# edit\n")
    draft(repo, packet, fields)
    git(repo, "config", "filter.probe.clean", f'echo ran >> "{marker}"; cat')
    result = subprocess.run([NODE, SCRIPT, "delivery", "src", packet[0]], cwd=repo,
                            capture_output=True, text=True, timeout=20)
    assert not marker.exists()
    assert result.returncode == 1 and "过滤器" in result.stderr + result.stdout


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_invalid_metric_directory(repo, packet):
    fields = setup_draft(repo, packet)
    draft(repo, packet, fields)
    for invalid in (repo, packet[0] / "link"):
        if invalid != repo:
            invalid.symlink_to(packet[0], target_is_directory=True)
        result = preview(repo, packet, pair=(repo, invalid), ready=False)
        assert result["metrics"]["retest"] == ["src"] and "目录" in str(result["gaps"])


@pytest.mark.parametrize("repo", ["reuse"], indirect=True)
@pytest.mark.parametrize("outcome", ["pass", "reject", "missing"])
def test_delivery_commitlint(repo, packet, binary, outcome, tmp_path_factory):
    fields, before = start(repo, packet, binary)
    write(repo, APP, LOW)
    pair = capture(before, binary, "after")
    write(repo, ".git/info/exclude", "/node_modules/\n")
    write(repo, ".commitlintrc.json", "{}")
    packet[1]["outside"] = [".commitlintrc.json"]
    marker = tmp_path_factory.mktemp("lint") / "stdin"
    if outcome != "missing":
        write(repo, "node_modules/@commitlint/cli/cli.js",
              "const fs = require('node:fs');\n"
              f"fs.appendFileSync({json.dumps(str(marker))}, fs.readFileSync(0));\n"
              f"process.exitCode = {int(outcome == 'reject')};\n")
    original = draft(repo, packet, fields, ready=False)["message"]
    default = preview(repo, packet, binary, pair, ready=False)
    assert "--commitlint" in str(default["gaps"]) and not marker.exists()
    preview(repo, packet, binary, pair, index=True, lint=True, ready=False)
    assert not marker.exists()
    git(repo, "add", APP, ".commitlintrc.json")
    result = preview(repo, packet, binary, pair, index=True, lint=True, ready=outcome == "pass")
    if outcome == "missing":
        assert "未找到本地 commitlint" in str(result["gaps"]) and not marker.exists()
    else:
        assert marker.read_text() == original + "\n"
    if outcome == "pass":
        assert result["message"] == original
        assert result["metrics"]["groups"]["production"] == {"before": 1, "after": 0}
    else:
        assert not result["message"] and not result["metrics"]["groups"]
        assert "commitlint" in str(result["gaps"])


def run_mutating_lint(repo, packet, script):
    """返回含副作用的本地检查所产生的交付报告。"""
    fields = setup_draft(repo, packet)
    write(repo, ".git/info/exclude", "/node_modules/\n")
    write(repo, "node_modules/@commitlint/cli/cli.js", script)
    draft(repo, packet, fields)
    result = subprocess.run([NODE, SCRIPT, "delivery", "src", packet[0], "--commitlint"],
                            cwd=repo, capture_output=True, text=True, timeout=20)
    report = json.loads(result.stdout)
    assert result.returncode == 1 and not report["ready"] and report["message"] is None
    return report


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_commitlint_changes_target(repo, packet):
    report = run_mutating_lint(repo, packet, "require('node:fs').appendFileSync('src/app.py', '# changed\\n');\n")
    assert (repo / APP).read_text() == LOW + "# changed\n"
    assert report["binding"]["changed"] == [APP]


@pytest.mark.parametrize("repo", ["tests"], indirect=True)
def test_commitlint_changes_message(repo, packet):
    path = packet[0] / "final/draft.json"
    report = run_mutating_lint(repo, packet, f"""
const fs = require("node:fs");
fs.readFileSync(0);
const path = {json.dumps(str(path))};
const data = JSON.parse(fs.readFileSync(path));
data.deferred = [["src/app.py", "待确认"]];
fs.writeFileSync(path, JSON.stringify(data));
""")
    assert report["binding"]["valid"] and "拟稿已变更" in str(report["gaps"])


@pytest.mark.parametrize("repo", ["impact"], indirect=True)
def test_outside_impact(repo, packet):
    fields = setup_draft(repo, packet)
    files = [f"lib/file-{i}" for i in range(8)]
    for path in files:
        write(repo, path, "change")
    note = {"module": "lib", "reason": "移除参数", "preserve": "先查库", "pending": "异常顺序"}
    plan = packet[1]
    plan.update(outside=[*files[:-1], "later"], outsideNotes={files[-1]: note, files[0]: {"reason": "待核实"}})
    draft(repo, packet, fields, ready=False)
    blocked = preview(repo, packet, ready=False)
    impact = blocked["outsideImpact"]
    assert [item["path"] for item in impact["changed"]] == files[:-1]
    assert impact["changed"][0]["note"] == {"reason": "待核实", "module": None, "preserve": None, "pending": None}
    assert impact["unconfirmed"] == [{"path": files[-1], "sources": ["untracked"], "note": note}]
    assert impact["planned"] == [{"path": "later", "sources": [], "note": None}]
    assert "范围外路径未确认 lib/file-7" in blocked["gaps"]
    plan["outside"].append(files[-1])
    result = draft(repo, packet, fields)
    assert result["outside"] == files and "outsideImpact" not in result
    allowed = preview(repo, packet)["outsideImpact"]
    assert not allowed["unconfirmed"]
    assert [item["path"] for item in allowed["changed"]] == files


@pytest.mark.parametrize("repo", ["impact"], indirect=True)
def test_outside_sources(repo, packet):
    write(repo, "doc.md", "v1")
    commit(repo)
    fields = setup_draft(repo, packet)
    packet[1]["outside"] = ["doc.md"]
    write(repo, "doc.md", "v2")
    git(repo, "add", "doc.md")
    write(repo, "doc.md", "v1")
    draft(repo, packet, fields)
    result = preview(repo, packet, index=True, ready=False)
    assert result["target"] == "index" and "doc.md" in result["binding"]["indexDiff"]
    assert result["outsideImpact"]["changed"] == [
        {"path": "doc.md", "sources": ["committed", "staged", "unstaged"], "note": None},
    ]


@pytest.mark.parametrize("repo", ["impact"], indirect=True)
def test_outside_rename(repo, packet):
    fields = setup_draft(repo, packet)
    git(repo, "mv", APP, "old.py")
    draft(repo, packet, fields, ready=False)
    assert preview(repo, packet, ready=False)["outsideImpact"]["unconfirmed"] == [
        {"path": "old.py", "sources": ["staged"], "note": None},
    ]


@pytest.mark.parametrize("repo", ["impact"], indirect=True)
def test_rename_from_outside(repo, packet):
    write(repo, "old.py", "previous")
    commit(repo)
    fields = setup_draft(repo, packet)
    git(repo, "mv", "old.py", "src/new.py")
    draft(repo, packet, fields, ready=False)
    assert preview(repo, packet, ready=False)["outsideImpact"]["unconfirmed"] == [
        {"path": "old.py", "sources": ["committed", "staged"], "note": None},
    ]
