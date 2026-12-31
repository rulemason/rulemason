// 按当前仓库的提交树与最终差异输出清理证据，不写工作区、索引或进度文件。
import { spawnSync } from "node:child_process";
import { existsSync, lstatSync, readdirSync, readFileSync, realpathSync } from "node:fs";
import { isAbsolute, join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

function runGit(args, allowed = [0]) {
  const result = spawnSync("git", ["--no-optional-locks", "-c", "core.fsmonitor=false", ...args], {
    maxBuffer: 64 * 1024 * 1024, env: { ...process.env, GIT_NO_LAZY_FETCH: "1" },
  });
  if (result.error) throw result.error;
  if (!allowed.includes(result.status)) throw new Error(result.stderr.toString().trim() || "Git 取数失败");
  return result;
}

function git(...args) {
  return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(runGit(args).stdout);
}

function fields(...args) {
  const data = git(...args);
  if (!data) return [];
  if (!data.endsWith("\0")) throw new Error("Git 记录截断");
  return data.slice(0, -1).split("\0");
}

function valid(path) {
  return typeof path === "string" && !path.includes("\0") && !/^(?:[a-z]:|\\)/iu.test(path)
    && path.split("/").every(part => part && part !== "." && part !== "..");
}

function covers(parent, path) {
  return parent === "." || path === parent || path.startsWith(parent + "/");
}

function ancestor(a, b) {
  // 没有共同祖先时也返回 1，不能据此让一条记录覆盖另一条。
  return runGit(["merge-base", "--is-ancestor", a, b], [0, 1]).status === 0;
}

function deferred(body, target, tree) {
  const result = [];
  const lines = body.split(/\r?\n/u);
  for (const [index, line] of lines.entries()) {
    if (!/^\s*Cleanup-Deferred\b/iu.test(line)) continue;
    if (!line.startsWith("Cleanup-Deferred:")) throw new Error("暂缓标记格式错误");
    let raw = line.slice("Cleanup-Deferred:".length).trim();
    if (raw === "[") {
      const [path, reason] = lines.slice(index + 1, index + 3);
      if (!/^  "[^\n]*",$/u.test(path) || !/^  "[^\n]*"\]$/u.test(reason)) {
        throw new Error("暂缓记录续行错误");
      }
      raw += path + reason;
    }
    const pair = JSON.parse(raw);
    if (!Array.isArray(pair) || pair.length !== 2 || !valid(pair[0])
        || pair[0] === target || !covers(target, pair[0]) || !tree.has(pair[0])
        || typeof pair[1] !== "string" || !pair[1].trim()) {
      throw new Error("暂缓路径或理由无效");
    }
    result.push(pair);
  }
  return result;
}

function cleanupRecord(commit, target, body, step) {
  const entry = { commit, target, step };
  if (!valid(target)) return { ...entry, error: "标题路径无效" };
  const rows = fields("ls-tree", "-rtz", "--full-tree", commit, "--", ":(literal)" + target);
  const tree = new Map(rows.map(row => [row.slice(row.indexOf("\t") + 1), row.split(" ", 2)[1]]));
  if (!tree.has(target)) return { ...entry, error: "标题路径在提交树中不存在" };
  try {
    return { ...entry, tree, exceptions: step ? [] : deferred(body, target, tree) };
  } catch (error) {
    return { ...entry, tree, error: "暂缓记录损坏或越界：" + error.message };
  }
}

function records(head) {
  const log = fields("log", "--no-show-signature", "--no-notes", "-z", "--format=%H%x00%s%x00%b",
    "--fixed-strings", "--grep=refactor(cleanup", head);
  if (log.length % 3) throw new Error("提交历史格式错误");
  const result = [];
  for (let i = 0; i < log.length; i += 3) {
    const [commit, title, body] = log.slice(i, i + 3);
    const step = /^refactor\(cleanup-step\): (.+) 第 [1-9]\d* 步$/u.exec(title);
    const done = /^refactor\(cleanup\): (.+)$/u.exec(title);
    if (step || done) result.push(cleanupRecord(commit, (step || done)[1], body, Boolean(step)));
  }
  return result;
}

function relevant(entry, path) {
  if (entry.tree) return covers(entry.target, path) && entry.tree.has(path) && entry.tree.get(path) !== "tree";
  // 旧标题可能在目录名后加了说明。只对可能受影响的路径保留疑问。
  return path.split("/").some((_, i, parts) => entry.target.startsWith(parts.slice(0, i + 1).join("/") + " "));
}

function classify(path, entries, precedes, shallow) {
  // 1. 每个路径独立裁决，后来的有效完成记录只替代自己的祖先。
  const matches = entries.filter(e => relevant(e, path));
  const done = matches.filter(e => !e.step && !e.error);
  const latest = matches.filter(e => !done.some(other => e !== other && precedes(e.commit, other.commit)));
  const steps = latest.filter(e => e.step).map(e => e.commit);
  const evidence = latest.filter(e => !e.step).map(e => ({
    commit: e.commit,
    reasons: (e.exceptions || []).filter(([dir]) => covers(dir, path)).map(([, reason]) => reason),
  }));

  // 2. 未裁决的并行分歧和证据损坏均不能排除候选。
  const decisions = new Set(evidence.map(e => JSON.stringify(e.reasons)));
  let status = "未完成";
  if (shallow || decisions.size > 1 || latest.some(e => e.error)) status = "待确认";
  else if (steps.length) status = "分阶段进行中";
  else if (evidence.length) status = evidence[0].reasons.length ? "已收尾，有暂缓" : "已完成";
  return { path, status, steps, records: evidence, notice: steps.length ? "可能漏了完成标记" : undefined };
}

function summarize(target, paths) {
  const values = new Set(paths.filter(row => covers(target, row.path)).map(row => row.status));
  const order = ["待确认", "未完成", "分阶段进行中", "已收尾，有暂缓", "已完成"];
  return { target, status: order.find(value => values.has(value)) || "待确认" };
}

function history(head, scope, additional = []) {
  const entries = records(head);
  const gaps = entries.filter(e => e.error).map(e => ({ commit: e.commit, target: e.target, error: e.error }));
  const shallow = git("rev-parse", "--is-shallow-repository").trim() === "true";
  if (shallow) gaps.push({ error: "浅克隆，历史不完整" });
  const candidates = fields("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--",
    ...scope.map(s => ":(literal)" + s));
  const cache = new Map();
  function precedes(a, b) {
    const key = a + ":" + b;
    if (!cache.has(key)) cache.set(key, ancestor(a, b));
    return cache.get(key);
  }
  const paths = [...new Set([...candidates, ...additional])].sort().map(path => classify(path, entries, precedes, shallow));
  for (const item of scope) {
    if (!paths.some(row => covers(item, row.path))) gaps.push({ target: item, error: "范围无候选" });
  }
  return { head, scope, summaries: scope.map(target => summarize(target, paths)), paths, gaps };
}

function diff(...refs) {
  const data = fields("diff", "--no-ext-diff", "--no-textconv", "--name-status", "-z", "-M", ...refs, "--");
  const rows = [];
  for (let i = 0; i < data.length;) {
    const status = data[i++][0];
    const from = status === "R" ? data[i++] : undefined;
    const path = data[i++];
    if (!path || !"ADMRT".includes(status)) throw new Error("差异不完整或存在未合并文件");
    rows.push({ path, status: status === "T" ? "M" : status, from });
  }
  return rows;
}

function complexity(args, gaps) {
  if (!args.length) {
    gaps.push("未提供复杂度证据");
    return null;
  }
  const script = fileURLToPath(new URL("./complexity-report.mjs", import.meta.url));
  if (args.length !== 6 || !["ruff", "eslint"].includes(args[0])) throw new Error("需要两侧的复杂度参数");
  const result = spawnSync(process.execPath, [script, ...args], { encoding: "utf8", maxBuffer: 32 * 1024 * 1024 });
  if (result.status === 0) return result.stdout;
  gaps.push("复杂度未测：" + (result.stderr || result.error?.message || "报告失败"));
  return null;
}

function layer(name, rows) {
  const paths = new Map();
  for (const row of rows) {
    paths.set(row.path, row.from || row.path);
    if (row.from) paths.set(row.from, row.from);
  }
  return { name, paths };
}

function sourcesOf(names, layers) {
  // 从工作区往原始起点追溯，暂存改名前的文件可能在上一阶段已经提交。
  const aliases = new Set(names);
  const sources = [];
  for (const { name, paths } of layers) {
    const touched = [...aliases].filter(path => paths.has(path));
    if (touched.length) sources.unshift(name);
    for (const path of touched) aliases.add(paths.get(path));
  }
  return sources;
}

function statistics(head, ref, scope, metrics) {
  // 1. 最终差异决定计数，各阶段的差异只标明来源。
  const base = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").trim();
  if (!ancestor(base, head)) throw new Error("基线不是当前提交的祖先");
  const tracked = new Map(diff(base).map(row => [row.path, row]));
  const untracked = new Set(fields("ls-files", "--others", "--exclude-standard", "-z"));
  const layers = [
    layer("未暂存", diff()), layer("暂存", diff("--cached", head)), layer("已提交", diff(base, head)),
  ];
  const renamed = new Set([...tracked.values()].map(row => row.from).filter(Boolean));
  const gaps = [];
  for (const path of untracked) {
    if (!scope.some(dir => covers(dir, path))) continue;
    if (tracked.has(path) || renamed.has(path) || path.endsWith("/")) {
      throw new Error("未跟踪路径与原路径重叠或包含嵌套仓库：" + path);
    }
    tracked.set(path, { path, status: "A" });
  }

  // 2. 先识别跨目录改名，再按两端过滤范围。
  const counts = { A: 0, M: 0, D: 0, R: 0 };
  const files = [];
  for (const row of tracked.values()) {
    const names = [row.path, row.from].filter(Boolean);
    if (!scope.some(dir => names.some(path => covers(dir, path)))) continue;
    counts[row.status]++;
    const sources = sourcesOf(names, layers);
    if (untracked.has(row.path)) sources.push("未跟踪");
    files.push({ ...row, sources });
  }
  return { base, head, scope, counts, files, complexity: complexity(metrics, gaps), gaps };
}

const groups = ["scenario", "observation", "mutation"];

function present(value) {
  if (typeof value !== "string") return false;
  const text = value.replace(/[\p{Cc}\p{Cf}]/gu, "").trim();
  return text !== "" && text !== "未存档";
}

function cleanLine(value) {
  return present(value) && value === value.trim() && !/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u.test(value);
}

function containsDirectory(parent, child) {
  const path = relative(parent, child);
  return !isAbsolute(path) && path !== ".." && !path.startsWith(".." + sep);
}

function evidenceRoot(directory) {
  const root = realpathSync(directory);
  const repo = realpathSync(".");
  if (lstatSync(directory).isSymbolicLink() || containsDirectory(repo, root) || containsDirectory(root, repo)) {
    throw new Error("请使用独立的仓库外证据目录");
  }
  return root;
}

// JSON.parse 默认只留下最后一个同名字段。按对象核对键，防止后写的状态覆盖失败。
function parseRecord(data) {
  const value = JSON.parse(data);
  const stack = [];
  for (const [token, key, colon] of data.matchAll(/[{}]|("(?:[^"\\]|\\.)*")(\s*:)?/gu)) {
    if (token === "{") stack.push(new Set());
    else if (token === "}") stack.pop();
    else if (colon) {
      const name = JSON.parse(key);
      if (stack.at(-1).has(name)) throw new Error("字段重复");
      stack.at(-1).add(name);
    }
  }
  return value;
}

function readEvidence(root, file) {
  if (!valid(file) || file.includes("\\")) throw new Error("无效证据路径");
  const path = join(root, file);
  if (realpathSync(path) !== path || !lstatSync(path).isFile()) throw new Error("证据需要普通文件");
  const data = new TextDecoder("utf-8", { fatal: true }).decode(readFileSync(path));
  try {
    const row = parseRecord(data);
    if (row?.schema !== 1) throw new Error();
    return row;
  } catch {
    throw new Error(file + " 格式错误，需要 schema 1 的 JSON");
  }
}

function checkIds(ids) {
  if (!Array.isArray(ids) || new Set(ids).size !== ids.length
      || !ids.every(id => cleanLine(id) && /^(scenario|observation|mutation):\S+$/u.test(id))) {
    throw new Error("证据标识无效或重复");
  }
}

function loadPlan(root) {
  const plan = readEvidence(root, "baseline/plan.json");
  checkIds(plan.required);
  if (!cleanLine(plan.base) || !/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/u.test(plan.base)
      || !cleanLine(plan.scope) || !valid(plan.scope) || !plan.required.length
      || !Array.isArray(plan.runs) || !plan.runs.length) throw new Error("计划缺少有效起点、范围或清单");
  const files = new Set();
  for (const { file, command } of plan.runs) {
    if (!cleanLine(file) || !/^(step [1-9]\d*|final)\/[^/\\]+\.json$/u.test(file)
        || files.has(file) || !cleanLine(command)) throw new Error("运行路径或命令无效、重复");
    files.add(file);
  }
  return plan;
}

function loadRun(root, plan, { file, command }, gaps) {
  let run;
  try {
    run = readEvidence(root, file);
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    gaps.push(file + " 未存档");
    return [];
  }
  if (run.base !== plan.base || run.scope !== plan.scope || run.command !== command
      || !Array.isArray(run.checks)) throw new Error(file + " 与计划不符");
  if (!run.checks.length) gaps.push(file + " 无检查记录");
  checkIds(run.checks.map(row => row.id));
  return run.checks.map(({ id, status, evidence, reason, retry }) => {
    if (!["passed", "failed", "not_run"].includes(status)) throw new Error(file + " 检查状态无效");
    const verified = status === "not_run" ? present(reason) && present(retry)
      : present(evidence) && (status !== "failed" || present(reason));
    if (!verified) gaps.push(file + " " + id + " 依据未存档");
    return { id, file, command, status, evidence, reason, retry, verified };
  });
}

function summarizeRuns(group, items, incomplete) {
  const rows = items.filter(row => row.id.startsWith(group + ":"));
  const unavailable = incomplete || !rows.length;
  const counts = { planned: rows.length, executed: unavailable ? null : rows.length,
    repeats: unavailable ? null : rows.reduce((n, row) => n + row.executions - 1, 0) };
  if (group === "mutation") {
    counts.captured = unavailable ? null : rows.filter(row => row.passed).length;
    counts.missed = unavailable ? null : rows.length - counts.captured;
  }
  return counts;
}

function evidence(head, root, plan = loadPlan(root)) {
  const stats = statistics(head, plan.base, [plan.scope], []);
  const gaps = [];
  if (stats.base !== plan.base) throw new Error("起点必须是提交对象全号");
  const byId = new Map(plan.required.map(id => [id, []]));
  for (const entry of plan.runs) {
    for (const row of loadRun(root, plan, entry, gaps)) {
      if (byId.has(row.id)) byId.get(row.id).push(row);
      else gaps.push(row.file + " 计划外标识 " + row.id);
    }
  }

  // 缺证影响计数可信度。已证实的失败仍是一次执行，单独影响结论。
  const items = [];
  for (const [id, sources] of byId) {
    const actual = sources.filter(row => row.status !== "not_run");
    if (!actual.length) gaps.push(id + " 未执行或未存档");
    const states = new Set(actual.map(row => row.status));
    items.push({ id, sources, executions: actual.length, conflict: states.size > 1,
      passed: states.size === 1 && states.has("passed") && actual.every(row => row.verified) });
  }
  const counts = Object.fromEntries(groups.map(group => [group, summarizeRuns(group, items, gaps.length > 0)]));
  for (const item of items) {
    if (item.conflict) gaps.push(item.id + " 复跑结果冲突");
    else if (item.sources.some(row => row.status === "failed")) gaps.push(item.id + " 失败");
  }
  return { complete: !gaps.length, gaps, counts, items, stats };
}

function pendingPaths(head, plan, gaps) {
  const scope = plan.scope;
  const untracked = fields("ls-files", "--others", "--exclude-standard", "-z");
  const names = rows => rows.flatMap(row => row.from ? [row.from, row.path] : [row.path]);
  const pending = new Set([...names(diff(head)), ...untracked]);
  if (![...pending].some(path => covers(scope, path))) gaps.push("范围内没有待提交实改，不补空提交");
  const touched = new Set([...names(diff(plan.base)), ...pending, ...names(diff("--cached", head))]);
  const outside = [...touched].filter(path => !covers(scope, path)).sort();
  if (!Array.isArray(plan.outside) || !plan.outside.every(path => cleanLine(path) && valid(path)
      && !covers(scope, path))) gaps.push("计划需要逐文件列出范围外路径");
  else for (const path of outside) {
    if (!plan.outside.includes(path)) gaps.push("范围外路径未确认 " + path);
  }
  const tree = new Set([...fields("ls-files", "--cached", "-z"), ...untracked]);
  for (const path of fields("ls-files", "--deleted", "-z")) tree.delete(path);
  return { outside, tree };
}

function checkStage(head, plan, request, gaps) {
  const { step } = request;
  if (!Number.isSafeInteger(step) || !Number.isSafeInteger(plan.steps) || step < 1 || step > plan.steps) {
    gaps.push("计划步数或当前步无效");
    return;
  }
  const titles = fields("log", "--no-show-signature", "--no-notes", "--reverse", "-z", "--format=%s",
    plan.base + ".." + head);
  const prefix = "refactor(cleanup-step): " + plan.scope + " 第 ";
  const stages = titles.filter(title => title.startsWith(prefix));
  if (stages.length !== step - 1 || stages.some((title, i) => title !== prefix + (i + 1) + " 步")) {
    gaps.push("阶段提交与计划不一致");
  }
  if (titles.includes("refactor(cleanup): " + plan.scope)) gaps.push("已有完成记录，请核实起点");
}

function draftDeferrals(head, request, paths, files, gaps) {
  const { scope, resolved } = request;
  const renamed = new Map(files.filter(row => row.from).map(row => [row.from, row.path]));
  const prior = history(head, [scope], [...renamed.keys()]);
  const current = [...paths.tree].filter(path => covers(scope, path));
  if (!current.length || prior.paths.some(row => row.status === "待确认")) gaps.push("范围为空或历史有疑问");
  const outstanding = new Map();
  for (const row of prior.paths) {
    const reasons = row.records[0]?.reasons || [];
    if (reasons.length && renamed.has(row.path)) {
      const next = renamed.get(row.path);
      if (!reasons.every(reason => request.deferred.some(pair => pair?.[0] === next && pair[1] === reason))) {
        gaps.push("改名暂缓项需要确认原理由 " + row.path);
      }
    }
    if (!paths.tree.has(row.path)) continue;
    if (reasons.length) outstanding.set(row.path, reasons);
  }
  for (const path of resolved) {
    if (!outstanding.has(path) || !files.some(file => file.path === path)) gaps.push("解除暂缓缺少对应历史或实改");
    outstanding.delete(path);
  }
  const pairs = [];
  for (const [path, reasons] of outstanding) {
    for (const reason of reasons) pairs.push([path, reason]);
  }
  for (const pair of request.deferred) {
    if (!Array.isArray(pair) || pair.length !== 2 || !pair.every(cleanLine)
        || !valid(pair[0]) || pair[0] === scope || !covers(scope, pair[0])
        || !current.some(path => covers(pair[0], path))) {
      gaps.push("暂缓路径或理由无效");
      continue;
    }
    if (resolved.some(path => covers(pair[0], path))) gaps.push("解除和暂缓相互矛盾");
    if (!pairs.some(([path, reason]) => path === pair[0] && reason === pair[1])) pairs.push(pair);
  }
  return pairs;
}

function renderDeferred(pair, width) {
  const single = "Cleanup-Deferred: " + JSON.stringify(pair);
  return single.length <= width ? single
    : "Cleanup-Deferred: [\n  " + JSON.stringify(pair[0]) + ",\n  " + JSON.stringify(pair[1]) + "]";
}

function draftMessage(report, plan, request, pairs, width) {
  const { step, scope } = request;
  const final = step === plan.steps;
  const title = final ? "refactor(cleanup): " + scope : "refactor(cleanup-step): " + scope + " 第 " + step + " 步";
  const { scenario, observation, mutation } = report.counts;
  const lines = [title, "", "范围内新增 " + report.stats.counts.A + " 个文件"];
  if (scenario.planned) lines.push("场景 " + scenario.executed);
  if (observation.planned) lines.push("观测项 " + observation.executed);
  if (mutation.planned) lines.push("植入 " + mutation.executed + "，捕获 " + mutation.captured);
  if (final && pairs.length) lines.push("", ...pairs.map(pair => renderDeferred(pair, width)));
  return lines.join("\n");
}

function hasLint() {
  const files = readdirSync(".");
  if (files.some(name => /^(?:\.commitlintrc(?:\.|$)|commitlint\.config\.)/u.test(name))) return true;
  if (!files.includes("package.json")) return false;
  if (!lstatSync("package.json").isFile()) throw new Error("项目配置不是普通文件");
  const data = new TextDecoder("utf-8", { fatal: true }).decode(readFileSync("package.json"));
  const pkg = parseRecord(data);
  if (!pkg || typeof pkg !== "object" || Array.isArray(pkg)) throw new Error("项目配置格式错误");
  return Object.hasOwn(pkg, "commitlint");
}

function checkLint(message, enabled, gaps) {
  try {
    if (!hasLint() && !enabled) return;
  } catch {
    gaps.push("无法安全读取项目配置，未执行 commitlint");
    return;
  }
  if (!enabled) {
    gaps.push("项目配置了 commitlint，确认信任后显式使用 --commitlint");
    return;
  }
  const binary = join(process.cwd(), "node_modules", ".bin", "commitlint");
  // Windows 的 .cmd 需要命令解释器，直接用当前 Node 启动本地 CLI。
  const entry = join(process.cwd(), "node_modules", "@commitlint", "cli", "cli.js");
  const options = { input: message + "\n", timeout: 15000, maxBuffer: 1024 * 1024 };
  const useNode = process.platform === "win32" || !existsSync(binary);
  if (useNode && !existsSync(entry)) {
    gaps.push("未找到本地 commitlint");
    return;
  }
  const result = useNode ? spawnSync(process.execPath, [entry], options) : spawnSync(binary, [], options);
  if (result.error) gaps.push("本地 commitlint 无法运行 " + result.error.code);
  else if (result.status !== 0) gaps.push("commitlint 未通过，请按项目配置核对完整原文");
}

function draft(head, scope, root, lint) {
  const plan = loadPlan(root);
  const request = readEvidence(root, "final/draft.json");
  const report = evidence(head, root, plan);
  const gaps = [...report.gaps];
  const width = plan.width ?? 100;
  if (!Number.isSafeInteger(width) || width < 1) gaps.push("行宽无效");
  if (request.scope !== scope || plan.scope !== scope || request.base !== plan.base || request.head !== head) {
    gaps.push("范围、起点或当前提交不符");
  }
  if (!Array.isArray(request.deferred) || !Array.isArray(request.resolved)) {
    gaps.push("缺少暂缓或解除清单");
  }
  checkStage(head, plan, request, gaps);
  const paths = pendingPaths(head, plan, gaps);
  const blocked = { ready: false, message: null, outside: paths.outside, gaps, report };
  if (gaps.length) return blocked;
  const pairs = draftDeferrals(head, request, paths, report.stats.files, gaps);
  if (gaps.length) return blocked;
  const message = draftMessage(report, plan, request, pairs, width);
  const tree = { has: dir => [...paths.tree].some(path => covers(dir, path)) };
  const expected = request.step === plan.steps ? pairs : [];
  if (JSON.stringify(deferred(message, scope, tree)) !== JSON.stringify(expected)) gaps.push("暂缓记录回读不符");
  if (message.split("\n").some(line => line.length > width)) gaps.push("单行超限，保留原文");
  checkLint(message, lint, gaps);
  return { ...blocked, ready: !gaps.length, message };
}

function main([mode, ...args]) {
  if (git("rev-parse", "--show-prefix") !== "\n") throw new Error("请在仓库根运行");
  const head = git("rev-parse", "--verify", "HEAD").trim();
  if (mode === "evidence" && args.length === 1) return evidence(head, evidenceRoot(args[0]));
  if (mode === "draft" && (args.length === 2 || (args.length === 3 && args[2] === "--commitlint"))) {
    return draft(head, args[0], evidenceRoot(args[1]), args.length === 3);
  }
  const ref = mode === "stats" ? args.shift() : null;
  const marker = args.indexOf("--complexity");
  const metrics = marker < 0 ? [] : args.splice(marker).slice(1);
  if (!args.length || !args.every(path => path === "." || valid(path))) throw new Error("需要仓库相对路径");
  if (mode === "history" && marker < 0) return history(head, args);
  if (mode === "stats" && ref) return statistics(head, ref, args, metrics);
  throw new Error("用法：draft <范围> <证据目录> [--commitlint]、evidence <证据目录>、history <路径...> 或 stats <基线提交> <路径...> [--complexity <已有报告参数>]");
}

try {
  const result = main(process.argv.slice(2));
  if (result.ready === false) process.exitCode = 1;
  process.stdout.write(JSON.stringify(result, null, 2) + "\n");
} catch (error) {
  process.stderr.write("无法核验：" + error.message + "\n");
  process.exitCode = 1;
}
