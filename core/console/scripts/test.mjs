// Runs the console's tests and its extensions' in two processes, each running its share of the files in one (`--experimental-test-isolation=none`: a test that leaves a composable mounted fails, `test/composable.ts`),
// unless they last passed on the same files.
// `TEST_PROCESSES` says another count: each one more loads and warms up the same again, for some 3 CPU seconds and 0.7 GB. The JUnit reports are merged into node_modules/.junit-test.xml, which core/tools/report.py reads.
import { spawn } from "node:child_process";
import { globSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { availableParallelism } from "node:os";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { MAPS, unlessDone } from "../lint/cache.mjs";
import { casesOf, merged } from "./e2e.mjs";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const FILES = ["app/**/*.test.ts", "layers/**/*.test.ts", "test/**/*.test.ts", "server/**/*.test.ts", "../../extensions/*/debussy_*/console/**/*.test.ts", "lint/*.test.mjs", "e2e/*.unit.test.mjs", "scripts/**/*.test.mjs"];
const JUNIT = resolve(ROOT, "node_modules/.junit-test.xml");
/* What they read outside the console and the extensions: Nuxt's names, Debussy's Python, which the e2e's helpers run, and the public page. */
const SOURCES = [MAPS, "../{domain/debussy,cli/debussy_cli,gateway/debussy_gateway}/**/*.{py,toml,json}", "../uv.lock", "../../site/src/*.html", "../../.gitignore"];

const files = FILES.flatMap((g) => globSync(g, { cwd: ROOT })).sort();
const n = Math.max(1, Math.min(Number(process.env.TEST_PROCESSES) || Math.min(2, availableParallelism()), files.length));
/* A share is a stretch of the files in the order of their paths: a layer's tests, which draw the same components, stay together. */
const shares = Array.from({ length: n }, () => []);
const weight = (file) => statSync(resolve(ROOT, file)).size * (file.startsWith("lint/") ? 14 : 1);   // a lint rule's test loads ESLint whole: 14 times the time of another, for its size
const total = files.reduce((sum, file) => sum + weight(file), 0);
let before = 0;
for (const file of files) {
  shares[Math.floor(before / total * n)].push(file);
  before += weight(file);
}

const run = (share, i) => new Promise((done) => {
  const junit = `${JUNIT}.${i}`;
  const child = spawn(process.execPath, [
    "--test", "--test-reporter=spec", "--test-reporter-destination=stdout", "--test-reporter=junit", `--test-reporter-destination=${junit}`,
    "--experimental-test-isolation=none", "--test-force-exit", "--experimental-strip-types", "--disable-warning=ExperimentalWarning",
    "--import", "./test/register.mjs", ...share,
  ], { cwd: ROOT, env: { ...process.env, TZ: "Europe/Paris" }, stdio: ["ignore", "pipe", "pipe"] });
  const out = [];
  child.stdout.on("data", (d) => out.push(d));
  child.stderr.on("data", (d) => out.push(d));
  child.on("close", (code) => done({ code: code ?? 1, out: Buffer.concat(out), junit }));
});

await unlessDone("test", { folders: [".", "../../extensions"], sources: SOURCES, made: ["node_modules/.junit-test.xml"] }, async () => {
  const ended = await Promise.all(shares.filter((s) => s.length).map(run));
  const cases = [];
  for (const { out, junit } of ended) {
    process.stdout.write(out);
    try { cases.push(casesOf(readFileSync(junit, "utf8")) ?? ""); } catch { /* none written */ }
    rmSync(junit, { force: true });
  }
  const xml = merged(cases);
  writeFileSync(JUNIT, xml);
  const count = (re) => (xml.match(re) ?? []).length;
  console.log(`ℹ ${ended.length} process(es): ${count(/<testcase /g)} tests, ${count(/<failure /g)} failed`);
  return ended.every((e) => e.code === 0);
});
