// 直接加载共享规则，区分基础检查、项目放宽和未启用的候选检查。
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import base from "../lint/eslint-base.mjs";

if (process.env.RULEMASON_CI_NODE) {
  assert.equal(process.versions.node, process.env.RULEMASON_CI_NODE, "Node 版本与必需检查不符");
}
const require = createRequire(import.meta.url);
try {
  require.resolve("eslint");
} catch (error) {
  if (error.code === "MODULE_NOT_FOUND") process.exit(77);
  throw error;
}
const { Linter } = require("eslint");
if (process.env.RULEMASON_CI_ESLINT) {
  assert.equal(Linter.version, process.env.RULEMASON_CI_ESLINT, "ESLint 版本与必需检查不符");
}
if (Number.parseInt(Linter.version, 10) < 9) process.exit(77);

const linter = new Linter();
function diagnostics(source, filename = "sample.js", overrides = {}) {
  const messages = linter.verify(source, [
    { rules: base },
    { files: ["legacy.js"], rules: overrides },
  ], { filename });
  return messages.map(({ ruleId, line, severity }) => [ruleId, line, severity]);
}

for (const [source, rule] of [
  ["console.log(1)", "no-console"],
  ["a ? b : c ? d : e", "no-nested-ternary"],
  ["try { run(); } catch (error) {}", "no-empty"],
]) {
  assert.deepEqual(diagnostics(source), [[rule, 1, 2]]);
}

// 同样的空块，项目只允许空 catch。
const exception = { "no-empty": ["error", { allowEmptyCatch: true }] };
assert.deepEqual(diagnostics("try { run(); } catch (error) {}", "legacy.js", exception), []);
assert.deepEqual(diagnostics("if (ready) {}", "legacy.js", exception), [["no-empty", 1, 2]]);

const fn = (count) => "function f(x) {\n" + "if (x) return x;\n".repeat(count) + "}";
const relaxed = { complexity: ["error", 27] };
assert.deepEqual(diagnostics(fn(14)), []);
assert.deepEqual(diagnostics(fn(15)), [["complexity", 1, 2]]);
assert.deepEqual(diagnostics(fn(15), "legacy.js", relaxed), []);
assert.deepEqual(diagnostics(fn(15), "new.js", relaxed), [["complexity", 1, 2]]);
assert.deepEqual(diagnostics(fn(27), "legacy.js", relaxed), [["complexity", 1, 2]]);

// 两个漏检对照不应被理解为允许这种写法。
assert.deepEqual(diagnostics("a(); b();"), []);
assert.deepEqual(diagnostics("// console.log(1)"), []);
