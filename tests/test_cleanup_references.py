"""用独立提交核对候选引用的来源、定位和保留边界。"""
import pytest
from conftest import commit, git, git_init, write
from test_cleanup_report import inspect
from test_cleanup_report import pytestmark as pytestmark


def test_reference_population(tmp_path):
    git_init(tmp_path)
    names = [f"helper{i}" for i in range(35)]
    code = [f"def {name}(): pass" for name in names]
    code.extend(f"{name}()" for name in names[:24])
    write(tmp_path, "src/a b.py", "\n".join(code))
    write(tmp_path, "tests/test_use.py", "\n".join(f"{name}()" for name in names))
    commit(tmp_path)
    head = git(tmp_path, "rev-parse", "HEAD").strip()
    write(tmp_path, "src/a b.py", "unrelated()")
    for i, name in enumerate(names):
        result = inspect(tmp_path, "references", "src/a b.py", name)
        assert result["head"] == head and result["limitations"]
        assert result["suggestion"] == ("retain" if i < 24 else "review")
        assert result["hits"]["tests"] == [{"path": "tests/test_use.py", "line": i + 1}]
        assert result["hits"]["sameFile"] == ([{"path": "src/a b.py", "line": 36 + i}] if i < 24 else [])
        assert result["hits"]["declarations"] == [{"path": "src/a b.py", "line": i + 1}]


def test_reference_contracts(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "api.ts", "interface Repo { load(): void; }")
    for i in range(25):
        write(tmp_path, f"src/{i}.ts", f"class Impl{i} {{ load() {{}} }}")
    write(tmp_path, "registry.ts", 'handlers["load"] = someHandler')
    write(tmp_path, "package.json", '{"bin":"load"}')
    write(tmp_path, "src/use.ts", "// load() 刻意保留\nconst loader = 'load()'")
    commit(tmp_path)
    result = inspect(tmp_path, "references", "api.ts", "load")
    assert result["suggestion"] == "review"
    hits = result["hits"]
    assert len(hits["declarations"]) == 26
    assert not hits["sameFile"] and not hits["external"]
    assert {item["path"] for item in hits["review"]} == {"package.json", "registry.ts", "src/use.ts"}


def test_reference_scope(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "src/main.py", "def run(a): return a")
    write(tmp_path, "tests/service.py", "return main.run(query())")
    write(tmp_path, "checks/helper.py", "main.run(1)")
    write(tmp_path, "pyproject.toml", 'app = "main:run"')
    commit(tmp_path)
    git(tmp_path, "config", "grep.column", "true")
    args = ["references", "src/main.py", "run", "--production", "tests", "--tests", "checks"]
    result = inspect(tmp_path, *args)
    assert result["args"] == args and result["suggestion"] == "retain"
    assert result["hits"]["external"] == [{"path": "tests/service.py", "line": 1}]
    assert result["hits"]["tests"] == [{"path": "checks/helper.py", "line": 1}]
    assert result["hits"]["review"] == [{"path": "pyproject.toml", "line": 1}]


@pytest.mark.parametrize("file,name", [("../main.py", "run"), ("none.py", "run"), ("main.py", "run.*"),
                                      ("main.py", "other"), ("link.py", "run")])
def test_invalid_symbol(tmp_path, file, name):
    git_init(tmp_path)
    write(tmp_path, "main.py", "def run(): pass")
    (tmp_path / "link.py").symlink_to("main.py")
    commit(tmp_path)
    inspect(tmp_path, "references", file, name, fail=True)


def test_reference_non_source(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "src/app.ts", "function run() {}\nconst ok = run()")
    write(tmp_path, "specs/case.md", "run()")
    write(tmp_path, "tests/fixture.json", '{"run": true}')
    commit(tmp_path)
    hits = inspect(tmp_path, "references", "src/app.ts", "run")["hits"]
    assert not hits["tests"]
    assert hits["sameFile"] == [{"path": "src/app.ts", "line": 2}]
    assert {item["path"] for item in hits["review"]} == {"specs/case.md", "tests/fixture.json"}


def test_ternary_call(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "src/a.ts", "function load() { return 1 }\nconst x = ok ? load() : 0")
    commit(tmp_path)
    result = inspect(tmp_path, "references", "src/a.ts", "load")
    assert result["hits"]["sameFile"] == [{"path": "src/a.ts", "line": 2}]
    assert result["hits"]["declarations"] == [{"path": "src/a.ts", "line": 1}]
    assert result["suggestion"] == "retain"


def test_script_and_local_names(tmp_path):
    git_init(tmp_path)
    candidate = "src/pkg/cli.py"
    write(tmp_path, candidate, "def main(): pass")
    write(tmp_path, "src/pkg/other.py", "def main(): pass\nmain()\nsys.exit(main())\ncli.main()")
    write(tmp_path, "loose.py", "main()")
    write(tmp_path, "consumer.py", "from pkg.cli import main\nmain()")
    write(tmp_path, "pyproject.toml", '[project.scripts]\napp = "pkg.cli:main"\n'
          'unrelated = "other.cli:main"\n[tool.demo]\nfoo = "pkg.cli:main"')
    commit(tmp_path)
    write(tmp_path, "pyproject.toml", "[tool.demo]")
    write(tmp_path, "src/pkg/other.py", "main()")
    result = inspect(tmp_path, "references", candidate, "main")
    hits = result["hits"]
    assert hits["entryPoints"] == [{"path": "pyproject.toml", "line": 2}]
    assert hits["localNames"] == [{"path": "src/pkg/other.py", "line": i} for i in (2, 3)]
    assert hits["external"] == [{"path": "consumer.py", "line": 2}, {"path": "src/pkg/other.py", "line": 4}]
    assert {"path": "loose.py", "line": 1} in hits["review"]
    assert {x["line"] for x in hits["review"] if x["path"] == "pyproject.toml"} == {3, 5}


@pytest.mark.parametrize("section", ["project.scripts", "project.gui-scripts"])
def test_only_public_entry(tmp_path, section):
    git_init(tmp_path)
    write(tmp_path, "app/__init__.py", "def start(): pass")
    write(tmp_path, "pyproject.toml", f"[{section}]\ncli = 'app:start' # public")
    commit(tmp_path)
    result = inspect(tmp_path, "references", "app/__init__.py", "start")
    assert result["hits"]["entryPoints"] == [{"path": "pyproject.toml", "line": 2}]
    assert result["suggestion"] == "retain"


def test_unbound_and_redefined_calls(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "source.py", "def run(): pass")
    write(tmp_path, "other.py", "def run(): pass\nrun()")
    write(tmp_path, "consumer.py", "def run(): pass\nfrom source import run\nrun()")
    write(tmp_path, "unrelated.py", "worker.run()")
    write(tmp_path, "pyproject.toml", 'description = """\n[project.scripts]\napp="source:run"\n"""')
    commit(tmp_path)
    result = inspect(tmp_path, "references", "source.py", "run")
    assert result["suggestion"] == "review"
    assert result["hits"]["localNames"] == [{"path": "other.py", "line": 2}]
    assert not result["hits"]["entryPoints"] and not result["hits"]["external"]
    assert {"path": "consumer.py", "line": 3} in result["hits"]["review"]


@pytest.mark.parametrize("extension", ["js", "mjs", "cjs"])
def test_direct_js_statement(tmp_path, extension):
    git_init(tmp_path)
    file = "helper." + extension
    write(tmp_path, file, "function load() {}\n  load();\nload(plan, request);\n// load();\n"
          "/*\nload();\n*/\nconst msg = `\nload();\n`;\n'load();';\nobj[fn]();")
    commit(tmp_path)
    write(tmp_path, file, "load()")
    result = inspect(tmp_path, "references", file, "load")
    assert result["suggestion"] == "retain"
    assert result["hits"]["sameFile"] == [{"path": file, "line": i} for i in (2, 3)]
    assert [x["line"] for x in result["hits"]["review"]] == [4, 6, 9, 11]


def test_ambiguous_bindings(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "source.py", "def run(): pass")
    write(tmp_path, "consumer.py", "from source import run\nrun=other\nrun()")
    write(tmp_path, "unrelated.py", "def run(): pass\nrunner.run()")
    write(tmp_path, "manual.js", "const x = run()")
    commit(tmp_path)
    result = inspect(tmp_path, "references", "source.py", "run")
    assert result["suggestion"] == "review"
    assert not result["hits"]["localNames"]
    assert {"path": "consumer.py", "line": 3} in result["hits"]["review"]


def test_js_ambiguous_statements(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "app.js", "function run() {}\nobj.\n  run();\nconst s = `\nescaped \\`\nrun();\n`;\nrun();")
    commit(tmp_path)
    hits = inspect(tmp_path, "references", "app.js", "run")["hits"]
    assert hits["sameFile"] == [{"path": "app.js", "line": 8}]


def test_js_quotes_in_pattern(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "main.js", 'const re = /["]/;\nfunction run() {}\nrun();')
    commit(tmp_path)
    result = inspect(tmp_path, "references", "main.js", "run")
    assert result["hits"]["sameFile"] == [{"path": "main.js", "line": 3}]


def test_binding_only_uses_whole_names(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "source.py", "def run(): pass")
    write(tmp_path, "consumer.py", "from util import runner\nfrom source import run\nrun()")
    write(tmp_path, "local.py", "from util import runner\ndef run(): pass\nrun()")
    commit(tmp_path)
    hits = inspect(tmp_path, "references", "source.py", "run")["hits"]
    assert hits["localNames"] == [{"path": "local.py", "line": 3}]
    assert hits["external"] == [{"path": "consumer.py", "line": 3}]


@pytest.mark.parametrize("receiver", ["obj. /*\n*/", "/*\n*/ obj."])
def test_js_receiver_across_comment(tmp_path, receiver):
    git_init(tmp_path)
    write(tmp_path, "main.js", f"function run() {{}}\n{receiver}\n  run();")
    commit(tmp_path)
    result = inspect(tmp_path, "references", "main.js", "run")
    assert result["suggestion"] == "review"
    assert result["hits"]["review"] == [{"path": "main.js", "line": 4}]


def test_script_after_comment(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "app.py", "def run(): pass")
    write(tmp_path, "pyproject.toml", '# """\n[project.scripts]\nstart = "app:run"')
    commit(tmp_path)
    hits = inspect(tmp_path, "references", "app.py", "run")["hits"]
    assert hits["entryPoints"] == [{"path": "pyproject.toml", "line": 3}]


def test_js_statement_after_block_comment(tmp_path):
    git_init(tmp_path)
    write(tmp_path, "main.js", "function run() {}\n/*\n说明\n*/\nrun();")
    commit(tmp_path)
    hits = inspect(tmp_path, "references", "main.js", "run")["hits"]
    assert hits["sameFile"] == [{"path": "main.js", "line": 5}]
