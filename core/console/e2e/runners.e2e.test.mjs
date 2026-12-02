// End to end, a session at a runner (ADR 0106, card 300 T4.3b): the Hub is `debussy start` with its door of the runners (`[runners] listen`); the runner is a
// second folder with no runtime, which `join`s the door by its pinned fingerprint and `serve`s its orders. A session told `--runner` runs there, with a fake
// `claude`: its steps show in the console, its own `debussy` reaches the Hub through the door (`POST /cli`, its files with it), `stop` kills it at the runner,
// and Observabilité draws the runner's line. Prerequisites as `sessions.e2e.test.mjs`. Run: `pnpm e2e` (`E2E_KEEP=1` keeps the folders).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { cleanEnv, e2ePorts, freePort, onKilled } from "./env.mjs";

const EACH = { timeout: 120_000 };
const here = dirname(fileURLToPath(import.meta.url));
const core = join(here, "..", "..");
const { gateway: GATEWAY, console: CONSOLE } = await e2ePorts("E2E_RUNNERS");
const BASE = `http://127.0.0.1:${CONSOLE}`;
const LOGIN = "jc", PASSWORD = "un mot de passe", RUNNER = "atelier-e2e";

const procs = [];
let root, hubEnv, runnerEnv, runnerFolder, door, fingerprint, browser, page, errors, cookie;
const json = { "content-type": "application/json" };

// `debussy` of the Hub (its instance and runtime) and of the runner (a folder of its own: no instance, no runtime).
const hub = (...args) => spawnSync("uv", ["run", "debussy", ...args], { cwd: core, env: hubEnv, encoding: "utf8" });
const atRunner = (args, input = "") => spawnSync("uv", ["run", "--project", core, "debussy", ...args], { cwd: runnerFolder, env: runnerEnv, encoding: "utf8", input });
const gateway = (path, init = {}) => fetch(`http://127.0.0.1:${GATEWAY}${path}`, { ...init, headers: { ...init.headers, cookie } });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function until(what, ask, { tries = 300, pause = 200 } = {}) {
  for (let i = 0; i < tries; i++) {
    const found = await ask();
    if (found) return found;
    await sleep(pause);
  }
  throw new Error(`${what}: never`);
}

/** The file named `name` the runner's runs left, wherever under the runner's folder. */
function leftBy(name, folder = runnerFolder) {
  for (const entry of existsSync(folder) ? readdirSync(folder) : []) {
    const path = join(folder, entry);
    if (entry === name) return path;
    if (statSync(path).isDirectory()) { const deeper = leftBy(name, path); if (deeper) return deeper; }
  }
  return undefined;
}

before(async () => {
  root = mkdtempSync(join(tmpdir(), "debussy-e2e-runners-"));
  const instance = join(root, "instance");
  runnerFolder = join(root, "runner");
  mkdirSync(instance);
  mkdirSync(runnerFolder);
  const doorPort = await freePort();
  writeFileSync(join(instance, "debussy.toml"), `[instance]\nid = "demo"\nname = "Démo"\nversion = "0.3.0"\n\n[runners]\nlisten = "127.0.0.1"\nport = ${doorPort}\n`);
  hubEnv = { ...cleanEnv(process.env), TZ: "UTC", DEBUSSY_RUNTIME: join(root, "runtime"), DEBUSSY_INSTANCE: instance, DEBUSSY_CLAUDE: join(here, "fake-claude.py"), DEBUSSY_GH: join(here, "fake-gh.py"), DEBUSSY_VIBE: join(here, "fake-vibe.py") };
  // The runner has no runtime and no instance: only its own harness (the fake) and the folder it works in.
  runnerEnv = { ...cleanEnv(process.env), TZ: "UTC", DEBUSSY_CLAUDE: join(here, "fake-claude.py") };
  const login = spawnSync("uv", ["run", "python", "-c", `from debussy.kernel.settings import Settings; Settings.from_env().directors.found('${LOGIN}', '${LOGIN}', '${PASSWORD}')`], { cwd: core, env: hubEnv, encoding: "utf8" });
  assert.equal(login.status, 0, login.stderr);
  procs.push(spawn("uv", ["run", "debussy", "start", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env: hubEnv, stdio: "inherit" }));
  await until("the gateway", async () => fetch(`http://127.0.0.1:${GATEWAY}/health`).then((r) => r.ok, () => false), { tries: 600 });
  await until("the console", async () => fetch(BASE).then((r) => r.ok, () => false), { tries: 600 });
  const given = await fetch(`http://127.0.0.1:${GATEWAY}/director`, { method: "POST", headers: json, body: JSON.stringify({ login: LOGIN, password: PASSWORD }) });
  cookie = given.headers.getSetCookie()[0].split(";")[0];
  door = `https://127.0.0.1:${doorPort}`;
  fingerprint = hub("runner", "list").stdout.match(/door fingerprint (\S+)/)?.[1];
  assert.ok(fingerprint, "the Hub says the fingerprint of its door");
  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  const [name, ...value] = cookie.split("=");   // the Director's session, as the console's door gives it
  await context.addCookies([{ name, value: value.join("="), url: BASE, httpOnly: true }]);
  page = await context.newPage();
  errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
}, { timeout: 600_000 });

let tidying;
const teardown = () => (tidying ??= (async () => {
  await browser?.close();
  for (const p of procs) if (p.exitCode === null) p.kill("SIGINT");
  if (hubEnv) spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env: hubEnv, timeout: 3000, stdio: "ignore" });
  await sleep(procs.every((p) => p.exitCode !== null) ? 0 : 3000);
  if (process.env.E2E_KEEP) console.log(`kept: ${root}`);
  else if (root) rmSync(root, { recursive: true, force: true });
})());
onKilled(teardown);
after(teardown);

test("a second folder with no runtime joins the Hub's door by its fingerprint, and the Hub lists it", EACH, async () => {
  const refused = atRunner(["runner", "join", door, "--folder", ".", "--login", LOGIN, "--name", RUNNER], PASSWORD + "\n");
  assert.equal(refused.status, 2, "outside a terminal, the fingerprint must be given");
  const wrong = atRunner(["runner", "join", door, "--folder", ".", "--login", LOGIN, "--name", RUNNER, "--fingerprint", "0".repeat(64)], PASSWORD + "\n");
  assert.notEqual(wrong.status, 0, "a door that is not the one pinned gets nothing");
  assert.equal(existsSync(join(runnerFolder, "runner.toml")), false, "and no token is kept");
  const joined = atRunner(["runner", "join", door, "--folder", ".", "--login", LOGIN, "--name", RUNNER, "--fingerprint", fingerprint], PASSWORD + "\n");
  assert.equal(joined.status, 0, joined.stderr + joined.stdout);
  assert.equal(existsSync(join(runnerFolder, "runner.toml")), true);
  assert.equal(existsSync(join(runnerFolder, "runtime")), false, "the runner keeps no runtime");
  procs.push(spawn("uv", ["run", "--project", core, "debussy", "runner", "serve", "--folder", "."], { cwd: runnerFolder, env: runnerEnv, stdio: "inherit" }));
  await until("the runner's beat", () => /atelier-e2e .*ready/.test(hub("runner", "list").stdout));
  assert.match(hub("runner", "list").stdout, new RegExp(`${RUNNER}\\s+${LOGIN}`));
});

test("a session told --runner runs at the runner: its steps show in the console, its CLI and its file reach the Hub through the door", EACH, async () => {
  const told = hub("session", "tell", "--create", "--runner", RUNNER, "--name", "aleph", "--title", "à l'atelier", "WHOAMI\nFILED name=fille\nbonjour");
  assert.equal(told.status, 0, told.stderr + told.stdout);
  const session = await until("the session", async () => (await (await gateway("/sessions/aleph")).json()).session);
  await page.goto(`${BASE}/observability/sessions/${session.id}`);
  const work = page.locator("[data-test=work]").last();
  await work.waitFor({ timeout: 60_000 });
  await work.getByRole("button", { name: /Travail/ }).click();
  await until("its five steps", async () => (await work.locator("[data-test=tool]").count()) === 5, { tries: 150 });   // streamed from the runner, parsed at the Hub
  await page.locator("[data-test=chat]").getByText(/^Réponse à : WHOAMI/).waitFor({ timeout: 30_000 });
  const whoami = await until("whoami.out", () => leftBy("whoami.out"));
  const [code, ...said] = readFileSync(whoami, "utf8").split("\n");
  assert.equal(code, "0", said.join("\n"));
  assert.match(said.join("\n"), /name aleph/, "the run's `debussy whoami` was answered by the Hub: it acts as its session");
  const [filedCode, ...filed] = readFileSync(leftBy("filed.out"), "utf8").split("\n");
  assert.equal(filedCode, "0", filed.join("\n"));
  assert.equal((await (await gateway("/sessions/fille")).json()).session?.name, "fille", "a file named in argv crossed the door with the command");
  assert.deepEqual(errors, []);
});

test("stop kills the run at the runner", EACH, async () => {
  const told = hub("session", "tell", "--name", "aleph", "encore [lent]");
  assert.equal(told.status, 0, told.stderr + told.stdout);
  const pidFile = await until("pid.out", () => { const f = leftBy("pid.out"); return f && readFileSync(f, "utf8").trim() ? f : undefined; });
  const pid = Number(readFileSync(pidFile, "utf8"));
  assert.doesNotThrow(() => process.kill(pid, 0), "the run lives at the runner");
  const stopped = hub("session", "stop", "--name", "aleph", "--reason", "e2e");
  assert.equal(stopped.status, 0, stopped.stderr + stopped.stdout);
  await until("the run's death", () => { try { process.kill(pid, 0); return false; } catch { return true; } }, { tries: 100 });
  const shown = JSON.parse(hub("session", "show", "--name", "aleph", "--json").stdout);
  assert.equal(shown.session.status, "stopped");
});

test("Observabilité draws the runner's line, the same as `debussy runner list`", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  const line = page.locator("[data-test=runner]").filter({ hasText: RUNNER });
  await line.waitFor({ timeout: 30_000 });
  assert.match(await line.innerText(), new RegExp(LOGIN));
  assert.equal(await line.locator("[data-test=runner-state]").getAttribute("data-state"), "present");
  assert.match(hub("runner", "list").stdout, new RegExp(RUNNER));
});
