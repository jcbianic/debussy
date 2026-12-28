import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import { existsSync, globSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { FILES, casesOf, filesOf, merged, plan, processes } from "./e2e.mjs";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const RUNNER = new URL("./e2e.mjs", import.meta.url).href;

const GIB = 2 ** 30;
const names = (groups) => groups.map((g) => g.map((j) => (j.part ? `${j.file}#${j.part}` : j.file)));

test("the files that turn on the same extensions run together, on one build of the console, and the groups one after the other, the one with none last; in a group the longest first", () => {
  const groups = plan([
    ["plain.mjs", ""],
    ["bare.mjs", "import {} from 'node:test';"],
    ["probe.mjs", "'[extensions.probe]\\n\\n[extensions.ghost]'"],
    ["same.mjs", "'[extensions.ghost]' + '[extensions.probe]' + '[extensions.probe]'"],
  ]);
  assert.deepEqual(names(groups), [["same.mjs", "probe.mjs"], ["bare.mjs", "plain.mjs"]]);
});

test("a file with parts is a job a part, before the others, or one job when tests are asked for by name, and a file without any is one", () => {
  const files = [["small.mjs", "x"], ["big.mjs", "head\npart(2);\nb\npart(3);\nc\n  part(4);\n"]];
  assert.deepEqual(names(plan(files)), [["big.mjs#1", "big.mjs#2", "big.mjs#3", "small.mjs"]]);
  assert.deepEqual(names(plan(files, true)), [["big.mjs", "small.mjs"]]);
});

test("the three parts of the e2e that have a lane each on the CI are the whole and share no file, and only `e2e:extensions` makes the console for other layers", () => {
  const { scripts } = JSON.parse(readFileSync(join(ROOT, "package.json"), "utf8"));
  const [all, sessions, pages, extensions] = ["e2e", "e2e:sessions", "e2e:pages", "e2e:extensions"].map((name) => filesOf(scripts[name].match(/"[^"]*"|\S+/g).slice(2).map((word) => word.replaceAll('"', ""))));
  assert.deepEqual(sessions, ["e2e/sessions.e2e.test.mjs"]);
  assert.deepEqual([...sessions, ...pages, ...extensions].sort(), all);
  assert.equal(plan(pages.map((f) => [f, readFileSync(resolve(ROOT, f), "utf8")])).length, 1);
});

test("in a job of the queue, as many jobs at once as the cores and a quarter of the memory hold, three at most, and one always", () => {
  assert.deepEqual([[4, 16], [4, 32], [2, 32], [1, 1], [16, 64], [8, 15], [8, 14]].map(([cores, gib]) => processes(cores, gib * GIB, true)), [2, 3, 1, 1, 3, 2, 1]);
});

test("on a machine that has only them, three jobs for two cores, in half the memory, twelve at most, and one always", () => {
  assert.deepEqual([[4, 16], [8, 16], [8, 32], [2, 32], [1, 1], [16, 64]].map(([cores, gib]) => processes(cores, gib * GIB, false)), [6, 6, 12, 3, 1, 12]);
});

test("the reports are one report, whole", () => {
  const report = (name) => `<?xml version="1.0" encoding="utf-8"?>\n<testsuites>\n\t<testcase name="${name}" time="1"/>\n</testsuites>\n`;
  const one = merged([report("a"), report("b")].map(casesOf));
  assert.deepEqual([one.match(/<testsuites>/g).length, one.match(/<\/testsuites>/g).length, ...one.matchAll(/name="(\w)"/g)].map((m) => m[1] ?? m), [1, 1, "a", "b"]);
  assert.match(merged([]), /<testsuites><\/testsuites>/);
  assert.equal(casesOf(report("a").slice(0, 60)), undefined, "a report cut short has no case");
});

/** A run of e2e files made here, `sources` by name: its folder, and the runner's process, on a report of its own. `limits`: the ones `main` takes; `dir`: the folder of another run, to share it. */
function runOf(sources, processes, limits, dir = mkdtempSync(join(tmpdir(), "debussy-e2e-runner-"))) {
  for (const [name, source] of Object.entries(sources)) {
    mkdirSync(dirname(join(dir, name)), { recursive: true });
    writeFileSync(join(dir, name), source(dir));
  }
  const files = Object.keys(sources).map((name) => join(dir, name));
  const env = { ...process.env, E2E_PROCESSES: String(processes) };
  delete env.NODE_TEST_CONTEXT;   // this file's own, which makes a runner below it run nothing
  const child = spawn(process.execPath, ["--input-type=module", "-e", `import { main } from ${JSON.stringify(RUNNER)}; process.exitCode = await main(${[files, join(dir, "junit.xml"), limits].map((x) => JSON.stringify(x)).join(", ")});`],
    { env, stdio: ["ignore", "pipe", "inherit"] });
  let out = "";
  child.stdout.setEncoding("utf8").on("data", (d) => { out += d; });
  return { dir, child, ended: once(child, "close").then(([code]) => ({ code, out })), there: (name) => existsSync(join(dir, name)) };
}

test("a red test is said as it ends with its job and again in full, the run is red, and the report has every case", async () => {
  const run = runOf({ "one.e2e.test.mjs": () => `import { test } from "node:test"; test("holds", () => {}); test("breaks", () => { throw new Error("for a reason"); }); test("left out", { skip: true }, () => {});`, "two.e2e.test.mjs": () => `import { test } from "node:test"; test("holds too", () => {});` }, 2);
  const { code, out } = await run.ended;
  assert.equal(code, 1);
  assert.match(out, /^one: ✖ breaks/m);
  assert.match(out, /^two: ✔ holds too/m);
  assert.match(out, /✖ failing tests:[\s\S]*for a reason/);
  assert.match(out, /ℹ 2 job\(s\), 2 at once: 4 tests, 1 failed/);
  const report = readFileSync(join(run.dir, "junit.xml"), "utf8");
  assert.deepEqual([...report.matchAll(/<testcase name="([^"]*)"/g)].map((m) => m[1]).sort(), ["breaks", "holds", "holds too", "left out"]);
  rmSync(run.dir, { recursive: true });
});

test("two jobs of one name and two runs of one checkout keep their reports apart", async () => {
  const waits = (name) => () => `import { test } from "node:test"; test("${name}", () => new Promise((r) => setTimeout(r, 400)));`;
  const files = { "a/same.e2e.test.mjs": waits("of a"), "b/same.e2e.test.mjs": waits("of b") };
  const first = runOf(files, 2), second = runOf(files, 2, undefined, first.dir);
  for (const { code, out } of [await first.ended, await second.ended]) {
    assert.equal(code, 0);
    assert.match(out, /ℹ 2 job\(s\), 2 at once: 2 tests, 0 failed/);
  }
  assert.deepEqual(readdirSync(first.dir).sort(), ["a", "b", "junit.xml"], "and leave none behind");
  rmSync(first.dir, { recursive: true });
});

/** What the runner says of one file: the names of the failing cases of its report, and its code. */
async function verdictOn(source) {
  const run = runOf({ "one.e2e.test.mjs": () => `import { test, after } from "node:test"; ${source}` }, 1);
  const { code, out } = await run.ended;
  const report = readFileSync(join(run.dir, "junit.xml"), "utf8");
  rmSync(run.dir, { recursive: true });
  return { code, out, red: report.split("<testcase ").filter((c) => c.includes("<failure ")).map((c) => c.match(/^name="([^"]*)"/)[1]) };
}

for (const [how, source] of Object.entries({
  "throws outside its tests": 'test("holds", () => {}); throw new Error("at import");',
  "does not parse": "const = 3;",
  "is killed": 'test("holds", () => {}); test("dies", () => process.kill(process.pid, "SIGKILL"));',
  "leaves on 0 before its last test": 'test("holds", () => {}); test("leaves", () => process.exit(0));',
})) test(`a file that ${how} makes the run red, and is a failing case of the report by its name`, async () => {
  const { code, out, red } = await verdictOn(source);
  assert.notEqual(code, 0);
  assert.match(out, /ℹ e2e 1\/1: one failed/);
  assert.deepEqual(red, ["one"]);
});

test("a file whose `after` fails makes the run red: Node ends it on 0", async () => {
  const { code, out, red } = await verdictOn('after(() => { throw new Error("the folder is not empty"); }); test("holds", () => {});');
  assert.equal(code, 1);
  assert.match(out, /ℹ e2e 1\/1: one failed/);
  assert.equal(red.length, 1);
});

test("a run that ran no job is red, and its report says so of each", async () => {
  const run = runOf({ "one.e2e.test.mjs": () => "" }, -1);
  assert.equal((await run.ended).code, 1);
  assert.match(readFileSync(join(run.dir, "junit.xml"), "utf8"), /<testcase name="one"[^>]*><failure [^>]*message="did not end"/);
  rmSync(run.dir, { recursive: true });
});

test("the runner launched through a link runs too, and says a file that is not there: it would end on 0 in silence", () => {
  const home = mkdtempSync(join(tmpdir(), "debussy-e2e-"));
  symlinkSync(fileURLToPath(RUNNER), join(home, "e2e.mjs"));
  const { status, stderr } = spawnSync(process.execPath, [join(home, "e2e.mjs"), "absent.e2e.test.mjs"], { encoding: "utf8" });
  assert.equal(status, 1);
  assert.match(stderr, /ENOENT.*absent\.e2e\.test\.mjs/);
  rmSync(home, { recursive: true });
});

const SOON = { timeout: 20_000 };   // well under what the two jobs below would last

test("a job past its time is stopped, one that does not answer is killed, and the next one runs", SOON, async () => {
  const run = runOf({ "one.e2e.test.mjs": () => `import { test } from "node:test"; process.on("SIGTERM", () => {}); test("hangs", () => { const end = Date.now() + 60_000; while (Date.now() < end); });`, "two.e2e.test.mjs": () => `import { test } from "node:test"; test("holds", () => {});` }, 1, { most: 500, grace: 200 });
  const { code, out } = await run.ended;
  assert.notEqual(code, 0);
  assert.match(out, /ℹ e2e 1\/2: one failed/);
  assert.match(out, /ℹ e2e 2\/2: two passed/);
  rmSync(run.dir, { recursive: true });
});

test("a job that is gone is over, though a program it left holds its output", SOON, async () => {
  const run = runOf({ "one.e2e.test.mjs": (dir) => `import { test } from "node:test"; import { spawn } from "node:child_process"; import { writeFileSync } from "node:fs";
    test("dies", () => { writeFileSync(${JSON.stringify(join(dir, "left"))}, String(spawn("sleep", ["60"], { stdio: "inherit" }).pid)); process.kill(process.pid, "SIGKILL"); });` }, 1);
  assert.notEqual((await run.ended).code, 0);
  process.kill(Number(readFileSync(join(run.dir, "left"), "utf8")));
  rmSync(run.dir, { recursive: true });
});

test("a run that is killed waits for each job to put away what it started, and starts no other", async () => {
  const waits = (name) => (dir) => `import { test } from "node:test"; import { writeFileSync } from "node:fs"; import { onKilled } from ${JSON.stringify(resolve(ROOT, "e2e/env.mjs"))};
    onKilled(async () => { await new Promise((r) => setTimeout(r, 300)); writeFileSync(${JSON.stringify(join(dir, `${name}.away`))}, ""); });
    test("waits", async () => { writeFileSync(${JSON.stringify(join(dir, `${name}.up`))}, ""); await new Promise((r) => setTimeout(r, 60_000)); });`;
  const run = runOf({ "one.mjs": waits("one"), "two.mjs": waits("two") }, 1);
  while (!run.there("one.up") && run.child.exitCode === null) await new Promise((r) => setTimeout(r, 20));   // up, or already gone
  run.child.kill("SIGTERM");
  assert.equal((await run.ended).code, 143);
  assert.deepEqual([run.there("one.away"), run.there("two.up")], [true, false]);
  rmSync(run.dir, { recursive: true });
});

const sources = (globs) => globSync(globs, { cwd: ROOT }).map((file) => [file, readFileSync(resolve(ROOT, file), "utf8")]);

test("a file's parts are numbered as they come, and it reads which one to run", () => {
  for (const [file, source] of sources(FILES)) {
    const parts = [...source.matchAll(/^part\((\d+)\);/gm)].map((m) => Number(m[1]));
    assert.deepEqual(parts, parts.map((_, i) => i + 2), file);
    assert.equal([...source.matchAll(/(?<![\w`.])part\s*\(/g)].length, parts.length, `${file}: a part opens as « part(2); », alone on its line; written otherwise, the plan makes no job of it and its tests run in none`);
    assert.equal(/process\.env\.E2E_PART/.test(source), parts.length > 0, `${file} opens parts and reads E2E_PART, or neither`);
  }
});

test("the extensions an instance turns on are written in the file that runs, where the plan reads them, never in what it imports", () => {
  const imported = sources(["e2e/*.mjs", "../../extensions/*/e2e/*.mjs"]).filter(([file]) => !file.endsWith(".test.mjs"));
  assert.ok(imported.length > 5);
  assert.deepEqual(imported.filter(([, source]) => /\[extensions\./.test(source)).map(([file]) => file), []);
});
