// 按当前仓库的提交树与最终差异输出清理证据，不写工作区、索引或进度文件。
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { existsSync, lstatSync, mkdtempSync, readdirSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { isAbsolute, join, relative, sep } from "node:path";
import { parseArgs } from "node:util";

function runGit(args, allowed = [0], input) {
  const result = spawnSync("git", ["--no-optional-locks", "-c", "core.fsmonitor=false", ...args], {
    input, maxBuffer: 64 * 1024 * 1024, env: { ...process.env, GIT_NO_LAZY_FETCH: "1" },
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

// 指标只核对该工具在指定范围内的目标，声明清单不能反过来决定扫描范围。
function metricTargets(scope, run) {
  if (!scope.length || !scope.every(dir => dir === "." || validModule(dir))) throw new InvalidEvidence("指标范围无效");
  if (["eslint", "ruff"].includes(run.tool)) return metricFiles(run, scope);
  const { files, ...options } = productionList(run);
  const accepts = path => fileGroup(path, options) === "supported" && !testFile(path, options)
    && (run.tool !== "pylint" || path.endsWith(".py"));
  return { files, accepts };
}

function metricTree(base, selected) {
  const files = new Map();
  for (const row of fields("ls-tree", "-r", "-z", base)) {
    const split = row.indexOf("\t");
    const path = row.slice(split + 1);
    if (!selected(path)) continue;
    const [mode, type, oid] = row.slice(0, split).split(" ");
    if (type !== "blob" || !["100644", "100755"].includes(mode)) throw new InvalidEvidence(path + " 基线不是普通文件");
    files.set(path, { path, mode, oid });
  }
  return files;
}

function metricState({ base, head, scope }, run, side) {
  const { files, accepts } = metricTargets(scope, run);
  const selected = path => scope.some(dir => covers(dir, path)) && accepts(path);
  const entries = side === "before" ? metricTree(base, selected)
    : snapshotWorktree(snapshotIndex(selected), selected, []);
  const missing = files.filter(path => !entries.has(path));
  const expected = new Set(files);
  const extra = [...entries.keys()].filter(path => !expected.has(path));
  const record = { schema: 1, side, base, head: side === "before" ? base : head,
    scope, input: digest(run), files: [...entries.values()] };
  return { record, entries, changed: [...missing, ...extra] };
}

function metricContext(head, ref, scope) {
  const base = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").trim();
  if (!ancestor(base, head)) throw new Error("基线不是当前提交的祖先");
  return { head, base, scope };
}

// 只有显式指定的本机程序能参与采集。证据里的路径和参数绝不用于启动进程。
function ruffDigest(binary) {
  const stat = lstatSync(binary);
  if (!stat.isFile() || !(stat.mode & 0o111)) throw new InvalidEvidence("请指定可信 Ruff 可执行文件");
  return byteDigest(readFileSync(binary));
}

function ruffProfile(binary, run, record) {
  const sha256 = ruffDigest(binary);
  const args = ["check", "--isolated", "--no-cache"];
  return { sha256, version: run.version, snapshot: digest(record),
    show: [...args, "--show-files", "--"],
    args: [...args, "--ignore-noqa", "--select", "C901", "--config", "lint.mccabe.max-complexity=0",
      "--output-format", "json", "--"] };
}

function executeRuff(binary, args, allowed) {
  const result = spawnSync(binary, args, {
    maxBuffer: 64 * 1024 * 1024, timeout: 10_000, killSignal: "SIGKILL", stdio: ["ignore", "pipe", "pipe"],
  });
  if (result.error || !allowed.includes(result.status) || result.stderr.length) {
    throw new Error("隔离 Ruff 执行失败或超时");
  }
  return result;
}

function collectRuff(binary, profile, paths) {
  const version = executeRuff(binary, ["--version"], [0]).stdout.toString().trim().split(/\s+/u)[1];
  if (!paths.length) return { version, listing: Buffer.alloc(0), raw: Buffer.from("[]"), exit: 0 };
  const listing = executeRuff(binary, [...profile.show, ...paths], [0]).stdout;
  const { stdout: raw, status: exit } = executeRuff(binary, [...profile.args, ...paths], [0, 1]);
  return { version, listing, raw, exit };
}

function verifyRuff(binary, run, record) {
  if (run.tool !== "ruff" || !record.files.length) throw new Error("隔离重验只用于非空 Ruff 清单");
  const profile = ruffProfile(binary, run, record);
  const result = collectRuff(binary, profile, run.files.map(file => join(run.root, file)));
  if (result.version !== run.version) throw new Error("Ruff 版本不符");
  if (byteDigest(result.listing) !== run.showSha256 || result.exit !== run.exit || byteDigest(result.raw) !== run.sha256) {
    throw new Error("隔离 Ruff 原始输出与记录不同");
  }
  return profile;
}

function saveCapture(directory, file, bytes) {
  writeFileSync(join(directory, file), bytes, { flag: "wx", mode: 0o600 });
}

function baselineSnapshot(binary, context, run) {
  const { record, changed } = metricState(context, run, "before");
  if (changed.length) throw new Error("目标清单不符");
  if (run.files.length) record.isolatedRuff = ruffProfile(binary, run, record);
  return record;
}

function copyBaseline(root, directory, binary, context, run, engine) {
  const { before } = readEvidence(root, "complexity.json");
  if (before.tool !== "ruff" || before.root !== run.root || before.limit !== run.limit
      || digest(metricPolicy(before)) !== digest(metricPolicy(run))) throw new Error("改前范围或工具不符");
  const expected = baselineSnapshot(binary, context, before);
  if (digest(readEvidence(root, "before.snapshot.json")) !== digest(expected)) throw new Error("改前快照不符");
  for (const file of ["before.json", "before.txt"]) saveCapture(directory, file, evidenceBytes(root, file));
  const measured = measurementSide(directory, "before", before, context.scope, engine);
  if (measured.status === "failed") throw new Error("改前工具失败");
  saveCapture(directory, "before.snapshot.json", JSON.stringify(expected));
  return before;
}

async function captureRuff(head, [ref, side, parent, ...args], binary) {
  // 1. 固定可信程序、完整提交与显式范围。
  if (!binary || !["before", "after"].includes(side) || !parent) {
    throw new Error("用法：capture-ruff --verify-ruff <程序> <基线> <before|after> <外部目录> <路径…>");
  }
  const list = { type: "string", multiple: true };
  const { positionals, values } = parseArgs({ args, allowPositionals: true, options: {
    "with-tests": { type: "boolean" }, tests: list, production: list,
  } });
  const context = metricContext(head, ref, positionals);
  if (context.base !== ref) throw new Error("需要完整基线提交号");
  const root = evidenceRoot(parent);
  const run = { tool: "ruff", root: realpathSync("."), limit: 10, probeMax: 0, files: [],
    population: values["with-tests"] ? "with-tests" : "production", ...scopeOptions(values) };
  // 2. 从当前目标生成清单，核对基线及已有证据。
  const first = metricState(context, run, "after");
  if (side === "before") metricBaseline(context, run, first);
  run.files = [...first.entries.keys()].sort();
  const profile = ruffProfile(binary, run, first.record);
  const engine = await import("./complexity-report.mjs");
  const directory = mkdtempSync(join(root, "ruff-"));
  const meta = { schema: 1 };
  if (side === "after") meta.before = copyBaseline(root, directory, binary, context, run, engine);
  // 3. 采集并回读原始输出，核对采集前后的目标。
  const { version, raw, listing, exit } = collectRuff(binary, profile, run.files.map(file => join(run.root, file)));
  if (meta.before && meta.before.version !== version) throw new Error("两侧 Ruff 版本不同");
  Object.assign(run, { version, exit, sha256: byteDigest(raw), showSha256: byteDigest(listing) });
  saveCapture(directory, side + ".json", raw);
  saveCapture(directory, side + ".txt", listing);
  const { status } = measurementSide(directory, side, run, context.scope, engine);
  const current = metricState(context, run, "after");
  if (digest(current.record.files) !== digest(first.record.files) || git("rev-parse", "--verify", "HEAD").trim() !== head
      || ruffDigest(binary) !== profile.sha256) throw new Error("采集期间目标或程序变化");
  const record = side === "before" ? metricBaseline(context, run, current) : current.record;
  if (run.files.length) record.isolatedRuff = { ...profile, version, snapshot: digest(record) };
  // 4. 最后写清单，避免把未完成的目录当作证据包。
  saveCapture(directory, side + ".snapshot.json", JSON.stringify(record));
  saveCapture(directory, "complexity.json", JSON.stringify({ ...meta, [side]: run }));
  return { directory, side, status, files: run.files.length };
}

function metricBaseline(context, run, current) {
  const baseline = metricState(context, run, "before");
  const changed = changedPaths(baseline.entries, current.entries);
  if (context.base !== context.head) changed.unshift("head 不符，请在基线提交的工作区采集");
  if (changed.length) throw new Error("改前工作区与基线不符：" + changed.join("、"));
  return baseline.record;
}

function captureMetric(head, [ref, side, kind, directory, ...scope], binary) {
  if (!["before", "after"].includes(side) || !["complexity", "duplicates"].includes(kind)) {
    throw new Error("用法：metric-snapshot <基线> <before|after> <complexity|duplicates> <证据目录> <路径…>");
  }
  const context = metricContext(head, ref, scope);
  const root = evidenceRoot(directory);
  const run = readEvidence(root, kind === "complexity" ? "complexity.json" : "comparison.json")[side];
  const tools = kind === "complexity" ? ["ruff", "eslint"] : Object.keys(detectors);
  if (!tools.includes(run?.tool)) throw new Error("工具与指标不匹配");
  if (kind === "complexity" && run.root !== realpathSync(".")) throw new Error("原始报告根与取数目录不同");
  metricInput(root, side + ".json", run.sha256);
  if (run.tool === "ruff") metricInput(root, side + ".txt", run.showSha256);
  const current = metricState(context, run, "after");
  if (current.changed.length) throw new Error("清单与目标不符：" + current.changed.join("、"));
  const record = side === "after" ? current.record : metricBaseline(context, run, current);
  if (binary) record.isolatedRuff = verifyRuff(binary, run, record);
  return record;
}

function metricDrift(files, entries) {
  const diff = { added: [], removed: [], content: [], mode: [] };
  for (const path of changedPaths(files, entries)) {
    const old = files.get(path);
    const current = entries.get(path);
    if (!old) diff.added.push(path);
    else if (!current) diff.removed.push(path);
    else {
      if (old.oid !== current.oid) diff.content.push(path);
      if (old.mode !== current.mode) diff.mode.push(path);
    }
  }
  return diff;
}

function checkMetricSide(side, run, context, previous, reasons) {
  if (!run?.tool) throw new InvalidEvidence("缺少实测工具记录");
  const { record, entries, changed } = metricState(context, run, side);
  for (const key of ["side", "base", "scope", "input"]) {
    if (JSON.stringify(previous[key]) !== JSON.stringify(record[key])) reasons.push(side + " " + key + " 不符");
  }
  const { files, reason } = fileEntries(previous.files);
  if (!files) throw new InvalidEvidence(reason);
  const differences = metricDrift(files, entries);
  return { entries, differences, changed: [...changed, ...Object.values(differences).flat()] };
}

function inHistory({ base, head }, prior) {
  if (typeof prior !== "string" || prior.length !== head.length || !/^[a-f0-9]+$/u.test(prior)) return false;
  if (runGit(["cat-file", "-t", prior], [0, 1, 128]).stdout.toString().trim() !== "commit") return false;
  return ancestor(base, prior) && ancestor(prior, head);
}

function confirmProfile(binary, run, { isolatedRuff, ...record }, side, reasons) {
  // 空侧没有执行扫描，只能说明当次清单增删，不能据此跨提交复用。
  if (!isolatedRuff && (!binary || (run.tool === "ruff" && !record.files.length))) return false;
  try {
    if (binary && run.tool === "ruff" && record.files.length && isolatedRuff
        && digest(ruffProfile(binary, run, record)) === digest(isolatedRuff)) return true;
  } catch (error) {
    if (!(error instanceof InvalidEvidence) && !inputError(error)) throw error;
  }
  reasons.push(side + " 隔离 Ruff 快照、程序或参数未核实，请重新取数");
  return false;
}

function unbound(reason) {
  return { usable: false, binding: { status: "unbound", reasons: [reason], changed: [] } };
}

function collectBinding(root, meta, context, snapshots, binary, binding) {
  const affected = new Set();
  const { reasons, differences } = binding;
  let verified = true;
  for (const side of ["before", "after"]) {
    try {
      const previous = readEvidence(root, side + ".snapshot.json");
      const expected = side === "before" ? context.base : context.head;
      if (previous.head !== expected) binding[side] = { from: previous.head, to: expected };
      const result = checkMetricSide(side, meta[side], context, previous, reasons);
      snapshots[side] = result.entries;
      differences[side] = result.differences;
      for (const path of result.changed) affected.add(path);
      if (!confirmProfile(binary, meta[side], previous, side, reasons)) verified = false;
    } catch (error) {
      if (!(error instanceof InvalidEvidence) && !inputError(error)) throw error;
      verified = false;
      if (error.code === "ENOENT") binding.status = "unbound";
      reasons.push(side + " " + (error.syscall ? "快照或目标不可读" : error.message));
    }
  }
  binding.changed = [...affected].sort();
  if (affected.size) reasons.push("文件内容、模式或范围变化，需要重测");
  return verified;
}

function bindMetric(root, meta, context, comparable, snapshots = {}, binary) {
  if (!context) return unbound("未指定基线和范围，仅作历史回读");
  const binding = { status: "matched", reasons: [], differences: {} };
  const verified = collectBinding(root, meta, context, snapshots, binary, binding);
  const { reasons, before, after } = binding;
  if (!comparable) reasons.push("两侧没有可比实测值");
  if (before) reasons.push("before head 不符，须在基线提交重新采集");
  if (after) {
    if (verified && !reasons.length && inHistory(context, after.from)) binding.revalidated = after;
    else reasons.push("after head 不符，提交历史或隔离依赖未核实，需要重测");
  }
  if (reasons.length && binding.status === "matched") binding.status = "stale";
  return { usable: !reasons.length, binding };
}

function metricInput(root, name, expected) {
  const bytes = evidenceBytes(root, name);
  if (byteDigest(bytes) !== expected) throw new InvalidEvidence(name + " 摘要不符");
  return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
}

function metricSuffix(tool) {
  return tool === "ruff" ? /\.pyi?$/iu : /\.(?:[cm]?[jt]s|[jt]sx|html)$/iu;
}

function scopeOptions({ production = [], tests = [] }) {
  return { production: scopeList(production), tests: scopeList(tests) };
}

function metricPolicy(run) {
  // 旧快照按后缀收集全部文件，不能追认为生产范围。
  const { population = "all" } = run;
  if (!["production", "with-tests", "all"].includes(population)) throw new InvalidEvidence("复杂度用途无效");
  const options = scopeOptions(run);
  if (population === "all" && (options.production.length || options.tests.length)) {
    throw new InvalidEvidence("全范围不接受生产或测试标记");
  }
  return { population, ...options };
}

function metricFiles(run, scope) {
  if (!Array.isArray(run.files)) throw new InvalidEvidence("缺少预期清单");
  const files = run.files.map(reportPath).sort();
  const suffix = metricSuffix(run.tool);
  const policy = metricPolicy(run);
  function accepts(file) {
    if (!suffix.test(file)) return false;
    if (policy.population === "all") return true;
    return fileGroup(file, policy) === "supported"
      && (policy.population === "with-tests" || !testFile(file, policy));
  }
  if (new Set(files).size !== files.length) throw new InvalidEvidence("清单重复");
  for (const file of files) {
    if (!accepts(file) || !scope.some(dir => covers(dir, file))) throw new InvalidEvidence("超出语言或统计范围 " + file);
  }
  return { files, accepts, policy };
}

function metricGroups(files, policy, rows, limit) {
  if (policy.population === "all") return null;
  const groups = { production: { files: [], over: null }, tests: { files: [], over: null } };
  const group = path => testFile(path, policy) ? groups.tests : groups.production;
  for (const file of files) {
    const target = group(file);
    target.files.push(file);
    target.over = 0;
  }
  for (const row of rows) {
    if (row.score > limit) group(row.file).over++;
  }
  return groups;
}

function metricIndex(entries, side) {
  const byBlob = new Map();
  const byPath = new Map();
  for (const [path, entry] of entries) {
    byBlob.set(entry.oid, byBlob.has(entry.oid) ? null : path);
    const group = side.groups ? (testFile(path, side.policy) ? "tests" : "production") : "all";
    byPath.set(path, { ...entry, group, rows: [], over: 0 });
  }
  for (const row of side.rows) {
    const file = byPath.get(row.file);
    file.rows.push(row);
    if (row.score > side.limit) file.over++;
  }
  return { byPath, byBlob };
}

function sameDiagnostics(a, b) {
  const signature = rows => JSON.stringify(rows.map(({ name, line, score }) => [name, line, score]));
  return a.mode === b.mode && a.group === b.group && signature(a.rows) === signature(b.rows);
}

// Git 的相似改名仅用作冲突线索。未暂存的移动也可能在范围外留下另一端。
function migrationHints(stats, before, after, tool) {
  const suffix = metricSuffix(tool);
  const conflicts = new Set();
  let outsideAddition = fields("ls-files", "--others", "--exclude-standard", "-z")
    .some(path => !after.has(path) && suffix.test(path));
  let outsideRemoval = false;
  for (const { status, from, path } of diff(stats.base)) {
    if (from && before.has(from) !== after.has(path)) conflicts.add(before.has(from) ? from : path);
    if ((from || status === "A") && !after.has(path) && suffix.test(path)) outsideAddition = true;
    const source = from || path;
    if ((from || status === "D") && !before.has(source) && suffix.test(source)) outsideRemoval = true;
  }
  return { conflicts, outsideAddition, outsideRemoval };
}

function compareFiles(stats, old, current, tool) {
  const hints = migrationHints(stats, old.byPath, current.byPath, tool);
  const common = [], renamed = [], removed = [];
  const additions = new Set(current.byPath.keys());
  for (const [from, file] of old.byPath) {
    if (additions.delete(from)) {
      common.push(from);
      continue;
    }
    const path = current.byBlob.get(file.oid);
    if (!hints.outsideAddition && !hints.outsideRemoval
        && old.byBlob.get(file.oid) === from && !old.byPath.has(path)
        && additions.has(path) && !hints.conflicts.has(from) && !hints.conflicts.has(path)
        && sameDiagnostics(file, current.byPath.get(path))) {
      additions.delete(path);
      renamed.push({ from, path });
    } else removed.push(from);
  }
  const review = [];
  const describe = ({ path, group, over }) => ({ path, group, over });
  function classify(paths, index, uncertain) {
    const confirmed = [];
    for (const path of paths) {
      if (uncertain || hints.conflicts.has(path)) review.push(path);
      else confirmed.push(describe(index.get(path)));
    }
    return confirmed;
  }
  return { common, renamed, review,
    added: classify(additions, current.byPath, removed.length || hints.outsideRemoval),
    removed: classify(removed, old.byPath, additions.size || hints.outsideAddition) };
}

function pairedMetrics(comparison, old, current) {
  const paired = {}, oldRows = [], newRows = [];
  function append(from, path) {
    const left = old.byPath.get(from);
    const right = current.byPath.get(path);
    const counts = paired[left.group] ??= { before: 0, after: 0 };
    counts.before += left.over;
    counts.after += right.over;
    for (const row of left.rows) oldRows.push({ ...row, file: path });
    for (const row of right.rows) newRows.push(row);
  }
  for (const path of comparison.common) append(path, path);
  for (const { from, path } of comparison.renamed) append(from, path);
  comparison.paired = paired;
  return { oldRows, newRows };
}

function changedMetrics(stats, snapshots, left, right, engine) {
  if (!stats.usable) {
    if (stats.measurement.status === "measured") stats.measurement.status = "unverified";
    stats.gaps.push("清单变化，须先核实两侧快照");
    return;
  }
  const old = metricIndex(snapshots.before, left);
  const current = metricIndex(snapshots.after, right);
  const comparison = compareFiles(stats, old, current, left.tool);
  stats.comparison = comparison;
  if (comparison.review.length) {
    stats.gaps.push("文件迁移待核对，无法确认同组、唯一且内容、模式和读数一致的对应关系");
    stats.usable = false;
    return;
  }
  if (stats.measurement.status === "not_applicable") {
    stats.usable = false;
    return;
  }
  const { oldRows, newRows } = pairedMetrics(comparison, old, current);
  stats.productionUsable = Boolean(comparison.paired.production);
  stats.complexity = engine.changeTable(comparison) + metricDetails(engine, right, oldRows, newRows, comparison.paired);
}

function metricDetails(engine, { tool, limit, groups }, oldRows, newRows, paired) {
  const table = (left, right) => engine.complexityTable(tool, limit, left, right);
  if (!groups) return "全部文件（未区分生产和测试）\n\n" + table(oldRows, newRows);
  const sections = [];
  for (const [name, title] of [["production", "生产"], ["tests", "测试"]]) {
    const paths = new Set(groups[name].files);
    if (!paths.size || (paired && !paired[name])) continue;
    const selected = row => paths.has(row.file);
    sections.push("# " + title + "文件\n\n" + table(oldRows.filter(selected), newRows.filter(selected)));
  }
  return sections.join("\n");
}

function measurementSide(root, side, run, scope, engine) {
  if (Number.isSafeInteger(run?.exit) && ![0, 1].includes(run.exit)) {
    return { status: "failed", over: null, reason: "工具退出码 " + run.exit };
  }
  if (!["eslint", "ruff"].includes(run?.tool) || !cleanLine(run.version) || !cleanLine(run.root)
      || run.probeMax !== 0 || !Number.isSafeInteger(run.limit) || run.limit < 0) {
    throw new InvalidEvidence("工具、版本、根目录或阈值未核实");
  }
  const { files, policy } = metricFiles(run, scope);
  const { tool, version, limit, exit, sha256 } = run;
  const base = { tool, version, limit, files, policy, sha256, over: null };
  if (!Number.isSafeInteger(exit)) throw new InvalidEvidence("未记录退出码");
  const entries = parseRecord(metricInput(root, side + ".json", sha256));
  const listing = tool === "ruff" ? metricInput(root, side + ".txt", run.showSha256) : null;
  const rows = engine.measureCoverage(run, files, entries, listing);
  if (!files.length) return { ...base, status: "not_applicable", reason: "清单为空", rows };
  const groups = metricGroups(files, policy, rows, limit);
  return { ...base, status: "measured", groups, over: rows.filter(row => row.score > limit).length, rows };
}

function measurementStatus(before, after, gaps) {
  for (const [label, side] of [["改前", before], ["改后", after]]) {
    if (side.reason) gaps.push(label + "：" + side.reason);
  }
  const status = [before.status, after.status];
  for (const code of ["failed", "unverified"]) {
    if (status.includes(code)) return code;
  }
  for (const key of ["tool", "version", "limit", "policy"]) {
    if (JSON.stringify(before[key]) !== JSON.stringify(after[key])) {
      gaps.push("两侧 " + key + " 不一致");
      return "unverified";
    }
  }
  return status.includes("not_applicable") ? "not_applicable" : "measured";
}

async function metricReport(stats, args, binary) {
  const { gaps, scope } = stats;
  const engine = await import("./complexity-report.mjs");
  if (args.length !== 1) {
    const message = "旧报告缺少覆盖清单，仅供回读";
    gaps.push(message);
    stats.measurement = { status: "unverified", reason: message };
    try {
      stats.complexity = engine.legacyReport(args, true);
    } catch (error) {
      if (!(error instanceof engine.DiagnosticError)) throw error;
      gaps.push("复杂度未测：" + error.message);
    }
    return { ...stats, ...unbound(message), productionUsable: false };
  }
  const root = evidenceRoot(args[0]);
  const meta = readEvidence(root, "complexity.json");
  // 两侧独立处理输入错误，保留另一侧已经核实的数据。
  function read(side) {
    try {
      return measurementSide(root, side, meta[side], scope, engine);
    } catch (error) {
      if (error instanceof InvalidEvidence || error instanceof engine.DiagnosticError) {
        return { status: "unverified", over: null, reason: error.message };
      }
      if (!inputError(error)) throw error;
      return { status: "unverified", over: null, reason: side + " 证据缺失或不可读" };
    }
  }
  const { rows: oldRows, ...before } = read("before");
  const { rows: newRows, ...after } = read("after");
  const status = measurementStatus(before, after, gaps);
  stats.measurement = { status, before, after };
  const snapshots = {};
  const canCheck = status === "measured" || (status === "not_applicable" && before.status !== after.status);
  Object.assign(stats, bindMetric(root, meta, stats, canCheck, snapshots, binary));
  stats.productionUsable = false;
  if (!canCheck) return stats;
  if (JSON.stringify(before.files) !== JSON.stringify(after.files)) {
    changedMetrics(stats, snapshots, { ...before, rows: oldRows }, { ...after, rows: newRows }, engine);
  } else {
    stats.complexity = metricDetails(engine, before, oldRows, newRows);
    stats.productionUsable = stats.usable && Boolean(before.groups?.production.files.length);
  }
  return stats;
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

function statistics(head, ref, scope) {
  // 1. 最终差异决定计数，各阶段的差异只标明来源。
  const { base } = metricContext(head, ref, scope);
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
  const stats = { base, head, scope, counts, files, complexity: null, gaps };

  gaps.push("未提供复杂度证据");
  return stats;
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

function validModule(path) {
  return cleanLine(path) && valid(path) && !path.includes("\\");
}

function containsDirectory(parent, child) {
  const path = relative(parent, child);
  return !isAbsolute(path) && path !== ".." && !path.startsWith(".." + sep);
}

function evidenceRoot(directory) {
  const root = realpathSync(directory);
  const repo = realpathSync(".");
  if (lstatSync(directory).isSymbolicLink() || containsDirectory(repo, root) || containsDirectory(root, repo)) {
    throw new InvalidEvidence("请使用独立的仓库外证据目录");
  }
  return root;
}

class InvalidEvidence extends Error {}

function inputError(error) {
  return error instanceof SyntaxError || error.code === "ERR_ENCODING_INVALID_ENCODED_DATA" || error.syscall;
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
      if (stack.at(-1).has(name)) throw new InvalidEvidence("字段重复");
      stack.at(-1).add(name);
    }
  }
  return value;
}

function evidenceBytes(root, file) {
  if (!valid(file) || file.includes("\\")) throw new InvalidEvidence("无效证据路径");
  const path = join(root, file);
  if (realpathSync(path) !== path || !lstatSync(path).isFile()) throw new InvalidEvidence("证据需要普通文件");
  return readFileSync(path);
}

function readEvidence(root, file) {
  const data = new TextDecoder("utf-8", { fatal: true }).decode(evidenceBytes(root, file));
  try {
    const row = parseRecord(data);
    if (row?.schema !== 1) throw new Error();
    return row;
  } catch {
    throw new InvalidEvidence(file + " 格式错误，需要 schema 1 的 JSON");
  }
}

function checkIds(ids) {
  if (!Array.isArray(ids) || new Set(ids).size !== ids.length
      || !ids.every(id => cleanLine(id) && /^(scenario|observation|mutation):\S+$/u.test(id))) {
    throw new Error("证据标识无效或重复");
  }
}

// 独立复算和最终验收读全程，中间拟稿只索取截至当前步的记录。
function runStep(file) {
  return file.startsWith("final/") ? Infinity : Number(file.slice(5, file.indexOf("/")));
}

function checkSteps(plan) {
  if (plan.steps !== undefined && (!Number.isSafeInteger(plan.steps) || plan.steps < 1)) {
    throw new Error("总步数无效");
  }
  const map = plan.stepRequired;
  if (map === undefined) return;
  if (!map || typeof map !== "object" || Array.isArray(map) || !plan.steps) throw new Error("阶段清单无效");
  for (const [key, ids] of Object.entries(map)) {
    checkIds(ids);
    if (!/^[1-9]\d*$/u.test(key) || Number(key) >= plan.steps || !ids.length
        || ids.some(id => !plan.required.includes(id))) throw new Error("阶段编号或验收范围无效");
    ids.sort();
  }
}

function checkRuns(plan) {
  const files = new Set();
  for (const { file, command } of plan.runs) {
    if (!cleanLine(file) || !/^(step [1-9]\d*|final)\/[^/\\]+\.json$/u.test(file)
        || files.has(file) || !cleanLine(command)) throw new Error("运行路径或命令无效、重复");
    if (!file.startsWith("final/") && (!Number.isSafeInteger(runStep(file)) || runStep(file) > plan.steps)) {
      throw new Error("运行步骤超出计划");
    }
    files.add(file);
  }
}

function loadPlan(root) {
  const plan = readEvidence(root, "baseline/plan.json");
  checkIds(plan.required);
  if (plan.finalRequired === undefined) plan.finalRequired = plan.required;
  checkIds(plan.finalRequired);
  if (plan.finalRequired.some(id => !plan.required.includes(id))) throw new Error("最终清单超出计划");
  if (!cleanLine(plan.base) || !/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/u.test(plan.base)
      || !validModule(plan.scope) || !plan.required.length
      || !Array.isArray(plan.runs) || !plan.runs.length) throw new Error("计划缺少有效起点、范围或清单");
  if (plan.adjustments !== undefined && !Array.isArray(plan.adjustments)) throw new Error("计划调整记录无效");
  checkSteps(plan);
  checkRuns(plan);
  return plan;
}

function loadRun(root, plan, { file, command }, gaps, step, snapshots) {
  let run;
  try {
    run = readEvidence(root, file);
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
    if (runStep(file) <= step) gaps.push(file + " 未存档");
    return [];
  }
  if (run.base !== plan.base || run.scope !== plan.scope || run.command !== command
      || !Array.isArray(run.checks)) throw new Error(file + " 与计划不符");
  snapshots.set(file, run.snapshot);
  if (!run.checks.length) gaps.push(file + " 无检查记录");
  checkIds(run.checks.map(row => row.id));
  return run.checks.map(({ id, status, evidence, reason, retry }) => {
    if (!["passed", "failed", "not_run"].includes(status)) throw new Error(file + " 检查状态无效");
    const verified = status === "not_run" ? present(reason) && present(retry)
      : present(evidence) && (status !== "failed" || present(reason));
    return { id, file, command, status, evidence, reason, retry, verified };
  });
}

function summarizeRuns(group, items, incomplete) {
  const rows = items.filter(row => row.id.startsWith(group + ":"));
  const unavailable = incomplete || !rows.length || rows.some(row => !row.verified);
  const counts = { planned: rows.length, executed: unavailable ? null : rows.length,
    repeats: unavailable ? null : rows.reduce((n, row) => n + row.executions - 1, 0) };
  if (group === "mutation") {
    counts.captured = unavailable ? null : rows.filter(row => !row.sources.some(source => source.status === "failed")).length;
    counts.missed = unavailable ? null : rows.length - counts.captured;
  }
  return counts;
}

function summarizeAcceptance(items, requireFinal, gaps, incomplete) {
  const final = items.filter(row => row.finalStatus !== "exempt");
  const missing = final.filter(row => row.finalStatus !== "passed");
  if (requireFinal) {
    for (const row of missing) gaps.push(row.id + " 最终验证未通过 " + row.finalStatus);
  }
  const runs = items.flatMap(row => row.sources);
  const known = value => incomplete ? null : value;
  return {
    phase: requireFinal ? "final" : "step",
    planned: items.length, covered: known(items.filter(row => row.covered).length),
    executions: known(runs.filter(row => row.status !== "not_run").length),
    required: final.length, passed: known(final.length - missing.length),
    outstanding: known(missing.map(row => row.id)),
    historicalFailures: known(runs.filter(row => row.status === "failed").length),
  };
}

function lastFinalRun(sources) {
  return sources.findLast(row => row.file.startsWith("final/"));
}

function finalStatus(sources, required) {
  if (!required) return "exempt";
  const latest = lastFinalRun(sources);
  if (!latest) return "missing";
  return latest.verified ? latest.status : "unverified";
}

// 既往步骤只核对当时的快照，后续步骤可能已修改文件。
function validPriorRun(rows, snapshots, scope, current, id, step) {
  const last = rows.findLast(row => runStep(row.file) === step);
  const snapshot = snapshots.get(last?.file);
  return last?.status === "passed" && last.verified && snapshotFiles(snapshot, scope).files
    && recordedPlan(snapshot.plan, last.file) && !planImpact(snapshot.plan, current, [id]).length;
}

function checkPriorSteps(plan, byId, step, gaps, snapshots) {
  // 旧计划未声明阶段责任时，收尾仍按原有最终清单核对。
  if (step === Infinity && plan.stepRequired === undefined) return;
  const until = step === Infinity ? plan.steps : step;
  if (!Number.isSafeInteger(until) || until <= 1) return;
  const current = planSnapshot(plan);
  const scope = { ...plan, outside: plan.outside ?? [], dependencies: plan.dependencies ?? {} };
  // 每步至少有一份运行记录，遇到首个整步缺失立即结束，避免按异常步数空转。
  const presentSteps = new Set([...snapshots.keys()].map(runStep));
  for (let n = 1; n < until; n++) {
    if (!presentSteps.has(n)) {
      gaps.push("第 " + n + " 步未存档");
      return;
    }
    for (const id of plan.stepRequired?.[n] ?? plan.required) {
      if (!validPriorRun(byId.get(id), snapshots, scope, current, id, n)) {
        gaps.push("第 " + n + " 步缺少有效验证 " + id);
      }
    }
  }
}

// 即使只拟本步，也不能隐去已发生的失败。其他步骤的成功不参与本步统计。
function stageEvidence(plan, byId, step, gaps) {
  if (step === Infinity) return byId;
  const selected = new Map((plan.stepRequired?.[step] ?? plan.required).map(id => [id, []]));
  for (const [id, rows] of byId) {
    for (const row of rows) {
      if (runStep(row.file) === step && selected.has(id)) selected.get(id).push(row);
      else if (!row.verified || row.status === "failed") gaps.push(row.file + " " + id + " 失败或缺证");
    }
  }
  return selected;
}

function readRuns(root, plan, step, gaps) {
  const snapshots = new Map();
  const byId = new Map(plan.required.map(id => [id, []]));
  for (const entry of plan.runs) {
    for (const row of loadRun(root, plan, entry, gaps, step, snapshots)) {
      if (byId.has(row.id)) byId.get(row.id).push(row);
      else gaps.push(row.file + " 计划外标识 " + row.id);
    }
  }
  return { snapshots, byId };
}

function reportItem(id, sources, history, required, final, incomplete, gaps) {
  const actual = sources.filter(row => row.status !== "not_run");
  const covered = actual.length > 0;
  const last = sources.at(-1)?.status;
  if (!final && last === "not_run") gaps.push(id + " 本步最后一次未执行");
  if (!covered) gaps.push(id + " 未执行或未存档");
  const missing = sources.filter(row => !row.verified);
  for (const row of missing) gaps.push(row.file + " " + id + " 依据未存档");

  // 计数只看本步，冲突检查仍须覆盖全部历史。
  const states = new Set(history.map(row => row.status).filter(status => status !== "not_run"));
  const status = finalStatus(sources, required);
  const verified = !missing.length && covered;
  const accepted = final ? status === "exempt" || status === "passed" : last === "passed";
  return { id, sources, covered, executions: actual.length, conflict: states.size > 1, verified,
    finalStatus: status, passed: verified && accepted && !incomplete && states.size === 1 && states.has("passed") };
}

function evidence(head, root, plan = loadPlan(root), step = Infinity, target = "worktree") {
  // 1. 从原始提交和运行清单读取事实，先确定统计是否完整。
  const requireFinal = step === Infinity;
  const stats = statistics(head, plan.base, [plan.scope]);
  const gaps = [];
  if (stats.base !== plan.base) throw new Error("起点必须是提交对象全号");
  const { snapshots, byId } = readRuns(root, plan, step, gaps);
  const incomplete = gaps.length > 0;

  // 2. 已证实的失败仍是一次执行，单独影响结论。
  checkPriorSteps(plan, byId, step, gaps, snapshots);
  const selected = stageEvidence(plan, byId, step, gaps);
  const finalIds = new Set(requireFinal ? plan.finalRequired : []);
  const items = Array.from(selected, ([id, sources]) =>
    reportItem(id, sources, byId.get(id), finalIds.has(id), requireFinal, incomplete, gaps));
  const counts = Object.fromEntries(groups.map(group => [group, summarizeRuns(group, items, incomplete)]));
  for (const item of items) {
    if (item.conflict) gaps.push(item.id + " 复跑结果冲突");
    else if (item.sources.some(row => row.status === "failed")) gaps.push(item.id + " 失败");
  }
  // 3. 汇总验收，再独立核对证据适用的计划和文件。
  const acceptance = summarizeAcceptance(items, requireFinal, gaps, incomplete);
  if (!requireFinal) {
    acceptance.step = step;
    if (!incomplete) acceptance.historicalFailures = [...byId.values()].flat().filter(row => row.status === "failed").length;
  }
  const binding = bindingReport(plan, items, snapshots, requireFinal, target);
  return { complete: !gaps.length, gaps, counts, items, stats, acceptance, binding };
}

// 按 Git 的普通文件对象格式计算标识，不调用过滤器，不往对象库写内容。
function regularFile(path) {
  let stat;
  try {
    const parts = path.split("/");
    for (let i = 1; i <= parts.length; i++) {
      stat = lstatSync(parts.slice(0, i).join("/"));
      if (stat.isSymbolicLink()) throw new InvalidEvidence(path + " 范围含链接");
    }
  } catch (error) {
    if (error.code === "ENOENT") return null;
    throw error;
  }
  if (!stat.isFile()) throw new InvalidEvidence(path + " 仅支持普通文件");
  return stat;
}

function worktreeEntry(path, algorithm) {
  const stat = regularFile(path);
  if (!stat) return null;
  const data = readFileSync(path);
  const oid = createHash(algorithm).update("blob " + data.length + "\0").update(data).digest("hex");
  return { path, mode: stat.mode & 0o100 ? "100755" : "100644", oid };
}

function changedPaths(before, after) {
  const keys = new Set([...before.keys(), ...after.keys()]);
  return [...keys].filter(path => {
    const a = before.get(path);
    const b = after.get(path);
    return !a || !b || a.mode !== b.mode || a.oid !== b.oid;
  }).sort();
}

function byteDigest(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function digest(value) {
  return byteDigest(JSON.stringify(value));
}

function planDigest({ version, steps, required, finalRequired, runs, stepRequired }) {
  const fields = [version, steps, required, finalRequired, runs];
  if (stepRequired !== undefined) fields.push(stepRequired);
  return digest(fields);
}

function planSnapshot(plan) {
  const record = {
    version: 1, steps: plan.steps ?? null, stepRequired: plan.stepRequired,
    required: [...plan.required].sort(), finalRequired: [...plan.finalRequired].sort(),
    runs: plan.runs.map(({ file, command }) => [file, digest(command)]),
  };
  return { ...record, digest: planDigest(record) };
}

// 原计划已有的每次运行都要保持位置和命令，只有尾部追加不使旧证据失效。
function planImpact(previous, current, ids) {
  if (JSON.stringify(previous.stepRequired) !== JSON.stringify(current.stepRequired)
      || previous.steps !== current.steps || JSON.stringify(previous.required) !== JSON.stringify(current.required)
      || !previous.runs.every((row, i) => JSON.stringify(row) === JSON.stringify(current.runs[i]))) {
    return ids;
  }
  return ids.filter(id => previous.finalRequired.includes(id) !== current.finalRequired.includes(id));
}

function recordedPlan(old, file) {
  return old?.version === 1 && Array.isArray(old.runs) && Array.isArray(old.finalRequired)
    && old.digest === planDigest(old) && old.runs.some(row => row?.[0] === file);
}

function adjustmentReasons(plan, gaps) {
  const reasons = new Map();
  for (const entry of plan.adjustments ?? []) {
    if (!cleanLine(entry?.reason) || typeof entry.from !== "string" || !/^[a-f0-9]{64}$/u.test(entry.from) || reasons.has(entry.from)) {
      gaps.push("计划调整缺少有效原摘要、理由或重复");
      continue;
    }
    reasons.set(entry.from, entry.reason);
  }
  return reasons;
}

function comparePlans(plan, snapshots, current, gaps) {
  const changes = new Map();
  const impacts = new Map();
  // snapshots 只含已读取的运行，顺序来自 runs。预登记的空位不算实际执行。
  const positions = new Map([...snapshots.keys()].map((file, index) => [file, index]));
  const cutoff = new Map();
  const reasons = adjustmentReasons(plan, gaps);
  for (const [file, snapshot] of snapshots) {
    const old = snapshot?.plan;
    if (!recordedPlan(old, file)) {
      impacts.set(file, plan.required);
      continue;
    }
    if (old.digest === current.digest) continue;
    const affected = planImpact(old, current, plan.required);
    for (const id of affected) cutoff.set(id, positions.get(file));
    if (!affected.length || changes.has(old.digest)) continue;
    const reason = reasons.get(old.digest);
    changes.set(old.digest, { from: old.digest, reason: reason ?? null, affected });
    if (!reason) gaps.push("缺少计划调整理由 " + old.digest);
  }
  // 多期计划并存时，较短的共同前缀看不到后来的重排，也不能充当调整后的复验。
  for (const [file, position] of positions) {
    if (!impacts.has(file)) impacts.set(file, plan.required.filter(id => position <= (cutoff.get(id) ?? -1)));
  }
  return { impacts, planChanges: [...changes.values()] };
}

function* indexEntries() {
  for (const line of fields("ls-files", "--stage", "-z")) {
    const split = line.indexOf("\t");
    const [mode, oid, stage] = line.slice(0, split).split(" ");
    yield { path: line.slice(split + 1), mode, oid, stage };
  }
}

function snapshotIndex(selected) {
  const index = new Map();
  for (const { path, mode, oid, stage } of indexEntries()) {
    if (!selected(path)) continue;
    if (stage !== "0" || !["100644", "100755"].includes(mode)) throw new InvalidEvidence(path + " 索引含冲突或不支持的类型");
    index.set(path, { path, mode, oid });
  }
  return index;
}

function planDependencies(plan, worktree) {
  const dependencies = plan.dependencies === undefined ? {} : plan.dependencies;
  if (!dependencies || typeof dependencies !== "object" || Array.isArray(dependencies)) {
    throw new Error("依赖表无效");
  }
  for (const [id, paths] of Object.entries(dependencies)) {
    if (!plan.required.includes(id) || !Array.isArray(paths) || !paths.length
        || !paths.every(path => worktree.has(path))) throw new Error("依赖项必须是验证范围内的现有文件");
  }
  return dependencies;
}

function snapshotWorktree(index, selected, outside) {
  const others = fields("ls-files", "--others", "--exclude-standard", "-z").filter(selected);
  const worktree = new Map();
  const algorithm = git("rev-parse", "--show-object-format").trim();
  for (const path of [...new Set([...index.keys(), ...others])].sort()) {
    if (!valid(path)) throw new Error("无法核对文件路径");
    const entry = worktreeEntry(path, algorithm);
    if (entry) worktree.set(path, entry);
  }
  for (const path of outside) {
    if (!worktree.has(path) && regularFile(path)) throw new Error("范围外文件被忽略或无法核对");
  }
  return worktree;
}

function validOutside(outside, scope) {
  return Array.isArray(outside) && outside.every(path => cleanLine(path) && valid(path) && !covers(scope, path));
}

function collectSnapshot(plan) {
  const outside = plan.outside === undefined ? [] : plan.outside;
  if (!validOutside(outside, plan.scope)) throw new Error("范围外清单无效");
  const selected = path => covers(plan.scope, path) || outside.includes(path);
  const index = snapshotIndex(selected);
  const worktree = snapshotWorktree(index, selected, outside);
  const dependencies = planDependencies(plan, worktree);
  const snapshot = { schema: 1, base: plan.base, scope: plan.scope, outside, dependencies,
    plan: planSnapshot(plan), files: [...worktree.values()] };
  // 空文件仅登记添加意图时，索引对象与内容摘要相同，但提交树中没有文件。
  const differences = new Set(changedPaths(index, worktree));
  for (const path of fields("diff", "--no-ext-diff", "--no-textconv", "--no-renames",
    "--ita-invisible-in-index", "--name-only", "-z", "--")) {
    if (selected(path)) differences.add(path);
  }
  return { snapshot, worktree, indexDiff: [...differences].sort() };
}

function snapshotFiles(previous, snapshot) {
  if (!previous || previous.schema !== 1 || previous.base !== snapshot.base
      || previous.scope !== snapshot.scope || !Array.isArray(previous.files)
      || JSON.stringify(previous.outside) !== JSON.stringify(snapshot.outside)
      || JSON.stringify(previous.dependencies) !== JSON.stringify(snapshot.dependencies)) {
    return { reason: "范围、依赖不符或缺少验证时摘要" };
  }
  return fileEntries(previous.files);
}

function fileEntries(entries) {
  if (!Array.isArray(entries)) return { reason: "缺少文件摘要" };
  const files = new Map();
  for (const entry of entries) {
    if (!valid(entry?.path) || files.has(entry.path) || !["100644", "100755"].includes(entry.mode)
        || !cleanLine(entry.oid) || !/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/u.test(entry.oid)) {
      return { reason: "文件摘要无效" };
    }
    files.set(entry.path, entry);
  }
  return { files };
}

function compareBinding(previous, current) {
  const { snapshot, worktree } = current;
  const { files, reason } = snapshotFiles(previous, snapshot);
  if (reason) return { reason };
  const changed = changedPaths(files, worktree);
  const structural = changed.some(path => !files.has(path) || !worktree.has(path));
  return { changed, structural };
}

// 部分复跑只更新实际验证的标识。免除最终复跑的项采用最后一次实际执行。
function bindingSource(item, final) {
  if (!final) return item.sources.at(-1);
  if (item.finalStatus === "exempt") return item.sources.findLast(row => row.status !== "not_run");
  return lastFinalRun(item.sources);
}

function affectedPaths(result, paths) {
  if (!result.changed) return [];
  if (result.structural || !paths) return result.changed;
  return result.changed.filter(path => paths.includes(path));
}

function bindingReason(row, planChanged, result, affected) {
  if (planChanged) return "计划变化或缺少有效计划摘要";
  if (result.reason) return result.reason;
  if (affected.length) return "文件变化";
  if (!row?.verified || row.status !== "passed") return "未有效通过";
  return null;
}

function bindingReport(plan, items, snapshots, final, target) {
  const gaps = [];
  const rerun = [];
  const changed = new Set();
  let current;
  try {
    current = collectSnapshot(plan);
  } catch {
    return { target, valid: false, gaps: ["无法安全核对范围、依赖或文件类型，需完整补验"],
      rerun: plan.required, planChanges: [], changed: null, indexDiff: null };
  }
  const { impacts, planChanges } = comparePlans(plan, snapshots, current.snapshot.plan, gaps);
  const comparisons = new Map();
  for (const item of items) {
    const row = bindingSource(item, final);
    const file = row?.file;
    if (!comparisons.has(file)) comparisons.set(file, compareBinding(snapshots.get(file), current));
    const result = comparisons.get(file);
    const planChanged = impacts.get(file)?.includes(item.id);
    const affected = affectedPaths(result, current.snapshot.dependencies[item.id]);
    const reason = bindingReason(row, planChanged, result, affected);
    if (reason) {
      rerun.push(item.id);
      gaps.push(item.id + " " + reason);
      for (const path of affected) changed.add(path);
    }
  }
  if (target === "index" && current.indexDiff.length) gaps.push("暂存区与工作区不一致，请核对后重新验证");
  return { target, valid: !gaps.length, gaps, rerun, planChanges, changed: [...changed].sort(), indexDiff: current.indexDiff };
}

function diffPaths(rows) {
  return rows.flatMap(row => row.from ? [row.from, row.path] : [row.path]);
}

function outsideNote(notes, path) {
  const note = notes && Object.hasOwn(notes, path) ? notes[path] : null;
  if (!note || typeof note !== "object" || Array.isArray(note)) return null;
  const keys = ["module", "reason", "preserve", "pending"];
  return Object.fromEntries(keys.map(key => [key, cleanLine(note[key]) ? note[key] : null]));
}

function outsideImpact(plan, outside, sources, gaps) {
  const listed = new Set();
  if (validOutside(plan.outside, plan.scope)) {
    for (const path of plan.outside) listed.add(path);
  } else {
    gaps.push("计划需要逐文件列出范围外路径");
  }

  const impact = { changed: [], planned: [], unconfirmed: [] };
  for (const path of outside) {
    const origins = Object.keys(sources).filter(key => sources[key].has(path));
    const item = { path, sources: origins, note: outsideNote(plan.outsideNotes, path) };
    if (listed.delete(path)) impact.changed.push(item);
    else {
      impact.unconfirmed.push(item);
      gaps.push("范围外路径未确认 " + path);
    }
  }
  for (const path of [...listed].sort()) {
    impact.planned.push({ path, sources: [], note: outsideNote(plan.outsideNotes, path) });
  }
  return impact;
}

function pendingPaths(head, plan, gaps) {
  const scope = plan.scope;
  const untracked = fields("ls-files", "--others", "--exclude-standard", "-z");
  const pending = new Set([...diffPaths(diff(head)), ...untracked]);
  if (![...pending].some(path => covers(scope, path))) gaps.push("范围内没有待提交实改，不补空提交");
  // 分别比较相邻端点，保留暂存后又被工作区还原的改动。
  const sources = {
    committed: new Set(diffPaths(diff(plan.base, head))),
    staged: new Set(diffPaths(diff("--cached", head))),
    unstaged: new Set(diffPaths(diff())),
    untracked: new Set(untracked),
  };
  const touched = new Set(Object.values(sources).flatMap(paths => [...paths]));
  const outside = [...touched].filter(path => !covers(scope, path)).sort();
  const impact = outsideImpact(plan, outside, sources, gaps);
  const tree = new Set([...fields("ls-files", "--cached", "-z"), ...untracked]);
  for (const path of fields("ls-files", "--deleted", "-z")) tree.delete(path);
  return { outside, tree, impact };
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

function outstandingDeferrals(prior, renamed, request, paths, gaps) {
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
  return outstanding;
}

function addDeferrals(request, current, pairs, gaps) {
  const { scope, resolved } = request;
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
}

function draftDeferrals(head, request, paths, files, gaps) {
  const { scope, resolved } = request;
  const renamed = new Map(files.filter(row => row.from).map(row => [row.from, row.path]));
  const prior = history(head, [scope], [...renamed.keys()]);
  const current = [...paths.tree].filter(path => covers(scope, path));
  if (!current.length || prior.paths.some(row => row.status === "待确认")) gaps.push("范围为空或历史有疑问");
  const outstanding = outstandingDeferrals(prior, renamed, request, paths, gaps);
  for (const path of resolved) {
    if (!outstanding.has(path) || !files.some(file => file.path === path)) gaps.push("解除暂缓缺少对应历史或实改");
    outstanding.delete(path);
  }
  const pairs = [];
  for (const [path, reasons] of outstanding) {
    for (const reason of reasons) pairs.push([path, reason]);
  }
  addDeferrals(request, current, pairs, gaps);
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

function checkLint(message, enabled, gaps, canRun) {
  try {
    if (!hasLint() && !enabled) return;
  } catch {
    gaps.push("无法安全读取项目配置，未执行 commitlint");
    return;
  }
  if (!canRun) return;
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

function checkDraftRequest(head, scope, plan, request, width, gaps) {
  if (!Number.isSafeInteger(width) || width < 1) gaps.push("行宽无效");
  if (request.scope !== scope || plan.scope !== scope || request.base !== plan.base || request.head !== head) {
    gaps.push("范围、起点或当前提交不符");
  }
  if (!Array.isArray(request.deferred) || !Array.isArray(request.resolved)) {
    gaps.push("缺少暂缓或解除清单");
  }
}

function draft(head, scope, root, flags, checkedMessage) {
  const plan = loadPlan(root);
  const request = readEvidence(root, "final/draft.json");
  const target = flags.includes("--index") ? "index" : "worktree";
  const report = evidence(head, root, plan, request.step === plan.steps ? Infinity : request.step, target);
  const { binding } = report;
  const gaps = [...report.gaps];
  const width = plan.width ?? 100;
  checkDraftRequest(head, scope, plan, request, width, gaps);
  checkStage(head, plan, request, gaps);
  const paths = pendingPaths(head, plan, gaps);
  const blocked = { ready: false, message: null, outside: paths.outside, outsideImpact: paths.impact,
    gaps, report, binding };
  if (gaps.length) return blocked;
  const pairs = draftDeferrals(head, request, paths, report.stats.files, gaps);
  if (gaps.length) return blocked;
  const message = draftMessage(report, plan, request, pairs, width);
  const tree = { has: dir => [...paths.tree].some(path => covers(dir, path)) };
  const expected = request.step === plan.steps ? pairs : [];
  if (JSON.stringify(deferred(message, scope, tree)) !== JSON.stringify(expected)) gaps.push("暂缓记录回读不符");
  if (message.split("\n").some(line => line.length > width)) gaps.push("单行超限，保留原文");
  if (checkedMessage === undefined) checkLint(message, flags.includes("--commitlint"), gaps, binding.valid);
  else if (checkedMessage !== message) gaps.push("commitlint 执行期间拟稿已变更，请重新检查");
  if (!binding.valid) {
    gaps.push(...binding.gaps);
    return { ...blocked, message: binding.changed === null ? message : null };
  }
  return { ...blocked, ready: !gaps.length, message };
}

function deliveryGroups({ usable, productionUsable, measurement, comparison }) {
  const groups = {};
  if (!usable) return groups;
  for (const name of ["production", "tests"]) {
    if (name === "production" && !productionUsable) continue;
    // 文件构成变了，只引用同组配对的文件，不能退回整组计数。
    if (comparison) {
      if (comparison.paired[name]) groups[name] = comparison.paired[name];
      continue;
    }
    const before = measurement.before.groups?.[name].over;
    const after = measurement.after.groups?.[name].over;
    if (Number.isInteger(before) && Number.isInteger(after)) groups[name] = { before, after };
  }
  return groups;
}

function metricSummary(report, targetReady) {
  const { binding, measurement, comparison, scope } = report;
  const reasons = [...report.gaps, ...binding.reasons];
  const groups = targetReady ? deliveryGroups(report) : {};
  if (!targetReady) reasons.push("交付目标或最终验证未通过，暂不引用读数");
  if (!Object.keys(groups).length && !reasons.length) reasons.push("没有可引用的同组配对读数");
  const status = reasons.length ? "unavailable" : "verified";
  const retest = binding.changed.length ? binding.changed : scope;
  const { tool, version, limit, policy } = measurement.before;
  const result = { status, reasons, groups, binding, retest: reasons.length ? retest : [] };
  if (status === "verified") {
    result.basis = { tool, version, limit, policy };
    result.summary = Object.entries(groups).map(([name, counts]) =>
      (name === "production" ? "生产" : "测试") + "超限 " + counts.before + " → " + counts.after);
  }
  if (comparison && !comparison.review.length && targetReady) {
    const { added, removed, renamed } = comparison;
    result.changes = { added, removed, renamed };
  }
  return result;
}

async function deliveryMetrics(stats, directory, binary, targetReady) {
  if (directory === undefined) return { status: "not_requested", groups: {}, reasons: [], retest: [] };
  try {
    const report = await metricReport({ ...stats, gaps: [] }, [directory], binary);
    return metricSummary(report, targetReady);
  } catch (error) {
    if (!(error instanceof InvalidEvidence) && !inputError(error)) throw error;
    const reason = error instanceof InvalidEvidence ? error.message : "复杂度证据缺失或不可读";
    return { status: "unavailable", groups: {}, reasons: [reason], retest: stats.scope };
  }
}

function checkDeliveryFilters() {
  // 即使禁用外部 diff，Git 也可能在比较工作区时启动 clean 或 process。
  const keys = runGit(["config", "--null", "--name-only", "--get-regexp", "^filter\\..*\\.(clean|process)$"], [0, 1]);
  if (keys.status === 1) return;
  const configured = new Set(keys.stdout.toString().split("\0").map(key => key.slice(7, key.lastIndexOf("."))));
  const paths = runGit(["ls-files", "-z", "--cached"]).stdout;
  const attrs = runGit(["check-attr", "-z", "--stdin", "filter"], [0], paths).stdout.toString().split("\0");
  for (let i = 2; i < attrs.length; i += 3) {
    if (configured.has(attrs[i])) throw new Error("发现外部 Git 过滤器，无法只读预览，请在无过滤器的隔离副本核验");
  }
}

async function delivery(head, args, binary) {
  // 1. 复用原拟稿和目标绑定，仅按显式请求执行本地检查。
  const { positionals, values } = parseArgs({ args, allowPositionals: true, options: {
    index: { type: "boolean" }, commitlint: { type: "boolean" }, complexity: { type: "string" },
  } });
  if (positionals.length !== 2 || (binary && !values.complexity)) {
    throw new Error("用法：delivery <范围> <证据目录> [--index] [--commitlint] [--complexity <指标目录>]");
  }
  const [scope, directory] = positionals;
  checkDeliveryFilters();
  const flags = values.index ? ["--index"] : [];
  if (values.commitlint) flags.push("--commitlint");
  const root = evidenceRoot(directory);
  let result = draft(head, scope, root, flags);
  // 本地程序可改变工作区。重新核对交付目标和已检查的原文，不重复启动程序。
  if (values.commitlint && result.ready) {
    checkDeliveryFilters();
    if (git("rev-parse", "--verify", "HEAD").trim() !== head || evidenceRoot(directory) !== root) {
      throw new Error("commitlint 执行期间提交或证据目录已变化，请重新核验");
    }
    result = draft(head, scope, root, flags, result.message);
  }
  const { binding, report: { stats, acceptance, counts } } = result;
  const gaps = new Set([...result.gaps, ...binding.gaps]);
  if (acceptance.phase !== "final") gaps.add("当前仅为阶段验证，需完成最终验证");

  // 2. 从同一份基线与范围重读指标，独立保留验收缺口。
  const metrics = await deliveryMetrics(stats, values.complexity, binary, result.ready && !gaps.size);
  for (const reason of metrics.reasons) gaps.add(reason);
  const ready = result.ready && !gaps.size;
  return { ready, message: ready ? result.message : null, base: stats.base, head, scope: stats.scope,
    target: binding.target, outsideImpact: result.outsideImpact, files: stats.counts, counts, acceptance,
    binding, metrics, gaps: [...gaps] };
}

// 以提交中的文本定位线索，不把检索不到调用解释为可删除。
function referenceLines(head, name) {
  const args = ["grep", "--no-color", "--no-column", "--no-textconv", "--no-recurse-submodules",
    "-I", "-F", "-n", "-z", "-e", name, head, "--"];
  const data = runGit(args, [0, 1]);
  const rows = new TextDecoder("utf-8", { fatal: true }).decode(data.stdout);
  const matches = [];
  for (const row of rows.split("\n")) {
    if (!row) continue;
    const [source, number, text, extra] = row.split("\0");
    const path = source.slice(head.length + 1);
    if (!source.startsWith(head + ":") || !validModule(path) || !/^[1-9]\d*$/u.test(number)
        || text === undefined || extra !== undefined) throw new Error("检索记录无法核对");
    matches.push({ path, line: Number(number), text });
  }
  return matches;
}

function referenceHint(path, before, after) {
  // 带引号、注释或无法分辨的行留给人工；只报告单行调用形态。
  if (/["'`#]|\/\/|\/\*/u.test(before)) return "review";
  if (/\b(?:def|class|function)(?:\s*\*)?\s+$/u.test(before)) return "declarations";
  if (!/^\s*\(/u.test(after)) return "review";
  if (!/\.pyi?$/iu.test(path) && !before.trimEnd().endsWith(".")) {
    // 三元表达式的冒号也可能紧跟调用，先判断表达式位置。
    if (/(?:[=?]|=>|\breturn)\s*$/u.test(before)) return "call";
    if (/^\s*\([^()]*\)\s*[:{]/u.test(after)) return "declarations";
    // 裸方法签名与无接收者调用可能相同。
    return "review";
  }
  return "call";
}

// 只核对根项目常见的平铺和 src 布局，不从同名文件推断包根。
function pythonModule(file) {
  if (!/^(?:[A-Za-z_]\w*\/)*[A-Za-z_]\w*\.py$/u.test(file)) return "";
  return file.replace(/^src\//u, "").replace(/(?:\/__init__)?\.py$/u, "").replaceAll("/", ".");
}

function scriptEntries(head, module, name, rows) {
  const entries = new Set();
  if (!module || !rows.some(row => row.path === "pyproject.toml")) return entries;
  const lines = git("cat-file", "blob", head + ":pyproject.toml").split(/\r?\n/u);
  let scripts = false;
  for (const [i, line] of lines.entries()) {
    if (line.trimStart().startsWith("#")) continue;
    // 复杂 TOML 不作入口证明，避免把多行字符串里的示例当作配置。
    if (/"""|'''/u.test(line)) break;
    if (/^\s*\[/u.test(line)) scripts = /^\s*\[project\.(?:gui-)?scripts\]\s*(?:#.*)?$/u.test(line);
    if (!scripts || line.length > 4096) continue;
    const match = /^\s*[\w.-]+\s*=\s*(["'])([\w.]+:\w+)\1\s*(?:#.*)?$/u.exec(line);
    if (match?.[2] === module + ":" + name) entries.add(i + 1);
  }
  return entries;
}

function pythonBindings(rows, module, name) {
  const bindings = new Map();
  const rebound = new RegExp("^\\s*" + name + "\\s*=(?!=)", "u");
  const definition = new RegExp("^(?:async\\s+)?def\\s+" + name + "\\s*\\(", "u");
  for (const { path, line, text } of rows) {
    if (!path.endsWith(".py") || text.length > 4096) continue;
    const imported = /^from\s+([\w.]+)\s+import\s+(\w+)\s*(?:#.*)?$/u.exec(text);
    let kind;
    if (definition.test(text)) kind = "localNames";
    else if (imported && imported[1] === module && imported[2] === name) kind = "external";
    else if (/^\s*(?:from|import)\s/u.test(text) || rebound.test(text)) kind = "review";
    else continue;
    // 多处可能的绑定不推断生效顺序。
    bindings.set(path, { line, kind: bindings.has(path) ? "review" : kind });
  }
  return bindings;
}

// 只跟踪跨行注释和字符串边界，不解释模板内插或执行脚本。
function statementLine(line, end) {
  let last = "";
  for (let i = 0; i < line.length; i++) {
    const char = line[i];
    if (end) {
      if (end !== "*/" && char === "\\") i++;
      else if (line.startsWith(end, i)) {
        i += end.length - 1;
        end = "";
      }
    } else if (line.startsWith("//", i)) break;
    else if (line.startsWith("/*", i)) {
      end = "*/";
      i++;
    } else if (["'", '"', "`"].includes(char)) {
      end = char;
      last = char;
    } else if (char.trim()) last = char;
  }
  // 普通引号只有行末续行才能跨行，正则里的引号不能吞掉后续代码。
  if ((end === "'" || end === '"') && !line.endsWith("\\")) end = "";
  return { end, last };
}

function directStatements(head, file, name) {
  const direct = new Set();
  if (!/\.[cm]?js$/u.test(file)) return direct;
  const body = git("cat-file", "blob", head + ":" + file);
  const declaration = new RegExp("^(?:export\\s+)?(?:async\\s+)?function\\s+" + name + "\\s*\\(", "u");
  const call = new RegExp("^\\s*" + name + "\\s*\\([\\w$., \\t]*\\)\\s*;\\s*$", "u");
  let defined = false;
  let end = "";
  let boundary = true;
  for (const [index, line] of body.split(/\r?\n/u).entries()) {
    const inside = Boolean(end);
    const parsed = statementLine(line, end);
    end = parsed.end;
    // 纯注释沿用上一行的语句边界，注释前后的接收者仍然有效。
    if (!parsed.last) continue;
    if (!inside && declaration.test(line)) defined = true;
    if (!inside && defined && boundary && line.length <= 4096 && call.test(line)) direct.add(index + 1);
    boundary = ";{}".includes(parsed.last);
  }
  return direct;
}

function externalHint(row, before, context) {
  if (!row.path.endsWith(".py")) return context.module ? "review" : "external";
  // 限定调用保留与模块名一致的线索，不借用本地同名函数的定义。
  const receiver = /([\w.]+)\.\s*$/u.exec(before);
  if (receiver) {
    const module = context.module;
    return receiver[1] === module || receiver[1] === module.split(".").at(-1) ? "external" : "review";
  }
  const binding = context.bindings.get(row.path);
  return binding && binding.line < row.line ? binding.kind : "review";
}

function referenceKind(row, file, pattern, options, context) {
  if (row.path === "pyproject.toml" && context.entries.has(row.line)) return "entryPoints";
  // 压缩产物等超长行只定位，避免逐次切片。
  if (row.text.length > 4096 || fileGroup(row.path, options) !== "supported") return "review";
  if (testFile(row.path, options)) return "tests";
  if (row.path === file && context.direct.has(row.line)) return "sameFile";
  const matches = [...row.text.matchAll(pattern)];
  const hints = matches.map(match => referenceHint(row.path, row.text.slice(0, match.index),
    row.text.slice(match.index + match[0].length)));
  if (hints.includes("call")) {
    if (row.path === file) return "sameFile";
    if (matches.length > 1) return "review";
    return externalHint(row, row.text.slice(0, matches[0].index), context);
  }
  return hints.every(hint => hint === "declarations") ? "declarations" : "review";
}

function referenceReport(head, args) {
  // 1. 锁定本次检索的候选、范围和提交。
  const list = { type: "string", multiple: true, default: [] };
  const { values, positionals } = parseArgs({ args, allowPositionals: true, options: { tests: list, production: list } });
  const [file, name] = positionals;
  if (positionals.length !== 2 || !validModule(file) || !/^[a-zA-Z_]\w*$/u.test(name)) {
    throw new Error("需要候选文件和单个标识符");
  }
  const scope = scopeOptions(values);
  if (!metricTree(head, path => path === file).size) throw new Error("提交中缺少候选文件");

  // 2. 逐行给出可回查的位置，不输出原文。
  const hits = { sameFile: [], external: [], tests: [], declarations: [], review: [], entryPoints: [], localNames: [] };
  const pattern = new RegExp("(?<![$\\p{ID_Continue}])" + name + "(?![$\\p{ID_Continue}])", "gu");
  const rows = referenceLines(head, name).filter(row => row.text.search(pattern) >= 0);
  const module = pythonModule(file);
  const context = {
    module, entries: scriptEntries(head, module, name, rows),
    bindings: pythonBindings(rows, module, name), direct: directStatements(head, file, name),
  };
  for (const row of rows) {
    const kind = referenceKind(row, file, pattern, scope, context);
    hits[kind].push({ path: row.path, line: row.line });
  }
  if (!Object.values(hits).some(rows => rows.some(row => row.path === file))) {
    throw new Error("候选文件没有对应标识符");
  }
  const suggestion = hits.entryPoints.length || hits.sameFile.length || hits.external.length ? "retain" : "review";
  return { head, file, name, args: ["references", ...args], scope, hits, suggestion,
    limitations: ["仅检索该提交的全仓文本，不含子模块、二进制和未提交改动，提交变化后重查。",
      "入口只核对根项目常见 Python 布局，同名定义与单行调用只是线索。动态调用、别名、跨行、公开入口、外部依赖及刻意保留项须人工复核，不能据此删除。"] };
}

function queueOptions(args) {
  const list = { type: "string", multiple: true, default: [] };
  const flag = { type: "boolean", default: false };
  const { values, positionals } = parseArgs({ args, allowPositionals: true, options: {
    after: list, low: list, tests: list, production: list, "non-production": list, "include-tests": flag, frontend: flag,
  } });
  const paths = [...positionals, ...values.after, ...values.low, ...values.tests, ...values.production];
  if (!paths.every(path => path === "." || validModule(path))) {
    throw new Error("队列需要仓库相对路径");
  }
  if (positionals.some((dir, i) => positionals.some((other, j) => i !== j && covers(dir, other)))) {
    throw new Error("队列模块不能重叠");
  }
  const confirm = new Set(values["non-production"]);
  if (![...confirm].every(validModule)) throw new Error("确认非生产用途时需要具体文件");
  return { ...values, confirm, modes: indexModes(), modules: positionals[0] === "." ? [] : positionals.sort() };
}

function testFile(file, options) {
  if (options.production.some(dir => covers(dir, file))) return false;
  return options.tests.some(dir => covers(dir, file))
    || /(^|\/)(tests?|__tests__|specs?)(\/|$)/iu.test(file)
    || /(^|\/)(test_[^/]*|conftest|[^/]+_test)\.pyi?$|\.(?:test|spec)\.[cm]?[jt]sx?$/iu.test(file);
}

const metadata = new Set([
  ".gitignore", ".gitattributes", ".gitkeep", ".gitmodules", ".openspec-target",
  "LICENSE", "LICENCE", "NOTICE", "COPYING", "uv.lock", "yarn.lock", "poetry.lock",
  "Cargo.lock", "Pipfile.lock", "package-lock.json", "pnpm-lock.yaml", "composer.lock",
]);

function indexModes() {
  const modes = new Map();
  for (const { path, mode, stage } of indexEntries()) {
    if (stage !== "0") throw new Error("索引冲突：" + path);
    modes.set(path, mode);
  }
  return modes;
}

// 逐级检查，以免工作区把索引里的目录换成指向仓库外的链接。
function workingMode(file) {
  const parts = file.split("/");
  let stat;
  for (let i = 1; i <= parts.length; i++) {
    stat = lstatSync(parts.slice(0, i).join("/"), { throwIfNoEntry: false });
    if (!stat) return null;
    if (stat.isSymbolicLink()) return "120000";
    if (!stat.isDirectory() && i < parts.length) return "other";
  }
  if (!stat.isFile()) return "other";
  return stat.mode & 0o111 ? "100755" : "100644";
}

function checkConfirmation(file, group, indexed, current) {
  if (!current || current === "other" || (indexed && indexed !== current)) {
    throw new Error("文件缺失或类型变化，请重新核对：" + file);
  }
  if (current !== "120000" && ["supported", "copies"].includes(group)) {
    throw new Error("不能排除支持的源码或副本：" + file);
  }
}

function queueGroup(file, group, options) {
  const indexed = options.modes.get(file);
  const current = workingMode(file);
  if (options.confirm.delete(file) && !options.production.some(dir => covers(dir, file))) {
    checkConfirmation(file, group, indexed, current);
    return "confirmed";
  }
  if (current === "120000" || indexed === "120000") return "links";
  if (current === "other") return "unsupported";
  if (group === "supported" || group === "copies") return group;
  if (indexed === "100755" || current === "100755") return "executables";
  return group;
}

function fileGroup(file, options) {
  if ([".rulemason", ".agents/skills/rulemason", ".claude/skills/rulemason"].some(dir => covers(dir, file))) {
    return "copies";
  }
  if (/\.(?:pyi?|[cm]?[jt]s|[jt]sx|html|vue|svelte)$/iu.test(file)) return "supported";
  if (options.production.some(dir => covers(dir, file))) return "unsupported";
  if (metadata.has(file.split("/").at(-1))) return "metadata";
  if (options.tests.some(dir => covers(dir, file))) return "testData";
  if (testFile(file, options) && /\.(?:jsonl?|ya?ml|csv|tsv|txt|xml|snap|toml)$/iu.test(file)) return "testData";
  if (/\.(?:md|rst|txt|png|jpe?g|gif|ico|webp|svg|mp4|webm|woff2?|css)$/iu.test(file)) return "resources";
  if (/\.(?:json[lc]?|ya?ml|toml|ini|cfg|tmpl|j2|tpl|template)$/iu.test(file)) return "configuration";
  return "unsupported";
}

function queueModule(file, coverage, options, details) {
  const item = coverage.find(entry => covers(entry.path, file));
  item.scanned++;
  const original = fileGroup(file, options);
  const group = queueGroup(file, original, options);
  item[group]++;
  if (group !== "supported") {
    details[group]?.push(file);
    if (group !== "links" || original !== "supported") return null;
  }
  const name = item.path === "." ? file.split("/")[0] : item.path;
  if (!validModule(file) || !validModule(name)) throw new Error("队列路径无效");
  return name;
}

function queueCandidates(records, options) {
  const categories = ["unsupported", "resources", "configuration", "testData", "metadata", "links", "executables", "confirmed"];
  const details = { noInline: [], ...Object.fromEntries(categories.map(key => [key, []])) };
  const coverage = records.scope.map(path => ({
    path, scanned: 0, copies: 0, supported: 0, ...Object.fromEntries(categories.map(key => [key, 0])),
  }));
  const modules = new Map();
  const tests = [];
  const completed = [];
  const deferred = [];
  const excluded = [];
  const uncertain = [];
  for (const row of records.paths) {
    const file = row.path;
    const name = queueModule(file, coverage, options, details);
    if (!name) continue;
    const testOnly = !options["include-tests"] && testFile(file, options);
    const finished = options.after.some(dir => covers(dir, file));
    if (testOnly) tests.push(file);
    if (finished) excluded.push(file);
    if (row.status === "已完成") {
      completed.push(file);
      continue;
    }
    if (row.status === "已收尾，有暂缓") {
      const reasons = [...new Set(row.records.flatMap(record => record.reasons))];
      deferred.push({ path: file, reasons, records: row.records });
      continue;
    }
    if (row.status !== "未完成") uncertain.push({ ...row, module: name, candidate: !testOnly && !finished });
    if (testOnly || finished) continue;
    if (!modules.has(name)) modules.set(name, []);
    modules.get(name).push(file);
  }
  if (options.confirm.size) throw new Error("未扫描到确认路径：" + [...options.confirm].join("、"));
  return { modules, coverage, ...details, tests, completed, deferred, excluded, uncertain };
}

async function queueRow(path, candidates, dirty, measure, noInline) {
  const files = [];
  const pending = dirty.filter(file => covers(path, file));
  const gaps = [];
  const softGaps = [];
  let hard = 0;
  let lines = 0;
  let soft = 0;
  for (const file of candidates) {
    const result = await measure(file);
    if (result.noInline) {
      noInline.push(file);
      continue;
    }
    files.push(file);
    if (result.reason) gaps.push({ file, reason: result.reason });
    else hard += result.over;
    if (result.soft == null) softGaps.push({ file, reason: result.softReason ?? result.reason });
    lines = lines === null || result.lines === null ? null : lines + result.lines;
    soft = soft === null || result.soft == null ? null : soft + result.soft;
  }
  const over = gaps.length && !hard ? null : hard;
  return { path, files, pending, over, lowerBound: gaps.length > 0 && hard > 0, soft, lines, gaps, softGaps };
}

function rankQueue(rows) {
  // 软指标同组不可比时整组略过。其余条件相同时，缺行数的排在有行数的后面。
  const useSoft = rows.every(row => row.soft !== null);
  const tier = row => row.over === null ? 1 : row.over > 0 ? 2 : 0;
  return rows.sort((a, b) => tier(b) - tier(a) || b.over - a.over
    || (useSoft && b.soft - a.soft) || (b.lines ?? -1) - (a.lines ?? -1)
    || (a.path < b.path ? -1 : a.path > b.path ? 1 : 0));
}

function scopeReviews(first, details, options) {
  const reviews = [];
  const reasons = {
    links: "链接未跟随，请核对用途", executables: "可执行入口，请核对用途",
    unsupported: "未支持，请核对生产范围", configuration: "请核对配置或模板",
  };
  for (const { path: module, scanned, supported } of details.coverage) {
    if (!scanned) reviews.push({ module, path: module, reason: "范围无候选，请核对路径", blocking: true });
    for (const [group, reason] of Object.entries(reasons)) {
      for (const path of details[group]) {
        if (!covers(module, path) || options.after.some(dir => covers(dir, path))) continue;
        const blocking = !first || !supported || requiresReview(path, group, options);
        reviews.push({ module, path, reason, blocking });
      }
    }
  }
  return reviews;
}

function requiresReview(path, group, options) {
  if (group === "configuration") return /\.(?:tmpl|j2|tpl|template)$/iu.test(path);
  if (group !== "unsupported") return true;
  // 混合范围的无后缀文件不影响首个候选，收尾前仍需核实。
  return /\.[^/]+$/u.test(path) || options.production.some(dir => covers(dir, path));
}

function queueReviews(ranked, details, options) {
  const reviews = scopeReviews(ranked[0], details, options);
  const links = new Set(details.links);
  for (const item of details.uncertain) {
    if (item.candidate) reviews.push({ module: item.module, path: item.path, reason: item.status, blocking: true });
  }
  for (const row of ranked) {
    for (const { file, reason } of row.gaps) {
      if (!links.has(file)) {
        reviews.push({ module: row.path, path: file, reason, blocking: row === ranked[0] && !row.pending.length });
      }
    }
  }
  return reviews;
}

function nextModule(first, reviews) {
  const issue = reviews.find(item => item.blocking);
  if (issue) return { code: "review", path: issue.module, reason: issue.path + " " + issue.reason };
  if (!first) return { code: "none" };
  const { path, pending } = first;
  if (pending.length) return { code: "commit", path, paths: pending };
  return { code: "cleanup", path, command: "/rulemason cleanup " + path };
}

async function queue(head, args) {
  // 1. 每次从 Git 重算范围和两层未提交差异。
  const options = queueOptions(args);
  const scope = options.modules.length ? options.modules : ["."];
  const tracked = diffPaths([...diff(), ...diff("--cached", head)]);
  const dirty = [...new Set([...tracked, ...fields("ls-files", "--others", "--exclude-standard", "-z")])].sort();
  // 暂存删除与改名前的路径已不在索引清单中。
  const records = history(head, scope, tracked.filter(file => scope.some(dir => covers(dir, file))));
  const { modules, ...excluded } = queueCandidates(records, options);

  // 2. 仅测候选。已抽样为低也不能跳过未测、超标或带未提交文件的模块。
  const { queueMeter } = await import("./complexity-report.mjs");
  const meter = queueMeter(options.frontend);
  const links = new Set(excluded.links);
  const measure = file => links.has(file) ? { reason: "链接未跟随", lines: null } : meter(file);
  const clean = [];
  const pending = [];
  const skipped = [];
  for (const [path, files] of modules) {
    const row = await queueRow(path, files, dirty, measure, excluded.noInline);
    if (!row.files.length && !row.pending.length) continue;
    if (row.pending.length) pending.push(row);
    else if (!options.after.length && row.over === 0 && options.low.includes(path)) skipped.push(row);
    else clean.push(row);
  }
  const ranked = [...rankQueue(clean), ...rankQueue(pending)];
  const reviews = queueReviews(ranked, excluded, options);
  return { head, scope, queue: ranked, ...excluded, skipped, gaps: records.gaps, reviews, next: nextModule(ranked[0], reviews) };
}

// 查重证据只读原始 JSON。运行范围和配置由记录人声明，不执行证据中的内容。
const detectors = {
  jscpd: { version: "5.4.2", params: { minLines: 5, minTokens: 50 } },
  pylint: { version: "4.1.3", params: { minSimilarityLines: 5 } },
};

function checkDetector({ tool, version, params }) {
  if (typeof tool !== "string" || !Object.hasOwn(detectors, tool)) throw new InvalidEvidence("查重工具不支持");
  const fixed = detectors[tool];
  if (version !== fixed.version) throw new InvalidEvidence("查重工具版本不符");
  const keys = Object.keys(fixed.params);
  if (!params || Object.keys(params).length !== keys.length || keys.some(key => params[key] !== fixed.params[key])) {
    throw new InvalidEvidence("查重参数不符");
  }
  return fixed.params;
}

function reportPath(value) {
  const file = typeof value === "string" ? value.replace(/^\.\//u, "") : "";
  if (!validModule(file)) throw new InvalidEvidence("清单路径必须是仓库相对路径");
  return file;
}

function scopeList(items) {
  if (!Array.isArray(items)) throw new InvalidEvidence("范围需要路径清单");
  return items.map(path => path === "." ? path : reportPath(path)).sort();
}

function productionList({ files, tests = [], production = [], tool }) {
  if (!Array.isArray(files) || !files.length || !Array.isArray(tests)) throw new InvalidEvidence("缺少生产清单或测试范围无效");
  const options = scopeOptions({ production, tests });
  const paths = files.map(reportPath).sort();
  if (new Set(paths).size !== paths.length) throw new InvalidEvidence("清单路径重复");
  for (const file of paths) {
    if (testFile(file, options) || fileGroup(file, options) !== "supported") {
      throw new InvalidEvidence(file + " 属于测试、副本或非支持的生产源码");
    }
    if (tool === "pylint" && !file.endsWith(".py")) throw new InvalidEvidence("Pylint 只核对 Python 生产文件");
  }
  return { files: paths, ...options };
}

// jscpd 可能去掉所有输入共有的目录前缀，不能只用文件名猜测归属。
function clonePaths(files) {
  const prefix = files[0].split("/");
  prefix.pop();
  while (prefix.length && !files.every(file => covers(prefix.join("/"), file))) prefix.pop();
  const paths = new Map();
  for (const file of files) {
    const short = file.split("/").slice(prefix.length).join("/");
    for (const name of new Set([file, short])) {
      if (paths.has(name)) throw new InvalidEvidence("查重路径存在多种解释");
      paths.set(name, file);
    }
  }
  return paths;
}

function cloneRange(entry, paths) {
  const file = paths.get(reportPath(entry?.name));
  if (!file || !Number.isSafeInteger(entry.start) || entry.start < 1
      || !Number.isSafeInteger(entry.end) || entry.end - entry.start + 1 < detectors.jscpd.params.minLines) {
    throw new InvalidEvidence("重复区间或文件不符");
  }
  return JSON.stringify([file, entry.start, entry.end]);
}

function clonePair(pair, paths) {
  const { firstFile, secondFile, lines, tokens } = pair;
  const ranges = [cloneRange(firstFile, paths), cloneRange(secondFile, paths)].sort();
  const { minTokens } = detectors.jscpd.params;
  if (ranges[0] === ranges[1] || !Number.isSafeInteger(tokens) || tokens < minTokens
      || lines !== firstFile.end - firstFile.start + 1) {
    throw new InvalidEvidence("重复对明细与行数或阈值不符");
  }
  return JSON.stringify(ranges);
}

function cloneSummary(rows, summary) {
  const lines = rows.reduce((sum, row) => sum + row.lines, 0);
  const tokens = rows.reduce((sum, row) => sum + row.tokens, 0);
  if (!Number.isSafeInteger(lines) || !Number.isSafeInteger(tokens) || summary?.clones !== rows.length
      || summary.duplicatedLines !== lines || summary.duplicatedTokens !== tokens) {
    throw new InvalidEvidence("查重摘要与明细不符");
  }
  return { pairs: rows.length, lines };
}

function pairsByFormat(rows, files, formats) {
  const paths = clonePaths(files);
  const seen = new Set();
  const byFormat = new Map();
  for (const pair of rows) {
    if (!cleanLine(pair?.format) || !Object.hasOwn(formats, pair.format)) throw new InvalidEvidence("缺少分格式摘要");
    const key = clonePair(pair, paths);
    if (seen.has(key)) throw new InvalidEvidence("重复对重复登记");
    seen.add(key);
    if (!byFormat.has(pair.format)) byFormat.set(pair.format, []);
    byFormat.get(pair.format).push(pair);
  }
  return byFormat;
}

function cloneCounts(report, files) {
  const { total, formats } = report?.statistics ?? {};
  if (!Array.isArray(report?.duplicates) || total?.sources !== files.length
      || !formats || typeof formats !== "object" || Array.isArray(formats)) throw new InvalidEvidence("查重范围或报告不完整");
  const byFormat = pairsByFormat(report.duplicates, files, formats);
  let sources = 0;
  for (const [format, row] of Object.entries(formats)) {
    cloneSummary(byFormat.get(format) ?? [], row);
    if (!Number.isSafeInteger(row.sources) || row.sources < 1) throw new InvalidEvidence("分格式来源无效");
    sources += row.sources;
  }
  if (sources !== total.sources) throw new InvalidEvidence("分格式来源不符");
  return cloneSummary(report.duplicates, total);
}

function similarRange(value, files) {
  const match = /^==(.+):\[(\d+):(\d+)\]$/u.exec(value);
  if (!match) throw new InvalidEvidence("R0801 区间不完整");
  const [, name, from, to] = match;
  const suffix = name.replaceAll(".", "/") + ".py";
  const paths = files.filter(file => file === suffix || file.endsWith("/" + suffix));
  if (paths.length !== 1 || !Number.isSafeInteger(+to) || +to - +from < detectors.pylint.params.minSimilarityLines) {
    throw new InvalidEvidence("R0801 模块无法唯一定位或区间无效");
  }
  return { key: JSON.stringify([paths[0], +from, +to]), length: +to - +from };
}

function similarGroup(row, files) {
  if (row?.["message-id"] !== "R0801" || row.symbol !== "duplicate-code" || row.type !== "refactor"
      || !files.includes(reportPath(row.path)) || typeof row.message !== "string") {
    throw new InvalidEvidence("Pylint 只接受清单内的 R0801");
  }
  const [title, ...lines] = row.message.split(/\r?\n/u);
  const count = Number(/^Similar lines in (\d+) files$/u.exec(title)?.[1]);
  if (!Number.isSafeInteger(count) || count < 2 || lines.slice(count).filter(line => line.trim()).length < detectors.pylint.params.minSimilarityLines) {
    throw new InvalidEvidence("R0801 组明细不完整");
  }
  const entries = lines.slice(0, count).map(value => similarRange(value, files));
  const body = lines.slice(count);
  if (body.at(-1) === "") body.pop();
  if (body.length !== entries[0].length || body.some(line => line.startsWith("=="))) {
    throw new InvalidEvidence("R0801 区间与正文不符");
  }
  const ranges = entries.map(entry => entry.key).sort();
  if (new Set(ranges).size !== count) throw new InvalidEvidence("R0801 区间重复");
  return JSON.stringify(ranges);
}

function groupCounts(report, files, exit) {
  if (!Array.isArray(report) || exit !== (report.length ? 8 : 0)) throw new InvalidEvidence("Pylint 退出码与明细不符");
  const groups = new Set(report.map(row => similarGroup(row, files)));
  if (groups.size !== report.length) throw new InvalidEvidence("R0801 组重复登记");
  return { groups: groups.size };
}

function measuredDuplicates(root, side, run) {
  const params = checkDetector(run);
  const { tool, version, context, exit } = run;
  if (run.status !== "measured" || run.complete !== true || !cleanLine(context)) throw new InvalidEvidence("缺少完整运行声明或配置上下文");
  if (tool === "jscpd" && exit !== 0) throw new InvalidEvidence("jscpd 运行失败");
  const { files, tests, production } = productionList(run);
  const report = parseRecord(metricInput(root, side + ".json", run.sha256));
  const counts = tool === "jscpd" ? cloneCounts(report, files) : groupCounts(report, files, exit);
  return { status: "measured", tool, version, params, context, files, tests, production, counts, sha256: run.sha256 };
}

function duplicateSide(root, side, run) {
  if (["not_run", "failed"].includes(run?.status) && cleanLine(run.reason)) {
    return { status: run.status, counts: null, reason: run.reason };
  }
  try {
    return measuredDuplicates(root, side, run ?? {});
  } catch (error) {
    if (error instanceof InvalidEvidence) return { status: "incomplete", counts: null, reason: error.message };
    if (inputError(error)) {
      return { status: "incomplete", counts: null, reason: side + ".json 缺失、不可读或格式不符" };
    }
    throw error;
  }
}

function duplicates(head, [directory, flag, ref, ...scope]) {
  if (flag !== undefined && (flag !== "--base" || !ref || !scope.length)) throw new Error("需要 --base <基线> <范围…>");
  const context = flag ? metricContext(head, ref, scope) : null;
  const root = evidenceRoot(directory);
  const meta = readEvidence(root, "comparison.json");
  const comparison = compareDuplicates(root, meta);
  return { ...comparison, ...bindMetric(root, meta, context, comparison.delta !== null) };
}

function compareDuplicates(root, { before, after, manual = [] }) {
  if (!Array.isArray(manual) || !manual.every(cleanLine)) throw new InvalidEvidence("人工发现应逐条记录");
  const left = duplicateSide(root, "before", before);
  const right = duplicateSide(root, "after", after);
  const result = { before: left, after: right, lowerBound: true, manual, delta: null };
  if (!left.counts || !right.counts) return { ...result, reason: "缺少同口径实测值" };
  for (const key of ["tool", "version", "params", "context", "files", "tests", "production"]) {
    if (JSON.stringify(left[key]) !== JSON.stringify(right[key])) return { ...result, reason: key + " 不一致" };
  }
  result.delta = Object.fromEntries(Object.keys(left.counts).map(key => [key, right.counts[key] - left.counts[key]]));
  return result;
}

function pathReport(head, mode, args, binary) {
  if (mode === "references") return referenceReport(head, args);
  const ref = mode === "stats" ? args.shift() : null;
  const marker = args.indexOf("--complexity");
  const metrics = marker < 0 ? [] : args.splice(marker).slice(1);
  if (!args.length || !args.every(path => path === "." || valid(path))) throw new Error("需要仓库相对路径");
  if (mode === "history" && marker < 0) return history(head, args);
  if (mode === "stats" && ref) {
    const stats = statistics(head, ref, args);
    if (marker < 0) return stats;
    return metricReport({ ...stats, gaps: [] }, metrics, binary);
  }
  throw new Error("用法：references <文件> <标识符>、queue [模块…]、duplicates <证据目录>、snapshot <证据目录>、draft <范围> <证据目录> [--index] [--commitlint]、evidence <证据目录>、history <路径...> 或 stats <基线提交> <路径...> [--complexity <已有报告参数>]");
}

function ruffOption(mode, args) {
  if (!["capture-ruff", "delivery", "metric-snapshot", "stats"].includes(mode) || args[0] !== "--verify-ruff") return;
  const [, binary] = args.splice(0, 2);
  if (!binary || !isAbsolute(binary)) throw new Error("请指定可信 Ruff 程序的绝对路径");
  if (mode === "stats" && args.indexOf("--complexity") !== args.length - 2) {
    throw new Error("重验时需要 --complexity <证据目录>");
  }
  return binary;
}

async function main([mode, ...args]) {
  if (git("rev-parse", "--show-prefix") !== "\n") throw new Error("请在仓库根运行");
  const head = git("rev-parse", "--verify", "HEAD").trim();
  if (mode === "duplicates") return duplicates(head, args);
  const binary = ruffOption(mode, args);
  if (mode === "delivery") return delivery(head, args, binary);
  if (mode === "capture-ruff") return captureRuff(head, args, binary);
  if (mode === "metric-snapshot") return captureMetric(head, args, binary);
  if (mode === "queue") return queue(head, args);
  if (mode === "evidence" && args.length === 1) return evidence(head, evidenceRoot(args[0]));
  if (mode === "snapshot" && args.length === 1) {
    const plan = loadPlan(evidenceRoot(args[0]));
    if (!ancestor(plan.base, head)) throw new Error("起点不是祖先");
    return collectSnapshot(plan).snapshot;
  }
  if (mode === "draft" && args.length >= 2) {
    const flags = args.slice(2);
    if (!flags.every(flag => ["--index", "--commitlint"].includes(flag))) throw new Error("未知拟稿选项");
    const result = draft(head, args[0], evidenceRoot(args[1]), flags);
    delete result.outsideImpact;
    return result;
  }
  return pathReport(head, mode, args, binary);
}

try {
  const result = await main(process.argv.slice(2));
  if (result.ready === false) process.exitCode = 1;
  process.stdout.write(JSON.stringify(result, null, 2) + "\n");
} catch (error) {
  process.stderr.write("无法核验：" + error.message + "\n");
  process.exitCode = 1;
}
