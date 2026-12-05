// 从两侧完整的 Ruff 或 ESLint 输出生成可复算的逐函数复杂度报告。
import { readFileSync } from "node:fs";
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

try {
  process.stdout.write(report(process.argv.slice(2)));
} catch (error) {
  process.stderr.write(error.message + "\n");
  process.exitCode = 1;
}
