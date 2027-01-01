"""各侧先验全，再解释已核实的文件变动。"""
import pytest
from conftest import commit, git, write
from test_cleanup_report import pytestmark as pytestmark
from test_metric_scope import project_metrics as project_metrics
from test_metric_scope import record_side, report

APP = "src/app.py"
NEW = "src/new.py"
KEEP = "src/keep.py"


def capture(packet, side, files, warnings=(), population="production"):
    record_side(packet, side, files, warnings, population=population)


@pytest.mark.parametrize("staged", [False, True])
def test_rename(project_metrics, staged):
    repo, _, _ = project_metrics
    capture(project_metrics, "before", [APP], [APP])
    (repo / APP).rename(repo / NEW)
    if staged:
        git(repo, "add", "-A")
    capture(project_metrics, "after", [NEW], [NEW])
    result = report(project_metrics)
    assert result["productionUsable"] and result["usable"]
    comparison = result["comparison"]
    assert comparison["renamed"] == [{"from": APP, "path": NEW}]
    assert comparison["paired"]["production"] == {"before": 1, "after": 1}
    assert "配对" in result["complexity"] and NEW in result["complexity"] and APP in result["complexity"]


@pytest.mark.parametrize("addition", [True, False])
def test_file_count_is_not_improvement(project_metrics, addition):
    repo, root, _ = project_metrics
    write(repo, KEEP, "other")
    commit(repo)
    packet = repo, root, git(repo, "rev-parse", "HEAD").strip()
    capture(packet, "before", [APP, KEEP], [APP])
    if addition:
        write(repo, NEW, "new")
        capture(packet, "after", [APP, KEEP, NEW], [APP, NEW])
        path, section, n = NEW, "added", 1
    else:
        (repo / APP).unlink()
        capture(packet, "after", [KEEP])
        path, section, n = APP, "removed", 0
    result = report(packet)
    assert result["productionUsable"] and result["binding"]["status"] == "matched"
    assert result["comparison"][section] == [{"path": path, "group": "production", "over": 1}]
    assert result["comparison"]["paired"]["production"] == {"before": n, "after": n}
    assert ("新增文件" if addition else "移除文件") in result["complexity"]


@pytest.mark.parametrize("case", ["changed", "mode", "ambiguous", "group", "outside", "untracked", "score"])
def test_uncertain_move(project_metrics, case):
    repo, root, _ = project_metrics
    population = "with-tests" if case == "group" else "production"
    write(repo, KEEP, "pass" if case == "ambiguous" else "other")
    commit(repo)
    packet = repo, root, git(repo, "rev-parse", "HEAD").strip()
    fixed = [KEEP, "src/test_app.py"] if case == "group" else [KEEP]
    capture(packet, "before", [APP, *fixed], population=population)
    new = {"group": "src/test_next.py", "outside": "outside.py", "untracked": "outside.py"}.get(case, NEW)
    (repo / APP).rename(repo / new)
    if case == "changed":
        write(repo, new, "edited")
    if case == "mode":
        (repo / new).chmod(0o755)
    if case != "untracked":
        git(repo, "add", "-A")
    files = [*fixed, new] if new.startswith("src/") else fixed
    capture(packet, "after", files, [new] if case == "score" else [], population)
    result = report(packet)
    assert not result["usable"] and result["gaps"] and result["complexity"] is None
    assert APP in result["comparison"]["review"] and not result["comparison"]["renamed"]


@pytest.mark.parametrize("case", ["missing", "stale"])
def test_incomplete_coverage(project_metrics, case):
    repo, root, _ = project_metrics
    capture(project_metrics, "before", [APP])
    write(repo, NEW, "extra")
    capture(project_metrics, "after", [NEW, APP])
    if case == "missing":
        (root / "before.snapshot.json").unlink()
    else:
        write(repo, "src/unmeasured.py", "unexpected")
    result = report(project_metrics)
    assert result["measurement"]["after"]["status"] == "measured"
    assert not result["usable"] and result["complexity"] is None and result["gaps"]
    assert result["binding"]["status"] == ("unbound" if case == "missing" else "stale")


@pytest.mark.parametrize("added", [True, False])
def test_one_empty_side(project_metrics, added):
    repo, root, _ = project_metrics
    if added:
        (repo / APP).unlink()
        commit(repo)
    packet = repo, root, git(repo, "rev-parse", "HEAD").strip()
    capture(packet, "before", [] if added else [APP], [] if added else [APP])
    if added:
        write(repo, APP, "new")
    else:
        (repo / APP).unlink()
    capture(packet, "after", [APP] if added else [], [APP] if added else [])
    result = report(packet)
    assert result["measurement"]["status"] == "not_applicable"
    assert result["measurement"]["before" if added else "after"]["over"] is None
    assert not result["usable"] and not result["productionUsable"] and not result["complexity"]
    assert result["comparison"]["added" if added else "removed"] == [{"path": APP, "group": "production", "over": 1}]


def test_two_destinations(project_metrics):
    repo, _, _ = project_metrics
    capture(project_metrics, "before", [APP])
    (repo / APP).rename(repo / NEW)
    write(repo, "outside.py", "pass")
    capture(project_metrics, "after", [NEW])
    result = report(project_metrics)
    assert not result["usable"] and APP in result["comparison"]["review"]


def test_independent_renames_with_identical_content(project_metrics):
    repo, root, _ = project_metrics
    write(repo, "other/b.py", "pass")
    commit(repo)
    packet = repo, root, git(repo, "rev-parse", "HEAD").strip()
    capture(packet, "before", [APP])
    for path in [APP, "other/b.py"]:
        old = repo / path
        dest = old.parent / "new" / old.name
        dest.parent.mkdir()
        old.rename(dest)
    git(repo, "add", "-A")
    capture(packet, "after", ["src/new/app.py"])
    result = report(packet)
    assert not result["usable"] and APP in result["comparison"]["review"]
