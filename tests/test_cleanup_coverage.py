"""按真实文件用途和 HTML 脚本内容验证队列覆盖。"""
import os

import pytest
from conftest import commit, git_init, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark


@pytest.fixture
def project(tmp_path):
    git_init(tmp_path)
    return tmp_path


def test_test_data_is_separate(project):
    write(project, "tests/test_one.py", "pass")
    for i in range(8):
        write(project, f"tests/fixtures/{i}.json", "{}")
    commit(project)
    result = inspect(project, "queue", "tests")
    assert result["next"] == {"code": "none"} and result["tests"] == ["tests/test_one.py"]
    row, = result["coverage"]
    assert row["testData"] == 8 and row["unsupported"] == 0 and row["scanned"] == 9
    assert len(result["testData"]) == 8
    assert inspect(project, "queue", "tests", "--tests", "tests/fixtures") == result


def test_explicit_priority(project):
    write(project, "assets/fixture.json", "{}")
    commit(project)
    args = ("queue", "--tests", "assets")
    assert inspect(project, *args)["next"]["code"] == "none"
    result = inspect(project, *args, "--production", "assets/fixture.json")
    assert result["next"]["code"] == "review" and not result["testData"]
    assert result["unsupported"] == ["assets/fixture.json"]


def test_docs_and_config(project):
    write(project, "docs/start.md", "intro")
    write(project, "docs/icon.png", "image")
    write(project, "cfg/project.toml", "x=1")
    write(project, "cfg/component.tsx.tmpl", "template")
    write(project, "docs/logo.svg", "<svg/>")
    write(project, "docs/sample.mp4", "video")
    commit(project)
    report = inspect(project, "queue", "docs")
    assert report["next"]["code"] == "none"
    assert report["resources"] == ["docs/icon.png", "docs/logo.svg", "docs/sample.mp4", "docs/start.md"]
    result = inspect(project, "queue", "cfg")
    assert result["next"]["code"] == "review"
    assert result["configuration"] == ["cfg/component.tsx.tmpl", "cfg/project.toml"]


@pytest.mark.parametrize("lang", ["go", "rs", "java"])
def test_mixed_languages(project, lang):
    file = "lib/main." + lang
    write(project, file, "source")
    write(project, "lib/x.py", "pass")
    commit(project)
    result = inspect(project, "queue", "lib")
    assert result["next"]["code"] == "review" and "command" not in result["next"]
    assert file in result["next"]["reason"] and result["unsupported"] == [file]
    assert result["queue"][0]["over"] == 0


def test_external_only(project):
    write(project, "web/index.html", '<script src="missing.js"></script>')
    write(project, "web/info.html", "<h1>Text</h1>")
    commit(project)
    result = inspect(project, "queue")
    assert result["noInline"] == ["web/index.html", "web/info.html"]
    assert not result["queue"] and result["next"]["code"] == "none"


@pytest.mark.parametrize("html", ["<script>bad (</script>", "<script>broken",
                                  '<script type="custom">x</script>', "<!-- <script>x</script> -->"])
def test_ambiguous_or_invalid(project, html):
    write(project, "web/index.html", html)
    commit(project)
    result = inspect(project, "queue", "--frontend")
    assert result["next"]["code"] == "review" and result["queue"][0]["over"] is None
    assert not result["noInline"]


def test_inline_script(project):
    js = "const one = 1; function f(x) {" + "if (x) return;" * 15 + "}"
    body = f'<script>{js}</script><script type="module">{js}</script>'
    write(project, "web/w.html", body)
    commit(project)
    assert inspect(project, "queue")["next"]["code"] == "review"
    result = inspect(project, "queue", "--frontend")
    row, = result["queue"]
    if row["gaps"] and "缺少 ESLint" in row["gaps"][0]["reason"] and not os.environ.get("RULEMASON_CI_ESLINT"):
        pytest.skip("需要本地 ESLint")
    assert row["over"] == 2 and not row["gaps"] and result["next"]["code"] == "cleanup"


def test_pending_html(project):
    file = "web/page.html"
    write(project, file, "<script>start()</script>")
    commit(project)
    write(project, file, '<script src="remote.js"></script>')
    result = inspect(project, "queue")
    assert result["noInline"] == [file]
    assert result["next"] == {"code": "commit", "path": "web", "paths": [file]}


@pytest.mark.parametrize("separator", [" ", "/"])
def test_raw_element_handler(project, separator):
    file = "web/embed.html"
    write(project, file, f'<iframe{separator}onload="start()"></iframe>')
    commit(project)
    result = inspect(project, "queue", "--frontend")
    assert result["next"]["code"] == "review" and not result["noInline"]
    gap, = result["queue"][0]["gaps"]
    assert gap["file"] == file and gap["reason"]


@pytest.mark.parametrize("src", [
    "data:text/javascript,run()", "JavaScript:run()", "data&colon;text/javascript,run()",
    "da&#116;a:text/javascript,run()", "blob:opaque", "  ", "https://",
])
def test_uncertain_script_source(project, src):
    file = "web/source.html"
    write(project, file, f'<script src="{src}"></script>')
    commit(project)
    result = inspect(project, "queue", "--frontend")
    assert not result["noInline"] and result["next"]["code"] == "review"
    row, = result["queue"]
    assert row["over"] is None and row["gaps"][0]["file"] == file


def test_plain_script_references(project):
    file = "web/page.html"
    write(project, file, """<script src="https://example.invalid/a.js?v=1&amp;lang=en"></script>
        <script src='/js/site.js'></script><script src="../app.js"></script>""")
    commit(project)
    result = inspect(project, "queue")
    assert result["noInline"] == [file] and result["next"]["code"] == "none"
