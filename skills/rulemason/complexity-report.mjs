// 从两侧完整的 Ruff 或 ESLint 输出生成可复算的逐函数复杂度报告。
import { execFile, spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { lstatSync, readFileSync, realpathSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export class DiagnosticError extends Error {}

function relativeFile(root, filename) {
  // 存下的 JSON 可以拿到另一种操作系统复算，按取数时的根路径解释。
  const paths = /^(?:[a-z]:[\\/]|\\\\)/iu.test(root) ? path.win32 : path.posix;
  if (!paths.isAbsolute(root) || typeof filename !== "string" || !paths.isAbsolute(filename)) {
    throw new DiagnosticError("lint 输出缺少文件的绝对路径");
  }
  const rel = paths.relative(root, filename);
  if (!rel || rel === ".." || rel.startsWith(".." + paths.sep) || paths.isAbsolute(rel)) {
    throw new DiagnosticError("文件位于所给仓库根以外：" + filename);
  }
  return rel.split(paths.sep).join("/");
}

function record(file, name, line, value) {
  const score = Number(value);
  if (!Number.isSafeInteger(line) || line < 1 || !Number.isSafeInteger(score) || score < 1) {
    throw new DiagnosticError(file + "：无效的行号或复杂度");
  }
  return { file, name, line, score };
}

function ruffRecords(root, entries) {
  return entries.map(entry => {
    if (typeof entry?.message !== "string") throw new DiagnosticError("Ruff 诊断消息无效");
    const match = /^`([^`]+)` is too complex \((\d+) > 0\)$/u.exec(entry?.message);
    if (entry?.code !== "C901" || !match) {
      throw new DiagnosticError("需要零阈值 C901 输出：" + entry?.message);
    }
    return record(relativeFile(root, entry.filename), match[1], entry.location?.row, match[2]);
  });
}

function eslintRecord(file, entry) {
  const match = /^(.+) has a complexity of (\d+)\. Maximum allowed is 0\.$/su.exec(entry?.message);
  if (!match) {
    throw new DiagnosticError(file + "：无法识别零阈值 complexity 告警：" + entry?.message);
  }
  // ESLint 给具名方法加引号，私有方法带 #；其余无名回调只按行定位。
  const label = match[1];
  const named = / '([\s\S]*)'$| (#[^\s]+)$/u.exec(label);
  let name = named?.[1] ?? named?.[2] ?? null;
  if (label === "Constructor") name = "constructor";
  return record(file, name, entry.line, match[2]);
}

function eslintRecords(root, entries) {
  const seen = new Set();
  return entries.flatMap(entry => {
    const file = relativeFile(root, entry?.filePath);
    if (seen.has(file)) throw new DiagnosticError("文件重复：" + file);
    seen.add(file);
    if (!Array.isArray(entry.messages) || !Array.isArray(entry.suppressedMessages)) {
      throw new DiagnosticError(file + "：ESLint 输出缺少消息列表");
    }
    const rows = [];
    for (const msg of [...entry.messages, ...entry.suppressedMessages]) {
      if (typeof msg?.message !== "string") throw new DiagnosticError(file + "：ESLint 诊断消息无效");
      if (msg.fatal || (!msg.ruleId && /ignored|no matching configuration|parsing error/iu.test(msg.message))) {
        throw new DiagnosticError(file + "：" + msg.message);
      }
      if (msg.ruleId === "complexity") rows.push(eslintRecord(file, msg));
    }
    return rows;
  });
}

function readSide(side, tool, root, input) {
  try {
    const entries = JSON.parse(readFileSync(input, "utf8"));
    if (!Array.isArray(entries)) throw new DiagnosticError("lint JSON 应为数组");
    return tool === "ruff" ? ruffRecords(root, entries) : eslintRecords(root, entries);
  } catch (error) {
    throw new DiagnosticError(side + " " + input + "：" + error.message, { cause: error });
  }
}

function compare(a, b) {
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

function groupsByFunction(before, after) {
  const groups = new Map();
  for (const [side, rows] of [["before", before], ["after", after]]) {
    for (const item of rows) {
      const { file, name } = item;
      const key = JSON.stringify([file, name]);
      if (!groups.has(key)) groups.set(key, { file, name, before: [], after: [] });
      groups.get(key)[side].push(item);
    }
  }
  return [...groups.values()].sort((a, b) => compare(a.file, b.file) || compare(a.name ?? "", b.name ?? "")
    || Number(a.name !== null) - Number(b.name !== null));
}

function tableRow(cells) {
  // 文件名与属性名可能包含 Markdown 表格分隔符或换行。
  const escape = value => String(value).replace(/[\\|&<>\x60*_[\]~\r\n]/gu, ch => "&#" + ch.codePointAt(0) + ";");
  return "| " + cells.map(escape).join(" | ") + " |";
}

function detailRows({ file, name, before, after }) {
  const row = (kind, old, current) => tableRow([file, name ?? "匿名", kind,
    old?.line ?? "—", old?.score ?? "—", current?.line ?? "—", current?.score ?? "—"]);
  if (name !== null && before.length <= 1 && after.length <= 1) {
    let kind = "配对";
    if (!before.length) kind = "新增";
    if (!after.length) kind = "消失";
    return [row(kind, before[0], after[0])];
  }
  const position = (a, b) => a.line - b.line || a.score - b.score;
  return [...before.sort(position).map(item => row("无法配对", item, null)),
    ...after.sort(position).map(item => row("无法配对", null, item))];
}

function summary(side, rows, threshold) {
  let max = 0, above = 0, equal = 0, branches = 0;
  for (const { score } of rows) {
    max = Math.max(max, score);
    if (score > threshold) above++;
    if (score === threshold) equal++;
    // 减 1 是去掉每个函数的基础复杂度，只剩分支。
    branches += score - 1;
  }
  return tableRow([side, max || "无", above, equal, branches]);
}

// 报表与统计入口共用同一套解析和配对逻辑，清单与告警分别核对。
function measuredPaths(tool, root, entries, listing) {
  if (tool === "eslint") return entries.map(row => relativeFile(root, row.filePath));
  const lines = listing.split(/\r?\n/u);
  if (lines.at(-1) === "") lines.pop();
  return lines.map(filename => relativeFile(root, filename));
}

function checkEslintCounts(row) {
  const errors = row.messages.filter(msg => msg.severity === 2).length;
  const warnings = row.messages.length - errors;
  for (const [key, value] of [["errorCount", errors], ["warningCount", warnings], ["fatalErrorCount", 0]]) {
    if (key in row && row[key] !== value) throw new DiagnosticError(row.filePath + " " + key + " 与诊断不符");
  }
  for (const msg of [...row.messages, ...row.suppressedMessages]) {
    if (!msg.ruleId || /Definition for rule .+ was not found/iu.test(msg.message)) {
      throw new DiagnosticError(row.filePath + " 存在未测或配置错误");
    }
  }
  return errors;
}

function checkDiagnostics(tool, entries, exit) {
  if (tool === "ruff") {
    if (exit !== Number(entries.length > 0)) throw new DiagnosticError("Ruff 退出码与诊断矛盾");
    return;
  }
  const errors = entries.map(checkEslintCounts).some(Boolean);
  if (exit !== Number(errors)) throw new DiagnosticError("ESLint 退出码与错误不符");
}

export function measureCoverage(run, files, entries, listing) {
  const { tool, root, exit } = run;
  if (!Array.isArray(entries)) throw new DiagnosticError("需要原始诊断数组");
  if (!path.posix.isAbsolute(root) && !path.win32.isAbsolute(root)) throw new DiagnosticError("需要绝对根路径");
  const rows = tool === "ruff" ? ruffRecords(root, entries) : eslintRecords(root, entries);
  checkDiagnostics(tool, entries, exit);
  const actual = measuredPaths(tool, root, entries, listing);
  const expected = new Set(files);
  const seen = new Set();
  for (const file of actual) {
    if (!expected.has(file) || seen.has(file)) throw new DiagnosticError("实测文件多出或重复 " + file);
    seen.add(file);
  }
  const missing = files.filter(file => !seen.has(file));
  if (missing.length) throw new DiagnosticError("漏测 " + missing.join("、"));
  for (const row of rows) {
    if (!seen.has(row.file)) throw new DiagnosticError("诊断超出实测范围 " + row.file);
  }
  return rows;
}

export function legacyReport(args, omitEmpty = false) {
  // 1. 两侧均读取成功后才生成输出，避免截断的汇报被误用。
  const [tool, limit, oldRoot, oldJson, newRoot, newJson] = args;
  const threshold = Number(limit);
  if (args.length !== 6 || !["eslint", "ruff"].includes(tool) || !limit?.trim()
      || !Number.isSafeInteger(threshold) || threshold < 0) {
    throw new DiagnosticError("用法：node complexity-report.mjs <ruff|eslint> <报告阈值> <改前根> <改前.json> <改后根> <改后.json>");
  }
  const before = readSide("改前", tool, oldRoot, oldJson);
  const after = readSide("改后", tool, newRoot, newJson);

  // 2. 按侧汇总，再列出来源位置与配对结果。
  if (omitEmpty && !before.length && !after.length) return null;
  return "旧输入未核实覆盖范围，表内仅统计收到的记录。\n\n" + complexityTable(tool, threshold, before, after);
}

export function changeTable({ common, renamed, added, removed }) {
  const lines = ["## 文件变化（仅配对文件参与下方对照）", "",
    "| 类型 | 改前路径 | 改后路径 | 范围 | 超限数 |", "| --- | --- | --- | --- | ---: |"];
  for (const path of common) lines.push(tableRow(["同路径", path, path, "配对", "—"]));
  for (const { from, path } of renamed) lines.push(tableRow(["纯改名", from, path, "配对", "—"]));
  for (const { path, group, over } of added) lines.push(tableRow(["新增文件", "—", path, group, over]));
  for (const { path, group, over } of removed) lines.push(tableRow(["移除文件", path, "—", group, over]));
  return lines.join("\n") + "\n\n";
}

export function complexityTable(tool, threshold, before, after) {
  const lines = ["## " + tool + " 复杂度（报告阈值 " + threshold + "）", "",
    "| 侧 | 最高 | 超过阈值 | 等于阈值 | 分支合计 |", "| --- | ---: | ---: | ---: | ---: |",
    summary("改前", before, threshold), summary("改后", after, threshold), "",
    "| 文件 | 函数 | 配对情况 | 改前行 | 改前值 | 改后行 | 改后值 |", "| --- | --- | --- | ---: | ---: | ---: | ---: |"];
  for (const group of groupsByFunction(before, after)) {
    for (const row of detailRows(group)) lines.push(row);
  }
  return lines.join("\n") + "\n";
}

// 增量审查只读基线对象和工作区文件。参数直接传给工具，不交给 shell。
const maxBuffer = 32 * 1024 * 1024;

function gitOutput(...args) {
  const result = spawnSync("git", args, { encoding: "utf8", maxBuffer });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error("git：" + (result.stderr.trim() || "未正常结束"));
  return result.stdout;
}

// 并行读写管道，避免大文件输入与诊断输出互相等待。每次只运行一个探针。
function runRuff(args, source, strict = false) {
  const options = { encoding: "utf8", maxBuffer, timeout: 10_000, killSignal: "SIGKILL" };
  return new Promise((resolve, reject) => {
    let sent = source === undefined;
    const child = execFile("ruff", args, options, (error, stdout, stderr) => {
      if (error?.killed) return reject(new Error("Ruff 超时（10 秒）", { cause: error }));
      // 仅检查模式允许退出码 1，诊断内容交给调用方核对。
      if (error?.code === "ENOENT") return reject(error);
      if (error && (source === undefined || error.code !== 1)) {
        return reject(new Error("ruff：" + (stderr.trim() || "未正常结束")));
      }
      if (!sent) return reject(new Error("Ruff 输入不完整"));
      if (strict && stderr.trim()) return reject(new Error(stderr.trim()));
      resolve(stdout);
    });
    child.stdin.on("error", () => { sent = false; });
    child.stdin.end(source, error => { sent = !error; });
  });
}

function scope(ref, tool) {
  const git = (...args) => gitOutput("--no-optional-locks", ...args);
  if (git("rev-parse", "--show-prefix").trim()) throw new Error("请在 Git 根目录运行");
  const base = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").trim();
  const tracked = git("diff", "--no-ext-diff", "--no-textconv", "--no-renames", "--name-only", "-z", base, "--");
  const others = git("ls-files", "-z", "--others", "--exclude-standard");
  const pattern = tool === "ruff" ? /\.pyi?$/u : /\.(?:[cm]?[jt]s|[jt]sx)$/u;
  const files = [...new Set((tracked + others).split("\0").filter(file => pattern.test(file)))].sort();
  const entries = new Map();
  if (files.length) {
    for (const line of git("ls-tree", "-rz", base).split("\0")) {
      const tab = line.indexOf("\t");
      if (tab >= 0) entries.set(line.slice(tab + 1), line.slice(0, tab));
    }
  }
  return { base, files, entries };
}

function baselineSource(entry) {
  if (!entry) return null;
  const [mode, type, oid] = entry.split(" ");
  if (type !== "blob" || !mode.startsWith("100")) throw new Error("基线为链接或非常规文件");
  return gitOutput("cat-file", "blob", oid);
}

function workingSource(file) {
  // 逐级排除链接，避免通过被替换成链接的父目录读取仓库外文件。
  let current = "";
  for (const part of file.split("/")) {
    current = path.join(current, part);
    const stat = lstatSync(current, { throwIfNoEntry: false });
    if (!stat) return null;
    if (stat.isSymbolicLink()) throw new Error("不读取符号链接");
    if (current === path.normalize(file) && !stat.isFile()) throw new Error("不是普通文件");
  }
  return readFileSync(current, "utf8");
}

function parameterRole(code, owner, line, column) {
  if (code === "ARG005") return "匿名函数，核对回调签名";
  if (/\*\s*$/u.test([...line].slice(0, column - 1).join(""))) return "可变参数，核对转发约定";
  if (code !== "ARG001") return "方法，核对接口或重写约定";
  if (/^(?:on_|handle_|callback(?:_|$))/u.test(owner)) return "回调命名，核对框架签名";
  return "普通函数，核对调用方";
}

async function ruffDiagnostics(file, source, options, strict = true) {
  const rows = JSON.parse(await runRuff(["check", "--no-cache", ...options, "--output-format", "json",
    "--stdin-filename", path.resolve(file), "-"], source, strict));
  if (!Array.isArray(rows) || (strict && rows.some(row => relativeFile(process.cwd(), row.filename) !== file))) {
    throw new Error("Ruff 文件不匹配");
  }
  return rows;
}

function complexityDiagnostics(file, source, select, strict = true) {
  return ruffDiagnostics(file, source, ["--isolated", "--ignore-noqa", "--select", select,
    "--config", "lint.mccabe.max-complexity=0"], strict);
}

async function pythonMetrics(file, source) {
  const rows = await complexityDiagnostics(file, source, "C901,ARG", false);
  const functions = ruffRecords(process.cwd(), rows.filter(row => !row.code?.startsWith("ARG")));
  const hints = [];
  const lines = source.split("\n");
  for (const row of rows) {
    if (!row.code?.startsWith("ARG")) continue;
    const line = row.location.row;
    const owner = functions.filter(fn => fn.line <= line).at(-1);
    const param = /`([^`]+)`$/u.exec(row.message)?.[1];
    if (!param) throw new Error("不能识别 Ruff 参数诊断");
    const role = parameterRole(row.code, owner?.name, lines[line - 1], row.location.column);
    hints.push({ line, key: [owner?.name, row.code, param], label: "未用参数候选 " + param + "（" + role + "），先核对回调或接口" });
  }
  return { functions, hints };
}

// 只找同一语句列表中紧邻的两个调用，单条 return 与外层声明不参与。
function siblingCalls(context) {
  function enclosingName(block) {
    const fn = context.sourceCode.getAncestors(block).reverse().find(node => /Function/u.test(node.type));
    const binding = fn?.parent;
    return fn?.id?.name ?? binding?.id?.name ?? binding?.key?.name;
  }

  function inspect(block) {
    const { body } = block;
    if (body.length < 2) return;
    const owner = enclosingName(block);
    for (let i = 1; i < body.length; i++) {
      const prev = body[i - 1], next = body[i];
      if (prev.expression?.type !== "CallExpression" || next.expression?.type !== "CallExpression") continue;
      if (prev.loc.end.line !== next.loc.start.line) continue;
      const pair = [owner, context.sourceCode.getText(prev), context.sourceCode.getText(next)];
      context.report({ node: next, message: JSON.stringify(pair) });
    }
  }
  return { Program: inspect, BlockStatement: inspect };
}

async function frontendMetrics() {
  const root = path.resolve(process.env.PROBE_ROOT || ".");
  const require = createRequire(path.join(root, "package.json"));
  const { Linter } = require("eslint");
  if (Number.parseInt(Linter.version, 10) < 9) throw new Error("需要 ESLint 9 或以上");
  process.env.PROBE_ROOT = root;
  process.env.PROBE_MAX = "0";
  const { default: config } = await import("./complexity-probe.mjs");
  const linter = new Linter();
  const trial = {
    plugins: { trial: { rules: { calls: { create: siblingCalls } } } },
    rules: { "trial/calls": "warn" },
  };
  function measure(file, source, sourceType) {
    const rules = [...config, trial];
    if (sourceType) rules.push({ languageOptions: { sourceType, parserOptions: { ecmaFeatures: { jsx: false } } } });
    const messages = linter.verify(source, rules, { filename: file, allowInlineConfig: false });
    const error = messages.find(m => m.fatal || !m.ruleId);
    if (error) throw new Error(error.message);
    const functions = eslintRecords(process.cwd(), [{ filePath: path.resolve(file), messages, suppressedMessages: [] }]);
    const hints = messages.filter(m => m.ruleId === "trial/calls")
      .map(m => ({ line: m.line, key: m.message, label: "同行连续调用（试验），核对是否分行" }));
    return { functions, hints };
  }
  return { version: "ESLint " + Linter.version, measure };
}

// 一个旧项只抵消一个新项，保留重复项的实际次数。
function unmatched(items, previous, keyOf) {
  const counts = new Map();
  for (const item of previous) {
    const key = keyOf(item);
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  return items.filter(item => {
    const key = keyOf(item);
    const count = counts.get(key);
    if (!count) return true;
    counts.set(key, count - 1);
    return false;
  });
}

function addedHints(file, before, after) {
  const fresh = unmatched(after, before, item => JSON.stringify(item.key));
  return [...new Set(fresh.map(item => tableRow([file, "—", item.label, "—", "—", item.line, "—"])))];
}

function sampleFunctions(metrics, source) {
  const lines = source.split("\n");
  for (const fn of metrics.functions) {
    // 片段仅提供复核线索，不据此配对或输出源代码。
    const sample = lines.slice(fn.line - 1, fn.line + 2).map(line => line.trim());
    if (fn.name) sample[0] = sample[0].replace(fn.name, "");
    fn.sample = sample.join("\n");
  }
  return metrics;
}

function migrationCheck(groups, incomplete) {
  const removed = groups.filter(g => g.before.length > g.after.length).flatMap(g => g.before);
  const candidates = [...removed, ...incomplete];
  const files = new Set(removed.map(fn => fn.file));
  const names = new Set(candidates.map(fn => fn.name));
  const samples = new Set(candidates.map(fn => fn.sample));
  return fn => files.has(fn.file) || names.has(fn.name) || samples.has(fn.sample);
}

function riskOrder(group, limit, suspect) {
  const { before, after, name } = group;
  if (name === null || before.length > 1 || after.length !== 1) return 2;
  const [now] = after, [old] = before;
  if (now.score <= limit || (old && now.score <= old.score)) return 3;
  if (!old && suspect(now)) return 2;
  return !old || old.score <= limit ? 0 : 1;
}

function deltaRows(group, limit, suspect) {
  const { file, name, before, after } = group;
  const row = (label, old, now) => tableRow([file, name ?? "匿名", label,
    old?.line ?? "—", old?.score ?? "—", now?.line ?? "—", now?.score ?? "—"]);
  if (name === null || before.length > 1 || after.length > 1) {
    // 无法稳定配对时只列需要复核的超标项，避免把普通匿名回调全列一遍。
    if (![...before, ...after].some(item => item.score > limit)) return [];
    const reason = name === null ? "无法确认（匿名）" : "无法确认（同名）";
    const key = item => JSON.stringify([item.line, item.score]);
    return [...unmatched(before, after, key).map(old => row(reason, old)),
      ...unmatched(after, before, key).map(now => row(reason, null, now))];
  }
  const [old] = before, [now] = after;
  if (!now) return [row("无法确认（移除、移动或拆分）", old)];
  if (!old) {
    if (now.score <= limit) return [];
    return [row(suspect(now) ? "无法确认（超标，复核移动或改名）" : "新增超标", null, now)];
  }
  if (old.score === now.score) return [];
  if (now.score < old.score) return [row("改善", old, now)];
  if (now.score <= limit) return [row("增加，未超标", old, now)];
  return [row(old.score > limit ? "继续恶化" : "新超标", old, now)];
}

async function measurePython(file, source) {
  let over;
  try {
    const rows = await complexityDiagnostics(file, source, "C901");
    over = ruffRecords(process.cwd(), rows).filter(fn => fn.score > 10).length;
  } catch (error) {
    if (error.cause?.killed) return { reason: error.message };
    return { reason: error.code === "ENOENT" ? "缺少 Ruff" : "Ruff 失败或无法解析" };
  }
  // 软指标保留项目豁免。即使项目配置无效，也保留已核实的硬指标。
  try {
    const rows = await ruffDiagnostics(file, source, ["--no-fix", "--no-fix-only", "--select", "ARG,ERA,BLE,S110,T201"]);
    const valid = rows.every(row => /^(ARG\d+|ERA\d+|BLE\d+|S110|T201)$/u.test(row.code));
    if (!valid) return { over, softReason: "Ruff 软指标输出无法解析" };
    return { over, soft: rows.length };
  } catch (error) {
    if (error.cause?.killed) return { over, softReason: error.message };
    return { over, softReason: "Ruff 软指标检查失败，请核对项目配置" };
  }
}

// 只解析地址，不请求资源。路径中的 HTML 实体可能改变协议，保留为未测。
function externalScript(attrs) {
  const match = /^\s*src\s*=\s*(?:"([^"]+)"|'([^']+)')\s*$/iu.exec(attrs);
  if (!match) return false;
  const src = match[1] ?? match[2];
  if (/[\s\p{Cc}\\]|^[^?]*&|^[?#]/u.test(src)) return false;
  try {
    const url = new URL(src, "https://example.invalid/");
    return url.protocol === "https:" || url.protocol === "http:";
  } catch (error) {
    if (error.code === "ERR_INVALID_URL") return false;
    throw error;
  }
}

// 仅接受边界明确的 script 子集，遇到嵌套、动态模板或不认识的属性就留给人工核对。
function htmlScripts(file, source) {
  const raw = /<!--[\s\S]*?-->|<(template|textarea|noscript|title|style|xmp|iframe|noembed)\b[^>]*>[\s\S]*?<\/\1\s*>/giu;
  // 不改写脚本中的字符串。只在检查标签上下文时遮住普通注释和原始文本。
  const markup = source.replace(raw, part => /<script\b/iu.test(part) ? "<!--" : " ");
  if (/<!--|<(?:template|textarea|noscript|title|style|xmp|iframe|plaintext|noembed)\b/iu.test(markup)) return null;
  if (/<%|<\?|\{\{|<[^>]+<script/iu.test(source)) return null;
  const scripts = [];
  const parts = source.split(/<script(?=[\s/>]|$)/iu);
  const ambiguous = /<\/script\b|<[a-z](?:[^<>"']|"[^"]*"|'[^']*')*?[\s/]on\w+\s*=|javascript\s*:/iu;
  if (ambiguous.test(parts.shift())) return null;
  for (const part of parts) {
    const match = /^([^<>]*)>([\s\S]*?)<\/script\s*>([\s\S]*)$/iu.exec(part);
    if (!match || ambiguous.test(match[3])) return null;
    const [, attrs, body] = match;
    if (!body.trim() && externalScript(attrs)) continue;
    if (!/^\s*(?:type\s*=\s*(?:"(?:module|text\/javascript)"|'(?:module|text\/javascript)'))?\s*$/iu.test(attrs)) return null;
    if (body.trim()) scripts.push({ file: file + ".js", source: body, sourceType: /module/iu.test(attrs) ? "module" : "script" });
  }
  return scripts;
}

function queueSources(file, source) {
  if (/\.html$/iu.test(file)) return htmlScripts(file, source);
  return /\.(?:[cm]?[jt]s|[jt]sx)$/u.test(file) ? [{ file, source }] : null;
}

// 队列只取当前内容，不把增量审查的变化数当作存量。
export function queueMeter(frontend) {
  let probe;
  return async file => {
    let source;
    try {
      source = workingSource(file);
    } catch {
      return { reason: "链接或文件不可读", lines: null };
    }
    if (source === null) return { lines: null, reason: "工作区已删除" };
    const lines = source ? source.split(/\r\n?|\n/u).length - Number(/[\r\n]$/u.test(source)) : 0;
    if (source.includes("\u0000") || source.includes("\ufffd")) return { lines, reason: "无法确认文本编码" };
    if (/\.pyi?$/iu.test(file)) return { lines, ...await measurePython(file, source) };
    const sources = queueSources(file, source);
    if (!sources) return { lines, reason: "前端文件需单独核对" };
    if (!sources.length) return { noInline: true };
    if (!frontend) return { lines, reason: "未启用可信前端探针" };
    try {
      probe ??= frontendMetrics();
      const { measure } = await probe;
      const functions = sources.flatMap(unit => measure(unit.file, unit.source, unit.sourceType).functions);
      return { lines, over: functions.filter(fn => fn.score > 15).length, softReason: "前端不适用 Ruff 软指标" };
    } catch (error) {
      if (error.code === "MODULE_NOT_FOUND" && error.message.includes("'eslint'")) return { lines, reason: "缺少 ESLint" };
      return { lines, reason: "ESLint 或解析器不可用，或语法错误" };
    }
  };
}

async function changes([tool, value, ref, ...exempt]) {
  const limit = Number(value);
  if (!["ruff", "eslint"].includes(tool) || !Number.isSafeInteger(limit) || limit < 1 || !ref) {
    throw new Error("用法：--changes <ruff|eslint> <基础上限> <基线提交> [豁免路径...]");
  }
  try {
    // 1. 两侧均成功才接收这个文件，缺测不能解释为没有函数。
    const { base, files, entries } = scope(ref, tool);
    const title = "## " + tool + " 增量审查（" + base + " → 工作区，上限 " + limit + "）\n";
    if (!files.length) return title + "无检查对象\n";
    const { version, measure } = tool === "ruff"
      ? { version: (await runRuff(["--version"])).trim(), measure: pythonMetrics }
      : await frontendMetrics();
    const before = [], after = [], notes = [], gaps = [];
    const incomplete = [];
    const read = async (file, text) => text === null ? { functions: [], hints: [] }
      : sampleFunctions(await measure(file, text), text);
    for (const file of files) {
      let a;
      try {
        a = await read(file, baselineSource(entries.get(file)));
        const b = await read(file, workingSource(file));
        before.push(...a.functions);
        after.push(...b.functions);
        notes.push(...addedHints(file, a.hints, b.hints));
      } catch (error) {
        if (a) incomplete.push(...a.functions);
        gaps.push(tableRow([file, "—", "未测：" + error.message, "—", "—", "—", "—"]));
      }
    }

    // 2. 只对有迁移线索的函数保留疑问，同等级沿用原文件和函数顺序。
    const groups = groupsByFunction(before, after);
    const suspect = migrationCheck(groups, incomplete);
    const priority = group => riskOrder(group, limit, suspect);
    groups.sort((a, b) => priority(a) - priority(b));
    const details = groups.flatMap(g => deltaRows(g, limit, suspect));
    const lines = [title, version + "，范围 " + files.length + " 个文件", "",
      "| 文件 | 范围 |", "| --- | --- |",
      ...files.map(file => tableRow([file, exempt.includes(file) ? "豁免文件，重点复核" : "按基础上限"])),
      "", "| 文件 | 函数 | 提醒 | 改前行 | 改前值 | 改后行 | 改后值 |",
      "| --- | --- | --- | ---: | ---: | ---: | ---: |", ...gaps, ...details, ...notes];
    if (!gaps.length && !details.length && !notes.length) lines.push("无增量提醒");
    return lines.join("\n") + "\n";
  } catch (error) {
    return tool + " 未测：" + error.message + "\n";
  }
}

if (realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const args = process.argv.slice(2);
    process.stdout.write(args[0] === "--changes" ? await changes(args.slice(1)) : legacyReport(args));
  } catch (error) {
    process.stderr.write(error.message + "\n");
    process.exitCode = 1;
  }
}
