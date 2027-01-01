"""分开验证离线比较、原始记录及实际文件归属。"""
import json

import pytest
from conftest import commit, git, write
from test_cleanup_duplication import packet as packet
from test_cleanup_duplication import pylint, save
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark
from test_metric_coverage import measurement
from test_metric_coverage import persist as store_bytes


def capture(packet, side, kind="duplicates", fail=False):
    repo, root, meta = packet
    if kind == "duplicates":
        save(packet, side, pylint() if side == "before" else [], "pylint")
    else:
        files = ["src/a.py", "src/b.py"]
        meta[side] = measurement(root, side, files=files)
        listing = "".join(f"{repo.resolve() / name}\n" for name in files)
        meta[side].update(root=str(repo.resolve()), showSha256=store_bytes(root / f"{side}.txt", listing.encode()))
    persist(packet, kind)
    record = inspect(repo, "metric-snapshot", "HEAD", side, kind, root, "src", fail=fail)
    if not fail:
        (root / f"{side}.snapshot.json").write_text(json.dumps(record))


def persist(packet, kind="duplicates"):
    _, root, meta = packet
    name = "comparison" if kind == "duplicates" else kind
    (root / f"{name}.json").write_text(json.dumps(meta))


def compare(packet, kind="duplicates", scope="src", base="HEAD"):
    repo, root, _ = packet
    persist(packet, kind)
    if kind == "duplicates":
        return inspect(repo, kind, root, "--base", base, scope)
    return inspect(repo, "stats", base, scope, "--complexity", root)


def test_history_only(packet):
    repo, root, _ = packet
    save(packet, "before", pylint(), "pylint")
    save(packet, "after", [], "pylint")
    persist(packet)
    old = inspect(repo, "duplicates", root)
    assert old["delta"] == {"groups": -1}
    assert old["binding"]["status"] == "unbound" and not old["usable"]
    assert not compare(packet)["usable"]


@pytest.fixture
def recorded(packet):
    capture(packet, "before")
    write(packet[0], "src/b.py", "changed")
    capture(packet, "after")
    return packet


@pytest.mark.parametrize("kind", ["complexity", "duplicates"])
def test_matches_then_expires(packet, kind):
    repo, _, _ = packet
    capture(packet, "before", kind)
    write(repo, "src/b.py", "changed")
    capture(packet, "after", kind)
    write(repo, "other/c.py", "unrelated")
    result = compare(packet, kind)
    assert result["binding"]["status"] == "matched" and result["usable"]
    write(repo, "src/b.py", "again")
    result = compare(packet, kind)
    assert not result["usable"] and result["binding"]["changed"] == ["src/b.py"]


@pytest.mark.parametrize("case", ["added", "deleted", "mode", "symlink", "rename", "staged"])
def test_drift(recorded, case):
    repo, _, _ = recorded
    file = repo / "src/a.py"
    if case == "added":
        write(repo, "src/extra.py", "")
    if case in ("deleted", "symlink"):
        file.unlink()
    if case == "symlink":
        file.symlink_to("b.py")
    if case == "mode":
        file.chmod(0o755)
    if case == "rename":
        file.rename(file.with_name("new.py"))
    if case == "staged":
        write(repo, "src/a.py", "stage")
        git(repo, "add", "src/a.py")
    result = compare(recorded)
    assert not result["usable"] and result["binding"]["status"] == "stale"
    assert "src/" in str(result["binding"])


@pytest.mark.parametrize("case", ["scope", "base", "head", "swap", "digest", "record", "truncated", "incomplete"])
def test_invalid_binding(recorded, case):
    repo, root, meta = recorded
    base = "HEAD"
    path = root / "before.snapshot.json"
    if case in ("head", "base"):
        commit(repo)
        if case == "head":
            base = "HEAD~1"
    if case == "swap":
        path.write_bytes((root / "after.snapshot.json").read_bytes())
    if case == "digest":
        data = json.loads(path.read_text())
        data["files"][0]["oid"] = "1" * 40
        path.write_text(json.dumps(data))
    if case == "record":
        for side in ("before", "after"):
            meta[side]["context"] = "different"
    if case == "truncated":
        path.write_text("{")
    if case == "incomplete":
        meta["after"]["complete"] = False
    result = compare(recorded, scope="." if case == "scope" else "src", base=base)
    assert not result["usable"] and result["binding"]["reasons"]


def test_reject_dirty_baseline_and_omissions(packet):
    repo, _, _ = packet
    write(repo, "src/a.py", "uncommitted")
    capture(packet, "before", fail=True)
    write(repo, "src/extra.py", "extra")
    capture(packet, "after", fail=True)


def test_wrong_measurement_root(packet):
    repo, root, meta = packet
    meta["before"] = measurement(root, "before", files=["src/a.py", "src/b.py"])
    persist(packet, "complexity")
    inspect(repo, "metric-snapshot", "HEAD", "before", "complexity", root, "src", fail=True)
