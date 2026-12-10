// End to end, the `usage` extension (ADR 0086, card 104 T2): `debussy start` with the extension « installed » by the PYTHONPATH (its package and
// `e2e/installed`, the dist-info that says its entry points), a real browser, and the Director's gestures. Proves what the trace holds, and above
// all what it does not: no witness text, no card number, no id. Run: `pnpm e2e` in core/console (`E2E_KEEP=1` keeps the folders).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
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
const usageDir = () => join(tmp, "runtime", "extensions", "usage");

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
  const login = spawnSync("uv", ["run", "python", "-c", "from debussy.kernel.settings import Settings; Settings.from_env().directors.found('jc', 'jc', 'un mot de passe')"], { cwd: core, env, encoding: "utf8" });
  assert.equal(login.status, 0, login.stderr);
  procs.push(spawn("uv", ["run", "debussy", "start", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: "inherit" }));
  await until(`http://127.0.0.1:${GATEWAY}/health`, "the gateway");
  await until(BASE, "the console");
  const adopted = spawnSync("uv", ["run", "python", "-c", "import sys; from debussy.ids import Ids; from debussy.kernel.settings import Settings; from debussy.schema import open_ledger; "
    + "Ids(open_ledger(Settings.from_env().ledger)).adopt([sys.argv[1]], 'board')", BOARD], { cwd: core, env, encoding: "utf8" });
  assert.equal(adopted.status, 0, adopted.stderr);
  const given = await fetch(`http://127.0.0.1:${GATEWAY}/director`, { method: "POST", headers: json, body: JSON.stringify({ login: "jc", password: "un mot de passe" }) });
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
  // a duration (`active_ms`, `first_ms`) is a number of its own, which may happen to equal the text's length (13 ms): only the others are compared
  assert.ok(drafts.every((d) => Object.entries(d).every(([k, v]) => typeof v === "string" || (Number.isInteger(v) && (k.endsWith("_ms") || v !== WITNESS.length)))), "a number that is the text's length");
  // The visit of the card's page: how deep it was read and the folds seen (one of the rail's for a second or more).
  const visit = lines.find((l) => l.type === "visit" && l.page === "cards-id");
  assert.ok(Number.isInteger(visit.depth) && visit.depth >= 0 && visit.depth <= 10, `depth: ${visit.depth}`);
  assert.ok(Object.keys(visit.blocks).length > 0 && Object.values(visit.blocks).some((ms) => ms > 0), `blocks: ${JSON.stringify(visit.blocks)}`);
  assert.ok(Object.keys(visit.blocks).every((b) => /^[a-z][a-z0-9-]*$/.test(b)));
  // Everything the page asked for went to its own origin.
  assert.ok(requests.filter((u) => /^https?:/.test(u)).every((u) => u.startsWith(BASE)), "a request left the console's origin");
});

// T4: the page, « Effacer », « Analyser ».
const posted = () => requests.filter((u) => u.includes("/api/usage/analyses"));
const files = () => (existsSync(usageDir()) ? readdirSync(usageDir()).filter((f) => f.endsWith(".jsonl")) : []);

test("usage.open, from the palette, shows the digest, which says the page of the card by its route name", EACH, async () => {
  await page.goto(`${BASE}/`);
  await hydrated();
  await page.keyboard.press(`${metaKey()}+k`);
  await page.keyboard.type("usage");
  await page.getByRole("option", { name: /Ouvrir l'usage de la console/ }).click();
  await page.waitForURL(`${BASE}/usage`);
  await hydrated();
  const digest = page.locator("[data-test=usage-digest]");
  await digest.waitFor();
  assert.match(await digest.innerText(), /cards-id/);
  assert.match(await page.locator("[data-test=usage-meta]").innerText(), /30 jours.*depuis le \d{4}-\d{2}-\d{2}/);
  assert.equal(await page.locator("[data-test=usage-analyse]").isDisabled(), false, "a board is configured");
  assert.match(await page.locator("[data-test=usage-board]").innerText(), /Produit/);
  assert.ok(!(await page.locator("[data-test=usage-board]").innerText()).includes(BOARD), "the board is shown by its name, not its id");
});

test("« Effacer » asks first, then empties the folder", EACH, async () => {
  assert.ok(files().length > 0, "there is a trace to clear");
  await page.locator("[data-test=usage-clear]").click();
  assert.ok(files().length > 0, "nothing is deleted before the confirmation");
  await page.locator("[data-test=usage-clear-keep]").click();
  assert.ok(files().length > 0);
  await page.locator("[data-test=usage-clear]").click();
  const done = page.waitForResponse((r) => r.url().includes("/api/usage/events") && r.request().method() === "DELETE");
  await page.locator("[data-test=usage-clear-confirm]").click();
  assert.equal((await done).status(), 204);
  assert.deepEqual(files(), []);
  assert.match(await page.locator("[data-test=usage-empty]").innerText(), /Rien de tracé sur cette période\./, "an empty window keeps its message");
  assert.equal(await page.locator("[data-test=usage-digest]").count(), 0, "and draws nothing");
});

test("« Analyser » previews the digest, creates nothing before the confirmation, then the card's file is that digest byte for byte", EACH, async () => {
  await page.goto(`${BASE}/boards/${BOARD}`);   // some use, which the page ends by posting
  await hydrated();
  await page.locator("[data-test=board-card]", { hasText: WITNESS }).locator("a").first().click();
  await page.waitForURL(`${BASE}/cards/${card}`);
  await hydrated();
  await page.waitForTimeout(1500);
  await page.goto("about:blank");
  for (let i = 0; i < 100 && !files().length; i++) await new Promise((r) => setTimeout(r, 200));
  let shown = null;
  page.on("response", async (r) => { if (r.url().includes("/api/usage/digest")) shown = (await r.json()).markdown; });
  await page.goto(`${BASE}/usage`);
  await hydrated();
  await page.locator("[data-test=usage-digest]").waitFor();
  await page.locator("[data-test=usage-analyse]").click();
  const preview = page.locator("[data-test=usage-preview]");
  await preview.waitFor();
  assert.match(await preview.innerText(), /cards-id/);
  assert.equal(posted().length, 0, "no card is created before the confirmation");
  assert.ok(shown?.includes("cards-id"), "the digest read for the preview");
  const created = page.waitForResponse((r) => r.url().includes("/api/usage/analyses"));
  await page.locator("[data-test=usage-confirm]").click();
  const made = await (await created).json();
  await page.waitForURL(`${BASE}/cards/${made.card}`);
  const detail = (await (await gateway(`/cards/${made.card}`)).json()).card;
  assert.equal(detail.board, BOARD);
  assert.match(detail.title, /Analyse de l'usage de la console \(7 jours\)/);
  const [file] = detail.brief_files;
  const body = await (await gateway(`/cards/${made.card}/files/${file.name}`)).text();
  assert.equal(body, shown, "the card's file is the markdown of the digest that served the preview, byte for byte");
  assert.ok(!body.includes(WITNESS), "the witness is not in the digest");
});

test("without a board, « Analyser » is disabled and the page says why before the click", EACH, async () => {
  await page.route("**/api/usage/digest*", async (route) => {
    const real = await (await route.fetch()).json();
    await route.fulfill({ json: { ...real, board: "", why: 'aucun board configuré : `[extensions.usage] board = "…"`' } });
  });
  await page.goto(`${BASE}/`);   // the page is reached in the browser, where the route can answer: the server's rendering is not intercepted
  await hydrated();
  await page.evaluate(() => window.useNuxtApp().$router.push("/usage"));
  await page.locator("[data-test=usage-digest]").waitFor();
  assert.equal(await page.locator("[data-test=usage-analyse]").isDisabled(), true);
  assert.match(await page.locator("[data-test=usage-why]").innerText(), /aucun board configuré/);
  await page.unroute("**/api/usage/digest*");
});

test("the page draws the figures: a drawing and its total a section, bars with their figure in text, the scroll gauge, and the text of the summary folded below", EACH, async () => {
  await page.goto(`${BASE}/boards/${BOARD}`);
  await hydrated();
  await page.waitForTimeout(1500);
  await page.goto("about:blank");
  for (let i = 0; i < 100 && !files().length; i++) await new Promise((r) => setTimeout(r, 200));
  let served = null;
  page.on("response", async (r) => { if (r.url().includes("/api/usage/digest")) served = await r.json(); });
  await page.goto(`${BASE}/usage`);
  await hydrated();
  await page.locator("[data-test=usage-digest]").waitFor();
  assert.equal(await page.locator("[data-test=usage-tiles]").count(), 0, "the tiles are gone: the totals head their sections");
  const row = page.locator("[data-test=usage-page]", { hasText: "boards-id" });
  assert.match(await row.innerText(), /boards-id[\s\S]*visite/, "the row says its figure in text");
  assert.equal(await row.locator(".usage-bars__track").getAttribute("aria-hidden"), "true");
  assert.ok(await row.locator("[data-test=usage-depth]").getAttribute("aria-label"), "the gauge says its value");
  // The page draws nothing that the text does not say: every page of the figures is in the text.
  const raw = page.locator("[data-test=usage-raw]");
  assert.equal(await raw.isVisible(), false, "the text is folded");
  await page.locator("[data-test=usage-page-raw] .fold__head").click();
  assert.equal(await raw.innerText(), served.markdown, "the raw text is the digest's markdown, byte for byte");
  assert.match(await raw.innerText(), /## Par jour/);
  for (const p of served.figures.pages) assert.ok(served.markdown.includes(`### ${p.page}`));
  // Narrow: nothing scrolls sideways.
  await page.setViewportSize({ width: 390, height: 800 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, "no horizontal scroll at 390 px");
});

test("each section is read on its drawing with its exact figure written beside it, nothing is warned, in both themes and both languages, with no console error", EACH, async () => {
  await page.goto(`${BASE}/boards/${BOARD}`);
  await hydrated();
  await page.waitForTimeout(1500);
  await page.goto("about:blank");
  for (let i = 0; i < 100 && !files().length; i++) await new Promise((r) => setTimeout(r, 200));
  const errors = [];
  const [name, value] = cookie.split("=");
  const shared = page;
  let reader;   // a fresh browser context a language: a page that was drawn in another one carries its state over
  const read = async (tongue) => {
    await reader?.close();
    reader = await browser.newContext({ viewport: { width: 1200, height: 800 } });
    await reader.addCookies([{ name, value, url: BASE }, { name: "debussy-lang-demo", value: tongue, url: BASE }]);
    page = await reader.newPage();
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    page.on("pageerror", (e) => errors.push(String(e)));
    await page.goto(`${BASE}/usage`);
    await hydrated();
    await page.locator("[data-test=usage-digest]").waitFor();
  };
  for (const [tongue, word] of [["fr", /visites?/], ["en", /visits?/]]) {
    await read(tongue);
    const pages = page.locator("[data-test=usage-pages]");
    assert.match(await pages.locator(".usage-sec__fig").innerText(), word, "the pages' total heads the section");
    assert.ok(await pages.locator("[data-test=usage-row]").count() > 0, "a row a page");
    for (const row of await pages.locator("[data-test=usage-row]").all()) {
      assert.match(await row.locator(".usage-bars__label").innerText(), /\d/, "each bar has its exact figure written beside it");
      assert.equal(await row.locator(".usage-bars__track").getAttribute("aria-hidden"), "true");
    }
    assert.equal(await page.locator("[data-test=usage-digest] [data-tone=warn]").count(), 0, "no warning tone in what the page draws (the shell's own header may warn of the machine)");
    assert.equal(await page.locator("[data-test=usage-digest] .usage-bars__part[data-tone]").count(), 0, "a part has a fill, never a tone");
    for (const test of ["usage-by-day", "usage-context"]) {
      const section = page.locator(`[data-test=${test}]`);
      if (await section.count()) {
        assert.ok((await section.locator(".usage-sec__fig").innerText()).trim().length > 0, `${test}: its total is written`);
        assert.ok((await section.locator("[role=img]").count()) > 0, `${test}: a drawing that says itself to a screen reader`);
      }
    }
    for (const mode of ["light", "dark"]) {
      await page.evaluate((m) => { document.documentElement.classList.toggle("dark", m === "dark"); document.documentElement.classList.toggle("light", m === "light"); }, mode);
      for (const part of await page.locator(".usage-bars__part").all()) {
        assert.equal(await part.evaluate((e) => { const c = getComputedStyle(e); return c.backgroundColor !== "rgba(0, 0, 0, 0)" || c.backgroundImage !== "none"; }), true, `${mode}: a part is drawn`);
      }
    }
  }
  await reader.close();
  page = shared;
  assert.deepEqual(errors, [], "no console error");
});
