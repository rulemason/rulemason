// 从两侧完整的 Ruff 或 ESLint 输出生成可复算的逐函数复杂度报告。
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { lstatSync, readFileSync } from "node:fs";
import path from "node:path";

function relativeFile(root, filename) {
  // 存下的 JSON 可以拿到另一种操作系统复算，按取数时的根路径解释。
  const paths = /^(?:[a-z]:[\\/]|\\\\)/iu.test(root) ? path.win32 : path.posix;
  if (!paths.isAbsolute(root) || typeof filename !== "string" || !paths.isAbsolute(filename)) {
    throw new Error("lint 输出缺少文件的绝对路径");
  }
  const rel = paths.relative(root, filename);
  if (!rel || rel === ".." || rel.startsWith(".." + paths.sep) || paths.isAbsolute(rel)) {
    throw new Error("文件位于所给仓库根以外：" + filename);
  }
  return rel.split(paths.sep).join("/");
}

function record(file, name, line, value) {
  const score = Number(value);
  if (!Number.isSafeInteger(line) || line < 1 || !Number.isSafeInteger(score) || score < 1) {
    throw new Error(file + "：无效的行号或复杂度");
  }
  return { file, name, line, score };
}

function ruffRecords(root, entries) {
  return entries.map(entry => {
    const match = /^`([^`]+)` is too complex \((\d+) > 0\)$/u.exec(entry.message);
    if (entry.code !== "C901" || !match) {
      throw new Error("需要零阈值 C901 输出：" + entry.message);
    }
    return record(relativeFile(root, entry.filename), match[1], entry.location?.row, match[2]);
  });
}

function eslintRecord(file, entry) {
  const match = /^(.+) has a complexity of (\d+)\. Maximum allowed is 0\.$/su.exec(entry.message);
  if (!match) {
    throw new Error(file + "：无法识别零阈值 complexity 告警：" + entry.message);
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
    const file = relativeFile(root, entry.filePath);
    if (seen.has(file)) throw new Error("文件重复：" + file);
    seen.add(file);
    if (!Array.isArray(entry.messages) || !Array.isArray(entry.suppressedMessages)) {
      throw new Error(file + "：ESLint 输出缺少消息列表");
    }
    const rows = [];
    for (const msg of [...entry.messages, ...entry.suppressedMessages]) {
      if (typeof msg.message !== "string" || msg.fatal || (!msg.ruleId && /ignored|no matching configuration|parsing error/iu.test(msg.message))) {
        throw new Error(file + "：" + msg.message);
      }
      if (msg.ruleId === "complexity") rows.push(eslintRecord(file, msg));
    }
    return rows;
  });
}

function readSide(side, tool, root, input) {
  try {
    const entries = JSON.parse(readFileSync(input, "utf8"));
    if (!Array.isArray(entries)) throw new Error("lint JSON 应为数组");
    return tool === "ruff" ? ruffRecords(root, entries) : eslintRecords(root, entries);
  } catch (error) {
    throw new Error(side + " " + input + "：" + error.message, { cause: error });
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

function report(args) {
  // 1. 两侧均读取成功后才生成输出，避免截断的汇报被误用。
  const [tool, limit, oldRoot, oldJson, newRoot, newJson] = args;
  const threshold = Number(limit);
  if (args.length !== 6 || !["eslint", "ruff"].includes(tool) || !limit?.trim()
      || !Number.isSafeInteger(threshold) || threshold < 0) {
    throw new Error("用法：node complexity-report.mjs <ruff|eslint> <报告阈值> <改前根> <改前.json> <改后根> <改后.json>");
  }
  const before = readSide("改前", tool, oldRoot, oldJson);
  const after = readSide("改后", tool, newRoot, newJson);

  // 2. 按侧汇总，再列出来源位置与配对结果。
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
function command(program, args, input) {
  const result = spawnSync(program, args, {
    input, encoding: "utf8", maxBuffer: 32 * 1024 * 1024,
  });
  if (result.error) throw result.error;
  // Ruff 发现诊断时返回 1，仍需解析实际内容。
  if (result.status !== 0 && !(program === "ruff" && input !== undefined && result.status === 1)) {
    throw new Error(program + "：" + (result.stderr.trim() || "未正常结束"));
  }
  return result.stdout;
}

function scope(ref, tool) {
  const git = (...args) => command("git", ["--no-optional-locks", ...args]);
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

function sources(file, entry) {
  let before = null;
  if (entry) {
    const [mode, type, oid] = entry.split(" ");
    if (type !== "blob" || !mode.startsWith("100")) throw new Error("基线为链接或非常规文件");
    before = command("git", ["cat-file", "blob", oid]);
  }
  // 逐级排除链接，避免通过被替换成链接的父目录读取仓库外文件。
  let current = "";
  for (const part of file.split("/")) {
    current = path.join(current, part);
    const stat = lstatSync(current, { throwIfNoEntry: false });
    if (!stat) return [before, null];
    if (stat.isSymbolicLink()) throw new Error("不读取符号链接");
    if (current === path.normalize(file) && !stat.isFile()) throw new Error("不是普通文件");
  }
  return [before, readFileSync(current, "utf8")];
}

function pythonMetrics(file, source) {
  const rows = JSON.parse(command("ruff", ["check", "--isolated", "--no-cache", "--ignore-noqa",
    "--select", "C901,ARG", "--config", "lint.mccabe.max-complexity=0", "--output-format", "json",
    "--stdin-filename", path.resolve(file), "-"], source));
  const functions = ruffRecords(process.cwd(), rows.filter(row => !row.code?.startsWith("ARG")));
  const hints = [];
  for (const row of rows) {
    if (!row.code?.startsWith("ARG")) continue;
    const line = row.location.row;
    const owner = functions.filter(fn => fn.line <= line).at(-1);
    const param = /`([^`]+)`$/u.exec(row.message)?.[1];
    if (!param) throw new Error("不能识别 Ruff 参数诊断");
    hints.push({ line, key: [owner?.name, row.code, param], label: "未用参数候选 " + param + "，先核对回调或接口" });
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
  function measure(file, source) {
    const messages = linter.verify(source, [...config, trial], { filename: file, allowInlineConfig: false });
    const error = messages.find(m => m.fatal || !m.ruleId);
    if (error) throw new Error(error.message);
    const functions = eslintRecords(process.cwd(), [{ filePath: path.resolve(file), messages, suppressedMessages: [] }]);
    const hints = messages.filter(m => m.ruleId === "trial/calls")
      .map(m => ({ line: m.line, key: m.message, label: "同行连续调用（试验），核对是否分行" }));
    return { functions, hints };
  }
  return { version: "ESLint " + Linter.version, measure };
}

function addedHints(file, before, after) {
  const counts = new Map();
  for (const item of before) {
    const key = JSON.stringify(item.key);
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  const notes = [];
  for (const item of after) {
    const key = JSON.stringify(item.key);
    const count = counts.get(key) || 0;
    if (count) counts.set(key, count - 1);
    else notes.push(tableRow([file, "—", item.label, "—", "—", item.line, "—"]));
  }
  return [...new Set(notes)];
}

function deltaRows(group, limit, uncertain) {
  const { file, name, before, after } = group;
  const row = (label, old, now) => tableRow([file, name ?? "匿名", label,
    old?.line ?? "—", old?.score ?? "—", now?.line ?? "—", now?.score ?? "—"]);
  if (name === null || before.length > 1 || after.length > 1) {
    // 无法稳定配对时只列需要复核的超标项，避免把普通匿名回调全列一遍。
    if (![...before, ...after].some(item => item.score > limit)) return [];
    const reason = name === null ? "无法确认（匿名）" : "无法确认（同名）";
    return [...before.map(old => row(reason, old)), ...after.map(now => row(reason, null, now))];
  }
  const [old] = before, [now] = after;
  if (!now) return [row("无法确认（移除、移动或拆分）", old)];
  if (!old) {
    if (now.score <= limit) return [];
    return [row(uncertain ? "无法确认（超标，复核移动或改名）" : "新增超标", null, now)];
  }
  if (old.score === now.score) return [];
  if (now.score < old.score) return [row("改善", old, now)];
  if (now.score <= limit) return [row("增加，未超标", old, now)];
  return [row(old.score > limit ? "继续恶化" : "新超标", old, now)];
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
      ? { version: command("ruff", ["--version"]).trim(), measure: pythonMetrics }
      : await frontendMetrics();
    const before = [], after = [], notes = [], gaps = [];
    const empty = { functions: [], hints: [] };
    for (const file of files) {
      try {
        const [a, b] = sources(file, entries.get(file)).map(text => text === null ? empty : measure(file, text));
        before.push(...a.functions);
        after.push(...b.functions);
        notes.push(...addedHints(file, a.hints, b.hints));
      } catch (error) {
        gaps.push(tableRow([file, "—", "未测：" + error.message, "—", "—", "—", "—"]));
      }
    }

    // 2. 有单侧消失或漏测时，另一侧的首次出现可能来自迁移。
    const groups = groupsByFunction(before, after);
    const uncertain = gaps.length > 0 || groups.some(g => g.before.length > g.after.length);
    const details = groups.flatMap(g => deltaRows(g, limit, uncertain));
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

try {
  const args = process.argv.slice(2);
  process.stdout.write(args[0] === "--changes" ? await changes(args.slice(1)) : report(args));
} catch (error) {
  process.stderr.write(error.message + "\n");
  process.exitCode = 1;
}
