"""用实际 Git 目录核对复杂度证据的用途与分组。"""
import json

import pytest
from conftest import commit, git, git_init, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_metric_coverage import measurement, persist


@pytest.fixture
def project_metrics(tmp_path):
    repo, root = tmp_path / "repo", tmp_path / "metrics"
    repo.mkdir()
    root.mkdir()
    git_init(repo)
    write(repo, "src/app.py", "pass")
    write(repo, "src/test_app.py", "pass")
    commit(repo)
    return repo, root, git(repo, "rev-parse", "HEAD").strip()


def record_side(packet, side, files, warnings=(), *, scope="src", fail=False, **options):
    repo, root, base = packet
    rows = [{"filename": str(repo.resolve() / file), "code": "C901", "location": {"row": 1, "column": 5},
             "message": "`run` is too complex (11 > 0)"} for file in warnings]
    entry = measurement(root, side, files=files, entries=rows, exit=int(bool(rows)), **options)
    listing = "".join(f"{repo.resolve() / name}\n" for name in files)
    entry.update(root=str(repo.resolve()), showSha256=persist(root / f"{side}.txt", listing.encode()))
    path = root / "complexity.json"
    meta = json.loads(path.read_text()) if path.exists() else {"schema": 1}
    meta[side] = entry
    path.write_text(json.dumps(meta))
    snapshot = inspect(repo, "metric-snapshot", base, side, "complexity", root, scope, fail=fail)
    if not fail:
        (root / f"{side}.snapshot.json").write_text(json.dumps(snapshot))


def report(packet, scope="src"):
    repo, root, base = packet
    return inspect(repo, "stats", base, scope, "--complexity", root)


def test_production_capture(project_metrics):
    repo, _, _ = project_metrics
    files = inspect(repo, "queue", "src")["queue"][0]["files"]
    assert files == ["src/app.py"]
    for side in ("before", "after"):
        record_side(project_metrics, side, files, population="production")
        if side == "before":
            write(repo, "src/test_app.py", "changed")
    result = report(project_metrics)
    assert result["productionUsable"] and result["usable"]
    assert result["measurement"]["before"]["groups"]["tests"]["over"] is None


def test_test_only_gain(project_metrics):
    files = ["src/app.py", "src/test_app.py"]
    record_side(project_metrics, "before", files, files[1:], population="with-tests")
    write(project_metrics[0], files[1], "changed")
    record_side(project_metrics, "after", files, population="with-tests")
    result = report(project_metrics)
    assert result["productionUsable"]
    groups = [result["measurement"][s]["groups"] for s in ["before", "after"]]
    assert [g["production"]["over"] for g in groups] == [0, 0]
    assert [g["tests"]["over"] for g in groups] == [1, 0]
    assert "生产" in result["complexity"] and "测试" in result["complexity"]


@pytest.mark.parametrize("options", [{}, {"population": "all"}])
def test_full_scope_is_not_production(project_metrics, options):
    for side in ("before", "after"):
        record_side(project_metrics, side, ["src/app.py", "src/test_app.py"], **options)
    result = report(project_metrics)
    assert result["usable"] and not result["productionUsable"]
    assert result["measurement"]["before"]["policy"]["population"] == "all"


def test_explicit_production_and_copies(project_metrics):
    repo, _, _ = project_metrics
    write(repo, ".rulemason/other.py", "pass")
    commit(repo)
    packet = repo, project_metrics[1], git(repo, "rev-parse", "HEAD").strip()
    for side in ("before", "after"):
        record_side(packet, side, ["src/test_app.py"], scope=".", population="production",
                    tests=["."], production=["src/test_app.py", ".rulemason"])
    assert report(packet, ".")["productionUsable"]


@pytest.mark.parametrize("population", ["invalid", None, 1])
def test_invalid_scope(project_metrics, population):
    record_side(project_metrics, "before", ["src/app.py", "src/test_app.py"], population=population, fail=True)


def test_wrong_scope(project_metrics):
    record_side(project_metrics, "before", ["src/app.py", "src/test_app.py"], population="production", fail=True)


def test_different_overrides(project_metrics):
    for side in ("before", "after"):
        record_side(project_metrics, side, ["src/app.py", "src/test_app.py"], population="with-tests",
                    production=["src/test_app.py"] if side == "before" else [])
    result = report(project_metrics)
    assert not result["usable"] and result["gaps"] and result["complexity"] is None


def test_missing_production(project_metrics):
    for side in ("before", "after"):
        record_side(project_metrics, side, ["src/app.py"], population="production")
    write(project_metrics[0], "src/untracked.py", "pass")
    result = report(project_metrics)
    assert not result["productionUsable"] and result["binding"]["changed"] == ["src/untracked.py"]


def test_no_production_files(project_metrics):
    for side in ("before", "after"):
        record_side(project_metrics, side, ["src/app.py", "src/test_app.py"], population="with-tests", tests=["src"])
    result = report(project_metrics)
    assert result["usable"] and not result["productionUsable"]
    for side in ("before", "after"):
        assert result["measurement"][side]["groups"]["production"] == {"files": [], "over": None}
