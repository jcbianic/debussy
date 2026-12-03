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
  // the run's own status, not the session's: the sub-session of the test above reports to `aleph` when it ends, which may wake it with a run of its own
  assert.equal(shown.runs.find((r) => r.stop_reason === "e2e")?.status, "stopped");
});

test("Observabilité draws the runner's line, the same as `debussy runner list`", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  const line = page.locator("[data-test=runner]").filter({ hasText: RUNNER });
  await line.waitFor({ timeout: 30_000 });
  assert.match(await line.innerText(), new RegExp(LOGIN));
  assert.equal(await line.locator("[data-test=runner-state]").getAttribute("data-state"), "present");
  assert.match(hub("runner", "list").stdout, new RegExp(RUNNER));
});

// ---- a card's handler at its Director's runner (card 300, T4.4): the handler runs there, the stewards stay at the Hub

const BOARD = `[board]
name = "Atelier"
[[types]]
id = "idea"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]
[[states]]
id = "framing"
label = "Cadrage"
[[states]]
id = "build"
label = "En route"
when = { decision = "framing" }
[[repositories]]
id = "app"
repository = "acme/app"
default = true
`;
let boardId;

/** A board asked for by its name (the system emits its id), then its definition written at that id: the pass registers it. */
async function boardNamed(definition) {
  boardId = (await (await gateway("/boards", { method: "POST", headers: json, body: JSON.stringify({ name: "Atelier", brief: "Un board pour l'essai." }) })).json()).board;
  writeFileSync(join(hubEnv.DEBUSSY_INSTANCE, "boards", `${boardId}.toml`), definition);
  await until("the board", async () => (await gateway(`/boards/${boardId}`)).status === 200);
}
const newCard = async (title, brief) => (await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, brief, board: boardId }) })).json()).id;
const detail = async (id) => (await gateway(`/cards/${id}`)).json();
const everySession = async () => (await (await gateway("/sessions?limit=200")).json()).sessions;
const runnerId = async () => (await (await gateway("/runners")).json()).find((r) => r.name === RUNNER).id;
/** The sessions that work for a card: its handler's, which a card owns as `card:<n>` (the stewards' own are a board's). */
const ofCard = async (id) => (await everySession()).filter((s) => s.owner === `card:${id}`);

test("a card of the Director's runs its handler at his runner, its stewards at the Hub, and the Director's go moves it, the journal signed", EACH, async () => {
  mkdirSync(join(hubEnv.DEBUSSY_INSTANCE, "boards"), { recursive: true });
  await boardNamed(BOARD);
  const id = await newCard("Une carte à l'atelier", "FRAME");
  const handler = await until("its handler", async () => (await detail(id)).handler);
  assert.equal(handler.runner, await runnerId(), "the handler is born at the Director's runner");
  const [code, ...said] = readFileSync(await until("frame.out", () => leftBy("frame.out")), "utf8").split("\n");   // the fake's own folder, at the runner
  assert.equal(code, "0", said.join("\n"));
  assert.ok(await until("the framing", async () => (await detail(id)).artifacts.find((a) => a.type === "framing")), "the framing crossed the door with the command, as a file");
  assert.ok((await ofCard(id)).every((s) => s.runner === handler.runner), "every session of the card is at the runner");
  const hubs = (await everySession()).filter((s) => s.runner === "");
  assert.ok(hubs.length > 0 && hubs.every((s) => s.owner !== `card:${id}`), "what runs at the Hub is no session of the card");
  // The Director's go, from his own login (a named Director): the card enters its next state, and the journal says who.
  const decided = await gateway(`/cards/${id}/decisions`, { method: "POST", headers: json, body: JSON.stringify({ decision: "framing", option: "go", seen: (await detail(id)).seen }) });
  assert.equal(decided.status, 200, await decided.clone().text());
  assert.equal(hub("card", "tell", "--id", String(id), `ADVANCE card=${id} to=build`).status, 0);   // the go opened the way: the handler, at the runner, moves the card
  const after = await until("the card in go", async () => { const d = await detail(id); return d.card.state === "build" ? d : undefined; });
  assert.equal(readFileSync(await until("advance.out", () => leftBy("advance.out")), "utf8").split("\n")[0], "0", "the handler's own `debussy card state` crossed the door");
  assert.equal(after.journal.find((l) => l.kind === "decision").actor, `director:${LOGIN}`, "the journal is signed by the Director who decided");
});

test("a silent runner holds the handler of a new card at ABSENT: nothing is born, nothing runs at the Hub", EACH, async () => {
  const id0 = await runnerId();
  const serving = procs.find((p) => p.spawnargs.includes("serve"));
  serving.kill("SIGINT");
  await until("serve's end", () => serving.exitCode !== null || serving.signalCode !== null);
  // Its last beat, long gone: the stamp the Hub keeps for it, aged past HEARD_S (a real silence lasts 90 s)
  writeFileSync(join(hubEnv.DEBUSSY_RUNTIME, "runners", "heard", id0), "2020-01-01T00:00:00Z\n");
  const id = await newCard("Une carte sans atelier", "FRAME");
  await sleep(3000);   // the pass would have started its handler by now
  assert.equal((await detail(id)).handler, null, "no handler is born");
  const told = hub("card", "tell", "--id", String(id), "Vas-y");
  assert.equal(told.status, 3, told.stderr + told.stdout);
  assert.match(told.stderr + told.stdout, /silencieux depuis/, "the message waits, and says since when");
  assert.deepEqual(await ofCard(id), [], "no run of the card's handler went to the Hub");
});
