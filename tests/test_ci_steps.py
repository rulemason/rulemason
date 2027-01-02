"""用真实工作流片段核对按事件、目录和执行条件识别的巡检结果。"""
from textwrap import indent

import pytest

from rulemason import check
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


@pytest.mark.parametrize("required,run,label", [
    ("pnpm test", "pytest", "缺少"),
    ("pnpm test", "pnpm test --filter app", "无法确认"),
    ("uv run pytest tests/api", "uv run pytest tests/unit", "缺少"),
    ("pytest tests/api", "pytest tests/api -k smoke", "无法确认"),
    ("pytest", "pytest --collect-only", "缺少"),
    ("pytest", "uv run pytest --version", "缺少"),
    ("pytest", "pytest -q --co", "缺少"),
    ("pytest", "pytest -h", "缺少"),
    ("pytest", "pytest -k smoke", "无法确认"),
    ("pytest", "pytest tests/unit", "无法确认"),
    ("pytest", "pytest -m slow", "无法确认"),
    ("pytest", "pytest --ignore=tests/api", "无法确认"),
    ("pytest", "pytest $ARGS", "无法确认"),
    ("make test", "pytest tests/unit", "无法确认"),
    ("uv run pytest", "python -m pytest", ""),
    ("pytest", "uv run pytest -rs", ""),
    ("pytest tests/api", "pytest -q tests/api -vv", ""),
    ("pytest -k smoke", "pytest -k smoke -rs", ""),
    ("make test", "pytest", ""),
    ("pnpm test", "pnpm test", ""),
])
def test_ci_test_selection(tmp_path, required, run, label):
    result = inspect_ci(tmp_path, workflow(f"- run: {run}\n- run: rulemason check"), f"| 测试 | `{required}` |")
    assert result == ([f"PR：{label}测试（命令表：{required}）"] if label else [])


@pytest.mark.parametrize("note", ["不允许跳过", "禁止跳过", "不得跳过", "不可跳过"])
def test_ci_required_note(tmp_path, note):
    table = f"| 测试 | `pytest`（{note}） |\n| 前端 lint | 无前端，跳过 |"
    assert inspect_ci(tmp_path, workflow("- run: rulemason check"), table) == ["PR：缺少测试（命令表：pytest）"]


@pytest.mark.parametrize("required,run", [
    ("pytest", "PYTEST_ADDOPTS=--collect-only pytest"),
    ("pytest", "PYTEST_ADDOPTS='-k smoke' uv run pytest"),
    ("pytest tests/api", "pytest tests/unit tests/api"),
    ("pytest tests/api tests/unit", "pytest tests/unit tests/api"),
])
def test_ci_indirect_selection(tmp_path, required, run):
    table = f"| 测试 | `{required}` |"
    assert inspect_ci(tmp_path, workflow(f"- run: {run}\n- run: rulemason check"), table) == [
        f"PR：无法确认测试（命令表：{required}）"
    ]


@pytest.mark.parametrize("note,skip", [
    ("不准跳过", False), ("严禁跳过", False), ("跳过", True), ("无前端，跳过", True),
    ("跳过，暂无用例", True), ("跳过,暂无用例", True),
])
def test_ci_explicit_skip(tmp_path, note, skip):
    table = f"| 测试 | `pytest`（{note}） |"
    result = inspect_ci(tmp_path, workflow("- run: rulemason check"), table)
    assert result == ([] if skip else ["PR：缺少测试（命令表：pytest）"])


def split_checks(root, first, second):
    inspect_ci(root, workflow("- run: ruff check . && rulemason check", first))
    path = root / ".github/workflows/second.yml"
    path.write_text(workflow("- run: pytest && rulemason check", second), encoding="utf-8")
    return ci_missing_gates(root, [".github/workflows/test.yml", ".github/workflows/second.yml"])[0]


@pytest.mark.parametrize("event,key", [
    ("pull_request", "branches"), ("push", "branches"), ("push", "tags"),
])
def test_disjoint_targets(tmp_path, event, key):
    main = f"{{{event}: {{{key}: [main]}}}}"
    result = split_checks(tmp_path, main, main.replace("main", "dev"))
    assert len(result) == 2
    assert any("main" in line and "缺少测试" in line for line in result)
    assert any("dev" in line and "缺少 ruff" in line for line in result)
    assert not split_checks(tmp_path, main, main)


def test_overlap_and_unrestricted(tmp_path):
    main = "{pull_request: {branches: [main]}}"
    result = split_checks(tmp_path, main, main.replace("[main]", "[main, dev]"))
    assert len(result) == 1 and "dev" in result[0] and "缺少 ruff" in result[0]
    result = split_checks(tmp_path, "pull_request", main)
    assert result == ["PR：缺少测试（命令表：uv run pytest）"]


@pytest.mark.parametrize("event", [
    "pull_request_target", "{push: {tags: [v1]}}",
])
def test_separate_event_families(tmp_path, event):
    other = "pull_request" if event == "pull_request_target" else "release"
    assert len(split_checks(tmp_path, event, other)) == 2


@pytest.mark.parametrize("filters", ["paths: ['src/**']", "branches-ignore: [dev]", "branches: ['**/x']"])
def test_uncertain_filters(tmp_path, filters):
    result = inspect_ci(tmp_path, workflow("- run: " + ALL, "{pull_request: {" + filters + "}}"))
    assert result and all("无法确认" in line and "test.yml" in line for line in result)


@pytest.mark.parametrize("step,job,reason", [
    ("pytest || true", "", "|| true"),
    ("'pytest || :'", "", "|| :"),
    ("pytest\n  continue-on-error: true", "", "continue-on-error"),
    ("pytest", "    continue-on-error: true\n", "continue-on-error"),
    ("pytest", "    continue-on-error: ${{ matrix.experimental }}\n", "无法确认"),
    ("pytest", "    continue-on-error: false\n", ""),
    ("pytest || exit 1", "", ""),
    ("pytest\n- run: echo 'pytest || true'", "", ""),
])
def test_failure_notice(tmp_path, step, job, reason):
    source = workflow("- run: " + step + "\n- run: rulemason check", condition=job)
    assert inspect_ci(tmp_path, source, "| 测试 | `pytest` |") == []
    notices = []
    gaps, _ = ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
    assert not gaps
    if reason:
        assert len(notices) == (2 if job else 1)
        if job:
            assert "rulemason check" in notices[1] and "步骤 2" in notices[1]
        assert all(x in notices[0] for x in ("PR", "test.yml", "test", "步骤 1", "测试", reason))
    else:
        assert notices == []


def test_composite_failure_notice(tmp_path):
    action = tmp_path / ".github/actions/local/action.yml"
    action.parent.mkdir(parents=True)
    action.write_text("runs: {using: composite, steps: [{run: 'ruff check . --exit-zero'}]}", encoding="utf-8")
    source = workflow("- uses: ./.github/actions/local\n- run: pytest && rulemason check")
    assert inspect_ci(tmp_path, source) == []
    notices = []
    ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
    assert len(notices) == 1 and "--exit-zero" in notices[0] and "local" in notices[0]


def test_target_prefix(tmp_path):
    result = split_checks(tmp_path, "{push: {tags: ['v*']}}", "{push: {tags: [v1]}}")
    assert len(result) == 1 and "v*" in result[0] and "缺少测试" in result[0]


def test_failure_notice_in_report(tmp_path):
    source = workflow("- run: ruff check . --exit-zero\n- run: pytest || true\n- run: rulemason check")
    assert inspect_ci(tmp_path, source) == []
    report, _ = check.collect(tmp_path)
    assert not dict(report.findings)["CI 缺少的检查"]
    reasons = dict(report.findings)["CI 失败处理"]
    assert len(reasons) == 2 and "--exit-zero" in reasons[0] and "|| true" in reasons[1]


def test_push_includes_filtered_tags(tmp_path):
    tag = "{push: {tags: [v1]}}"
    assert split_checks(tmp_path, "push", tag) == ["推送：缺少测试（命令表：uv run pytest）"]
    assert len(split_checks(tmp_path, "{push: {branches: [main]}}", tag)) == 2


@pytest.mark.parametrize("event,step", [
    ("{pull_request: {paths: ['src/**']}}", "pytest || true"),
    ("pull_request", "|\n    pytest ||\n      true"),
    ("pull_request", "pytest || true\n  continue-on-error: true"),
])
def test_combined_warning(tmp_path, event, step):
    inspect_ci(tmp_path, workflow("- run: " + step, event), "| 测试 | `pytest` |")
    notices = []
    gaps, _ = ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
    assert len(notices) == 1 and "|| true" in notices[0]
    if "paths" in event:
        assert any("无法确认测试" in gap for gap in gaps)
    if "continue-on-error" in step:
        assert "continue-on-error" in notices[0]


@pytest.mark.parametrize("command,reasons", [
    ("ruff check . --exit-zero || true", ("--exit-zero", "|| true")),
    ('pytest || echo "$(true)" && false', ()),
])
def test_failure_evidence_from_direct_command(tmp_path, command, reasons):
    inspect_ci(tmp_path, workflow("- run: " + command))
    notices = []
    ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
    if reasons:
        assert len(notices) == 1 and all(reason in notices[0] for reason in reasons)
    else:
        assert not notices


@pytest.mark.parametrize("required,run,label", [
    ("tests/api", "tests", ""),
    ("tests/api", "./tests/api/", ""),
    ("tests/api/test_order.py::test_buy", "tests/api/test_order.py", ""),
    ("tests/a.py::TestCart::test_add", "tests/a.py::TestCart", ""),
    ("tests/api/test_order.py::test_buy", ".", ""),
    ("tests/api", "tests/api_v2", "缺少"),
    ("tests/a.py::TestCartExtra", "tests/a.py::TestCart", "缺少"),
    ("tests", "tests/api", "无法确认"),
    ("tests/api", "tests -k smoke", "无法确认"),
    ("tests/api", "tests/*", "无法确认"),
])
def test_pytest_target_scope(tmp_path, required, run, label):
    table = f"| 测试 | `pytest {required}` |"
    result = inspect_ci(tmp_path, workflow(f"- run: pytest {run}\n- run: rulemason check"), table)
    assert result == ([f"PR：{label}测试（命令表：pytest {required}）"] if label else [])


@pytest.mark.parametrize("required,run,label", [
    ("test_buy[case]", "test_buy", ""),
    ("TestCart::test_buy[case::one]", "TestCart::test_buy", ""),
    ("test_buy", "test_buy[case]", "无法确认"),
    ("test_buy[one]", "test_buy[two]", "缺少"),
    ("test_buyer[x]", "test_buy", "缺少"),
])
def test_pytest_parametrized_scope(tmp_path, required, run, label):
    command = f"pytest test_shop.py::{required}"
    source = workflow(f"- run: pytest test_shop.py::{run}\n- run: rulemason check")
    result = inspect_ci(tmp_path, source, f"| 测试 | `{command}` |")
    assert result == ([f"PR：{label}测试（命令表：{command}）"] if label else [])


@pytest.mark.parametrize("run", [
    "ruff check . --help", "ruff check . --show-files", "ruff check . --show-settings",
    "ruff check -h .", "rulemason check --help", "rulemason check -h",
])
def test_ci_query_is_not_a_check(tmp_path, run):
    ruff = run.startswith("ruff")
    steps = f"- run: {run}\n- run: pytest\n- run: " + ("rulemason check" if ruff else "ruff check .")
    expected = "ruff（命令表：uv run ruff check .）" if ruff else "rulemason check"
    assert inspect_ci(tmp_path, workflow(steps)) == ["PR：缺少 " + expected]


@pytest.mark.parametrize("options", [
    ". --select F401", ". --exclude src", ". --config other.toml", "--ignore F401 .",
    ". --unknown", ". --output-format --select F401", ". --ignore F401 --exit-zero",
])
def test_ci_unproven_ruff_scope(tmp_path, options):
    steps = f"- run: ruff check {options}\n- run: pytest\n- run: rulemason check"
    assert inspect_ci(tmp_path, workflow(steps)) == ["PR：无法确认 ruff（命令表：uv run ruff check .）"]
    assert not inspect_ci(tmp_path, workflow(steps + "\n- run: ruff check ."))
    if "--exit-zero" in options:
        notices = []
        ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
        assert len(notices) == 1 and "--exit-zero" in notices[0]


@pytest.mark.parametrize("options", [
    ". --output-format=github", "--output-format github .", ". --statistics",
    "--no-cache .", ". --exit-zero",
])
def test_ci_check_output_options(tmp_path, options):
    steps = f"- run: ruff check {options}\n- run: pytest\n- run: rulemason check --json"
    assert not inspect_ci(tmp_path, workflow(steps))


def test_ci_ruff_preserves_explicit_selection(tmp_path):
    table = "| ruff | `ruff check src --select E` |"
    steps = "- run: ruff check src --select E --output-format=json\n- run: rulemason check"
    assert not inspect_ci(tmp_path, workflow(steps), table)
    assert inspect_ci(tmp_path, workflow(steps.replace("select E", "select F")), table) == [
        "PR：无法确认 ruff（命令表：ruff check src --select E）"
    ]


@pytest.mark.parametrize("fmt", ["$FORMAT", "bogus", ""])
def test_ci_unverified_output_format(tmp_path, fmt):
    source = workflow(f"- run: ruff check . --output-format={fmt} && pytest && rulemason check")
    assert inspect_ci(tmp_path, source) == ["PR：无法确认 ruff（命令表：uv run ruff check .）"]


def test_ci_redirect_reports(tmp_path):
    source = workflow("- run: ruff check . --output-format=json > ruff.json\n"
                      "- run: rulemason check --json > report.json\n- run: pytest")
    assert not inspect_ci(tmp_path, source)


def pytest_environment(level, value, run="pytest"):
    setting = f"env: {{PYTEST_ADDOPTS: '{value}'}}\n"
    step = "  " + setting if level == "step" else ""
    job = "    " + setting if level == "job" else ""
    source = workflow(f"- run: {run}\n{step}- run: ruff check . && rulemason check", condition=job)
    return setting + source if level == "workflow" else source


@pytest.mark.parametrize("level", ["workflow", "job", "step"])
@pytest.mark.parametrize("value,label", [
    ("--collect-only", "缺少"), ("-q --co", "缺少"), ("-k private_filter", "无法确认"),
    ("${{ secrets.HIDDEN_OPTION }}", "无法确认"), ("--maxfail=2", "无法确认"), ("-q -rs", ""),
])
def test_ci_environment_levels(tmp_path, level, value, label):
    result = inspect_ci(tmp_path, pytest_environment(level, value, "uv run python -m pytest"))
    assert result == ([f"PR：{label}测试（命令表：uv run pytest）"] if label else [])
    report, _ = check.collect(tmp_path)
    notices = dict(report.findings).get("CI 测试环境", [])
    assert "private_filter" not in str(report) and "HIDDEN_OPTION" not in str(report)
    if label:
        assert len(notices) == 1
        assert all(word in notices[0] for word in ("PR", "test.yml", "test 步骤 1", "PYTEST_ADDOPTS"))
    else:
        assert not notices


@pytest.mark.parametrize("level", ["job", "step"])
def test_ci_environment_override(tmp_path, level):
    inherited = "env: {PYTEST_ADDOPTS: '--collect-only'}\n"
    assert not inspect_ci(tmp_path, inherited + pytest_environment(level, ""))
    assert not inspect_ci(tmp_path, inherited + pytest_environment(level, "-q"))
    source = inherited + pytest_environment(level, "-m slow")
    assert inspect_ci(tmp_path, source) == ["PR：无法确认测试（命令表：uv run pytest）"]


def test_ci_environment_inline_and_siblings(tmp_path):
    assert not inspect_ci(tmp_path, pytest_environment("job", "--co", "PYTEST_ADDOPTS='' pytest"))
    source = pytest_environment("job", "--co", "PYTEST_ADDOPTS='-m smoke' pytest")
    assert inspect_ci(tmp_path, source) == ["PR：无法确认测试（命令表：uv run pytest）"]
    source = pytest_environment("step", "--co") + "      - run: pytest\n"
    assert not inspect_ci(tmp_path, source)
    source = pytest_environment("job", "--co") + "  next:\n    steps:\n      - run: pytest\n"
    assert not inspect_ci(tmp_path, source)


def test_ci_environment_composite(tmp_path):
    action = tmp_path / "local"
    action.mkdir()
    config = action / "action.yml"
    config.write_text("runs: {using: composite, steps: [{run: pytest}]}", encoding="utf-8")
    source = pytest_environment("step", "--co").replace("run: pytest", "uses: ./local")
    assert inspect_ci(tmp_path, source) == ["PR：缺少测试（命令表：uv run pytest）"]
    report, _ = check.collect(tmp_path)
    assert "./local 步骤 1" in dict(report.findings)["CI 测试环境"][0]
    config.write_text("runs: {using: composite, steps: [{run: pytest, env: {PYTEST_ADDOPTS: ''}}]}", encoding="utf-8")
    assert not inspect_ci(tmp_path, source)


@pytest.mark.parametrize("level", ["inline", "step"])
def test_ci_environment_can_add_targets(tmp_path, level):
    source = pytest_environment("step", "tests/api", "pytest tests/unit")
    if level == "inline":
        source = workflow("- run: PYTEST_ADDOPTS=tests/api pytest tests/unit\n- run: rulemason check")
    assert inspect_ci(tmp_path, source, "| 测试 | `pytest tests/api` |") == [
        "PR：无法确认测试（命令表：pytest tests/api）"
    ]


def test_ci_environment_collection_in_dynamic_directory(tmp_path):
    step = "run: pytest\n        working-directory: ${{ matrix.dir }}"
    source = pytest_environment("step", "--co").replace("run: pytest", step)
    assert inspect_ci(tmp_path, source) == ["PR：缺少测试（命令表：uv run pytest）"]


@pytest.mark.parametrize("level,options,run,uncertain", [
    ("workflow", "--co", "make test", True),
    ("job", "-k only_some", "make test", True),
    ("step", "--collect-only", "make test", True),
    ("job", "--co", "PYTEST_ADDOPTS='' make test", False),
    ("step", "", "PYTEST_ADDOPTS=--co make test", True),
    ("step", "-rs", "make test", False),
])
def test_make_test_environment(tmp_path, level, options, run, uncertain):
    source = pytest_environment(level, options, run)
    gaps = inspect_ci(tmp_path, source, "| 测试 | `make test` |")
    assert gaps == (["PR：无法确认测试（命令表：make test）"] if uncertain else [])
    report, _ = check.collect(tmp_path)
    notices = dict(report.findings).get("CI 测试环境", [])
    assert bool(notices) == uncertain
    assert "only_some" not in str(notices)


@pytest.mark.parametrize("required,actual,label", [
    ("src", "src tests", ""), ("src tests", "tests ./src/", ""), (".", ". tests", ""),
    ("src", "src tests --exclude tmp", "无法确认"), ("src", "src $EXTRA", "无法确认"),
    ("src tests", "src", "无法确认"), ("src", "src_extra", "缺少"),
])
def test_ruff_multiple_paths(tmp_path, required, actual, label):
    table = f"| ruff | `ruff check {required}` |"
    gaps = inspect_ci(tmp_path, workflow(f"- run: ruff check {actual}\n- run: rulemason check"), table)
    assert gaps == ([f"PR：{label} ruff（命令表：ruff check {required}）"] if label else [])


@pytest.mark.parametrize("extra", [
    "\n```md\n| 测试 | 无，跳过 |\n```",
    "\n~~~\n本项目命令表（自动识别，请确认）：\n~~~",
    "\n<!--\n| 测试 | 无，跳过 |\n-->",
    "\n## 其他示例\n| 步骤 | 说明 |\n|---|---|\n| 测试 | 无，跳过 |",
    "\n\n| 名称 | 命令 |\n|---|---|\n| 测试 | 无，跳过 |",
])
def test_visible_table(tmp_path, extra):
    table = "本项目命令表：\n\n| 名称 | 命令 |\n|---|---|\n| 测试 | `pytest` |" + extra
    assert inspect_ci(tmp_path, workflow("- run: rulemason check"), table) == ["PR：缺少测试（命令表：pytest）"]
    assert inspect_ci(tmp_path, workflow("- run: pytest\n- run: rulemason check"), table) == []


def test_table_heading_in_example(tmp_path):
    table = ("```\n项目命令表（在 `wrong` 下执行）：\n```\n"
             "本项目命令表（在 `api` 下执行）：\n| 测试 | `pytest`（版本 `3.13`） |")
    assert inspect_ci(tmp_path, workflow("- run: pytest\n  working-directory: api\n- run: rulemason check"), table) == []


@pytest.mark.parametrize("other", ["无，跳过", "`pnpm test`"])
def test_table_conflict(tmp_path, other):
    table = f"| 测试 | `pytest` |\n| 测试 | {other} |"
    result = inspect_ci(tmp_path, workflow("- run: rulemason check"), table)
    assert any("pytest" in item for item in result)
    assert any("冲突" in item for item in result)
    if "pnpm" in other:
        assert any("pnpm test" in item for item in result)


def test_table_escaped_pipe(tmp_path):
    table = r"| 测试 | `pytest \| tee log`；`pnpm test` |"
    result = inspect_ci(tmp_path, workflow("- run: rulemason check"), table)
    assert any("pytest | tee log" in item and "pnpm test" in item for item in result)
    assert inspect_ci(tmp_path, workflow("- run: pytest | tee log\n- run: pnpm test\n- run: rulemason check"), table) == []


def test_table_unclosed_command(tmp_path):
    table = "| 测试 | `pytest`；`pnpm test |"
    result = inspect_ci(tmp_path, workflow("- run: rulemason check"), table)
    assert any("pytest" in item for item in result)
    assert any("核对" in item for item in result)


def test_table_comment_between_rows(tmp_path):
    table = "本项目命令表：\n| ruff | `ruff check .` |\n<!-- 说明 -->\n| 测试 | `pytest` |"
    assert inspect_ci(tmp_path, workflow("- run: ruff check .\n- run: rulemason check"), table) == [
        "PR：缺少测试（命令表：pytest）"
    ]


@pytest.mark.parametrize("pending_first", [True, False])
def test_pending_table_with_legacy_table(tmp_path, pending_first):
    pending = "本项目命令表（自动识别，请确认）：\n| 测试 | `pnpm test` |"
    legacy = "| 测试 | `pytest` |"
    table = "\n\n".join([pending, legacy] if pending_first else [legacy, pending])
    assert inspect_ci(tmp_path, workflow("- run: rulemason check"), table) == ["PR：缺少测试（命令表：pytest）"]
    assert inspect_ci(tmp_path, workflow("- run: pytest\n- run: rulemason check"), table) == []


def test_table_pending_near_confirmed(tmp_path):
    table = ("本项目命令表（自动识别，请确认）：\n| 测试 | `pnpm test` |\n"
             "本项目命令表（在 `api` 下执行）：\n| 测试 | `pytest` |")
    result = inspect_ci(tmp_path, workflow("- run: pytest\n- run: rulemason check"), table)
    assert any("缺少测试" in item for item in result)
    assert inspect_ci(tmp_path, workflow("- run: pytest\n  working-directory: api\n- run: rulemason check"), table) == []


@pytest.mark.parametrize("shell,script,reason", [
    ("", "pytest | cat", "未开启 pipefail"),
    ("bash -e {0}", "pytest | tee private.log", "未开启 pipefail"),
    ("bash", "pytest | cat", ""),
    ("bash", 'true; pytest | exit "$?" && exit 0; exit 1', ""),
    ("bash -e {0}", 'true; pytest | exit "$?" && exit 0; exit 1', "未开启 pipefail"),
    ("bash --noprofile --norc -eo pipefail {0}", "pytest | cat", ""),
    ("bash", "set +o pipefail; pytest | cat", "未开启 pipefail"),
    ("bash -e {0}", "set -euo pipefail\npytest | tee private.log", ""),
    ("bash", "pytest | cat || true", "|| true"),
    ("bash", "pytest | cat || exit 1", ""),
    ("bash", "pytest || echo private-value", "|| echo"),
    ("bash", "pytest || printf '%s' private-value", "|| printf"),
    ("bash", "pytest || echo failed && exit 1", ""),
    ("bash", "pytest || exit 1", ""),
    ("bash", "pytest || echo failed | false && exit 0; exit 1", ""),
    ("bash", "pytest || echo failed | false | true && exit 0; exit 1", ""),
    ("sh", "pytest || echo failed | false | true && exit 0; exit 1", "|| echo"),
    ("${{ matrix.private }}", "pytest | cat", "核实"),
    ("custom private {0}", "pytest | tee private.log", "核实"),
    ("bash -e {0}", "pytest; echo 'x | cat'", ""),
    ("bash -e {0}", "pytest | cat\nexit ${PIPESTATUS[0]}", ""),
    ("bash -e {0}", "false && set -o pipefail; pytest | cat", "pipefail"),
    ("bash -e {0}", 'echo "$(set -o pipefail)"; pytest | cat', "未开启 pipefail"),
    ("bash -e {0}", "set -o pipefail & pytest | cat", "未开启 pipefail"),
    ("bash", 'echo "$(set +o pipefail)"; pytest | cat', ""),
    ("bash", "set +o pipefail & pytest | cat", ""),
    ("bash", "pytest || FLAG=1 true", "|| true"),
    ("bash", "pytest || FLAG=private echo failed", "|| echo"),
    ("bash", "pytest || FLAG=1 OTHER=private printf failed", "|| printf"),
    ("bash", "pytest || FLAG=private exit 1", ""),
    ("bash", "FLAG=1 set +o pipefail; pytest | cat", "未开启 pipefail"),
    ("bash -e {0}", "FLAG=1 set -o pipefail; pytest | cat", ""),
    ("bash", "pytest || echo failed; FLAG=1 exit 1", ""),
    ("bash", "pytest || python -m echo", ""),
    ("bash", "pytest | cat || echo failed; exit ${PIPESTATUS[0]}", "|| echo"),
    ("bash", "pytest | cat || exit 1; exit ${PIPESTATUS[0]}", ""),
    ("bash", "pytest | cat || true && false; exit ${PIPESTATUS[0]}", ""),
    ("bash", "pytest | cat || true && true; exit ${PIPESTATUS[0]}", "|| true"),
    ("bash", "pytest | cat | cat || printf failed; exit ${PIPESTATUS[0]}", "|| printf"),
    ("bash -e {0}", "pytest | false || true; exit ${PIPESTATUS[0]}", "|| true"),
    ("bash -e {0}", "pytest | cat || true; exit ${PIPESTATUS[0]}", ""),
    ("bash -e {0}", "pytest | false || exit 1; exit ${PIPESTATUS[0]}", ""),
    ("bash", "pytest || exit ${PIPESTATUS[0]}", ""),
    ("bash", "pytest | cat || exit ${PIPESTATUS[0]}", ""),
    ("bash", "true | pytest | cat || exit ${PIPESTATUS[0]}", "核实"),
    ("bash -e {0}", "pytest | cat || exit ${PIPESTATUS[0]}", "未开启 pipefail"),
])
def test_ci_pipeline(tmp_path, shell, script, reason):
    step = "- run: |\n" + indent(script, "    ")
    if shell:
        step += "\n  shell: " + shell
    source = workflow(step + "\n- run: rulemason check")
    gaps = inspect_ci(tmp_path, source, "| 测试 | `pytest` |")
    if "PIPESTATUS" not in script:
        assert not gaps
    notices = []
    ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
    if reason:
        assert len(notices) == 1 and reason in notices[0]
        assert "步骤 1" in notices[0] and "private" not in notices[0]
    else:
        assert not notices


@pytest.mark.parametrize("job,step,expected", [
    ("", "", False), ("bash -e {0}", "", True), ("bash -e {0}", "bash", False),
])
def test_pipeline_defaults(tmp_path, job, step, expected):
    setting = f"    defaults:\n      run:\n        shell: {job}\n" if job else ""
    override = f"\n  shell: {step}" if step else ""
    source = "defaults:\n  run:\n    shell: bash\n" + workflow(
        "- run: pytest | tee output" + override + "\n- run: rulemason check", condition=setting)
    assert inspect_ci(tmp_path, source, "| 测试 | `pytest` |") == []
    report, _ = check.collect(tmp_path)
    assert bool(dict(report.findings).get("CI 失败处理")) == expected


def test_pipeline_scope(tmp_path):
    source = workflow("- run: |\n    set -o pipefail\n    pytest | cat\n- run: ruff check . | cat\n- run: rulemason check")
    assert inspect_ci(tmp_path, source) == []
    notices = []
    ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
    assert len(notices) == 1 and "步骤 2" in notices[0] and "ruff" in notices[0]


@pytest.mark.parametrize("script,warning", [
    ("pytest | tee log; exit ${PIPESTATUS[0]}", False),
    ("pytest || echo problem; exit 1", False),
    ("pytest || echo failed; exit 1 | cat", True),
    ("pytest | cat; exit 1 | cat", True),
    ('pytest || echo failed; echo "$(exit 1)"', True),
    ('pytest | cat; echo "$(exit 1)"', True),
    ("pytest | cat | cat; exit 1", False),
    ("pytest | cat | cat; exit ${PIPESTATUS[0]}", False),
    ("echo ok | pytest | cat; exit ${PIPESTATUS[0]}", True),
    ("echo ok | pytest | cat | cat; exit 1", False),
    ("pytest | cat | cat; exit 1 | cat", True),
    ("pytest | cat | cat || echo failed; exit 1", False),
    ("pytest | cat | cat || echo failed; exit 1 | cat", True),
    ("pytest | cat && exit 0; exit 1", True),
    ("pytest || true && exit 0; exit 1", True),
    ("pytest || echo failed && exit 0; exit 1", True),
    ("pytest || exit 0; exit 1", True),
    ("pytest | cat && echo ok; exit 1", False),
    ("pytest || true && exit 1; exit 1", False),
    ("pytest || echo failed && exit; exit 1", True),
    ("pytest | cat | exit 0; exit 1", False),
    ("pytest || exit; exit 1", False),
    ('pytest || exit "$?"; exit 1', False),
    ('pytest || exit "${?}"; exit 1', False),
    ('pytest || echo failed && exit "$?"; exit 1', True),
    ("pytest || echo failed && true && exit 0; exit 1", True),
    ("pytest || printf failed && true && true && exit; exit 1", True),
    ('pytest || echo failed && echo yes && exit "$?"; exit 1', True),
    ('pytest || echo "$(exit 1)" && true && exit 0; exit 1', True),
    ("pytest || true || exit 0; exit 1", False),
    ("pytest || echo failed && false && exit 0; exit 1", False),
    ("pytest | cat && false && exit 0; exit 1", False),
    ("pytest | cat || exit 0; exit 1", False),
    ("pytest || true && false || exit 0; exit 1", True),
    ("pytest || true || false && exit 0; exit 1", True),
    ("pytest || echo failed && true && exit 1", False),
    ("pytest || exit 257; exit 1", False),
    ("pytest || exit -1; exit 1", False),
    ("pytest || exit +000257; exit 1", False),
    ("pytest || exit 256; exit 1", True),
    ("pytest || exit -256; exit 1", True),
    ("pytest || exit +512; exit 1", True),
    ("pytest || echo failed; exit 257", False),
    ("pytest || true; exit -1", False),
    ("pytest | cat; exit 256", True),
    ("pytest | cat;", True),
    ("pytest || echo failed | false && exit 0; exit 1", False),
    ("pytest || echo failed | true || exit 0; exit 1", False),
    ("pytest || echo failed | exit 257 && exit 0; exit 1", False),
    ("pytest || echo failed | exit 0 && exit 0; exit 1", True),
    ("pytest || echo failed | false || exit 0; exit 1", True),
    ("pytest | false && exit 0; exit 1", False),
    ("pytest | false || exit 0; exit 1", True),
    ("pytest | cat && true | false && exit 0; exit 1", False),
    ("pytest | cat; exit ${PIPESTATUS[0]} | cat", True),
    ("pytest | cat; exit -257", False),
    ("pytest || exit 9223372036854775808; exit 1", False),
    ("pytest || exit -9223372036854775808; exit 1", True),
    ("pytest || true && false && exit 1; exit 256", True),
    ("pytest || true && false && exit 1; exit 257", False),
    ('pytest || true && false && exit 1; exit "$?"', False),
    ("pytest || true && false; exit 256", False),
    ("pytest || echo failed && false && true && exit 1; exit -256", True),
    ("pytest | cat && false && exit 1; exit 0", True),
    ("pytest | cat && false; exit 0", False),
    ('true; pytest | exit "$?" && exit 0; exit 1', True),
    ('pytest | exit "${?}" && exit 0; exit 1', True),
    ("pytest | exit && exit 0; exit 1", True),
    ('pytest | exit "$?" && exit 1; exit 0', False),
    ('pytest || exit "$?"; exit 256', False),
    ("pytest || true && false && exit 1; exit ${PIPESTATUS[0]}", False),
    ("pytest || true && true | false && exit 1; exit ${PIPESTATUS[0]}", True),
    ("pytest || true && false | true || exit 1; exit ${PIPESTATUS[0]}", False),
    ("pytest | cat || exit 1; exit ${PIPESTATUS[0]}", False),
    ("true | pytest | cat || exit 1; exit ${PIPESTATUS[0]}", True),
    ("pytest || true | false; exit ${PIPESTATUS[0]}", False),
    ("pytest || true | cat; exit ${PIPESTATUS[0]}", True),
])
def test_explicit_exit_after_pipeline(tmp_path, script, warning):
    assert not inspect_ci(tmp_path, workflow(f"- run: {script}\n- run: rulemason check"), "| 测试 | `pytest` |")
    notices = []
    ci_missing_gates(tmp_path, [".github/workflows/test.yml"], notices=notices)
    assert bool(notices) == warning
    if warning:
        assert len(notices) == 1 and "测试" in notices[0]
