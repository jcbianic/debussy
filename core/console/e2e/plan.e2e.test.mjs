// The Plan brick: the page Planification as the Director uses it. An idea is noted (the key n), ranked from the keyboard (r) and leaves the list to sort; no card is born, and z brings it back.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { cleanEnv, e2ePorts, onKilled } from "./env.mjs";

const EACH = { timeout: 120_000 };
const here = dirname(fileURLToPath(import.meta.url));
const core = join(here, "..", "..");
const { gateway: GATEWAY, console: CONSOLE } = await e2ePorts("E2E");
const BASE = `http://127.0.0.1:${CONSOLE}`;
const BOARD = "pl4nbd";   // a board's file at an id of the emitted form, which a new ledger adopts (ADR 0076)
const json = { "content-type": "application/json" };

let tmp, instance, env, browser, page, cookie, errors;
const procs = [];

async function until(url, what) {
  for (let i = 0; i < 600; i++) {   // the first time, `debussy start` builds the console
    try { if ((await fetch(url)).ok) return; } catch { /* not yet */ }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`${what} does not answer (${url})`);
}
const gateway = (path, init = {}) => fetch(`http://127.0.0.1:${GATEWAY}${path}`, { ...init, headers: { ...init.headers, cookie } });
const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);

before(async () => {
  tmp = mkdtempSync(join(tmpdir(), "debussy-e2e-plan-"));
  instance = join(tmp, "instance");
  mkdirSync(join(instance, "boards"), { recursive: true });
  mkdirSync(join(instance, "plans"), { recursive: true });
  writeFileSync(join(instance, "plans", "plan.toml"), 'recruits = ["satie"]\n');   // 539: a recruit of the team (an id the instance does not declare is listed by its id)
  writeFileSync(join(instance, "debussy.toml"), '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.3.0"\nproduct = "acme/demo"\n');
  writeFileSync(join(instance, "boards", `${BOARD}.toml`),
    '[board]\nname = "Le plan"\nicon = "rocket"\ncolor = "teal"\n[[states]]\nid = "draft"\nlabel = "Brouillon"\n[[states]]\nid = "done"\nlabel = "Fini"\nend = "success"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  env = {
    ...cleanEnv(process.env), TZ: "UTC", DEBUSSY_RUNTIME: join(tmp, "runtime"), DEBUSSY_INSTANCE: instance,
    DEBUSSY_CLAUDE: join(here, "fake-claude.py"), DEBUSSY_VIBE: join(here, "fake-vibe.py"), DEBUSSY_GH: join(here, "fake-gh.py"),
  };
  const login = spawnSync("uv", ["run", "python", "-c", "from debussy.kernel.settings import Settings; Settings.from_env().directors.found('jc', 'jc', 'un mot de passe')"], { cwd: core, env, encoding: "utf8" });
  assert.equal(login.status, 0, login.stderr);
  procs.push(spawn("uv", ["run", "debussy", "start", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: "inherit" }));
  await until(`http://127.0.0.1:${GATEWAY}/health`, "the gateway");
  await until(BASE, "the console");
  const adopted = spawnSync("uv", ["run", "python", "-c", "import sys; from debussy.ids import Ids; from debussy.kernel.settings import Settings; from debussy.schema import open_ledger; "
    + "Ids(open_ledger(Settings.from_env().ledger)).adopt([sys.argv[1]], 'board')", BOARD], { cwd: core, env, encoding: "utf8" });
  assert.equal(adopted.status, 0, adopted.stderr);
  readFileSync(join(tmp, "runtime", "director.key"), "utf8");   // made by `debussy start`, before the gateway
  const given = await fetch(`http://127.0.0.1:${GATEWAY}/director`, { method: "POST", headers: json, body: JSON.stringify({ login: "jc", password: "un mot de passe" }) });
  cookie = given.headers.getSetCookie()[0].split(";")[0];
  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url: BASE, httpOnly: true }]);
  page = await context.newPage();
  errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.location().url ? `${m.text()} (${m.location().url})` : m.text()));
}, { timeout: 600_000 });   // the first `debussy start` builds the console

let tidying;
const teardown = () => (tidying ??= (async () => {
  await browser?.close();
  for (const p of procs) if (p.exitCode === null) p.kill("SIGINT");
  if (env) spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env, timeout: 3000, stdio: "ignore" });
  await new Promise((r) => setTimeout(r, procs.every((p) => p.exitCode !== null) ? 0 : 3000));
  if (process.env.E2E_KEEP) console.log(`kept: ${tmp}`);
  else if (tmp) rmSync(tmp, { recursive: true, force: true });
})());
onKilled(teardown);
after(teardown);

const cards = async () => (await (await gateway("/cards?all=true")).json()).total;
const plan = async () => (await gateway("/plan")).json();
/** The board and the type an idea is ranked on: nobody chose them for the Director. The board has one type, which comes with it. */
const choose = () => page.locator("[data-test=plan-board]").selectOption({ label: "Le plan" });
const triaged = async (state) => (await plan()).columns.flatMap((c) => c.tiles).filter((t) => t.intake.triage === state).map((t) => t.intake.title);

test("a plan with nothing in it welcomes a first use, and the sidebar leads to the page", EACH, async () => {
  await page.goto(`${BASE}/`);
  await hydrated();
  await page.locator("a[href='/plan']").first().click();
  await page.waitForURL("**/plan");
  await hydrated();
  await page.locator("[data-test=plan-empty-first]").waitFor();
  assert.match(await page.locator("[data-test=plan-empty-first]").innerText(), /Rien n'arrive encore ici/);
});

test("an idea is noted with the key n, and comes in front, raw, in the list to sort", EACH, async () => {
  await page.keyboard.press("n");
  await page.locator("[data-test=plan-capture-title]").fill("Juger les captures au pouce");
  await page.locator("textarea[data-test=plan-capture-brief]").fill("Une lecture plein écran, au pouce");
  await page.locator("[data-test=plan-capture-title]").press("Enter");   // the form is sent from the keyboard too
  await page.locator("[data-test=plan-intake]").waitFor();
  assert.match(await page.locator("[data-test=plan-focus]").innerText(), /Juger les captures au pouce/);
  assert.match(await page.locator("[data-test=plan-intake]").innerText(), /brute/);
  assert.equal(await cards(), 0);
});

test("it is ranked ready from the keyboard (r): it leaves the list, and no card is born", EACH, async () => {
  await page.locator("[data-test=plan-board] option", { hasText: "Le plan" }).waitFor({ state: "attached" });   // the engine registers the board file on its next pass: the form offers it from then on
  await page.evaluate(() => document.activeElement?.blur());
  await page.keyboard.press("r");
  assert.equal(await page.locator("[data-test=plan-rank]").isDisabled(), true, "nothing is ranked on a board nobody chose");
  assert.deepEqual(await triaged("ready"), []);
  await choose();
  assert.equal(await page.locator("[data-test=plan-type]").inputValue(), "carte");
  await page.evaluate(() => document.activeElement?.blur());   // no field holds the focus: the keys are the page's
  await page.keyboard.press("r");
  await page.locator("[data-test=plan-empty-done]").waitFor();
  assert.match(await page.locator("[data-test=plan-empty-done]").innerText(), /Tout est trié/);
  assert.deepEqual(await triaged("ready"), ["Juger les captures au pouce"]);
  assert.equal(await cards(), 0, "ranking arms nothing");
});

test("z brings it back, raw, in front of the list", EACH, async () => {
  await page.keyboard.press("z");
  await page.locator("[data-test=plan-intake]").waitFor();
  assert.match(await page.locator("[data-test=plan-focus]").innerText(), /Juger les captures au pouce/);
  assert.deepEqual(await triaged("raw"), ["Juger les captures au pouce"]);
  assert.equal(await cards(), 0);
});

test("511:C1 at 1200 px the rail is a gutter on arrival, and « Écarter » and its confirmation are reachable", EACH, async () => {
  await page.goto(`${BASE}/plan`);
  await page.locator("[data-test=aside-fold][aria-expanded=false]").waitFor();
  await page.locator("[data-test=plan-intake]").waitFor();
  assert.equal((await page.locator("[data-test=page-rail]").boundingBox()).width, 48);
  assert.ok(await page.locator("[data-test=rail-gutter] .iconify, [data-test=rail-gutter] svg, [data-test=rail-gutter] [class*=i-]").count() > 0, "the gutter carries the team's icon");
  assert.ok(await reachable(page, "[data-test=plan-drop]"), "« Écarter » is under something");
  await page.locator("[data-test=plan-drop]").click();
  assert.ok(await reachable(page, "[data-test=plan-drop-submit]"), "the confirmation is under something");
  assert.ok(await reachable(page, "[data-test=plan-drop-cancel]"), "the cancel is under something");
  await page.locator("[data-test=plan-drop-cancel]").click();
});

test("511:C5 the fold for room writes no preference: another page with a rail keeps its own", EACH, async () => {
  const cookies = await page.context().cookies();
  assert.ok(!cookies.some((c) => c.name === "debussy-aside-folded" && c.value === "true"), "the preference was written");
  await page.goto(`${BASE}/boards/${BOARD}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await settled(page);
  assert.equal(await folded(page), false, "the board's rail is folded");
});

test("511:C4 at 1200 px the Director's unfold holds until the view changes: the triage stacks, « Écarter » stays reachable, only the road scrolls", EACH, async () => {
  await page.goto(`${BASE}/plan`);
  await page.locator("[data-test=aside-fold][aria-expanded=false]").waitFor();
  await page.locator("[data-test=plan-intake]").waitFor();
  await page.locator("[data-test=aside-fold]").click();
  await page.locator("[data-test=aside-fold][aria-expanded=true]").waitFor();
  await settled(page);
  assert.equal(await folded(page), false, "the unfold did not hold");
  const [list, focus] = await Promise.all([page.locator("[role=listbox]").boundingBox(), page.locator("[data-test=plan-focus]").boundingBox()]);
  assert.ok(list.y + list.height <= focus.y, `the list is not above the panel: ${JSON.stringify([list, focus])}`);
  assert.ok(await reachable(page, "[data-test=plan-drop]"), "« Écarter » is under something");
  await page.locator('a.tabs__tab[href*="vue=route"]').click();
  await page.locator("[data-test=aside-fold][aria-expanded=false]").waitFor();
  await page.locator("[data-test=aside-fold]").click();
  await page.locator("[data-test=aside-fold][aria-expanded=true]").waitFor();
  const sizes = await page.evaluate(() => {
    const g = document.querySelector(".plan-grid"), d = document.documentElement;
    return { grid: g.scrollWidth > g.clientWidth, page: d.scrollWidth <= d.clientWidth };
  });
  assert.ok(sizes.grid, "the road does not scroll");
  assert.ok(sizes.page, "the page scrolls sideways");
});

test("the board's group offers its issues, apart from the ideas; one is taken in and dropped, and reloading does not bring it back", EACH, async () => {
  const set = await gateway(`/boards/${BOARD}/groups`, { method: "PUT", headers: json, body: JSON.stringify({ id: "back", assignee: "" }) });
  assert.equal(set.status, 200);
  await page.goto(`${BASE}/plan`);
  await hydrated();
  await page.locator("[data-test=plan-issue]").first().waitFor();
  assert.match(await page.locator("[data-test=plan-issues]").innerText(), /Le tableau des issues/);
  await page.locator("[data-test=plan-issue]", { hasText: "Le tableau des issues" }).locator("[data-test=plan-issue-take]").click();
  await page.locator("[data-test=plan-focus]", { hasText: "Le tableau des issues" }).waitFor();
  await page.locator("[data-test=plan-drop]").click();
  await page.locator("[data-test=plan-motive-duplicate]").click();
  await page.locator("[data-test=plan-drop-submit]").click();
  await page.locator("[data-test=plan-focus]", { hasText: "Le tableau des issues" }).waitFor({ state: "detached" });
  await page.reload();
  await hydrated();
  await page.locator("[data-test=plan-issue]").first().waitFor();
  assert.doesNotMatch(await page.locator("[data-test=plan-issues]").innerText(), /Le tableau des issues/);
  assert.match(await page.locator("[data-test=plan-issues]").innerText(), /Une autre issue/);
  assert.equal(await cards(), 0);
});

test("the road puts an intake in « Ensuite », and nothing else changes; the console showed no error", EACH, async () => {
  await page.goto(`${BASE}/plan?vue=route`);
  await hydrated();
  await page.locator("[data-test=plan-road]").waitFor();
  const tile = page.locator("[data-test=plan-column][data-horizon=''] [data-test=plan-tile]", { hasText: "Juger les captures au pouce" });
  await tile.waitFor();
  await tile.locator("[data-test=plan-tile-horizon]").selectOption("next");
  await page.locator("[data-test=plan-column][data-horizon='next'] [data-test=plan-tile]", { hasText: "Juger les captures au pouce" }).waitFor();
  const placed = (await plan()).columns.find((c) => c.key === "next").tiles.map((t) => t.intake);
  assert.deepEqual(placed.map((i) => [i.title, i.horizon, i.triage, i.card]), [["Juger les captures au pouce", "next", "raw", null]]);
  assert.equal(await cards(), 0);
  await page.reload();
  await hydrated();
  await page.locator("[data-test=plan-column][data-horizon='next'] [data-test=plan-tile]").waitFor();
  assert.deepEqual(errors, []);
});

test("a ready intake is armed from the road: the board's load is shown, the card is born on its board, the tile moves to the live column and z does not undo it", EACH, async () => {
  const ranked = await gateway("/plan/changes", { method: "POST", headers: json, body: JSON.stringify({ key: "intake:1", change: { kind: "triaged", triage: "ready", board: BOARD, type: "carte", brief: "Une lecture plein écran" } }) });
  assert.equal(ranked.status, 200);
  await page.goto(`${BASE}/plan?vue=route`);
  await hydrated();
  const tile = page.locator("[data-test=plan-column][data-horizon='next'] [data-test=plan-tile]", { hasText: "Juger les captures au pouce" });
  await tile.waitFor();
  assert.equal(await cards(), 0);
  await tile.locator("[data-test=plan-tile-arm]").click();
  await page.locator("[data-test=plan-arm-load]").waitFor();
  assert.match(await page.locator("[data-test=plan-arm-load]").innerText(), /Le plan/);
  assert.equal(await cards(), 0, "opening the arming creates nothing");
  await page.locator("form button[type=submit]").click();
  const live = page.locator("[data-test=plan-column][data-horizon='live'] [data-test=plan-tile]", { hasText: "Juger les captures au pouce" });
  await live.waitFor();
  assert.equal(await live.locator("[data-test=plan-tile-horizon]").count(), 0, "an armed tile is read-only");
  assert.equal(await cards(), 1);
  const made = (await (await gateway("/cards?all=true")).json()).cards[0];
  assert.equal(made.title, "Juger les captures au pouce");
  assert.equal(made.board, BOARD);
  assert.equal((await plan()).columns.find((c) => c.key === "live").tiles[0].intake.card, made.id);
  await page.goto(`${BASE}/plan`);
  await hydrated();
  await page.evaluate(() => document.activeElement?.blur());
  await page.keyboard.press("z");   // nothing to undo: the arming stays
  assert.equal(await cards(), 1);
  assert.deepEqual(errors, []);
});

test("a feature is made while ranking, a second intake joins it, the road drags it to « Maintenant » with what it holds, and its page shows its progress", EACH, async () => {
  const before = await cards();
  for (const title of ["Trier les idées", "Lire la feuille de route"])
    assert.equal((await gateway("/plan/ideas", { method: "POST", headers: json, body: JSON.stringify({ title, brief: "Pour y voir clair" }) })).status, 201);
  await page.goto(`${BASE}/plan`);
  await hydrated();
  await page.locator("[data-test=plan-intake]", { hasText: "Trier les idées" }).click();
  await page.locator("[data-test=plan-feature-pick]").selectOption("__new");
  await page.locator("[data-test=plan-feature-title]").fill("Planifier");
  await page.locator("[data-test=plan-feature-destination]").fill("Le Directeur trie sans créer de carte.");
  await choose();
  await page.locator("[data-test=plan-rank]").click();
  await page.locator("[data-test=plan-intake]", { hasText: "Trier les idées" }).waitFor({ state: "detached" });
  await page.locator("[data-test=plan-intake]", { hasText: "Lire la feuille de route" }).click();
  await page.locator("[data-test=plan-feature-pick]").selectOption({ label: "Planifier" });
  await choose();
  await page.locator("[data-test=plan-rank]").click();
  await page.locator("[data-test=plan-intake]", { hasText: "Lire la feuille de route" }).waitFor({ state: "detached" });
  const features = (await plan()).columns.flatMap((c) => c.tiles).filter((t) => t.kind === "feature").map((t) => t.feature);
  assert.deepEqual(features.map((f) => [f.title, f.destination, f.progress.total, f.progress.to_arm]), [["Planifier", "Le Directeur trie sans créer de carte.", 2, 2]]);
  assert.equal(await cards(), before, "attaching makes no card");

  await page.goto(`${BASE}/plan?vue=route`);
  await hydrated();
  const feature = page.locator("[data-test=plan-feature]", { hasText: "Planifier" });
  await feature.waitFor();
  assert.match(await feature.locator("[data-test=plan-feature-progress]").innerText(), /0\/2 finies/);
  await feature.dragTo(page.locator("[data-test=plan-column][data-horizon='now']"));
  await page.locator("[data-test=plan-column][data-horizon='now'] [data-test=plan-feature]", { hasText: "Planifier" }).waitFor();
  const held = (await (await gateway("/plan?scope=feature:1")).json()).feature.intakes;
  assert.deepEqual(held.map((i) => [i.horizon, i.feature]), [["now", "feature:1"], ["now", "feature:1"]], "what the feature holds takes its horizon");

  await page.locator("[data-test=plan-cut]", { hasText: "Par feature" }).click();
  await page.locator("[data-test=plan-row-head]", { hasText: "Planifier" }).waitFor();
  assert.match(page.url(), /coupe=horizon%3Afeature%3Aall/);
  await page.goto(`${BASE}/plan?vue=route`);
  await hydrated();
  await page.locator("[data-test=plan-feature-open]", { hasText: "Planifier" }).click();
  await page.waitForURL(/\/plan\/features\/1$/);
  await page.locator("[data-test=plan-feature-meta]").waitFor();
  assert.match(await page.locator("[data-test=plan-feature-meta]").innerText(), /Horizon : Maintenant\s+Sans release/);
  assert.equal(await page.getByRole("heading", { name: "Planifier" }).count(), 1, "the title is said once");
  await page.waitForFunction(() => document.querySelector(".crumbs__cur[aria-current=page]")?.textContent === "Planifier");
  assert.match(await page.locator("[data-test=plan-feature-destination]").innerText(), /sans créer de carte/);
  assert.match(await page.locator("[data-test=plan-feature-progress]").innerText(), /0\/2 finies/);
  assert.equal(await page.locator("[data-test=plan-featureview] [data-test=plan-tile]").count(), 2);
  assert.equal(await page.getByRole("button", { name: "Armer", exact: true }).count(), 2, "one « Armer » an intake");
  for (const path of ["/plan/features/1", "/plan?vue=route"]) {
    await page.goto(`${BASE}${path}`);
    await hydrated();
    await page.locator("[data-test=plan-tile-board], [data-test=plan-feature]").first().waitFor();
    assert.ok(!(await page.locator("body").innerText()).includes(BOARD), `${path} shows the board's id`);
  }
  assert.deepEqual(errors, []);
});

test("a blocked intake offers no « Armer » and says what it waits for; its blocker armed and finished by the CLI makes it armable", EACH, async () => {
  const post = async (path, body) => (await (await gateway(path, { method: "POST", headers: json, body: JSON.stringify(body) })).json());
  const change = (key, c) => gateway("/plan/changes", { method: "POST", headers: json, body: JSON.stringify({ key, change: c }) });
  const ready = { kind: "triaged", triage: "ready", board: BOARD, type: "carte", brief: "Pour avancer" };
  const feature = (await post("/plan/features", { title: "Dépendre", destination: "Ce qui attend sait pourquoi." })).key;
  const [first, second] = [(await post("/plan/ideas", { title: "Poser le socle", brief: "b" })).key, (await post("/plan/ideas", { title: "Bâtir dessus", brief: "b" })).key];
  for (const key of [first, second]) for (const c of [ready, { kind: "attached", feature }]) assert.equal((await change(key, c)).status, 200);
  assert.equal((await change(second, { kind: "blocked", by: [first] })).status, 200);
  assert.equal((await change(first, { kind: "blocked", by: [second] })).status, 409, "a cycle is refused");

  await page.goto(`${BASE}/plan/features/${feature.split(":")[1]}`);
  await hydrated();
  const frontier = page.locator("[data-test=plan-tile]", { has: page.locator("[data-test=plan-tile-armable]") });
  await frontier.first().waitFor();
  assert.deepEqual(await frontier.allInnerTexts().then((t) => t.map((x) => /Poser le socle/.test(x))), [true]);
  const tile = page.locator(`[data-test=plan-tile][data-tile="${second}"]`);
  assert.equal(await tile.locator("[data-test=plan-tile-arm]").count(), 0);
  assert.match(await tile.locator("[data-test=plan-blocker]").innerText(), /bloquée par Poser le socle/);

  const armed = await post(`/plan/intakes/${first.split(":")[1]}/arm`, {});
  const moved = spawnSync("uv", ["run", "debussy", "card", "state", "--id", String(armed.id), "--to", "done"], { cwd: core, env, encoding: "utf8" });
  assert.equal(moved.status, 0, moved.stderr + moved.stdout);
  await page.goto(`${BASE}/plan/features/${feature.split(":")[1]}`);
  await hydrated();
  await frontier.filter({ hasText: "Bâtir dessus" }).waitFor();
  assert.equal(await page.locator(`[data-test=plan-tile][data-tile="${second}"]`).locator("[data-test=plan-tile-arm]").count(), 1);
  assert.deepEqual(errors, []);
});

test("while the cut by release is read, the road keeps the horizons it draws, dimmed, then draws the releases", EACH, async () => {
  assert.equal((await gateway("/plan/releases", { method: "POST", headers: json, body: JSON.stringify({ name: "2.4", date: "2099-12-18" }) })).status, 201);
  await page.goto(`${BASE}/plan?vue=route`);
  await hydrated();
  const heads = () => page.locator("[data-test=plan-column-head]").evaluateAll((els) => els.map((e) => e.firstChild.textContent.trim()));
  const horizons = await heads();
  let release;
  const held = new Promise((r) => { release = r; });
  await page.route(/\/api\/plan\?.*columns=release/, async (route) => { await held; await route.continue(); });
  await page.locator("[data-test=plan-axis]", { hasText: "Release" }).click();
  await page.waitForURL(/coupe=release/);
  await page.locator("[data-test=plan-grid][aria-busy=true]").waitFor();
  assert.deepEqual(await heads(), horizons, "horizons and releases are mixed");
  release();
  await page.locator("[data-test=plan-grid][aria-busy=false]").waitFor();
  assert.deepEqual(await heads(), ["Armées depuis le plan", "2.4", "Sans release"]);
  assert.match(await page.locator("[data-test=plan-release-date-shown]").innerText(), /^ven\. 18 déc\. · dans \d+ j$/);
  assert.match(await page.locator("[data-test=plan-release-bare]").innerText(), /Aucune feature rangée/);
  await page.unroute(/\/api\/plan\?.*columns=release/);
  assert.deepEqual(errors, []);
});

async function at(width, path, run) {
  const context = await browser.newContext({ viewport: { width, height: 800 } });
  try {
    const [name, ...value] = cookie.split("=");
    await context.addCookies([{ name, value: value.join("="), url: BASE, httpOnly: true }]);
    const p = await context.newPage();
    await p.goto(`${BASE}${path}`);
    await p.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    return await run(p);
  } finally { await context.close(); }
}
const folded = (p) => p.locator("[data-test=aside-fold]").getAttribute("aria-expanded").then((v) => v === "false");
// An open rail is read two frames after hydration: the first ResizeObserver callback must have passed.
const settled = (p) => p.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
// True when the middle of `selector`, scrolled into view, is the element itself (or inside it): nothing lies over it.
const reachable = (p, selector) => p.locator(selector).evaluate((el) => {
  el.scrollIntoView({ block: "center" });
  const r = el.getBoundingClientRect();
  const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
  return !!hit && el.contains(hit);
});

test("511:C2 at 1200 px the road shows its five columns side by side and does not scroll", EACH, async () => {
  await at(1200, "/plan?vue=route", async (p) => {
    await p.locator("[data-test=aside-fold][aria-expanded=false]").waitFor();
    const grid = await p.locator(".plan-grid").first().evaluate((el) => ({ scroll: el.scrollWidth, client: el.clientWidth }));
    assert.ok(grid.scroll <= grid.client, `the road scrolls: ${grid.scroll} > ${grid.client}`);
    const columns = p.locator("[data-test=plan-column]");
    assert.equal(await columns.count(), 5);
    for (let i = 0; i < 5; i++) {
      const box = await columns.nth(i).boundingBox();
      assert.ok(box.x >= 0 && box.x + box.width <= 1200, `column ${i} is out of the window: ${JSON.stringify(box)}`);
    }
  });
});

test("511:C3 at 1440 px the rail stays open to sort and folds for the road; at 1800 px it stays open in both", EACH, async () => {
  for (const [width, tri, route] of [[1440, true, false], [1800, true, true]]) {
    await at(width, "/plan", async (p) => {
      if (tri) { await settled(p); assert.equal(await folded(p), false, `${width}: triage`); }
      await p.goto(`${BASE}/plan?vue=route`);
      await p.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      if (route) { await settled(p); assert.equal(await folded(p), false, `${width}: road`); }
      else await p.locator("[data-test=aside-fold][aria-expanded=false]").waitFor();
    });
  }
});

// The conversation with a recruit opens a rail of 480 px, and the sidebar folds for it; nothing is remembered.
const railWidth = async (p) => Math.round((await p.locator("[data-test=page-rail]").boundingBox()).width * 10) / 10;   // a layout unit is 1/64 px: 480 is read 479.99994 on some machines
const sidebarFolded = (p) => p.locator(".shell").evaluate((el) => el.hasAttribute("data-collapsed"));

const teamRead = async () => { for (let i = 0; i < 100 && !(await (await gateway("/plan/recruits")).json()).length; i++) await new Promise((r) => setTimeout(r, 200)); };

test("539:C1 at 1440 px a recruit open: the rail is 480 px and stays open beside the triage and the road, the sidebar folded", EACH, async () => {
  await teamRead();
  const before = errors.length;
  for (const path of ["/plan?recrue=satie", "/plan?vue=route&recrue=satie"]) {
    await at(1440, path, async (p) => {
      await p.locator(".page[data-rail-wide]").waitFor();
      await settled(p);
      assert.equal(await railWidth(p), 480, path);
      assert.equal(await folded(p), false, `${path}: the rail is open`);
      assert.equal(await sidebarFolded(p), true, `${path}: the sidebar is folded`);
    });
  }
  assert.deepEqual(errors.slice(before), []);
});

test("539:C2 without a recruit, or with one out of the team, the rail is 320 px and the sidebar as it was", EACH, async () => {
  for (const path of ["/plan", "/plan?recrue=inconnu"]) {
    await at(1800, path, async (p) => {
      await p.locator("[data-test=page-rail]").waitFor();
      await settled(p);
      assert.equal(await railWidth(p), 320, path);
      assert.equal(await sidebarFolded(p), false, path);
    });
  }
});

test("539:C3 closing the conversation gives the rail back and leaves the sidebar as it is (561), and writes no preference; 539:C4 the board's rail stays 320 px", EACH, async () => {
  await at(1440, "/plan?recrue=satie", async (p) => {
    await p.locator("section.plan-talk").waitFor();
    await settled(p);
    const was = JSON.stringify((await p.context().cookies()).filter((c) => c.name.startsWith("debussy-")).map((c) => [c.name, c.value]).sort());
    await p.locator("[data-test=talk-head-close]").click();
    await p.waitForFunction(() => !document.querySelector("section.plan-talk"));
    await settled(p);
    assert.equal(await railWidth(p), 320);
    assert.equal(await sidebarFolded(p), true, "card 561: closing the conversation gives the claim back, never the fold: only the Director's gesture unfolds the sidebar");
    await p.goto(`${BASE}/boards/${BOARD}`);
    await p.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await settled(p);
    assert.equal(await railWidth(p), 320, "the board's rail");
    assert.equal(await sidebarFolded(p), false, "a full load starts from the Director's choice, which nothing wrote");
    const now = JSON.stringify((await p.context().cookies()).filter((c) => c.name.startsWith("debussy-")).map((c) => [c.name, c.value]).sort());
    assert.equal(now, was, "no preference was written");
  });
});

test("539:C5 at 1200 px the rail is a gutter, and the Conversation icon opens a 480 px popover held in the window", EACH, async () => {
  await at(1200, "/plan?recrue=satie", async (p) => {
    await p.locator("[data-test=aside-fold][aria-expanded=false]").waitFor();
    await p.locator("[data-test=rail-gutter] button").last().click();
    await p.locator("[data-test=rail-peek]:popover-open").waitFor();
    const box = await p.locator("[data-test=rail-peek]").boundingBox();
    assert.equal(Math.round(box.width * 10) / 10, 480);
    assert.ok(box.x >= 0 && box.x + box.width <= 1200, JSON.stringify(box));
  });
});

test("539:C6 at 1000 px the panel opened on a recruit is min(480px, 90vw)", EACH, async () => {
  await at(1000, "/plan?recrue=satie", async (p) => {
    await p.locator("[data-test=aside-open]").click();
    await p.locator("section.plan-talk").waitFor();
    await settled(p);
    assert.equal(await railWidth(p), 480);
  });
});
