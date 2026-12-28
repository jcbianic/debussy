// Runs the e2e, several files at once, each on an instance of its own: `pnpm e2e`, or `pnpm e2e e2e/shell.e2e.test.mjs …` for some of them (`pnpm e2e:sessions`, `pnpm e2e:pages`
// and `pnpm e2e:extensions`, its three parts, are a lane each on the CI).
// The instances of a checkout share one folder for the console's build (`.output`), made for the layers of the extensions they turn on: the files that turn on the same ones run
// side by side, on one build, and these groups one after the other. A file whose source opens parts (`part(2);`) runs a part at a time, `E2E_PART` saying which: that many jobs, but when
// tests are asked for by name (`--test-name-pattern`): one instance is enough for them.
// `E2E_PROCESSES` says how many jobs run at once; by default, what the cores and the memory hold (`processes`), less in a job of the queue. A test is said as it ends, with its job; what a job writes besides, once
// it has ended, its failures in full at the end.
// The JUnit reports are merged into node_modules/.junit-e2e.xml, which core/tools/report.py reads. It is written before the first job and again as each ends: a run cut short leaves
// those that did not end as failing cases, never the report of the run before.
import { spawn } from "node:child_process";
import { globSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { availableParallelism, totalmem } from "node:os";
import { basename, dirname, resolve } from "node:path";
import { createInterface } from "node:readline";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
export const FILES = ["e2e/*.e2e.test.mjs", "../../extensions/*/e2e/*.e2e.test.mjs"];
const JUNIT = resolve(ROOT, "node_modules/.junit-e2e.xml");
const JOB_BYTES = 1.8 * 2 ** 30;   // a browser, a console, a gateway and the test's process, at their peak
const MOST = 12;   // the parts of the longest file, and some: more would only start more instances

/** How many jobs run at once, one at least. In a job of the queue (`queued`) the machine is shared: one core is left to it, three jobs at most, and the whole stays under a quarter of the memory, which is
 *  what the queue lets a job take by default (ADR 0052). Otherwise the run has it: three jobs for two cores, since each waits part of its time (6 on 4 cores: 169 s for what 3 did in 250), in half the memory at their peak. */
export const processes = (cores, bytes, queued) => Math.max(1, queued ? Math.min(3, cores - 1, Math.floor(bytes / 4 / JOB_BYTES)) : Math.min(MOST, Math.floor(cores * 1.5), Math.floor(bytes / 2 / 1.2 / 2 ** 30)));

/** The files asked for, each by its name or by a pattern; all of them when none is. A name is kept as it is, so that one that is not there is said. */
export const filesOf = (asked) => (asked.length ? asked : FILES).flatMap((f) => (/[*?!{[]/.test(f) ? globSync(f, { cwd: ROOT }) : f)).sort();

/** The jobs of `files` (`[path, source]`), by groups that run one after the other: the files that turn on the same extensions, the `[extensions.<name>]` their source writes. Those that
 *  turn on none come last: the build without layers is already there, made when the layer of `extensions-build` broke its own. In a group the longest first, or one of them would end the run alone: the files
 *  cut in parts, which is why they are, then by the size of their source. `whole`: a file is one job, its parts together. */
export function plan(files, whole = false) {
  const groups = new Map(), cutsOf = (source) => [...source.matchAll(/^part\(\d+\);/gm)].length;
  const longestFirst = [...files].sort(([, a], [, b]) => (cutsOf(b) > 0) - (cutsOf(a) > 0) || b.length - a.length);
  for (const [file, source] of longestFirst) {
    const layers = [...new Set([...source.matchAll(/\[extensions\.([\w-]+)\]/g)].map((m) => m[1]))].sort().join(" ");
    const cuts = whole ? 0 : cutsOf(source);
    const jobs = cuts ? Array.from({ length: cuts + 1 }, (_, i) => ({ file, part: i + 1 })) : [{ file }];
    groups.set(layers, [...(groups.get(layers) ?? []), ...jobs]);
  }
  const bare = groups.get("");
  groups.delete("");
  return [...groups.values(), ...(bare ? [bare] : [])];
}

/** The cases of a job's report. Node writes it last: a file that died, or left, before its last test has none, and that is `undefined`. */
export const casesOf = (report) => /^<\?xml[^>]*>\s*<testsuites>([\s\S]*)<\/testsuites>\s*$/.exec(report)?.[1];
/** One JUnit report of several jobs' cases, under one root. */
export const merged = (cases) => `<?xml version="1.0" encoding="utf-8"?>\n<testsuites>${cases.join("")}</testsuites>\n`;
/** Whether one of the `cases` fails. A `todo` that does is no failure for Node. */
const failing = (cases) => cases.split("<testcase ").some((c) => c.includes("<failure ") && !c.includes('<skipped type="todo"'));
/** A job as a case that fails, for the one that ends badly while no test of it does: `node --test` says a file so. */
const itself = (name, why) => `\n\t<testcase name="${name}" time="0" classname="test"><failure type="testCodeFailure" message="${why}"/></testcase>\n`;

/** `most`: how long a job may last, in ms (`--test-timeout` bounds no hook, no call that does not return, and nothing on Node 22). `grace`: what it has to put its instance away once asked to
 *  end, before it is killed. */
export async function main(argv, junitOf = JUNIT, { most = 40 * 60_000, grace = 60_000 } = {}) {
  const flags = argv.filter((a) => a.startsWith("-"));   // node's own: --test-name-pattern=…
  const files = filesOf(argv.filter((a) => !a.startsWith("-")));
  const groups = plan(files.map((f) => [f, readFileSync(resolve(ROOT, f), "utf8")]), flags.some((f) => f.startsWith("--test-name-pattern")));
  const n = Number(process.env.E2E_PROCESSES) || processes(availableParallelism(), totalmem(), Boolean(process.env.DEBUSSY_JOB_ID));
  const running = new Set(), jobs = groups.flat();
  const nameOf = ({ file, part }) => `${basename(file, ".e2e.test.mjs")}${part ? ` (part ${part})` : ""}`;
  const reports = new Map(jobs.map((job) => [job, itself(nameOf(job), "did not end")]));
  const write = () => writeFileSync(junitOf, merged([...reports.values()]));
  write();
  const stop = (child, signal) => { child.kill(signal); setTimeout(() => child.kill("SIGKILL"), grace).unref(); };
  let code = 0, done = 0, stopped;
  const run = (job) => new Promise((ended) => {
    const { file, part } = job, name = nameOf(job);
    const junit = `${junitOf}.${process.pid}.${jobs.indexOf(job)}`;   // its own: another run of the checkout, or a file of the same name, writes beside it
    const began = Date.now();
    console.log(`ℹ e2e: ${name} starts`);
    // The file itself, not `node --test`: killed, that one is gone before the file has put its instance away.
    const child = spawn(process.execPath, ["--test-reporter=spec", "--test-reporter-destination=stdout", "--test-reporter=junit", `--test-reporter-destination=${junit}`,
      "--test-force-exit", ...flags, file], { cwd: ROOT, env: { ...process.env, ...(part && { E2E_PART: String(part) }) }, stdio: ["ignore", "pipe", "pipe"] });
    running.add(child);
    const late = setTimeout(stop, most, child, "SIGTERM");
    // Gone, it has said all it had to: a program it left behind may hold its output for as long as it lives.
    child.on("exit", () => { clearTimeout(late); setTimeout(() => { child.stdout.destroy(); child.stderr.destroy(); }, 1000).unref(); });
    const held = [];
    let live = true;
    for (const stream of [child.stdout, child.stderr]) createInterface({ input: stream }).on("line", (line) => {
      live &&= !line.startsWith("✖ failing tests:");   // from there on, each of them again, in full
      if (live && /^[✔✖﹣] /.test(line)) console.log(`${name}: ${line}`);
      else held.push(line);
    });
    child.on("close", (status, signal) => {
      running.delete(child);
      let cases;
      try { cases = casesOf(readFileSync(junit, "utf8")); } catch { /* none written */ }
      rmSync(junit, { force: true });
      // The report too, not the code alone: Node ends on 0 a file whose `after` fails, and one that leaves by itself before its last test.
      const named = cases !== undefined && failing(cases), failed = status !== 0 || cases === undefined || named;
      reports.set(job, (cases ?? "") + (failed && !named ? itself(name, `ended on ${signal ?? status}${cases === undefined ? ", before its report" : ""}`) : ""));
      write();
      console.log(held.join("\n"));
      console.log(`ℹ e2e ${++done}/${jobs.length}: ${name} ${failed ? "failed" : "passed"} in ${Math.round((Date.now() - began) / 1000)} s`);
      if (failed) code = Math.max(code, status || 1);
      ended();
    });
  });
  // Killed: each job puts away what it started (`onKilled`, e2e/env.mjs), and this process waits for them.
  for (const [signal, number] of [["SIGHUP", 1], ["SIGINT", 2], ["SIGTERM", 15]]) process.on(signal, () => { stopped ??= 128 + number; for (const child of running) stop(child, signal); });
  for (const group of groups) {
    const waiting = [...group];
    await Promise.all(Array.from({ length: n }, async () => { while (waiting.length && !stopped) await run(waiting.shift()); }));
  }
  if (!done || done < jobs.length) code ||= 1;   // no file found, a job not run: nothing is proven
  const count = (re) => ([...reports.values()].join("").match(re) ?? []).length;
  console.log(`ℹ ${jobs.length} job(s), ${n} at once: ${count(/<testcase /g)} tests, ${count(/<failure /g)} failed`);
  return stopped ?? code;
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) process.exitCode = await main(process.argv.slice(2));
