"""仓库级诊断不把元数据混入生产风险，确认仅限本次。"""
import pytest
from conftest import commit, write
from test_cleanup_duplication import compare, save
from test_cleanup_duplication import packet as packet
from test_cleanup_queue import project as project
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark


def test_metadata(project):
    meta = [".gitignore", "LICENSE", ".gitkeep", "NOTICE", "uv.lock", "yarn.lock",
            ".tools/.openspec-target", ".gitattributes", "package-lock.json"]
    for name in meta:
        write(project, name, "")
    write(project, "settings.jsonc", "{}")
    write(project, "src/a.py", "pass")
    commit(project)
    report = inspect(project, "queue", ".")
    assert report["metadata"] == sorted(meta)
    assert report["configuration"] == ["settings.jsonc"] and report["unsupported"] == []
    assert report["next"]["code"] == "cleanup"
    review, = report["reviews"]
    assert review["path"] == "settings.jsonc" and not review["blocking"] and review["reason"]
    assert inspect(project, "queue", "--after", "src")["next"]["code"] == "review"


def test_complete_review(project):
    write(project, "src/x.py", "pass")
    write(project, "main.rs", "fn main() {}")
    write(project, "bin/tool", "#!/bin/sh")
    (project / "bin/tool").chmod(0o755)
    (project / "link").symlink_to("missing")
    write(project, "view.ts.tmpl", "...")
    commit(project)
    result = inspect(project, "queue")
    assert result["links"] == ["link"] and result["executables"] == ["bin/tool"]
    assert result["unsupported"] == ["main.rs"]
    assert {r["path"] for r in result["reviews"] if r["blocking"] and r["reason"]} == {
        "main.rs", "link", "bin/tool", "view.ts.tmpl"}
    assert result["next"]["code"] == "review"
    assert result["coverage"][0]["scanned"] == 5


@pytest.mark.parametrize("name", ["LICENSE", "uv.lock", ".gitignore", "tool.jsonc", "docs/README.md"])
def test_exec_beats_metadata(project, name):
    write(project, name, "#!/bin/sh")
    (project / name).chmod(0o755)
    commit(project)
    (project / name).chmod(0o644)
    result = inspect(project, "queue")
    assert result["executables"] == [name] and result["next"]["code"] == "review"


def test_confirm_once(project):
    write(project, "src/main.py", "pass")
    (project / "tool").symlink_to("missing")
    write(project, "cfg.jsonc", "{}")
    commit(project)
    args = ("queue", "--non-production", "tool", "--non-production", "cfg.jsonc")
    report = inspect(project, *args)
    assert report["confirmed"] == ["cfg.jsonc", "tool"] and not report["reviews"]
    assert report["next"]["code"] == "cleanup"
    assert inspect(project, *args, "--after", "src")["next"] == {"code": "none"}
    assert inspect(project, "queue")["next"]["code"] == "review"
    result = inspect(project, *args, "--tests", ".", "--production", "tool")
    assert result["next"]["code"] == "review" and result["confirmed"] == ["cfg.jsonc"]


@pytest.mark.parametrize("name", ["src", ".", "../other", "absent", "src/main.py"])
def test_no_blanket_exclusion(project, name):
    write(project, "src/main.py", "pass")
    commit(project)
    inspect(project, "queue", "--non-production", name, fail=True)


def test_symlink_source_gap_and_parent(project):
    write(project, "lib/a.py", "pass")
    (project / "shortcut.py").symlink_to("lib/a.py")
    commit(project)
    (project / "lib").rename(project / "other")
    (project / "lib").symlink_to("other", target_is_directory=True)
    report = inspect(project, "queue")
    assert {"lib/a.py", "shortcut.py"} <= set(report["links"])
    assert report["next"]["code"] == "review"
    assert all(row["over"] is None for row in report["queue"] if row["path"] != "other")


def test_production_priority(project):
    write(project, ".gitignore", "")
    write(project, "tests/test_x.py", "pass")
    commit(project)
    report = inspect(project, "queue", "--tests", ".", "--production", ".")
    assert report["unsupported"] == [".gitignore"] and report["queue"][0]["files"] == ["tests/test_x.py"]


def test_duplicate_production_override(packet):
    for side in ("before", "after"):
        save(packet, side, [], "pylint", tests=["src"], production=["src/a.py", "src/b.py"])
    assert compare(packet)["delta"] == {"groups": 0}
    packet[2]["after"]["production"] = ["src"]
    assert compare(packet)["delta"] is None


def test_duplicate_invalid_override(packet):
    for side in ("before", "after"):
        save(packet, side, [], "pylint", production=["../src"])
    assert compare(packet)["delta"] is None


def test_unknown_name_is_not_metadata(project):
    write(project, "lib/real.lock", "unknown")
    write(project, ".hidden/script.sh", "echo x")
    write(project, "LICENSE.py", "pass")
    commit(project)
    report = inspect(project, "queue", "--after", "lib")
    assert report["unsupported"] == [".hidden/script.sh", "lib/real.lock"]
    assert {r["path"] for r in report["reviews"]} == {".hidden/script.sh"}
    assert report["queue"][0]["files"] == ["LICENSE.py"]


@pytest.mark.parametrize("link_first", [True, False])
def test_confirmation_rejects_type_change(project, link_first):
    file = project / "app.py"

    def create(link):
        if link:
            file.symlink_to("missing")
        else:
            file.write_text("pass")

    create(link_first)
    commit(project)
    file.unlink()
    create(not link_first)
    inspect(project, "queue", "--non-production", "app.py", fail=True)
