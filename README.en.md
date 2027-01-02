[![rulemason: AI-written code. Human-readable.](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/banner-en.gif)](https://rulemason.com/en/)

# rulemason

**AI-written code that reads like a person wrote it.**

[Website](https://rulemason.com/en/) · [中文](https://github.com/rulemason/rulemason/blob/main/README.md) · English · [Releases](https://github.com/rulemason/rulemason/releases)

The CLI output, generated rules and skill text are written in Chinese.

[![PyPI](https://img.shields.io/pypi/v/rulemason)](https://pypi.org/project/rulemason/)
[![CI](https://github.com/rulemason/rulemason/actions/workflows/ci.yml/badge.svg)](https://github.com/rulemason/rulemason/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.11-blue)](https://pypi.org/project/rulemason/)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](https://github.com/rulemason/rulemason/blob/main/LICENSE)

[Three steps](#three-steps) · [With and without](#with-and-without) · [How it works](#how-it-works) · [One real cleanup](#one-real-cleanup) · [FAQ](#faq)

Keep coding rules, post-edit checks and review steps in the repository. Claude Code, Cursor, Codex, OpenCode and Antigravity can share them. You choose the project constraints and test commands.

## Choose your task

Install with `uv tool install rulemason` or upgrade with `uv tool upgrade rulemason`. Run the terminal commands below from the project root.

| Task | Where to start | Next step |
| --- | --- | --- |
| Set up a project | Terminal · `rulemason init --plan` | Run `rulemason init`, choose tools and confirm the files. Then use `/rulemason` in your AI tool. |
| Check a project (read-only) | Terminal · `rulemason check` | Review the rules and entry points. In CI, read `next.code` from `rulemason check --json`. |
| Refresh copies | Terminal · `rulemason update --dry-run` | Review the plan, run `rulemason update`, then check again. |
| Clean up existing code | AI tool · `/rulemason cleanup` | Omit the module for a read-only diagnosis. Select a module, confirm the plan and commit the result yourself. |

### Read a cleanup report

Simplifying a test should leave the production count unchanged. Explore the [0.8.69 examples](https://rulemason.com/en/#cleanup). Check `productionUsable`, separate tests from production and compare only paired files when the file list changes. Only explicitly verified isolated Ruff results can carry over to a later commit. See [Advanced](#advanced) for the measurement procedure.

### What you get

Configured post-edit hooks check files by type. At handoff, the AI follows the project checkpoints to simplify changes, request an independent review and run lint and tests. Setup leaves commits and pushes to you.

## Three steps

You need [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer. Checkpoints that involve plans and code need [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`npm install -g @fission-ai/openspec@latest`). Without it, rulemason still installs the rules and lint setup; run `rulemason update` after OpenSpec is installed to fill in the checkpoints.

```bash
uv tool install rulemason    # 1. Once per machine
rulemason init               # 2. In the project root: pick your AI tools, read the plan, confirm, then write
```

This sets up the current directory. To set up another directory, run `rulemason init <project-root>`. A non-interactive terminal must pass both the tools and the confirmation: `rulemason init --tools claude,cursor --yes`. The tool ids are `opencode`, `claude`, `cursor`, `codex`, and `antigravity`.

```txt
/rulemason                   # 3. Once inside the AI tool: check the project summary, confirm the red lines and the command table
```

![rulemason init: pick tools, read the plan, confirm the write, then list the changed files and the next step](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r1-init.gif)

<!-- TODO R9: recording of /rulemason checking the project summary, red lines, and command table. -->

After that, develop as usual. On the OpenSpec path the AI runs the checkpoints from the rules, so you do not have to remember the commands:

```txt
/openspec-propose <name>         # write the plan (Claude Code, Cursor, OpenCode, Antigravity; Codex: $openspec-propose)
/openspec-apply-change <name>   # write the code, then simplify, review, lint, and test
/openspec-archive-change <name> # archive
```

`init` writes only the files in the plan. It does not commit or push. At the end it prints the `check` result, the files it changed, anything you still have to handle, and the next step.

<!-- TODO: measure the time from install to the first apply. Do not publish a duration until measured. -->

### Why I built it

I use AI to write code, plans, PRDs and copy. As projects grew, duplication and dead code made them harder to understand. I built rulemason to keep AI-written code concise, easy to follow and easier to debug.

## With and without

| | Without rulemason | With rulemason |
|---|---|---|
| Code keeps growing | Duplication, dead code, and extra abstraction accumulate | Each change is simplified, then handed to an independent reviewer |
| Where the rules live | Separate copies in `CLAUDE.md` and `AGENTS.md`, synced by hand | Maintained in one place; every tool reads the same read-only copy, committed with the project |
| The AI says it is done | You run lint, tests, and a line-by-line review yourself | Post-edit hooks catch issues right away; ruff, tests, and frontend lint run at the end, must-fix issues are fixed, then the review runs again |
| Before any code | Whether the plan is good is up to you | With judgment on, the plan is checked when it is written and again before code; a red line stops and waits for you |
| Someone edits a rule | Nobody notices | `rulemason check` exits non-zero, so CI can block it |
| An existing project | Lint is red and there is no place to start | Set a baseline first; later checkpoints fix only problems the new change introduces |
| Switching tools or accounts | The rules are rewritten | `rulemason init` adds the new tool; the rules and checkpoints come along |
| Secrets and live systems | Left to the AI | Reads go ahead; each write needs your approval; deletion is handed to a person; secrets stay out of the chat |

<!-- TODO R10: recording of adding a second tool with rulemason init. The rule copies should stay the same. -->

## How it works

Four layers of defense: keep soft guidance light, and remove memory from the checks that can be automated.

```mermaid
flowchart TB
  subgraph s0["Built-in rules (no context bloat)"]
    direction LR
    R1["5 resident rules<br/>nine writing rules · external ops & secrets<br/>Python / React guides · 3 copy tiers · coding caution · checkpoints"]
    R2["On-demand pointers<br/>plan rules · product-artifact caution<br/>prose hygiene (5 principles + 3 examples) · CJK typography"]
    R1 ~~~ R2
  end
  subgraph s1["1. Before writing: plan and judgment"]
    direction LR
    A["/openspec-propose<br/>write the plan"] --> B{"judge the plan<br/>Jev only with a key"}
    B -- format issue --> A
    B -- red line --> U["stop and ask you"]
    B -- pass --> C["/openspec-apply-change<br/>check again before code"]
    B -- no key --> N["format locally, rest manual<br/>--lint-only is format only"]
  end
  subgraph s2["2. While writing: post-edit hook (feed errors back to AI)"]
    direction LR
    H1[".py → ruff"] ~~~ H2[".ts / .tsx → eslint"] ~~~ H3[".md → CJK + prose (hint)"] --> H4["no full tests / no network"]
  end
  subgraph s3["3. Finishing: checkpoints and review (logic & edges)"]
    direction LR
    E["simplify"] --> F["independent review<br/>max 2 rounds"] --> G["ruff / frontend lint<br/>full tests"] --> H["UI copy judge<br/>Jev only with a key"] --> I["verification.md<br/>archive"]
  end
  subgraph s4["4. Commit / PR: Git / CI gate (cannot be bypassed)"]
    direction LR
    D1["rulemason check"] ~~~ D2["ruff / eslint"] ~~~ D3["pytest"] ~~~ D4["result-check"] --> D5["branch protection"]
  end
  s0 --> s1 --> s2 --> s3 --> s4
```

| Stage | What runs | Why it sits here |
|---|---|---|
| **1. Before writing (rules and plan)** | 5 resident rules (nine writing rules, language guides, coding caution, checkpoints, external ops and secrets) + on-demand pointers + plan judgment (format locally; Jev only with a key) | Keeps long docs out of pure coding sessions |
| **2. While writing (post-edit hook)** | All 5 tools call `rulemason hook`: `.py → ruff`, `.ts/.tsx → eslint`, `.md → cjk_typography + prose_hygiene (hint)` | Fast, low-noise checks fed back to the AI on the spot |
| **3. Finishing (checkpoints and review)** | Simplify + independent review (at most two rounds) + full tests + UI copy check + `verification.md` + archive | With nits gone, review focuses on logic, security, and edge cases |
| **4. Commit / PR (Git / CI gate)** | `rulemason check` + `ruff / eslint` + `pytest` + `result-check` + branch protection | Hooks improve experience; CI is the tool-agnostic backstop |

<!-- TODO R3: recording of /openspec-apply-change running simplify, review, ruff, and tests, plus verification.md. -->

- **Simplify.** Only duplication, dead code, extra abstraction, and overly complex logic in this change. Requirements, observable behavior, and APIs stay the same. On Claude Code this step uses its built-in `/simplify`.
- **Independent review.** The reviewer gets no files and no commands. It only sees the change and the plan it was given, and it reports on six points: requirements, correctness, security, code quality, tests, and whether the diff is clean. Must-fix issues, and comments that can be fixed safely inside the change, are fixed and reviewed again, for at most two rounds. If a must-fix issue is still there after that, the work stops and the remaining items are reported. You are not asked to review the code line by line.
- **Lint and tests.** Only problems introduced by this change are fixed. Problems that were already there are counted and left alone.
- **Judgment.** It runs after the plan is written and again before code, and it is optional. The plan is sent to Jev only when a key is set. The design-doc format check (a rejected alternative, a mitigation for each risk, and a rollback note) always runs locally and does not call Jev; `--lint-only` does only that part. With no key, Jev is not called, and the remaining rules are left for a person.
- **Copy check.** This runs when UI copy changed and judgment is enabled. Banned phrases and short labels are checked locally. Longer copy is sent to Jev only when a key is set. Without judgment it is skipped, and the report says the judgment layer is not installed (`判断层未装`). With no key, Jev is not called.
- **Small edits outside OpenSpec.** If the project has `openspec/`, the AI reads the main specs first. A change that would break a promised behavior stops and asks you. Anything else is edited directly, then ruff and tests run. Without OpenSpec there is no plan judgment; the edit is made and ruff and tests still run. Neither path simplifies, runs the independent review, or writes `verification.md`.

## Files it adds

All of these are committed with the project. Teammates, cloud agents, and CI can read them without installing rulemason.

| File | Role |
|---|---|
| `.rulemason/rules/` | Read-only copies of the rules the project actually uses (a Go project does not receive the Python or React rules) |
| `.rulemason/lint/` | Base ruff and ESLint rules; your config extends them |
| `.rulemason/result-check/` | Presets for copy and doc checks (written only the first time; your edits are not overwritten) |
| Post-edit hook configs | Merged for each selected tool to call `rulemason hook --stdin` or `--file` (see table below) |
| `AGENTS.md` | Project summary, red lines, command table, and the marked blocks that point at the rules |
| `CLAUDE.md` | Written when Claude Code is selected |
| `.claude/skills/rulemason/`, `.agents/skills/rulemason/` | The `/rulemason` skill. Cursor, Codex, OpenCode, and Antigravity share the `.agents/` copy |
| `opencode.jsonc` | Written when OpenCode is selected and the project has no OpenCode config yet; an existing config only gains the missing references |
| `ruff.toml` and other lint config | Created, or extended inside the config you already have |
| `openspec/config.yaml`, `openspec/specs/workflow-gates/spec.md` | With OpenSpec: plan-writing rules and the checkpoint spec |
| `.rulemason.yaml` | Selected tools, the rulemason version, the date the project was set up, and a checksum for each copy |

In `AGENTS.md` and `CLAUDE.md`, rulemason owns only the text between `<!-- rulemason:… -->` and `<!-- /rulemason:… -->`. Everything outside those markers is yours.

## Supported tools

| Tool | Where it reads the rules | `/rulemason` skill | Post-edit hook | OpenSpec commands |
|---|---|---|---|---|
| Claude Code | `CLAUDE.md` (which points at `AGENTS.md` and the rule copies) | `.claude/skills/rulemason/` | `.claude/settings.json` | `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change` |
| Cursor | `AGENTS.md` | `.agents/skills/rulemason/` | `.cursor/hooks.json` | `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change` |
| Codex | `AGENTS.md` | `.agents/skills/rulemason/` | `.codex/hooks.json` (approve once in `/hooks`) | `$openspec-propose`, `$openspec-apply-change`, `$openspec-archive-change` |
| OpenCode | `instructions` in `opencode.jsonc` | `.agents/skills/rulemason/` (if it is not in the `/` list, say “use the rulemason skill”) | `.opencode/plugins/rulemason-hook.ts` | `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change` |
| Antigravity | `AGENTS.md` | `.agents/skills/rulemason/` | `.agents/hooks.json` | `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change` |

`openspec init` generates these commands, and the filenames it writes win if a version differs. As of OpenSpec 2.0, Claude Code, Cursor, OpenCode, and Antigravity use the skill name, for example `/openspec-propose`. Codex uses `$` plus the skill name. The skills in this repo live in `.agents/skills/`; Claude Code reaches the same files through `.claude/skills/`.

## Designed so you can trust it

- **Look before it writes.** `init` and `remove` list the files first and write only after you confirm. `update` refreshes the copies and entry points it owns immediately. For your own files (ruff, ESLint, `openspec/config.yaml`, and the like), a missing setting is listed in a fill-in plan and written only after you confirm. `init` and `remove` accept `--plan`; `update` accepts `--dry-run`. Those flags only print the plan.
- **It does not commit or push.** The changes stay in the worktree for you to review.
- **It does not force your config.** If a ruff config sets `select`, extends a file outside the project, or the ESLint config is in a form it cannot read, it reports the file, the line, the original text, and what to change.
- **An existing project does not go red on day one.** Run `/rulemason` to set a baseline. Nothing is written until you confirm. ruff can auto-fix import sorting and unused imports. FastAPI and Typer parameter defaults, and normal script output, are declared in the config. Everything else is recorded per file as pre-existing. ESLint, per file, turns off only the base rules that file breaks, and writes a complexity cap only for files that exceed the global one. No rule is switched off globally, and the global cap is not raised. After that, checkpoints fix only problems the new change introduces. <!-- TODO R5: recording of an existing-project baseline. Do not publish problem counts until recorded. -->
- **CI can block it.** If a rule copy is edited, a tool entry point is missing, or lint does not extend the base rules, `rulemason check` exits non-zero. If the recorded version is older and the copy contents match, the exit code stays 0.

![After a rule copy is edited, rulemason check exits 1; after update it exits 0](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r4-check.gif)

- **Secrets stay out of the chat.** `rulemason key` reads the key in your own terminal, does not echo it, and does not put it in shell history. It is stored in `~/.config/rulemason/env` on this machine (mode 600 on POSIX) and is never committed. The environment variable `TYPESAFE_API_KEY` takes priority over that file.
- **You can remove it.** `rulemason remove --plan` shows what would be deleted and changes nothing; confirm to remove, and add `--yes` in a non-interactive shell. Generated copies, skills, marker blocks, and the hook entries rulemason added go away (your own hooks stay untouched; the OpenCode plugin is deleted only if unmodified). A copy you edited, so it no longer matches the recorded checksum, is kept and listed. The project summary, red lines, and command table stay in `AGENTS.md`. ruff and ESLint base files that are still referenced move to the project's `lint/` directory, and lint results stay the same.

![rulemason remove --plan lists the removal plan and leaves the worktree unchanged](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r6-remove-plan.gif)

## How to tell it is working

- When the AI reports completion, it writes the result of simplify, review, ruff, and tests, including what it skipped and why. An OpenSpec change also gets a `verification.md`.
- The review looks for unrelated edits, commented-out code, and debug output.
- Logic that appears a second time is extracted into a function. Parameters and functions nobody calls are not left behind.
- The first line of `rulemason check` is `日常巡检：一切一致`.

## One real cleanup

An assistant tidied the permissions module of an existing project, following RuleMason 0.8.29. `rulemason init` wrote the rule copies and entry points and left that module's business code unchanged. No AI coding CLI was available, so there is no two-group generation comparison on the same task.

The same reviewer check was written twice. After the cleanup it lives in one function, and both call sites use it. The file now opens with a line that says what the module is for.

Behavior tests: 4 lock tests were added on the untouched module, and 16 passed; the same 16 passed after the cleanup. Tests that do not touch a database: 101 passed. The full run was 101 passed and 145 skipped. The skipped tests need a local Postgres, which was not started. `ruff check` reported 0 issues before and after. `access.py` went from 120 lines to 130. The extra lines are not a quality improvement.

The motion image is an 82-second contrast animation, not a screen recording. The link opens the full MP4 in the repo.

![The same check was written twice; after the cleanup it lives in one function](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-before-after.png)

[![82-second contrast animation, not a screen recording](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-contrast.gif)](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-contrast.mp4)

![Recorded results: behavior tests 16 to 16, 101 passed without a database, 101 passed and 145 skipped overall, ruff at 0, lines 120 to 130](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-verification.png)

## Optional: judge plans and copy with Jev

Everything above works with no account. To have “does this plan break a written rule?” checked as well, turn on judgment. The Jev model from TypeSafe scores a plan, UI copy, and the note for a direct edit as pass / review / block. Saving a key does not turn judgment on by itself.

1. The project must be in git and have at least 3 archived OpenSpec changes. The “判断” line of `rulemason check` says what is still missing.
2. Run `rulemason key` in your own terminal (request a key at https://typesafe.ai/). You can also set `TYPESAFE_API_KEY` yourself.
3. In the AI tool, run `/rulemason` and say you want judgment enabled. It drafts the judgment rules, and you confirm them one by one.

You can check format without a key. `rulemason judge --change <name> --lint-only` checks the design doc only (a rejected alternative for each decision, a mitigation for each risk, and a rollback note). It does not use the network.

![judge --lint-only reports 3 design-doc format issues, then passes after the rejected alternative, risk mitigation, and rollback note are added](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r7-judge.gif)

## FAQ

<details>
<summary><strong>How is this different from writing AGENTS.md or CLAUDE.md myself?</strong></summary>

A hand-written rule file is a prompt. The AI might follow it, and it might not, and nobody notices if it is edited. rulemason adds three things: the rules are maintained in one place and every tool reads the same copy; finished code goes through a fixed set of checkpoints; `rulemason check` can fail CI when a copy is edited or an entry point is missing. Your own text still lives outside the markers.

</details>

<details>
<summary><strong>How does it relate to OpenSpec?</strong></summary>

OpenSpec is how a plan is written and carried out step by step. rulemason is which rules to follow while writing, and which checkpoints to pass when the writing is done. rulemason adds the plan-writing rules to `openspec/config.yaml` and attaches the checkpoints to apply and archive. Without OpenSpec, you get the rules and lint setup only.

</details>

<details>
<summary><strong>Does it conflict with workflow plugins such as superpowers or get-shit-done (GSD)?</strong></summary>

They focus on different things. Those plugins mainly tell the AI how to plan and carry out a task. rulemason mainly says what the code and docs should look like, and how to check them after they are written. The rules are committed with the project, so CI can check them.

<!-- TODO: try installing rulemason together with superpowers and with GSD. Do not claim they coexist until that is done. -->

</details>

<details>
<summary><strong>Will it damage my project?</strong></summary>

`init` writes only the files in the plan, and it does not commit or push. Lint config it cannot rewrite is reported, not forced. To look first, run `rulemason init --plan`. To leave, run `rulemason remove --plan` and read what would be deleted.

</details>

<details>
<summary><strong>Does it need a network? Does it cost money?</strong></summary>

The rules, the checkpoints, `check`, `hook`, `result-check`, and `judge --lint-only` all run on your machine. Only Jev judgment calls TypeSafe over the network, and the key comes from https://typesafe.ai/. Pricing is whatever that site says at the time.

</details>

<details>
<summary><strong>Can I use it if I do not read Chinese?</strong></summary>

The command-line output, the generated rules, and the skill are written in Chinese. This page is the English version of the [Chinese README](https://github.com/rulemason/rulemason/blob/main/README.md). The output you see while using it is still Chinese.

</details>

<details>
<summary><strong>Can it file a software copyright or a patent for me?</strong></summary>

No, and it does not guarantee that any application will be approved. What it can do is keep the code concise, the structure clear, and the comments in place, with a check record for each change. Those make the filing materials easier to prepare.

</details>

## Common commands

| When | Command |
|---|---|
| Preview setup | `rulemason init --plan` |
| Preview an update | `rulemason update --dry-run` |
| Read check results in CI | `rulemason check --json` |
| First time in a project, or to add or remove AI tools | `rulemason init` |
| After an upgrade, to fill in missing config, or to restore an edited copy | `rulemason update` |
| See the current state and the next step; also for CI | `rulemason check` |
| Inside the AI tool: fill in the summary, red lines, and command table, or enable judgment | `/rulemason` |
| Diagnose leftovers in the whole repo, or clean one module | `/rulemason cleanup` |
| Configure the key once, when you enable judgment | `rulemason key` |
| Judge one plan by hand | `rulemason judge --change <name>` |
| Fast post-edit check for one file (used by tool hooks or Git hooks) | `rulemason hook --file <file>` |
| Check a piece of text, a Markdown file, or a structured record | `rulemason result-check --file <doc.md> --preset hint` |
| Compare strict spec checks before and after an archive (optional) | `rulemason archive-check --help` |
| Stop using it in this project | `rulemason remove` |

## Advanced

<details>
<summary><strong>Compare strict spec checks</strong></summary>

In an isolated project, set `OUT` to a private directory outside the project. Run `rulemason archive-check --save "$OUT/before.json"` with a fresh filename. After a separate experiment in that same copy, use `rulemason archive-check --compare "$OUT/before.json"`. Both commands run the local OpenSpec validator. They never archive changes or run the project health check. Tested with OpenSpec 2.0.0 and JSON report 1.0 including project root and totals.

For known OpenSpec 2.0.0 length warnings, the command reads parsed requirements with local `openspec show`. A unique name within a spec identifies the requirement even if its position changes. The report distinguishes unchanged, longer and shorter text that still exceeds the limit, with lengths in UTF-16 units. Duplicate names, same-length rewrites and missing evidence remain uncertain. Renaming may show one new and one disappeared warning.

Other diagnostics and version 1 baselines still use spec, location, severity, message and count. Matching diagnostics in changed files remain uncertain. Version 2 adds hashes of the name and text, length and name uniqueness for long requirements. Keep diagnostic text and hashes private and use only trusted baselines.

Exit 0 means the current strict check passed. Exit 1 still means stop, even for existing issues. Save mode can still record the failed check. Exit 2 means the inputs, tool or coverage were unreliable. The normal archive sequence and its stop conditions still apply.

</details>

<details>
<summary><strong>CI</strong></summary>

The read-only CI audit compares test commands and their scope. Collection and version queries do not count as test runs. Filtered runs cannot establish full coverage. It recognizes `python -m pytest`, `uv run pytest -rs`, and the existing `make test` alias.

Ruff file lists, settings queries and help, including `rulemason check --help`, do not count as checks. Review changes to rule selection, exclusions or configuration. Output formatting and `rulemason check --json` preserve coverage.

The audit prefers the table under the command heading and accepts a standalone legacy table. It ignores fenced examples and HTML comments. Conflicting rows retain identifiable commands and prompt a review.

The CI test environment finding locates `PYTEST_ADDOPTS` without printing its value. Job settings override workflow settings and step settings override both. An empty string clears inherited options. Collection alone does not run tests. Review filters, expressions and nonempty inline assignments manually.

For checks piped into other commands, the audit considers workflow, job and step shell settings and direct pipefail switches. Verify dynamic settings manually. Direct echo or printf fallbacks are flagged without exposing their arguments.

The audit separates events and target branches or tags. Review complex filters manually. A separate notice locates jobs or steps allowing failure, direct `|| true` fallbacks, and Ruff’s `--exit-zero`. Check the actual workflow and branch protection to determine the effect on merging.

Run your project's lint, tests, and `rulemason check` together in GitHub Actions, and mark the job as required before merge. Read the version directly from the `rulemason:` line in `.rulemason.yaml` so you do not have to edit the workflow after `rulemason update`, and CI does not fail just because someone upgraded their own machine. If that recorded version is older and the copy contents match, the exit code is still 0.

```yaml
- uses: astral-sh/setup-uv@v7
- run: uv run ruff check .
- run: uv run pytest
- run: uv tool install "rulemason==$(sed -n 's/^rulemason: *//p' .rulemason.yaml)"
- run: rulemason check
```

![After a rule copy is edited, rulemason check exits 1; after update it exits 0](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r4-check.gif)

<!-- TODO R4-ci: screenshot of a pull request whose rulemason check is red after a rule copy is edited. -->

</details>

<details>
<summary><strong>Upgrade</strong></summary>

```bash
uv tool upgrade rulemason   # upgrade the rulemason program on this machine: once per machine
rulemason update            # refresh the copies committed in the project: once per project
```

One person runs `rulemason update` and commits. Everyone else pulls and only upgrades their own machine. Copies and entry points that rulemason owns are refreshed immediately. Your own files (ruff, ESLint, `openspec/config.yaml`, and the like) get a fill-in plan when something is missing, and that plan is written only after you confirm. In a non-interactive shell, add `--yes`.

</details>

<details>
<summary><strong>Existing projects: baseline and cleanup</strong></summary>

After setup, run `/rulemason` in the AI tool. Nothing is written until you confirm. ruff can auto-fix import sorting and unused imports. FastAPI and Typer parameter defaults, and normal script output, are declared in the config. Everything else is recorded per file as pre-existing. ESLint, per file, turns off only the base rules that file breaks, and writes a complexity cap only for files that exceed the global one. No rule is switched off globally, and the global cap is not raised. After that, checkpoints fix only new problems.

To clear what remains, run `/rulemason cleanup`. With no module name it only diagnoses and changes nothing. It lists the modules still to do, and the last line is either the next cleanup command or the paths to commit first. With a module name it cleans just that module: it lists the plan first, and you can accept only some of it. You commit the result. Title the commit `refactor(cleanup): <module>` and the next diagnosis treats that module as done.

Record `steps` before taking the first snapshot. For intermediate steps, use `stepRequired` to specify a subset, for example `{"1":["scenario:empty"]}`. Omitted steps require all checks. Only records from the current step count toward that step. Later files can remain pending. Final acceptance still uses `finalRequired`.

Inspect reviews for paths, reasons and blocking. Blocking items affect the current recommendation. Check the rest before closing. Known metadata, licenses and common lockfiles appear under metadata. Links are listed without reading their targets. Unknown executable entry points appear in executables. Supported executable sources still use the language checks. Unknown languages and ambiguous templates remain visible for review.

After confirming non-production use, repeat `--non-production file` for individual scanned paths and rerun. Supported regular source files cannot be excluded this way. Review missing files or differences between worktree and index modes first. Confirmations appear in confirmed for this invocation only. Pass the same flags when closing. Production overrides confirmation and test classification. The optional tests and production path arrays on both sides of comparison.json use the same priority for duplication comparisons and snapshots.

To check the order, run `node "<skill directory>/cleanup-report.mjs" queue [modules…]` from a trusted repository root. Pass non-overlapping relative paths or omit them to group by top-level directory or file. Override test detection with `--tests path` or `--production path`. Use `--include-tests` for requested tests. Pass `--low module` only after sampling. At finish, `--after path` excludes the completed scope for this run and ignores low ratings. Path options are repeatable.

Explicit production paths override test paths. Inspect `testData`, `resources`, `configuration` and `unsupported` separately. Review unsupported production languages first and check configuration, templates and extensionless files before finishing. HTML with no script or only simple external references appears in `noInline`. The probe never follows links. Use `--frontend` for simple inline scripts. Ambiguous tags and parse errors remain gaps.

The script reads Git and the working tree. Local Ruff checks Python and respects project exemptions for ARG, ERA, BLE, S110 and T201 counts. Only enable `--frontend` in a trusted environment to load local ESLint for JS and TS variants. See `softGaps` for missing soft metrics. With all else equal, modules with unknown line counts follow those with known counts. Check `gaps`, `uncertain` and production coverage. Review other file types, duplication and samples separately. Missing counts are `null`. A positive partial count sets `lowerBound`. Passing `.` alone is equivalent to omitting modules. For each scope, `coverage` counts scanned files, generated copies, supported files and unsupported files. When the queue returns `next.code` of `review`, use the path and reason to check the scope, history or missing measurements before rerunning. Otherwise use `next.code` to plan cleanup (`cleanup`), review pending paths (`commit`) or finish (`none`). The script never installs tools, commits changes or saves a queue.

Each Ruff call in the cleanup queue and incremental review has a 10-second limit. Timeouts stop the process and flag missing measurements. A soft metric timeout preserves measured complexity.

**Check complexity coverage**

Run `node "<skill directory>/cleanup-report.mjs" stats <base> <paths…> --complexity <external directory>`. Use a separate directory per tool. Save both raw zero-threshold outputs as before.json and after.json, with complexity.json as follows.

```json
{
  "schema": 1,
  "before": {"tool":"eslint","population":"production","version":"10.17.0","probeMax":0,"limit":15,"root":"/old","files":["lib/a.js"],"exit":1,"sha256":"<SHA-256>"},
  "after": {"tool":"eslint","population":"production","version":"10.17.0","probeMax":0,"limit":15,"root":"/new","files":["lib/a.js"],"exit":0,"sha256":"<SHA-256>"}
}
```

Supply the actual absolute roots, versions, exit codes, expected repository-relative files and lowercase SHA-256 hex digests of the original bytes. ESLint coverage comes from filePath. For Ruff set tool to ruff and limit to 10. Also save raw `ruff check --isolated --show-files -- <files…>` output for each side as before.txt and after.txt, with its digest in showSha256. Check stderr. For no input, skip execution and use empty arrays, empty Ruff listings and exit 0.

For production cleanup set `"population":"production"` on both sides of complexity.json. Use the same tests and production path arrays as the queue. Explicit production takes precedence and generated copies are excluded. For a separate test breakdown use `"population":"with-tests"`. Inspect files and over under groups.production and groups.tests. An empty group has a null count. Keep the same classification on both sides and include all eligible targets regardless of queue progress.

An omitted population or all selects every file of the language without overrides. Each over count describes that side only. For production claims require productionUsable and use only the production group.

When file lists differ, verify both snapshots first. Inspect common and renamed under comparison. A rename requires unique identical content on both sides, unchanged file mode, group and function readings. Compare only the paired group counts. Inspect added and removed files and their counts separately. Do not subtract the raw totals. A single empty side permits a file inventory only. Concurrent additions or removals outside the selection in the same language can make a rename uncertain. Resolve any paths in review before claiming improvement. Duplication still requires identical production lists for a delta.

Inspect measurement and gaps. Only measured results are comparable. Other states are not_applicable (empty), failed (tool failure) and unverified (missing evidence or inconsistent settings). The six legacy arguments still replay records without verifying coverage.

**Check which code the results describe**

Save each snapshot in the measuring worktree immediately after saving the raw output and the corresponding side of the record. Use a separate external directory per metric. Never reconstruct a past snapshot from today's files.

```sh
node "$skill/cleanup-report.mjs" metric-snapshot "$base" before complexity "$dir" src > "$dir/before.snapshot.json"
node "$skill/cleanup-report.mjs" metric-snapshot "$base" after complexity "$dir" src > "$dir/after.snapshot.json"
node "$skill/cleanup-report.mjs" stats "$base" src --complexity "$dir"
```

Set skill to the skill directory, base to the fixed starting commit ID and dir to the evidence directory. Run the first command before changes and the second afterwards. For duplication use duplicates in both snapshots and compare with `duplicates "$dir" --base "$base" src`. Supply the same ordered repository paths. Before files must match the base commit. The complexity root must match the physical worktree root at capture time. After files cover the current HEAD and regular worktree targets including non-ignored untracked files. The tool determines the relevant languages. Duplication also filters for production files.

Only cite a current improvement when usable is true. Check binding for matched, unbound (missing or incomparable) or stale. Use changed and reasons to rerun affected measurements. Tables and delta remain available for historical inspection. Snapshots check file content, modes and records. They cannot prove execution or detect coordinated tampering.

**Optional two-step Ruff capture**

From the repository root, use an absolute path to a trusted native Ruff binary and the full baseline commit ID. Create a separate directory outside the repository (outside). Run the first line before editing and set beforeDir to the returned directory. After editing, run the second line and set pairDir to its returned directory. Verify with the last line.

```sh
node "$skill/cleanup-report.mjs" capture-ruff --verify-ruff "$ruffBin" "$base" before "$outside" src
node "$skill/cleanup-report.mjs" capture-ruff --verify-ruff "$ruffBin" "$base" after "$beforeDir" src
node "$skill/cleanup-report.mjs" stats --verify-ruff "$ruffBin" "$base" src --complexity "$pairDir"
```

Both calls default to production. Use the same `--with-tests`, `--tests <path>` or `--production <path>` options on both sides. The limit is 10. Empty lists skip scanning and provide no measured zero. Each call creates a new subdirectory. Ignore incomplete directories on failure. Each Ruff subprocess has a 10-second timeout and a 64 MiB buffer. Avoid edits and checkouts during capture. The manual workflow below remains available.

**Optional isolated Ruff verification across commits**

Use a trusted native Ruff executable. Set ruffBin to its absolute path. Use the same version on both sides. List every target in the order recorded in files. Save each command’s stdout and check stderr, exit codes and digests.

```sh
"$ruffBin" check --isolated --no-cache --show-files -- src/a.py
"$ruffBin" check --isolated --no-cache --ignore-noqa --select C901 --config lint.mccabe.max-complexity=0 --output-format json -- src/a.py
```

Insert `--verify-ruff "$ruffBin"` directly after metric-snapshot on both sides and after stats, before the fixed "$base". Capture repeats the version check and both commands with a 10-second timeout each. Keep the targets stable during capture. Isolation ignores project Ruff settings. Verification reads the executable digest, snapshots, raw output and current targets. It never runs commands from evidence.

Capture before at the base commit. The after commit must lie on a history path from the base to current HEAD. Inspect binding.revalidated for the previous and current commits and still check usable. Inspect differences for added, removed, content and mode changes. Remeasure after a commit change for older evidence, mismatched tools or flags, duplication and frontend results. Staging and draft checks remain separate.

**Review a removal candidate**

Run `node "$skill/cleanup-report.mjs" references src/util.py helper` at the repository root. Supply a relative file and an ASCII identifier (letters, digits and underscores, no leading digit). Repeat `--tests checks` or `--production tests/service` to classify paths. Production takes precedence. Save head and args and repeat after changing commits.

Check entryPoints for matching script entries in the root pyproject.toml. The localNames list separates calls with a local definition in another Python module from external hits. Simple standalone JavaScript calls can appear in sameFile. Treat these as text clues and verify the binding.

Read sameFile and external for production call hints, tests for test references, declarations for definitions and review for other hits. Keep both retain and review items pending human checks. Inspect argument evaluation, exceptions and outside paths before requesting deletion approval.

The search covers Git text at HEAD. Names, comments and strings can mislead. Check aliases, multiline calls, dynamic registration, public contracts, bare methods, binary files, uncommitted work and external consumers separately.

**Preview cleanup delivery**

Prepare the external plan, runs, snapshots and final/draft.json as for draft. Set evidence to their directory. The first command requires no metrics. The second checks staged content against the original complexity evidence. Omit `--index` for the working tree. Only isolated Ruff verification needs `--verify-ruff`.

```sh
node "$skill/cleanup-report.mjs" delivery src "$evidence"
node "$skill/cleanup-report.mjs" delivery --verify-ruff "$ruffBin" src "$evidence" --complexity "$pairDir" --index
```

Read outsideImpact.changed (listed and touched), planned (listed only) and unconfirmed (blocks delivery). Sources can overlap. committed compares the base with HEAD, staged compares HEAD with the index, unstaged compares the index with the worktree, and untracked covers new untracked paths. Use target for the delivery destination.

Add optional notes to baseline/plan.json, e.g. `"outsideNotes":{"lib/query.py":{"module":"lib","reason":"adjust caller","preserve":"query order and exceptions","pending":"check retries"}}`. Missing notes appear as null. Confirm paths in outside separately and review the actual behavior.

Deliver only when ready is true. Read paired counts in metrics.summary and the tool, threshold and policy in metrics.basis. Production and tests stay separate. Missing groups are unknown. Additions, removals and renames appear in metrics.changes. For stale metrics, target differences or failed final checks, inspect gaps, binding.rerun and metrics.retest. Preview is read-only by default. If the project requires commitlint, add `--commitlint` to either command only after trusting the local tool and project configuration. This runs local code with the complete draft on stdin. A missing, skipped or failed check blocks delivery. Nothing is installed or committed automatically. If tracked files use external Git filters, preview stops before computing differences.

**Verify duplication results**

From the repository root run `node "<skill directory>/cleanup-report.mjs" duplicates <external evidence directory>`. This offline reader never invokes detectors. Follow cleanup.md and retain each original jscpd-report.json or Pylint JSON stdout as `before.json` or `after.json`. Keep these files private as they may contain source. Save `comparison.json` alongside them. This example has a baseline only.

```json
{
  "schema": 1,
  "before": {
    "status": "measured", "tool": "jscpd", "version": "5.4.2",
    "params": {"minLines": 5, "minTokens": 50},
    "files": ["src/a.py", "src/b.py"], "tests": ["tests"],
    "context": "default", "complete": true, "exit": 0, "sha256": "<SHA-256>"
  },
  "after": {"status": "not_run", "reason": "offline"},
  "manual": []
}
```

Replace the placeholder with the lowercase SHA-256 hex digest of the original bytes. Use the same fields for a measured after run. List the nonempty production inputs as repository-relative paths in files and optional test paths in tests. Confirm full coverage and check for tool errors before setting complete to true. Identify the effective configuration in context. For not_run or failed, supply a reason.

jscpd 5.4.2 requires exit 0. The report sums lines per pair, so overlaps can count twice. For Pylint use `"tool":"pylint","version":"4.1.3","params":{"minSimilarityLines":5}`, Python files only and `--output-format=json`. Exit 8 requires only R0801 findings. Exit 0 requires no findings. The unit is groups.

Check each status and reason even on a successful read. Unverifiable records are incomplete. Only comparable measured results yield a delta (after minus before). Otherwise delta is null. Treat counts as lower bounds and list manual observations separately. Digests bind bytes but cannot prove execution, full input coverage or the declared settings.

<!-- TODO R5: recording of an existing-project baseline. Do not publish problem counts until recorded. -->

</details>

<details>
<summary><strong>Chinese typography and stock phrases (result-check)</strong></summary>

`rulemason result-check` checks a plain-text or Markdown file (`--file <doc.md>`) or an existing structured record (`--record <record.json>`). The result is deterministic and does not call a model.

- `--preset hint` / `--preset strict` (also `prose-hygiene.hint` / `prose-hygiene.strict`) checks stock phrases, such as a closing `希望对你有帮助`. The default hint only warns. strict exits non-zero on a hit.
- `--preset product-artifact.hint` / `product-artifact.strict` checks that a PRD or requirements doc has sections such as “non-goals” and “acceptance criteria”. It checks structure only. It does not prove the requirements are right.
- `--preset verification-walkthrough.hint` / `verification-walkthrough.strict` checks that a walkthrough has sections such as an observable expectation and a list of gaps. A heading does not mean the product was tested.
- To check Chinese typography, write your own requirements with `type: cjk_typography`: a space between Han characters and Latin letters, no fullwidth digits, no stacked punctuation, and the rest of the rules.

Save the redacted example as `record.json`. Run `rulemason result-check --record record.json --preset verification-evidence` for Markdown or add `--json` for individual results. This built-in preset requires no project seed. It checks consistency without executing commands or authenticating evidence.

```json
{"schema":1,"scope":"base..HEAD","required":["tests"],
 "checks":[{"id":"tests","status":"passed","evidence":"pytest 8 passed"}],
 "before":{"count":1,"failures":[{"id":"test_empty","reason":"expected 1, got 0","rerun":"passed","evidence":"pytest -k test_empty 1 passed"}]}}
```

Checks listed in `required` must pass with evidence. Give a `reason` for `failed`, `not_run`, `not_applicable` and `no_changes`. Include redacted `retry` instructions for `not_run`. Set `before` to null if tests did not precede the change. Otherwise list each initial cause, rerun status (`passed`, `failed` or `not_run`) and evidence. Exit 0 indicates consistent evidence, 1 means missing evidence, failure or no execution, and 2 indicates invalid input or duplicate IDs within a list.

JSON adds `outcome` (`passed`, `failed`, `incomplete`, `no_changes` for an empty comparison, or `invalid`). Only `passed` exits 0. The `counts` field separates unverified passes and missing required checks, excluding pre-change reruns. The `retry` list includes skipped checks and reruns. Inspect it even on success for optional skips.

For archive inspection, add `review` to both `required` and `checks` with the actual review evidence. Save the redacted **input** as `verification.json` beside the required `verification.md`. Both `tests` and `review` need evidence of passing. Malformed records and `--json` output used as input are flagged. Without this optional file, inspection only checks for mentions of review and tests. Findings leave the exit code and next step unchanged.

For a new capability, write at least 50 characters of prose under `## Purpose` in its delta spec. Placeholders, comments and fenced examples do not count. Existing capabilities need no repeated purpose.

Before moving any change, run `rulemason archive-check --preflight change-a change-b` from the project root with the entire batch. Stop on missing evidence (1) or invalid input (2). This read-only check covers tasks and reports. Markdown alone only shows mentions of tests and review. Keep strict validation after each archive.

For structured records, add a top-level `"change":"change-a"` matching the parent directory. Require both `tests` and `review` with evidence of passing. Inspect one record with `rulemason result-check --record openspec/changes/change-a/verification.json --preset archive-evidence --json`. Use the relative path above from the project root. The record and directory components of the supplied path must not be symbolic links. After archiving, the full directory name still matches. Only under `openspec/changes/archive/` can one valid date prefix be omitted. Legacy archives without `change` carry an identity warning and still need passing test and review evidence. Leave the original files intact.

`init` and `update` do not scan the whole repo or change the exit code of `check`. They do merge post-edit hooks for your selected tools so edits to `.md` / `.mdx` run `rulemason hook` automatically (CJK typography strict, prose hygiene hint by default). Existing hook entries are preserved, and malformed JSON is never overwritten. Add `--help` for the full scope and the exit codes: 0 is a pass (warnings allowed), 1 is a failure or an item that could not be judged, 2 is bad input.

![result-check flags a stock closing line and Chinese typography, then passes after the text is fixed](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r8-result-check.gif)

</details>

<details>
<summary><strong>Several projects in one folder</strong></summary>

Run `rulemason init` in each project. Do not set up the folder itself. If that folder has no recognized language and contains other repositories, `init` and `check` print an extra hint. To change several projects in one session, open the AI tool in the main project and attach the others. The checkpoints then run once per project, using the files that were changed. Claude Code does not read an attached directory's `CLAUDE.md` unless you set:

```bash
cd products/app
CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1 claude --add-dir ../api
```

</details>

<details>
<summary><strong>For AI tools and scripts</strong></summary>

```bash
rulemason check --json                # structured result; next.code is a stable action code; same exit code
rulemason init --plan --json          # list the setup plan only: no writes, no questions, no openspec init
rulemason update --dry-run --json     # list the upgrade and fill-in plan only
```

`--json` cannot be passed to `init` or `update` on its own. Without `--plan` or `--dry-run` it errors and writes nothing. `/rulemason` reads `check --json`.

Project code can import the engine: `from rulemason.judge import load_rules, verdict_or_pending`.

</details>

<details>
<summary><strong>More judgment commands</strong></summary>

```bash
rulemason judge --change <name> --dry-run     # print the request that would be sent
rulemason judge --copy                        # review new or edited UI copy (needs openspec/judge.yaml)
rulemason judge --direct note.md              # review a note for an edit made outside OpenSpec
rulemason judge --template judgments          # print a template used to enable judgment
```

`--template` also accepts `judge` and `judge_cases`. The shared rule `direct-route-respects-specs` currently returns review only and does not block. Judgment connects directly to TypeSafe. If that direct connection is refused because of the region (HTTP 451) and this machine already has a proxy, it retries through the proxy and says so. It does not go looking for a proxy. Linux and WSL only see variables such as `HTTPS_PROXY`. macOS and Windows also see the system proxy.

</details>

## When something is wrong

Run `rulemason check` and follow the first line. The lines below are the real output, in Chinese:

| First line of `check` | Why | What to do |
|---|---|---|
| `接入：运行 rulemason update` | A copy or marker was edited, an entry point is missing, or config is incomplete | Run `rulemason update`. To change a rule, change it in the rulemason repo and release a new version |
| `接入：修改 .gitignore，放行 skills/rulemason/（副本要随项目提交）` | `.gitignore` ignores a tool directory, so the copy cannot be committed | Allow only `skills/rulemason/`. Put the explanation on its own line; git does not support end-of-line comments |
| `接入：运行 rulemason init` | This directory is not set up | Run `rulemason init` in the directory you want |
| `接入：手动修改 <文件>（rulemason update 改不了）：…` | The lint config uses a form rulemason will not decide for you | Follow the file, line, and instructions under “接入 lint 继承”, then run `rulemason check` |
| `接入：先修正 .rulemason.yaml` | The manifest cannot be read | Fix it as the message says, or delete it and run `rulemason init` again |
| `补项目信息：在 AI 工具中运行 /rulemason` | The summary, red lines, or command table still need confirmation | Run `/rulemason` in the AI tool |
| `日常巡检：先升级本机 rulemason` | The version recorded in the project is newer than the local install | Run `uv tool upgrade rulemason`, or install the recorded version |
| `日常巡检：一切一致；版本号落后（…），副本内容相同` | Only the recorded version is older; the copy contents match | Keep using it. Run `rulemason update` when you want the record refreshed. The exit code is still 0 |

## Contributing

A change to the shared rules affects every project that uses them. Open an OpenSpec change in this repo, verify it in the projects it affects, release a new version, then run `rulemason update` in each project.

```bash
git config core.hooksPath .githooks   # enable the pre-commit hook that blocks machine-local paths (once per clone)
uv sync
uv run ruff check .
uv run pytest
```

## License

[Apache-2.0](https://github.com/rulemason/rulemason/blob/main/LICENSE). Copyright notices are in [NOTICE](https://github.com/rulemason/rulemason/blob/main/NOTICE).
