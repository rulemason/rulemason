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
