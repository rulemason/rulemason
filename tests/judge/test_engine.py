"""引擎测试：在临时搭的接入项目里跑，不联网、不依赖任何真实项目。各项目的 Jev 回归用例留在项目里。
运行（仓库根目录）：uv run pytest judge/tests
"""
import json
import subprocess
from pathlib import Path

import pytest

from rulemason import cli, shared
from rulemason.judge import judge
from rulemason.judge.judge import verdict

PROJECT_RULE = """
- id: design-no-yaml
  target: design
  enforces: L1/context
  type: noul
  question: 该设计最终采纳的方案是：运行时直接读 YAML
  expect: false
  thresholds: { pass: 0.7, block: 0.3 }

- id: copy-voice
  target: copy
  enforces: L1/context
  type: score
  question: 这条界面文案的语气属于哪一档
  levels: [模板, 生硬, 自然]
  thresholds: { pass: 0.75, block: 0.25, min_confidence: 0.5 }
"""


# ---------- 1. 临时接入项目 ----------

def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _commit(root: Path, *args: str) -> None:
    _git(
        root,
        "-c", "user.email=t@t",
        "-c", "user.name=t",
        "-c", "commit.gpgsign=false",
        "commit", "-q", *args,
    )


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def project(tmp_path, monkeypatch):
    """一个最小的接入项目：git 仓库、CLAUDE.md、openspec 配置与项目规则，当前目录切到它的子目录。"""
    root = tmp_path / "proj"
    _write(root, "CLAUDE.md", "# x\n\n## Code style\n\n九条\n")
    _write(root, "openspec/config.yaml", "context: 项目\nrules:\n  proposal: [a]\n  design: [b]\n")
    _write(root, "openspec/judgments.yaml", PROJECT_RULE)
    _write(root, "openspec/copy-lexicon.yaml", "labels:\n  - 待收录\n")
    _write(root, "api/README.md", "子目录\n")
    _git(root, "init", "-q", "-b", "main")
    _commit(root, "--allow-empty", "-m", "init")
    monkeypatch.chdir(root / "api")
    monkeypatch.setattr(judge, "USER_ENV", tmp_path / "no-such-env")
    monkeypatch.setattr(judge, "OLD_USER_ENV", tmp_path / "no-such-old-env")
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    monkeypatch.delenv("JUDGE_PROVIDER", raising=False)
    judge.root.cache_clear()
    judge.config.cache_clear()
    yield root
    judge.root.cache_clear()
    judge.config.cache_clear()


def _commit_all(root: Path) -> None:
    _git(root, "add", "-A")
    _commit(root, "-m", "x")


# ---------- 2. 项目根 ----------

def test_root_is_git_toplevel_from_subdir(project):
    assert judge.root() == project.resolve()


def test_l0_enforces_uses_agents_when_only_agents_exists(project):
    (project / "CLAUDE.md").unlink()
    _write(project, "AGENTS.md", "# x\n\n## Code style\n\n共享规矩\n")

    assert judge.enforces_exists("L0/Code style")


def test_l0_enforces_falls_back_to_claude_when_agents_is_missing(project):
    assert judge.enforces_exists("L0/Code style")


def test_l0_enforces_does_not_fall_back_when_agents_exists(project):
    _write(project, "AGENTS.md", "# x\n\n## Project rules\n")

    assert not judge.enforces_exists("L0/Code style")
    assert judge.enforces_exists("L0/Project rules")


def test_outside_git_exits(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    judge.root.cache_clear()
    with pytest.raises(SystemExit) as e:
        judge.root()
    assert "git" in str(e.value)


def test_legacy_console_error_starts_with_cross(tmp_path, monkeypatch):
    """Windows 旧控制台的字库里没有 ✗，报错改以 × 开头，其余文字不变。"""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(shared, "legacy_console", lambda: True)    # 哪些终端算旧控制台由 test_shared 测
    judge.root.cache_clear()
    with pytest.raises(SystemExit) as e:
        judge.root()
    assert str(e.value) == "× 当前目录不在 git 仓库里：请在接入项目内运行 rulemason judge"


def test_git_repo_without_openspec_exits(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q")
    monkeypatch.chdir(tmp_path)
    judge.root.cache_clear()
    with pytest.raises(SystemExit) as e:
        judge.root()
    assert "openspec" in str(e.value)


# ---------- 3. 规则：通用 + 项目 ----------

def test_base_rules_load_with_project_rules(project):
    ids = [r.id for r in judge.load_rules()]
    assert ids[:3] == ["proposal-states-non-goals", "design-no-speculative-extension", "direct-route-respects-specs"]
    assert "design-decisions-have-alternatives" not in ids          # 已改由 lint/design 检查
    assert "design-no-yaml" in ids


def test_project_rule_overrides_base_by_id(project):
    _write(project, "openspec/judgments.yaml", PROJECT_RULE + """
- id: proposal-states-non-goals
  target: proposal
  enforces: L1/proposal
  type: noul
  question: 收紧版
  expect: true
  thresholds: { pass: 0.7, block: 0.5 }
""")
    rules = judge.load_rules()
    assert [r.id for r in rules].count("proposal-states-non-goals") == 1
    assert _rules(project)["proposal-states-non-goals"].thresholds.block == 0.5


def test_project_without_rules_file_uses_base_only(project):
    (project / "openspec/judgments.yaml").unlink()
    assert len(judge.load_rules()) == 3


def _load_bad(project: Path, body: str) -> str:
    _write(project, "openspec/judgments.yaml", body)
    with pytest.raises(SystemExit) as e:
        judge.load_rules()
    return str(e.value)


def test_rule_without_enforces_is_rejected(project):
    msg = _load_bad(project, "- {id: x, target: design, type: noul, question: q, expect: true, thresholds: {pass: 0.7, block: 0.3}}")
    assert "'x'" in msg


def test_choice_type_is_rejected(project):
    msg = _load_bad(project, "- {id: y, target: design, enforces: L1/design, type: choice, question: q, thresholds: {pass: 0.7, block: 0.3}}")
    assert "'y'" in msg


def test_dangling_enforces_is_rejected(project):
    msg = _load_bad(project, "- {id: z, target: design, enforces: specs/no-such-spec, type: noul, question: q, expect: true, thresholds: {pass: 0.7, block: 0.3}}")
    assert "z" in msg and "specs/no-such-spec" in msg


# ---------- 4. 三段判定的算数 ----------

def _rules(project) -> dict:
    return {r.id: r for r in judge.load_rules()}


def test_noul_expect_false_flips(project):
    rule = _rules(project)["design-no-yaml"]
    assert verdict(rule, 0.02, None) == ("pass", "p=0.98")
    assert verdict(rule, 0.95, None)[0] == "block"


def test_thresholds_boundaries_inclusive_pass_exclusive_block(project):
    rule = _rules(project)["design-no-yaml"]                       # pass 0.7 / block 0.3
    assert verdict(rule, 0.30, None)[0] == "pass"                  # p = 0.70 等于 pass 阈值算 pass
    assert verdict(rule, 0.70, None)[0] == "review"                # p = 0.30 等于 block 阈值不算 block
    assert verdict(rule, 0.71, None)[0] == "block"


def test_score_normalizes_and_checks_confidence(project):
    rule = _rules(project)["copy-voice"]
    assert verdict(rule, 1.96, 0.93)[0] == "pass"
    assert verdict(rule, 1.0, 0.9)[0] == "review"
    assert verdict(rule, 0.02, 0.95)[0] == "block"
    v, why = verdict(rule, 0.91, 0.14)
    assert v == "review" and "置信度不足" in why


def test_speculative_extension_blocks_below_threshold(project):
    rule = _rules(project)["design-no-speculative-extension"]       # expect false：模型认为「有过度设计」的概率越高，得分越低
    assert verdict(rule, 0.92, None)[0] == "block"                  # 得分 0.08，与校准时的插件架构样本相当
    assert verdict(rule, 0.35, None)[0] == "review"                 # 得分 0.65，回放中正常 design 的最低分
    assert verdict(rule, 0.07, None)[0] == "pass"


# ---------- 5. lint ----------

@pytest.mark.parametrize("text", ["操作失败!", "操作失败！", "出错了 :(", "Oops! 出错了"])
def test_copy_lint_blocks_banned(project, text):
    assert judge.lint_copy(text)


def test_copy_lint_blocks_project_words(project):
    _write(project, "openspec/judge.yaml", "banned: [保证应验]\n")
    assert judge.lint_copy("此卦保证应验") == "含项目禁词「保证应验」"
    assert judge.lint_copy("服务暂时没有响应，可以稍后重试。") is None


DESIGN_OK = "## Risks / Trade-offs\n\n- [字体体积大] → 子集化\n\n## Migration Plan\n\n随 PR 发布。回滚即回退该 PR。\n"


def test_design_lint_ok():
    assert judge.lint_design(DESIGN_OK) == []
    assert judge.lint_design(DESIGN_OK.replace("[字体体积大]", "**字体体积大**")) == []


def test_design_lint_catches_bad_risk_line_and_missing_rollback():
    bad = DESIGN_OK.replace("- [字体体积大] → 子集化", "- 字体体积大，要子集化").replace("回滚即回退该 PR。", "")
    problems = judge.lint_design(bad)
    assert any("Risks" in p for p in problems) and any("回滚" in p for p in problems)


# ---------- 6. 短标签与词表 ----------

def test_label_len_ignores_placeholders():
    assert judge.label_len("前 {y}") == 1
    assert judge.label_len("已收录 {live} / 共 {total} 人") > judge.SHORT_LABEL


def test_lexicon_is_base_plus_project(project):
    labels = judge.lexicon()
    assert {"重试", "关闭"} <= labels                              # 通用
    assert "待收录" in labels                                       # 项目


# ---------- 7. 目标文件 ----------

def test_missing_design_is_skipped_not_error(project, capsys):
    _write(project, "openspec/changes/archive/2026-01-01-x/proposal.md", "# P\n")
    files = judge.change_files("archive/2026-01-01-x")
    assert [f for f, _, _ in files] == ["proposal.md"]
    assert "跳过 design.md" in capsys.readouterr().out


def test_unknown_change_exits(project):
    with pytest.raises(SystemExit):
        judge.change_files("no-such-change")


def test_change_found_in_archive_by_bare_name(project):
    _write(project, "openspec/changes/archive/2026-11-01-adopt-x/proposal.md", "# P\n")
    assert judge.change_dir("adopt-x").name == "2026-11-01-adopt-x"
    assert judge.change_dir("archive/2026-11-01-adopt-x").name == "2026-11-01-adopt-x"


def test_active_change_wins_over_archive(project):
    _write(project, "openspec/changes/adopt-x/proposal.md", "# P\n")
    _write(project, "openspec/changes/archive/2026-11-01-adopt-x/proposal.md", "# P\n")
    assert judge.change_dir("adopt-x") == judge.root() / "openspec/changes/adopt-x"


def test_ambiguous_archive_match_exits_and_lists(project):
    _write(project, "openspec/changes/archive/2026-10-01-fix/proposal.md", "# P\n")
    _write(project, "openspec/changes/archive/2026-11-01-fix/proposal.md", "# P\n")
    _write(project, "openspec/changes/archive/2026-11-01-prefix-fixes/proposal.md", "# P\n")
    with pytest.raises(SystemExit) as exc:
        judge.change_dir("fix")
    assert "archive/2026-10-01-fix" in str(exc.value) and "archive/2026-11-01-fix" in str(exc.value)
    assert "prefix-fixes" not in str(exc.value)


def test_archive_lookup_needs_date_prefix_and_full_name(project):
    _write(project, "openspec/changes/archive/2026-11-01-cli-migration-fixes/proposal.md", "# P\n")
    with pytest.raises(SystemExit):
        judge.change_dir("migration-fixes")                     # 只是另一个 change 名的后缀
    with pytest.raises(SystemExit):
        judge.change_dir("*")                                   # 通配符按字面处理
    assert judge.change_dir("cli-migration-fixes").name == "2026-11-01-cli-migration-fixes"


# ---------- 8. 文案：两种格式与配置 ----------

def test_copy_without_config_exits(project):
    with pytest.raises(SystemExit) as e:
        judge.copy_config()
    assert "copy.file" in str(e.value)


def test_js_i18n_needs_lang(project):
    _write(project, "openspec/judge.yaml", "copy: {file: index.html, format: js-i18n}\n")
    with pytest.raises(SystemExit) as e:
        judge.copy_config()
    assert "copy.lang" in str(e.value)


def test_json_copy_changed_against_main(project):
    _write(project, "openspec/judge.yaml", "copy: {file: web/zh.json, format: json}\n")
    _write(project, "web/zh.json", json.dumps({"a": {"b": "旧"}, "c": "不变"}, ensure_ascii=False))
    _commit_all(project)
    _write(project, "web/zh.json", json.dumps({"a": {"b": "新"}, "c": "不变", "d": "加"}, ensure_ascii=False))
    assert judge.changed_copy(*judge.copy_config()) == {"a.b": "新", "d": "加"}


I18N = """<script>
const I18N = {
  "zh-Hans": { title: "易经", items: ["初", "二"], go: "开始" },
  "zh-Hant": { title: "易經", go: "開始" },
};
</script>"""


def test_js_i18n_copy_reads_one_lang_and_skips_arrays(project):
    _write(project, "openspec/judge.yaml", "copy: {file: index.html, format: js-i18n, lang: zh-Hans}\n")
    _write(project, "index.html", I18N)
    assert judge.changed_copy(*judge.copy_config()) == {"title": "易经", "go": "开始"}       # main 上没有这个文件，全部算新增


@pytest.mark.parametrize("html", ["<script>const OTHER = {};</script>", "<script>\nconst I18N = {a: 'x'};\n</script>"])
def test_js_i18n_without_expected_shape_exits_readably(html):
    with pytest.raises(SystemExit) as exc:
        judge.extract_i18n(html, "zh-Hans")
    assert "const I18N = {" in str(exc.value) and "无法审查" in str(exc.value)


def test_long_copy_without_copy_rule_goes_review(project, capsys):
    _write(project, "openspec/judgments.yaml", PROJECT_RULE.split("- id: copy-voice")[0])
    _write(project, "openspec/judge.yaml", "copy: {file: web/zh.json, format: json}\n")
    _write(project, "web/zh.json", json.dumps({"a": "服务暂时没有响应，可以稍后重试。"}, ensure_ascii=False))
    results = judge.run_copy(judge.load_rules(), judge.Judge("manual"))
    assert results == ["review"]
    assert "未启用文案打分规则" in capsys.readouterr().out


# ---------- 9. 裁判与 key ----------

def test_provider_defaults_to_manual_without_key(project):
    assert judge.pick_provider() == "manual"


def test_jev_without_key_exits(project, monkeypatch):
    monkeypatch.setenv("JUDGE_PROVIDER", "jev")
    with pytest.raises(SystemExit) as e:
        judge.pick_provider()
    assert "TYPESAFE_API_KEY" in str(e.value)


def _user_env(tmp_path: Path, monkeypatch, text: str) -> None:
    """把 ~/.config/rulemason/env 换成临时文件。"""
    env = tmp_path / "env"
    env.write_text(text, encoding="utf-8")
    monkeypatch.setattr(judge, "USER_ENV", env)


def test_key_read_from_user_env_file(project, tmp_path, monkeypatch):
    _user_env(tmp_path, monkeypatch, "# key\nTYPESAFE_API_KEY=\"abc\"\n")
    assert judge.api_key() == "abc"
    assert judge.pick_provider() == "jev"


def test_env_var_wins_over_user_env_file(project, tmp_path, monkeypatch):
    _user_env(tmp_path, monkeypatch, "TYPESAFE_API_KEY=file\n")
    monkeypatch.setenv("TYPESAFE_API_KEY", "var")
    assert judge.api_key() == "var"


def test_project_dotenv_is_ignored(project):
    _write(project, "api/.env", "TYPESAFE_API_KEY=should-not-be-read\n")
    assert judge.api_key() == ""


def test_dry_run_without_key_prints_payload(project, capsys):
    rule = _rules(project)["design-no-yaml"]
    assert judge.Judge(judge.pick_provider(), dry_run=True).ask("正文", [rule]) == {}
    payload = json.loads(capsys.readouterr().out)
    assert payload["model"] == judge.JEV_MODEL and "design-no-yaml" in payload["questions"]


def test_manual_mode_prints_checklist(project, capsys):
    rule = _rules(project)["design-no-yaml"]
    assert judge.Judge("manual").ask("正文", [rule]) == {}
    assert "[ ] design-no-yaml" in capsys.readouterr().out


def test_rejected_key_gives_one_line_error(project, monkeypatch, capsys):
    import httpx2
    from typesafe_sdk import TypeSafeAuthenticationError

    def rejected(argv=None):
        raise TypeSafeAuthenticationError(401, {}, httpx2.Headers(), "Cannot authenticate")

    monkeypatch.setattr(judge, "main", rejected)
    with pytest.raises(SystemExit) as exc:
        judge.cli()
    message = str(exc.value.code)
    assert "key" in message and str(judge.USER_ENV) in message
    assert "Traceback" not in message + capsys.readouterr().err


# ---------- 被按地区拒绝时改走本机代理（judge-region-proxy-fallback） ----------

PROXY = {"https": "http://127.0.0.1:7890"}
SWITCHED = "直连 Typesafe 被按地区拒绝，已改用本机代理"


class _FakeJev:
    """假的 SDK 客户端：按连接是否走代理给出状态码，记下每次请求走的路。"""

    def __init__(self, routes: dict[bool, int], calls: list[bool], api_key: str, model: str, http_client):
        self.via_proxy = http_client.trust_env
        self._http, self._routes, self._calls = http_client, routes, calls

    def system_one(self, state, questions):
        import httpx2
        from typesafe_sdk import TypeSafeAPIError

        self._calls.append(self.via_proxy)
        status = self._routes[self.via_proxy]
        if status != 200:
            raise TypeSafeAPIError(status, {}, httpx2.Headers(), "Typesafe is not available in your region.")
        return type("Resp", (), {"answers": {q: type("A", (), {"noul": 1.0})() for q in questions}})()

    def close(self):
        self._http.close()


class _FakeHttp:
    """假的 httpx2.Client：只记 trust_env，不读运行机器的代理设置。"""

    def __init__(self, trust_env: bool):
        self.trust_env = trust_env

    def close(self):
        pass


def _fake_jev(monkeypatch, direct: int, proxy: int, proxies: dict[str, str]) -> list[bool]:
    """装上假的 SDK 客户端与本机代理设置。返回每次请求是否经代理的记录（False 为直连）。"""
    import httpx2
    import typesafe_sdk

    calls: list[bool] = []
    monkeypatch.setenv("TYPESAFE_API_KEY", "sk-test")
    monkeypatch.setattr(judge.urllib.request, "getproxies", lambda: proxies)
    monkeypatch.setattr(httpx2, "Client", _FakeHttp)
    monkeypatch.setattr(typesafe_sdk, "TypeSafeClient", lambda **kw: _FakeJev({False: direct, True: proxy}, calls, **kw))
    return calls


@pytest.mark.parametrize(("proxies", "expected"), [
    (PROXY, True),
    ({"all": "socks5://127.0.0.1:7891"}, True),
    ({"http": "http://127.0.0.1:7890"}, False),                             # 只有 http 代理，管不到 https 请求
    ({}, False),
])
def test_has_proxy_reads_https_or_all(monkeypatch, proxies, expected):
    monkeypatch.setattr(judge.urllib.request, "getproxies", lambda: proxies)
    assert judge.has_proxy() is expected


def test_socks_proxy_connection_can_be_built(monkeypatch):
    """Clash 等工具常导出 all_proxy=socks5://…：改走代理时按 trust_env=True 建连接，缺 socks 支持会直接报错。"""
    import httpx2

    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ALL_PROXY", "socks5://127.0.0.1:1")
    httpx2.Client(trust_env=True).close()                                      # 只建连接，不发请求


def test_direct_success_never_uses_proxy(project, monkeypatch, capsys):
    calls = _fake_jev(monkeypatch, direct=200, proxy=200, proxies=PROXY)
    rule = _rules(project)["design-no-yaml"]
    j = judge.Judge("jev")
    j.ask("正文", [rule])
    j.ask("正文", [rule])
    j.close()
    assert calls == [False, False]
    assert SWITCHED not in capsys.readouterr().out


def test_region_blocked_switches_to_proxy_once_per_run(project, monkeypatch, capsys):
    calls = _fake_jev(monkeypatch, direct=451, proxy=200, proxies=PROXY)
    rule = _rules(project)["design-no-yaml"]
    j = judge.Judge("jev")
    assert j.ask("正文", [rule]) == {"design-no-yaml": (1.0, None)}
    j.ask("正文", [rule])
    j.close()
    assert calls == [False, True, True]                                      # 只有第一个请求先直连
    assert capsys.readouterr().out.count(SWITCHED) == 1

    again = judge.Judge("jev")
    again.ask("正文", [rule])
    again.close()
    assert calls[-2:] == [False, True]                                       # 下一次运行重新先直连


def test_region_blocked_run_prints_switch_before_results(project, monkeypatch, capsys):
    _fake_jev(monkeypatch, direct=451, proxy=200, proxies=PROXY)
    _write(project, "openspec/changes/x/proposal.md", "## Why\n无\n\n## Non-Goals\n无\n")
    assert judge.main(["--change", "x"]) == 0
    out = capsys.readouterr().out
    assert out.index(SWITCHED) < out.index("pass   proposal-states-non-goals")
    assert "合计：pass 1 / review 0 / block 0" in out


def _cli_message(project, monkeypatch, capsys) -> tuple[str, str]:
    """cli 跑一次只问一条规则的判断，返回 (退出提示, 标准输出)；要求以非 0 退出且没有堆栈。"""
    rule = _rules(project)["design-no-yaml"]
    monkeypatch.setattr(judge, "main", lambda argv=None: judge.Judge("jev").ask("正文", [rule]))
    with pytest.raises(SystemExit) as exc:
        judge.cli()
    message = str(exc.value.code)
    out, err = capsys.readouterr()
    assert message.startswith("✗ ") and "Traceback" not in message + err
    return message, out


def test_region_blocked_without_proxy_says_set_https_proxy(project, monkeypatch, capsys):
    calls = _fake_jev(monkeypatch, direct=451, proxy=200, proxies={})
    message, out = _cli_message(project, monkeypatch, capsys)
    assert calls == [False]
    assert "按地区拒绝" in message and "没有设置代理" in message and "HTTPS_PROXY" in message
    assert SWITCHED not in out


def test_region_blocked_through_proxy_says_change_proxy(project, monkeypatch, capsys):
    calls = _fake_jev(monkeypatch, direct=451, proxy=451, proxies=PROXY)
    message, out = _cli_message(project, monkeypatch, capsys)
    assert calls == [False, True]
    assert SWITCHED in out
    assert "经本机代理仍被" in message and "换一个" in message


def test_connection_error_still_gives_one_line(project, monkeypatch, capsys):
    """连接失败不是 TypeSafeAPIError，仍由最外层的 OSError 分支接住，不被 451 分支截走。"""
    from typesafe_sdk import TypeSafeAPIConnectionError

    def unreachable(argv=None):
        raise TypeSafeAPIConnectionError("Connection refused")

    monkeypatch.setattr(judge, "main", unreachable)
    with pytest.raises(SystemExit) as exc:
        judge.cli()
    assert str(exc.value.code).startswith("✗ rulemason judge 失败")
    assert "Traceback" not in capsys.readouterr().err


def test_other_api_errors_are_not_retried_through_proxy(project, monkeypatch):
    from typesafe_sdk import TypeSafeAPIError

    calls = _fake_jev(monkeypatch, direct=403, proxy=200, proxies=PROXY)
    with pytest.raises(TypeSafeAPIError):
        judge.Judge("jev").ask("正文", [_rules(project)["design-no-yaml"]])
    assert calls == [False]


# ---------- key 位置：新位置优先，旧位置只读兜底 ----------


def _key_files(tmp_path: Path, monkeypatch, new: str | None, old: str | None) -> tuple[Path, Path]:
    new_env, old_env = tmp_path / "home/.config/rulemason/env", tmp_path / "home/.config/jev-judge/env"
    for path, text in ((new_env, new), (old_env, old)):
        if text is not None:
            _write(path.parent, path.name, text)
    monkeypatch.setattr(judge, "USER_ENV", new_env)
    monkeypatch.setattr(judge, "OLD_USER_ENV", old_env)
    return new_env, old_env


@pytest.mark.parametrize(
    ("new", "old", "expected"),
    [
        ("TYPESAFE_API_KEY=new-key\n", None, "new-key"),
        (None, "TYPESAFE_API_KEY=old-key\n", "old-key"),
        ("TYPESAFE_API_KEY=new-key\n", "TYPESAFE_API_KEY=old-key\n", "new-key"),
        (None, None, ""),
    ],
)
def test_key_location_order(project, tmp_path, monkeypatch, new, old, expected):
    new_env, _ = _key_files(tmp_path, monkeypatch, new, old)
    assert judge.setting("TYPESAFE_API_KEY") == expected
    assert judge.pick_provider() == ("jev" if expected else "manual")
    assert new_env.exists() == (new is not None)      # 只读：不因旧位置有 key 而创建新文件


def test_missing_key_message_names_new_location(project, tmp_path, monkeypatch):
    new_env, old_env = _key_files(tmp_path, monkeypatch, None, None)
    monkeypatch.setenv("JUDGE_PROVIDER", "jev")
    with pytest.raises(SystemExit) as e:
        judge.pick_provider()
    assert str(new_env) in str(e.value) and str(old_env) not in str(e.value)


# ---------- rulemason judge：参数原样转交引擎 ----------


def test_judge_subcommand_help_names_new_command(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["judge", "--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: rulemason judge")
    assert all(flag in out for flag in ("--change", "--copy", "--lint-only", "--dry-run"))


def test_judge_subcommand_matches_engine(project, capsys):
    _write(project, "openspec/changes/demo/proposal.md", "## Why\n\n要做。\n")
    _write(project, "openspec/changes/demo/design.md", "## Decisions\n\n### 1. 用 A\n\n否决 B。\n")
    expected = judge.main(["--change", "demo", "--lint-only"])
    direct = capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        cli.main(["judge", "--change", "demo", "--lint-only"])
    assert e.value.code == expected
    assert capsys.readouterr().out == direct


def test_other_commands_reject_unknown_arguments(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["check", "--change", "demo"])
    assert e.value.code == 2
    assert "无法识别的参数" in capsys.readouterr().err


# ---------- 项目根：往上找清单；没有清单时用 git 仓库根（与 init 不同） ----------


def test_root_without_manifest_is_repo_root(project):
    """未接入 rulemason 的仓库，在子目录 api/ 运行：没有清单就用 git 仓库根，才能找到 openspec/。"""
    assert Path.cwd() == (project / "api").resolve() and not (project / ".rulemason.yaml").exists()   # 夹具已切到 api/、没有清单
    assert judge.root() == project.resolve()


def test_root_is_nearest_subproject(project, monkeypatch):
    sub = project / "packages/web"
    _write(sub, ".rulemason.yaml", "version: 1\ntools: []\n")
    _write(sub, "openspec/changes/x/proposal.md", "## Why\n\n要做。\n")
    (sub / "src").mkdir()
    monkeypatch.chdir(sub / "src")
    judge.root.cache_clear()
    assert judge.root() == sub.resolve()
    assert judge.change_dir("x") == sub.resolve() / "openspec/changes/x"


# ---------- 判断层模板随引擎提供 ----------


@pytest.mark.parametrize("name", judge.TEMPLATE_NAMES)
def test_template_prints_file(tmp_path, monkeypatch, capsys, name):
    monkeypatch.chdir(tmp_path)                                  # 不要求在项目里
    assert judge.main(["--template", name]) == 0
    assert capsys.readouterr().out == (judge.TEMPLATES / f"{name}.yaml").read_text(encoding="utf-8")


def test_unknown_template_lists_names(capsys):
    assert judge.main(["--template", "rules"]) == 1
    out = capsys.readouterr().out
    assert all(name in out for name in judge.TEMPLATE_NAMES)


# ---------- 裁判那一行 ----------


def test_judge_line_manual_without_key_suggests_key_command(project):
    line = judge.judge_line("manual", dry_run=False)
    assert line == "裁判：人工（没有 key；运行 rulemason key 配置后自动用 Jev 判断）"
    assert judge.JEV_MODEL not in line


def test_judge_line_manual_by_choice_and_jev(project, monkeypatch):
    monkeypatch.setenv("JUDGE_PROVIDER", "manual")
    assert judge.judge_line("manual", dry_run=False) == "裁判：人工（已指定人工）"
    assert judge.judge_line("jev", dry_run=True) == f"裁判：jev（dry-run，不发送），模型 {judge.JEV_MODEL}"


# ---------- 项目配置写错时的可读提示（judge-config-errors） ----------

@pytest.mark.parametrize(("rel", "text", "expected"), [
    ("openspec/judgments.yaml", "- id: a\n  target: design\n bad: x\n", "✗ openspec/judgments.yaml 不是合法的 YAML（第 3 行"),
    ("openspec/judgments.yaml", "- id: a\n- target: design\n", "✗ openspec/judgments.yaml 第 2 条不是带 id 的映射"),
    ("openspec/judgments.yaml", "- just-a-string\n", "✗ openspec/judgments.yaml 第 1 条不是带 id 的映射"),
    ("openspec/config.yaml", "context: a: b\n", "✗ openspec/config.yaml 不是合法的 YAML（第 1 行"),
])
def test_bad_config_gives_one_line_without_traceback(project, rel, text, expected):
    _write(project, rel, text)
    with pytest.raises(SystemExit) as exc:
        judge.cli(["--change", "x", "--lint-only"])
    assert str(exc.value.code).startswith(expected)


@pytest.mark.parametrize("text", ["- copy\n", "copy: {file: [\n"])
def test_bad_judge_yaml_with_copy(project, text):
    _write(project, "openspec/judge.yaml", text)
    with pytest.raises(SystemExit) as exc:
        judge.cli(["--copy", "--lint-only"])
    assert str(exc.value.code).startswith("✗ openspec/judge.yaml ")


def test_non_string_id_is_rejected(project):
    _write(project, "openspec/judgments.yaml", "- id: [a, b]\n")
    with pytest.raises(SystemExit) as exc:
        judge.cli(["--change", "x", "--lint-only"])
    assert str(exc.value.code) == "✗ openspec/judgments.yaml 第 1 条不是带 id 的映射"


def test_unreadable_file_gives_one_line(project):
    (project / "openspec/judgments.yaml").unlink()
    (project / "openspec/judgments.yaml").mkdir()                      # 路径是目录：读文件时抛 OSError
    with pytest.raises(SystemExit) as exc:
        judge.cli(["--change", "x", "--lint-only"])
    assert str(exc.value.code).startswith("✗ rulemason judge 失败：")


# ---------- 10. lint：决策须写否决理由 ----------

DECISIONS = """## Decisions

### 1. 用 A
理由。**否决：** B，太慢。

### 2. 用 C
理由。备选 D 需要额外服务。

### 3. 用 E
Alternative considered: F, rejected because it is heavier.
"""


def test_decisions_with_rejections_pass():
    assert judge.lint_design(DECISIONS + DESIGN_OK) == []


def test_decision_without_rejection_is_reported():
    bad = DECISIONS.replace("理由。备选 D 需要额外服务。", "只写了理由。") + DESIGN_OK
    assert judge.lint_design(bad) == ["决策缺否决理由：2. 用 C"]


def test_decisions_without_subsections_checked_as_one():
    assert judge.lint_design("## Decisions\n\n用 A，没有比较。\n" + DESIGN_OK) == ["决策缺否决理由：用 A，没有比较。"]
    assert judge.lint_design("## Decisions\n\n用 A；否决 B。\n" + DESIGN_OK) == []


def test_design_without_decisions_skips_this_check():
    assert "## Decisions" not in DESIGN_OK
    assert judge.lint_design(DESIGN_OK) == []


def test_keyword_in_title_does_not_count():
    md = "## Decisions\n\n### 1. 备选方案的缓存策略\n用 Redis。\n" + DESIGN_OK
    assert judge.lint_design(md) == ["决策缺否决理由：1. 备选方案的缓存策略"]


def test_empty_decisions_and_lead_text():
    assert judge.lint_design("## Decisions\n\n" + DESIGN_OK) == []
    md = "## Decisions\n\n下面各条都否决了别的做法。\n\n### 1. 用 A\n只写了理由。\n" + DESIGN_OK
    assert judge.lint_design(md) == ["决策缺否决理由：1. 用 A"]          # 引导文字不算进任何一条


def test_run_change_blocks_without_calling_model(project, capsys):
    _write(project, "openspec/changes/x/design.md", "## Decisions\n\n### 1. 用 A\n只写了理由。\n" + DESIGN_OK)

    class NoModel:
        def evaluate(self, *_args, **_kwargs):
            raise AssertionError("lint 命中后不应送模型")
    results = judge.run_change("x", judge.load_rules(), NoModel())
    assert results == ["block"]
    assert "决策缺否决理由：1. 用 A" in capsys.readouterr().out


# ---------- 直接改动说明（direct-edit-judgment） ----------

DIRECT_OK = """## 要做什么
给后台操作补审计日志。

## 改哪些文件
api/audit.py、api/tests/test_audit.py。

## 主规格与检索命中
读了 audit-log；检索「audit」命中其中一条 requirement。

## 判路与理由
主规格已写到审计，行为一致，判为「不改行为」。
"""


def test_lint_direct_names_missing_sections():
    assert judge.lint_direct(DIRECT_OK) == []
    problems = judge.lint_direct("## 要做什么\nx\n\n## 改哪些文件\ny\n")
    assert problems == ["缺少「主规格与检索命中」一段", "缺少「判路与理由」一段"]


def test_lint_direct_rejects_empty_sections():
    assert judge.lint_direct(DIRECT_OK.replace("给后台操作补审计日志。", "")) == ["「要做什么」一段是空的"]


def test_direct_block_threshold_zero_never_blocks(project):
    rule = _rules(project)["direct-route-respects-specs"]
    assert rule.thresholds.block == 0.0
    assert verdict(rule, 1.0, None) == ("review", "p=0.00")                      # 得分恰好 0：不拦，只 review


def test_direct_missing_sections_block_without_calling_model(project, tmp_path, capsys):
    note = tmp_path / "note.md"                                                 # 说明文件在项目之外
    note.write_text("## 要做什么\nx\n\n## 改哪些文件\ny\n", encoding="utf-8")

    class NoModel:
        def ask(self, *_args, **_kwargs):
            raise AssertionError("缺段时不应送模型")
    assert judge.run_direct(str(note), judge.load_rules(), NoModel()) == ["block", "block"]
    assert "缺少「主规格与检索命中」一段" in capsys.readouterr().out


def test_direct_complete_note_uses_only_direct_rules(project, tmp_path):
    _write(project, "openspec/judgments.yaml", PROJECT_RULE + """
- id: direct-no-second-entry
  target: direct
  enforces: L1/context
  type: noul
  question: 这次改动：新增商务咨询表单以外的数据提交入口
  expect: false
  thresholds: { pass: 0.7, block: 0.0 }
""")
    note = tmp_path / "note.md"
    note.write_text(DIRECT_OK, encoding="utf-8")
    asked = []

    class Fake:
        def ask(self, text, rules):
            asked.append([r.id for r in rules])
            return {r.id: (0.9, None) for r in rules}                           # 模型说「有」：expect false 的违规检查得分 0.1
    results = judge.run_direct(str(note), judge.load_rules(), Fake())
    assert asked == [["direct-route-respects-specs", "direct-no-second-entry"]]
    assert results == ["pass", "review", "review"]                                # 四段齐全 pass；两条 direct 规则 block 为 0，低分只 review


def test_direct_lint_only_needs_no_judge(project, tmp_path, capsys):
    note = tmp_path / "note.md"
    note.write_text(DIRECT_OK, encoding="utf-8")
    assert judge.main(["--direct", str(note), "--lint-only"]) == 0
    assert "四段齐全" in capsys.readouterr().out


def test_direct_missing_sections_exit_nonzero(project, tmp_path):
    note = tmp_path / "note.md"
    note.write_text("## 要做什么\nx\n", encoding="utf-8")
    assert judge.main(["--direct", str(note), "--lint-only"]) == 1


def test_direct_note_not_found_exits_with_one_line(project, tmp_path):
    with pytest.raises(OSError):
        judge.run_direct(str(tmp_path / "no-such.md"), judge.load_rules(), None)    # 命令行最外层把 OSError 转成一行说明


def test_direct_note_not_utf8_is_config_error(project, tmp_path):
    note = tmp_path / "note.md"
    note.write_bytes("## 要做什么\n补审计".encode("gbk"))
    with pytest.raises(judge.ConfigError, match="不是 UTF-8 编码"):
        judge.run_direct(str(note), judge.load_rules(), None)


def test_direct_dry_run_sends_only_the_note(project, tmp_path, capsys):
    note = tmp_path / "note.md"
    note.write_text(DIRECT_OK, encoding="utf-8")
    assert judge.main(["--direct", str(note), "--dry-run"]) == 0
    out = capsys.readouterr().out
    payload = json.loads(out[out.index("{"):out.rindex("}") + 1])
    assert payload["state"] == DIRECT_OK and list(payload["questions"]) == ["direct-route-respects-specs"]


def test_direct_with_change_adds_up_results(project, tmp_path, capsys):
    note = tmp_path / "note.md"
    note.write_text("## 要做什么\nx\n", encoding="utf-8")
    _write(project, "openspec/changes/x/proposal.md", "## Why\n无\n\n## Non-Goals\n无\n")
    assert judge.main(["--direct", str(note), "--change", "x", "--lint-only"]) == 1
    assert "合计：pass 0 / review 0 / block 3" in capsys.readouterr().out         # 说明缺三段，change 无 design 与 tasks 被跳过，不计违规

def test_change_does_not_use_direct_rules(project, capsys):
    _write(project, "openspec/changes/x/proposal.md", "## Why\n无\n\n## Non-Goals\n无\n")
    seen = []

    class Fake:
        def ask(self, text, rules):
            seen.append([r.id for r in rules])
            return {r.id: (1.0, None) for r in rules}
    judge.run_change("x", judge.load_rules(), Fake())
    assert seen == [["proposal-states-non-goals"]]                              # --change 时只有原来的通用规则参与

# ---------- Windows 中文版：git 按 UTF-8 读、key 含无效字符、路径分隔符（windows-followups） ----------

def test_changed_copy_reads_main_as_utf8_under_gbk(project, gbk_default):
    """git show main:<文件> 按 GBK 解码会失败，旧版本读不到就把整份文案当新增；按 UTF-8 只剩改过的一条。"""
    _write(project, "web/messages/zh.json", '{"a": "加载中", "b": "保存"}\n')
    _commit_all(project)
    _write(project, "web/messages/zh.json", '{"a": "加载中", "b": "保存草稿"}\n')
    assert judge.changed_copy("web/messages/zh.json", "json", None) == {"b": "保存草稿"}


def test_invalid_key_in_file_exits_with_one_line(project, tmp_path, monkeypatch, capsys):
    _user_env(tmp_path, monkeypatch, "TYPESAFE_API_KEY=\x16\n")
    _write(project, "openspec/changes/x/proposal.md", "## Why\n\n要做。\n")
    with pytest.raises(SystemExit) as exc:
        judge.main(["--change", "x"])
    message = str(exc.value.code)
    assert message == (f"✗ TYPESAFE_API_KEY（来自{judge.USER_ENV}）含控制字符 0x16（按 Ctrl+V 没有粘贴进去）："
                       "运行 rulemason key 重新输入，用右键或 Ctrl+Shift+V 粘贴")
    assert "Traceback" not in capsys.readouterr().err


def test_invalid_key_in_env_var_names_the_variable(project, monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "sk-ab cd")
    with pytest.raises(SystemExit) as exc:
        judge.Judge("jev")._jev()
    assert str(exc.value.code) == "✗ TYPESAFE_API_KEY（来自环境变量 TYPESAFE_API_KEY）含空白：请修正或删除环境变量 TYPESAFE_API_KEY"


def test_lint_only_ignores_invalid_key(project, tmp_path, monkeypatch, capsys):
    _user_env(tmp_path, monkeypatch, "TYPESAFE_API_KEY=\x16\n")
    _write(project, "openspec/changes/x/proposal.md", "## Why\n\n要做。\n")
    assert judge.main(["--change", "x", "--lint-only"]) == 0
    assert "## proposal.md" in capsys.readouterr().out                       # 照常输出正则检查结果


def test_spec_labels_use_forward_slashes(project):
    """specs 小标题各平台都用 /（Windows 上 str(Path) 会是反斜杠）。"""
    _write(project, "openspec/changes/x/specs/a/spec.md", "## ADDED Requirements\n")
    labels = [label for label, target, _ in judge.change_files("x") if target == "specs"]
    assert labels == ["specs/a/spec.md"]
