// 按当前仓库的提交树与最终差异输出清理证据，不写工作区、索引或进度文件。
import { spawnSync } from "node:child_process";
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

function history(head, scope) {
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
  const paths = [...new Set(candidates)].sort().map(path => classify(path, entries, precedes, shallow));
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

function main([mode, ...args]) {
  if (git("rev-parse", "--show-prefix") !== "\n") throw new Error("请在仓库根运行");
  const head = git("rev-parse", "--verify", "HEAD").trim();
  const ref = mode === "stats" ? args.shift() : null;
  const marker = args.indexOf("--complexity");
  const metrics = marker < 0 ? [] : args.splice(marker).slice(1);
  if (!args.length || !args.every(path => path === "." || valid(path))) throw new Error("需要仓库相对路径");
  if (mode === "history" && marker < 0) return history(head, args);
  if (mode === "stats" && ref) return statistics(head, ref, args, metrics);
  throw new Error("用法：history <路径...> 或 stats <基线提交> <路径...> [--complexity <已有报告参数>]");
}

try {
  process.stdout.write(JSON.stringify(main(process.argv.slice(2)), null, 2) + "\n");
} catch (error) {
  process.stderr.write("无法核验：" + error.message + "\n");
  process.exitCode = 1;
}
