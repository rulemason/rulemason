"""用真实工作流片段核对按事件、目录和执行条件识别的巡检结果。"""
from textwrap import indent

import pytest

from rulemason.check import ci_missing_gates

TABLE = "| ruff | `uv run ruff check .` |\n| 测试 | `uv run pytest` |\n"
ALL = "uv run ruff check . && uv run pytest && rulemason check"


def workflow(steps, event="pull_request", condition=""):
    return (f"on: {event}\njobs:\n  test:\n    runs-on: ubuntu-latest\n{condition}"
            "    steps:\n" + indent(steps, "      ") + "\n")


def inspect_ci(root, source, table=TABLE):
    (root / "AGENTS.md").write_text(table, encoding="utf-8")
    path = root / ".github/workflows/test.yml"
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(source, encoding="utf-8")
    return ci_missing_gates(root, [".github/workflows/test.yml"])[0]


@pytest.mark.parametrize("steps", [
    f"- name: {ALL}\n  run: echo ok",
    f'- run: echo "{ALL}"',
    f"- run: echo ok # {ALL}",
    "- run: uv tool install ruff pytest rulemason check",
])
def test_text_is_not_execution(tmp_path, steps):
    result = inspect_ci(tmp_path, workflow(steps))
    assert len(result) == 3 and all("缺少" in line for line in result)


@pytest.mark.parametrize("step,job", [
    ("- if: false\n  run: ", ""), ("- run: ", "    if: ${{ false }}\n"),
])
def test_disabled(tmp_path, step, job):
    result = inspect_ci(tmp_path, workflow(step + ALL, condition=job))
    assert len(result) == 3 and all("未启用" in line for line in result)


def test_tag_release_does_not_cover_pr(tmp_path):
    file = tmp_path / ".github/workflows/publish.yaml"
    file.parent.mkdir(parents=True)
    file.write_text(workflow("- run: " + ALL, "{push: {tags: ['v*']}}"), encoding="utf-8")
    inspect_ci(tmp_path, workflow("- run: echo ok"))
    missing, _ = ci_missing_gates(tmp_path, [".github/workflows/test.yml", ".github/workflows/publish.yaml"])
    assert len(missing) == 3 and all("PR" in item for item in missing)


def test_conditions_and_composite_action(tmp_path):
    action = tmp_path / ".github/actions/verify/action.yml"
    action.parent.mkdir(parents=True)
    action.write_text("runs:\n  using: composite\n  steps:\n"
                      "    - run: ruff check . && rulemason check\n      shell: bash\n"
                      "    - run: python -m pytest\n      shell: bash\n      if: inputs.enabled\n", encoding="utf-8")
    source = workflow("- uses: ./.github/actions/verify")
    result = inspect_ci(tmp_path, source)
    assert len(result) == 1 and "测试" in result[0] and "无法确认" in result[0]
    action.write_text("runs: {using: composite, steps: [{uses: ./.github/actions/verify}]}", encoding="utf-8")
    assert "无法确认" in inspect_ci(tmp_path, source)[0]


def test_directory_is_part_of_command(tmp_path):
    steps = "- run: pnpm run lint\n  working-directory: other\n- run: rulemason check"
    table = "| 前端 lint | `cd web && pnpm run lint` |"
    assert "缺少前端 lint" in inspect_ci(tmp_path, workflow(steps), table)[0]
    assert inspect_ci(tmp_path, workflow(steps.replace("other", "./web")), table) == []
    assert inspect_ci(tmp_path, workflow("- run: cd web && pnpm run lint\n- run: rulemason check"), table) == []


def test_unreadable_and_outside_actions(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "action.yml").write_text("runs: {using: composite, steps: [{run: '" + ALL + "'}]}", encoding="utf-8")
    (root / "link").symlink_to(tmp_path, target_is_directory=True)
    for source in ("jobs: [", workflow("- uses: ./link"), workflow("- uses: ./..")):
        result = inspect_ci(root, source)
        assert result and all("无法确认" in item for item in result)


def test_table_directory_and_prefix(tmp_path):
    table = ('项目命令表（在 `server/` 下执行）：\n' + TABLE
             + '| 前端 lint | `npm --prefix ../ui run lint`（改 `ui/` 时） |')
    steps = ("- run: npm run lint\n  working-directory: ui\n"
             "- run: ruff check . && pytest\n  working-directory: server\n"
             "- run: rulemason check")
    assert inspect_ci(tmp_path, workflow(steps), table) == []


def test_nested_script_is_not_proof(tmp_path):
    steps = "- run: |\n    if false; then\n      pytest\n    fi"
    assert any("无法确认测试" in s for s in inspect_ci(tmp_path, workflow(steps)))


@pytest.mark.parametrize("run", ["echo '&&' pytest", "echo ';' pytest", r"echo \; pytest"])
def test_quoted_operator_is_output(tmp_path, run):
    assert inspect_ci(tmp_path, workflow(f"- run: {run}\n- run: rulemason check"), "| 测试 | `pytest` |") == [
        "PR：缺少测试（命令表：pytest）"
    ]


def test_paths_as_arguments_remain_in_scope(tmp_path):
    table = "| ruff | `ruff check src/` |\n| 测试 | `pytest tests/` |"
    assert inspect_ci(tmp_path, workflow("- run: rulemason check"), table) == [
        "PR：缺少 ruff（命令表：ruff check src/）", "PR：缺少测试（命令表：pytest tests/）"
    ]


@pytest.mark.parametrize("steps,label", [
    ("- run: false && pytest", "未启用"),
    ("- run: bash ci.sh", "无法确认"),
    ("- if: false\n  run: bash ci.sh", "未启用"),
])
def test_shell_limits(tmp_path, steps, label):
    result = inspect_ci(tmp_path, workflow(steps), "| 测试 | `pytest` |")
    assert f"PR：{label}测试（命令表：pytest）" in result


def test_continued_chain_and_disabled_cd(tmp_path):
    steps = "- run: |\n    false &&\n      pytest\n    false && cd web; pnpm run lint\n    rulemason check"
    table = "| 测试 | `pytest` |\n| 前端 lint | `cd web && pnpm run lint` |"
    result = inspect_ci(tmp_path, workflow(steps), table)
    assert "PR：未启用测试（命令表：pytest）" in result
    assert "PR：缺少前端 lint（命令表：cd web && pnpm run lint）" in result
    assert len(result) == 2


@pytest.mark.parametrize("prefix", ["uv run --frozen", "uv run --locked --offline", "uv run --no-sync --"])
def test_uv_execution_flags(tmp_path, prefix):
    assert not inspect_ci(tmp_path, workflow("- run: " + ALL.replace("uv run", prefix)))


@pytest.mark.parametrize("argument", ["issue#12", "${#files}", r"foo\ #bar"])
def test_hash_inside_words_keeps_following_checks(tmp_path, argument):
    assert not inspect_ci(tmp_path, workflow(f"- run: |\n    echo {argument} && {ALL}"))


@pytest.mark.parametrize("command", ['echo "$(pytest)"', 'result=$(pytest)', 'echo $(echo ok && pytest)'])
def test_substitution_is_inconclusive(tmp_path, command):
    result = inspect_ci(tmp_path, workflow(f"- run: {command}\n- run: rulemason check"), "| 测试 | `pytest` |")
    assert result == ["PR：无法确认测试（命令表：pytest）"]


@pytest.mark.parametrize("command", ["echo '$(pytest)'", "echo ok # $(pytest)", r"echo \$(pytest)"])
def test_literal_substitution_does_not_count(tmp_path, command):
    steps = f"- run: |\n    {command}\n- run: rulemason check"
    assert inspect_ci(tmp_path, workflow(steps), "| 测试 | `pytest` |") == ["PR：缺少测试（命令表：pytest）"]


def test_simple_substitution_is_specific_and_keeps_adjacent_commands(tmp_path):
    steps = '- run: echo "$(pytest)" && uv run ruff check . && rulemason check'
    table = TABLE + "| 前端 lint | `npm run lint` |"
    result = inspect_ci(tmp_path, workflow(steps), table)
    assert "PR：无法确认测试（命令表：uv run pytest）" in result
    assert "PR：缺少前端 lint（命令表：npm run lint）" in result
    assert len(result) == 2


@pytest.mark.parametrize("script", [
    "echo $(echo a && echo b) && " + ALL,
    "false && echo $(echo a && echo b)\n" + ALL,
    "false && value=$(echo a && echo b)\n" + ALL,
    'echo "$(printf \')\')" && ' + ALL,
    "echo $(echo $(printf a)) && " + ALL,
    "echo $(printf a) $(printf b) && " + ALL,
    "echo '$(literal)' $(printf a) && " + ALL,
    "echo $(printf a) && " + ALL + " # $(ignored)",
    'echo "$(printf \"%s\" \"x && y\")" && ' + ALL,
])
def test_substitution_keeps_later_checks(tmp_path, script):
    assert not inspect_ci(tmp_path, workflow("- run: |\n" + indent(script, "    ")))


def test_quoted_substitution_cannot_introduce_checks(tmp_path):
    script = 'echo "$(printf "%s" "ok && pytest")" && rulemason check'
    result = inspect_ci(tmp_path, workflow("- run: " + script), "| 测试 | `pytest` |")
    assert result == ["PR：缺少测试（命令表：pytest）"]


def test_multiline_substitution_does_not_discard_other_steps_or_jobs(tmp_path):
    steps = ("- run: uv run ruff check .\n"
             "- run: |\n    value=$(\n      printf ok\n    )\n"
             "- run: rulemason check")
    source = workflow(steps) + "  other:\n    runs-on: ubuntu-latest\n    steps:\n      - run: pytest\n"
    assert inspect_ci(tmp_path, source) == []


def test_case_pattern_inside_substitution_is_not_a_top_level_check(tmp_path):
    steps = ('- run: |\n    value=$(case "$flag" in a) echo yes && pytest ;; esac)\n'
             '- run: uv run ruff check . && rulemason check')
    assert inspect_ci(tmp_path, workflow(steps)) == ["PR：无法确认测试（命令表：uv run pytest）"]


@pytest.mark.parametrize("command", ["grep case log", "cat case", "printf case"])
def test_case_argument_in_substitution_preserves_adjacent_commands(tmp_path, command):
    assert not inspect_ci(tmp_path, workflow(f"- run: value=$({command}) && {ALL}"))
