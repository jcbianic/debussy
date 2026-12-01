// `pnpm test`: the console's tests, and its extensions', in a few processes at once, each running its share of the files in one process
// (`--experimental-test-isolation=none`: a file's test that leaves a composable mounted fails, `test/composable.ts`). A share is chosen by
// the files' size, the lint rules' tests apart (they load ESLint whole). Each process's report is printed once it ends, in order; their
// JUnit reports are merged into node_modules/.junit-test.xml, which the report of named numbers reads (core/tools/report.py).
// `TEST_PROCESSES=1` runs them all in one.
import { spawn } from "node:child_process";
import { globSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { availableParallelism } from "node:os";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const FILES = ["app/**/*.test.ts", "layers/**/*.test.ts", "test/**/*.test.ts", "server/**/*.test.ts", "../../extensions/*/debussy_*/console/**/*.test.ts", "lint/*.test.mjs", "e2e/*.unit.test.mjs", "scripts/**/*.test.mjs"];
const HEAVY = /^lint\//;   // a process of their own when there are several
const JUNIT = resolve(ROOT, "node_modules/.junit-test.xml");

const files = FILES.flatMap((g) => globSync(g, { cwd: ROOT })).sort();
const n = Math.max(1, Math.min(Number(process.env.TEST_PROCESSES) || Math.min(4, availableParallelism()), files.length));
const shares = Array.from({ length: n }, () => ({ files: [], weight: 0 }));
const [heavy, light] = [files.filter((f) => HEAVY.test(f)), files.filter((f) => !HEAVY.test(f))];
if (n > 1) shares[0].files.push(...heavy), shares[0].weight = Infinity;
else light.push(...heavy);
for (const f of light.map((f) => [f, statSync(resolve(ROOT, f)).size]).sort((a, b) => b[1] - a[1])) {
  const lightest = shares.reduce((a, b) => (b.weight < a.weight ? b : a));
  lightest.files.push(f[0]);
  lightest.weight += f[1];
}

const run = (share, i) => new Promise((done) => {
  const junit = `${JUNIT}.${i}`;
  const child = spawn(process.execPath, [
    "--test", "--test-reporter=spec", "--test-reporter-destination=stdout", "--test-reporter=junit", `--test-reporter-destination=${junit}`,
    "--experimental-test-isolation=none", "--test-force-exit", "--experimental-strip-types", "--disable-warning=ExperimentalWarning",
    "--import", "./test/register.mjs", ...share.files,
  ], { cwd: ROOT, env: { ...process.env, TZ: "Europe/Paris" }, stdio: ["ignore", "pipe", "pipe"] });
  const out = [];
  child.stdout.on("data", (d) => out.push(d));
  child.stderr.on("data", (d) => out.push(d));
  child.on("close", (code) => done({ code: code ?? 1, out: Buffer.concat(out), junit }));
});

const ended = await Promise.all(shares.filter((s) => s.files.length).map(run));
const cases = [];
for (const { out, junit } of ended) {
  process.stdout.write(out);
  try { cases.push(readFileSync(junit, "utf8").replace(/^<\?xml[^>]*>\s*<testsuites>/, "").replace(/<\/testsuites>\s*$/, "")); } catch { /* none written */ }
  rmSync(junit, { force: true });
}
const xml = cases.join("");
writeFileSync(JUNIT, `<?xml version="1.0" encoding="utf-8"?>\n<testsuites>${xml}</testsuites>\n`);
const count = (re) => (xml.match(re) ?? []).length;
console.log(`ℹ ${ended.length} process(es): ${count(/<testcase /g)} tests, ${count(/<failure /g)} failed`);
process.exitCode = Math.max(...ended.map((e) => e.code));
