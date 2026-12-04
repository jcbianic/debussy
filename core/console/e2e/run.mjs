// `pnpm e2e`: the core's file in shards that run at once, each on an instance of its own (e2e/shard.mjs), then, one at a time, its chapters
// that need the machine to themselves (the shard `alone`) and the other files, as before: those turn on other layers of the console, whose
// build one checkout serves at a time (`stack.reuse_console`), so they never run beside the shards. E2E_SHARDS says how many shards (by default the machine's cores, at most MOST); E2E_SHARDS=1 runs the file whole, and
// more shards than that wait their turn (as many as there are chapters runs each chapter alone, on an instance of its own). The second
// phase waits for the machine to calm down from the first (`calm`): the queue holds its line on a loaded machine. Each
// phase writes its JUnit, and the two are merged into node_modules/.junit-e2e.xml, which `tools/report.py` reads. The run fails if a phase does.
import { spawn } from "node:child_process";
import { existsSync, globSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { availableParallelism, loadavg, tmpdir } from "node:os";
import { dirname, join, relative } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chapters } from "./shard.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const consoleDir = join(here, "..");
const SHARDED = join(here, "sessions.e2e.test.mjs");
const MOST = 4;   // each shard is an instance and a browser: past four, the machine's CPU, not the waits, sets the pace
const JUNIT = join(consoleDir, "node_modules", ".junit-e2e.xml");

/** The shards asked for: E2E_SHARDS, else the cores, at most MOST. */
export function shardCount(value = process.env.E2E_SHARDS, cores = availableParallelism()) {
  if (value === undefined || value === "") return Math.max(1, Math.min(cores, MOST));
  const n = Number(value);
  if (!Number.isInteger(n) || n < 1) throw new Error(`E2E_SHARDS must be a whole number of 1 or more, not ${JSON.stringify(value)}`);
  return n;
}

/** The JUnit texts of the phases as one: their test cases in order, under one `testsuites`; a phase with no file adds nothing. The control
 *  characters XML forbids are dropped: node writes a failure's message as it is, and Playwright's colours would leave a file no parser reads. */
export function mergeJunit(texts) {
  const cases = texts.map((t) => (/<testsuites>([\s\S]*)<\/testsuites>/.exec(t)?.[1] ?? "").replace(/^\s*<!-- \w+ [\d.]+ -->\n/gm, "").replace(/^\n+|\n+$/g, ""))
    .map((t) => [...t].filter((c) => c >= " " || "\t\n\r".includes(c)).join(""));
  return `<?xml version="1.0" encoding="utf-8"?>\n<testsuites>\n${cases.filter(Boolean).join("\n")}\n</testsuites>\n`;
}

/** The machine's strain on its CPU, in % as the Host brick reads it (`host/model.py`): the higher of the 1-minute load per core and the
 *  avg60 of the CPU pressure's `some` line (`/proc/pressure/cpu`, Linux; none elsewhere). */
export function cpuStrain(load, cores, pressure = "") {
  const wait = Number(/^some .*avg60=([\d.]+)/m.exec(pressure)?.[1] ?? 0);
  return Math.max((100 * load) / cores, wait);
}

const CALM = 50;   // the Host brick's warn limit of the cpu: under it the queue runs its line, and the pages that read the machine are at rest
const WAIT = 180_000;   // past it, the second phase runs anyway: its failures will say the machine was loaded

/** Resolves once the machine's strain is under CALM, or after WAIT: the shards leave the load averages high for a minute after them. */
async function calm(cores = availableParallelism()) {
  const pressure = () => { try { return readFileSync("/proc/pressure/cpu", "utf8"); } catch { return ""; } };
  for (const end = Date.now() + WAIT; Date.now() < end && cpuStrain(loadavg()[0], cores, pressure()) >= CALM;) await new Promise((r) => setTimeout(r, 2000));
}

/** `node --test` on `files`, `concurrency` at once, its spec on stdout and its JUnit in `junit`; its exit code. */
function nodeTest(files, concurrency, junit, env = process.env) {
  const args = ["--test", "--test-reporter=spec", "--test-reporter-destination=stdout", "--test-reporter=junit", `--test-reporter-destination=${junit}`,
    `--test-concurrency=${concurrency}`, "--test-timeout=2400000", "--test-force-exit", ...files];
  return new Promise((done) => spawn(process.execPath, args, { cwd: consoleDir, env, stdio: "inherit" }).once("exit", (code) => done(code ?? 1)));
}

async function main() {
  const count = shardCount();
  const run = mkdtempSync(join(tmpdir(), "debussy-e2e-run-"));   // not under node_modules, whose files node's runner never runs
  // One file per shard, which says its shard and then runs the core's file: the same file, `count` processes of node's runner.
  const entry = (shard) => {
    const file = join(run, `sessions.${shard.replace("/", "-of-")}.e2e.test.mjs`);
    writeFileSync(file, `process.env.E2E_SHARD = "${shard}";\nawait import(${JSON.stringify(pathToFileURL(SHARDED).href)});\n`);
    return relative(consoleDir, file);
  };
  const shards = Array.from({ length: count }, (_, i) => entry(`${i + 1}/${count}`));
  const alone = chapters(readFileSync(SHARDED, "utf8")).some((c) => c.alone) ? [entry("alone")] : [];
  const others = [...globSync("e2e/*.e2e.test.mjs", { cwd: consoleDir }), ...globSync("../../extensions/*/e2e/*.e2e.test.mjs", { cwd: consoleDir })]
    .filter((f) => join(consoleDir, f) !== SHARDED).sort();
  const junits = [join(run, "shards.xml"), join(run, "others.xml")];
  const first = await nodeTest(shards, Math.min(count, shardCount("")), junits[0], { ...process.env, E2E_START_LOCK: join(run, "start.lock") });
  await calm();
  const second = await nodeTest([...alone, ...others], 1, junits[1]);
  writeFileSync(JUNIT, mergeJunit(junits.filter(existsSync).map((f) => readFileSync(f, "utf8"))));
  rmSync(run, { recursive: true, force: true });
  process.exitCode = first || second;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) await main();
