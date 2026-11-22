// End to end, the `usage` extension (ADR 0085, card 104 T2): `debussy start` with the extension « installed » by the PYTHONPATH (its package and
// `e2e/installed`, the dist-info that says its entry points), a real browser, and the Director's gestures. Proves what the trace holds, and above
// all what it does not: no witness text, no card number, no id. Run: `pnpm e2e` in core/console (`E2E_KEEP=1` keeps the folders).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { cleanEnv, e2ePorts, metaKey, onKilled } from "../../../core/console/e2e/env.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const core = join(here, "..", "..", "..", "core");
const consoleDir = join(core, "console");
const { chromium } = createRequire(join(consoleDir, "package.json"))("playwright");   // the console's: this folder has no node_modules
const { gateway: GATEWAY, console: CONSOLE } = await e2ePorts("E2E_USAGE");
const BASE = `http://127.0.0.1:${CONSOLE}`;
const EACH = { timeout: 180_000 };
const json = { "content-type": "application/json" };
const WITNESS = "ornithorynque";   // a word no source holds: it must be nowhere in the trace
const BOARD = "prd7k2";            // an id of the emitted form (ADR 0076), the file of the instance's board, which the new ledger adopts

const procs = [];
let tmp, aside, instance, env, browser, page, cookie, card;
const requests = [];
const gateway = (path, init = {}) => fetch(`http://127.0.0.1:${GATEWAY}${path}`, { ...init, headers: { ...init.headers, cookie } });
const debussy = (...args) => spawnSync("uv", ["run", "debussy", ...args], { cwd: core, env, encoding: "utf8" });
const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
const usageDir = () => join(tmp, "runtime", "usage");

async function until(url, what) {
  for (let i = 0; i < 600; i++) {
    try { if ((await fetch(url)).ok) return; } catch { /* not yet */ }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`${what} does not answer (${url})`);
}

before(async () => {
  tmp = mkdtempSync(join(tmpdir(), "debussy-e2e-usage-"));
  aside = mkdtempSync(join(tmpdir(), "debussy-e2e-usage-aside-"));
  instance = join(aside, "demo");
  mkdirSync(join(instance, "boards"), { recursive: true });
  writeFileSync(join(instance, "debussy.toml"),
    `[instance]\nid = "demo"\nname = "Démo"\nversion = "0.3.0"\n\n[extensions.usage]\nboard = "${BOARD}"\n`);
  writeFileSync(join(instance, "boards", `${BOARD}.toml`),
    '[board]\nname = "Produit"\n[[types]]\nid = "work"\nhandler = "card-handler"\n[[states]]\nid = "review"\nlabel = "En revue"\n');
  env = {
    ...cleanEnv(process.env), TZ: "UTC", DEBUSSY_RUNTIME: join(tmp, "runtime"), DEBUSSY_CLAUDE: join(core, "console", "e2e", "fake-claude.py"),
    DEBUSSY_GH: join(core, "console", "e2e", "fake-gh.py"), DEBUSSY_INSTANCE: instance,
    PYTHONPATH: [join(here, ".."), join(here, "installed"), process.env.PYTHONPATH].filter(Boolean).join(delimiter),
  };
  const login = spawnSync("uv", ["run", "python", "-c", "from debussy.kernel.settings import Settings; Settings.from_env().director.set_login('jc', 'un mot de passe')"], { cwd: core, env, encoding: "utf8" });
  assert.equal(login.status, 0, login.stderr);
  procs.push(spawn("uv", ["run", "debussy", "start", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: "inherit" }));
  await until(`http://127.0.0.1:${GATEWAY}/health`, "the gateway");
  await until(BASE, "the console");
  const adopted = spawnSync("uv", ["run", "python", "-c", "import sys; from debussy.ids import Ids; from debussy.kernel.settings import Settings; from debussy.schema import open_ledger; "
    + "Ids(open_ledger(Settings.from_env().ledger)).adopt([sys.argv[1]], 'board')", BOARD], { cwd: core, env, encoding: "utf8" });
  assert.equal(adopted.status, 0, adopted.stderr);
  const given = await fetch(`http://127.0.0.1:${GATEWAY}/director`, { method: "POST", headers: json, body: JSON.stringify({ name: "jc", password: "un mot de passe" }) });
  cookie = given.headers.getSetCookie()[0].split(";")[0];
  for (let i = 0; i < 100 && (await gateway(`/boards/${BOARD}`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const made = await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: `Une carte ${WITNESS}`, board: BOARD, brief: "Livre." }) });
  assert.equal(made.status, 201);
  card = (await made.json()).id;
  browser = await chromium.launch();
  const [name, value] = cookie.split("=");
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  await context.addCookies([{ name, value, url: BASE }]);
  page = await context.newPage();
  page.on("request", (r) => requests.push(r.url()));
}, { timeout: 600_000 });

let tidying;
const teardown = () => (tidying ??= (async () => {
  await browser?.close();
  for (const p of procs) if (p.exitCode === null) p.kill("SIGINT");
  if (env) spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env, timeout: 3000, stdio: "ignore" });
  await new Promise((r) => setTimeout(r, procs.every((p) => p.exitCode !== null) ? 0 : 3000));
  if (process.env.E2E_KEEP) console.log(`kept: ${tmp} ${aside}`);
  else for (const dir of [tmp, aside]) if (dir) rmSync(dir, { recursive: true, force: true });
})());
onKilled(teardown);
after(teardown);

/** Every string of a value, keys and values, recursively. */
const strings = (v) => (typeof v === "string" ? [v] : Array.isArray(v) ? v.flatMap(strings) : v && typeof v === "object" ? Object.entries(v).flatMap(([k, x]) => [k, ...strings(x)]) : []);

test("the layer asks /limits, and the route and its limits are served while the extension is loaded", EACH, async () => {
  const limits = await (await gateway("/limits")).json();
  assert.deepEqual(limits.extensions.usage, { batch_events: 200, batch_bytes: 65536 });
  assert.equal((await gateway("/usage/events", { method: "POST", headers: json, body: JSON.stringify({ events: [{ type: "scroll" }] }) })).status, 422);
  assert.equal(existsSync(usageDir()), false, "a refused batch leaves no file");
});

test("the Director's gestures leave a trace of words of the code: no text they wrote, no number, no id", EACH, async () => {
  await page.goto(`${BASE}/boards/${BOARD}`);
  await hydrated();
  await page.locator("[data-test=board-card]", { hasText: WITNESS }).locator("a").first().click();   // the card's tile
  await page.waitForURL(`${BASE}/cards/${card}`);
  await hydrated();
  await page.waitForTimeout(1500);   // the rail's folds are seen for a second at least
  const field = page.locator("[data-test=card-tell]");
  await field.click();
  await field.fill(WITNESS);   // typed, then abandoned (the field emptied), then typed again and sent
  await field.fill("");
  await field.fill(WITNESS);
  await field.press("Enter");
  await page.locator("h1.page-title").click();   // the focus is on no field: the plain keys act
  await page.keyboard.press("g");
  await page.keyboard.press("h");   // « g h »: the key
  await page.waitForURL(`${BASE}/`);
  await page.keyboard.press(`${metaKey()}+k`);
  await page.getByRole("option").first().click();   // a command of the palette
  await page.locator("h1.page-title").click();
  await page.keyboard.press("g");
  await page.keyboard.press("b");   // « g b »: the first board's page, whose address holds its id
  await page.waitForURL(`${BASE}/boards/${BOARD}`);
  await page.goto("about:blank");   // the page ends: pagehide sends what waits
  let lines = [];
  for (let i = 0; i < 100 && !lines.some((l) => l.type === "visit"); i++) {
    const day = join(usageDir(), `${new Date().toISOString().slice(0, 10)}.jsonl`);
    lines = existsSync(day) ? readFileSync(day, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)) : [];
    if (!lines.some((l) => l.type === "visit")) await new Promise((r) => setTimeout(r, 200));
  }
  assert.ok(lines.length > 0, "the day's file has lines");
  // Absence: the witness, the card's number, and every id the registry emitted.
  const ids = [
    ...JSON.parse(debussy("board", "list", "--json").stdout).boards.map((b) => b.id),
    ...JSON.parse(debussy("agent", "list", "--json").stdout).agents.map((a) => a.id),
  ];
  assert.ok(ids.includes(BOARD));
  const all = strings(lines);
  assert.ok(all.every((s) => !s.includes(WITNESS)), "the witness is in the trace");
  assert.ok(all.every((s) => !s.split(/[^A-Za-z0-9]+/).includes(String(card))), `the card's number (${card}) is in the trace: ${JSON.stringify(all.filter((s) => s.split(/[^A-Za-z0-9]+/).includes(String(card))))}`);
  // a word-id (an agent of a template, `board-steward`) may be the beginning of a word of the code (`board-stewards`, a fold): a whole word is compared
  // and a surface is a word of reword.ts: `card-handler` is also the word-id of the board's handler, until the migration of ADR 0076
  const unsurfaced = strings(lines.map(({ surface, ...rest }) => rest));
  for (const id of ids) assert.ok(unsurfaced.every((s) => !s.split(/[^A-Za-z0-9-]+/).includes(id)), `the id ${id} is in the trace`);
  // Presence.
  const click = (el) => lines.find((l) => l.type === "click" && l.el === el);
  assert.ok(click("board-card"), "the tile's click");
  assert.deepEqual([click("card-tell").role, click("card-tell").page], ["field", "cards-id"]);
  assert.ok(lines.some((l) => l.type === "visit" && l.page === "cards-id" && ["narrow", "medium", "wide"].includes(l.width) && l.lang === "fr"));
  assert.ok(lines.some((l) => l.type === "command" && l.via === "key" && l.id === "go.home"));
  assert.ok(lines.some((l) => l.type === "command" && l.via === "palette"));
  assert.ok(lines.some((l) => l.type === "command" && l.id === "go.boards-id"), "a go command to a route with a parameter keeps the route's name");
  assert.ok(lines.every((l) => ["click", "visit", "command", "draft", "capped"].includes(l.type)));
  // The drafts: two of the handler's surface, abandoned then sent, with their eight keys and no trace of the text nor of its length.
  const drafts = lines.filter((l) => l.type === "draft");
  assert.deepEqual(drafts.map((d) => [d.surface, d.outcome]), [["card-handler", "abandoned"], ["card-handler", "sent"]]);
  for (const d of drafts) {
    assert.deepEqual(Object.keys(d).sort(), ["active_ms", "files", "first_ms", "outcome", "page", "reword", "surface", "type"]);
    assert.equal(d.page, "cards-id");
    assert.equal(d.reword, "none");
    assert.equal(d.files, 0);
  }
  assert.ok(drafts.every((d) => Object.values(d).every((v) => typeof v === "string" || (Number.isInteger(v) && v !== WITNESS.length))), "a number that is the text's length");
  // The visit of the card's page: how deep it was read and the folds seen (one of the rail's for a second or more).
  const visit = lines.find((l) => l.type === "visit" && l.page === "cards-id");
  assert.ok(Number.isInteger(visit.depth) && visit.depth >= 0 && visit.depth <= 10, `depth: ${visit.depth}`);
  assert.ok(Object.keys(visit.blocks).length > 0 && Object.values(visit.blocks).some((ms) => ms > 0), `blocks: ${JSON.stringify(visit.blocks)}`);
  assert.ok(Object.keys(visit.blocks).every((b) => /^[a-z][a-z0-9-]*$/.test(b)));
  // Everything the page asked for went to its own origin.
  assert.ok(requests.filter((u) => /^https?:/.test(u)).every((u) => u.startsWith(BASE)), "a request left the console's origin");
});
