// End to end, the guard of card 596: what the server reads to draw a page. The HTML of a card is fetched with the Director's cookie and no browser, so no hydration and no refresh
// runs: every read the gateway is asked during the fetch, counted by a proxy in front of it, comes from the server's render. Run alone: `node --test --test-force-exit e2e/ssr-reads.e2e.test.mjs` (through `debussy run`).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { createServer, request as httpRequest } from "node:http";
import { join } from "node:path";
import { chromium } from "playwright";
import { cleanEnv, freePort, launched, onKilled } from "./env.mjs";
import { throwaway, LOGIN, PASSWORD, OWN_CORE } from "./instance.mjs";

const BOARD = "ssrread";   // an id of the emitted form, which a new ledger adopts (ADR 0076)
const TOML = `[board]
name = "Les lectures"
[[states]]
id = "a"
label = "Étape 1"
[[states]]
id = "b"
label = "Étape 2"
[[types]]
id = "work"
handler = "card-handler"
`;

let instance, cookie, first, second, browser, counted;
const consoles = [];
const stopAll = async () => { await browser?.close(); for (const c of consoles) { c.child.kill("SIGKILL"); c.proxy.close(); } await instance?.stop(); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}
const create = async (title) => JSON.parse((await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", title, "--type", "work", "--json"))).stdout).id;

const after3s = () => new Promise((done) => setTimeout(done, 3000));
/** What waits for `held` waits until `release` is called: an order the test decides, whatever the machine's pace. */
const gate = () => { let release; const held = new Promise((done) => { release = done; }); return { held, release }; };

/** A console of its own, the build `debussy start` made, behind a proxy to the gateway that records what it is asked (`asked`) and when (`at`), and holds each answer of `late` until what `held` gives then resolves.
 *  Nothing checks its `Host` (no DEBUSSY_CONSOLE_HOSTS): it answers where it listens. The gateway writes no access log: the proxy is the count. */
async function consoleBehind(late = [], held) {
  const asked = [], at = [];
  const port = await freePort();
  const target = new URL(instance.gatewayUrl);
  const proxy = createServer((req, res) => {
    if (req.method === "GET") { asked.push(req.url); at.push(Date.now()); }
    const forward = () => {
      const out = httpRequest({ host: target.hostname, port: target.port, path: req.url, method: req.method, headers: req.headers }, (r) => { res.writeHead(r.statusCode, r.headers); r.pipe(res); });
      out.on("error", () => res.destroy());
      req.pipe(out);
    };
    if (late.some((p) => req.url.startsWith(p))) held().then(forward); else forward();
  });
  await new Promise((done) => proxy.listen(port, "127.0.0.1", done));
  const own = await freePort();
  const core = process.env.E2E_CORE || OWN_CORE;
  const child = spawn(process.execPath, [".output/server/index.mjs"], { cwd: join(core, "console"), env: { ...cleanEnv(process.env), PORT: String(own), HOST: "127.0.0.1", NUXT_CORE_URL: `http://127.0.0.1:${port}`, NITRO_SHUTDOWN_TIMEOUT: "1000" }, stdio: "inherit" });
  consoles.push({ child, proxy });
  const url = `http://127.0.0.1:${own}`;
  for (let i = 0; i < 100; i++) { try { if ((await fetch(url)).status) break; } catch { await new Promise((done) => setTimeout(done, 200)); } }
  return { url, asked, at };
}

/** The routes the gateway was asked while the console drew `path` (the HTML, by `fetch`). */
async function readsOf(path) {
  const from = counted.asked.length;
  const html = await fetch(`${counted.url}${path}`, { headers: { cookie, connection: "close" } });   // a new connection: one the console closed while idle would reset the first request
  assert.equal(html.status, 200, `${path} is not drawn`);
  await html.text();
  const reads = counted.asked.slice(from);
  assert.ok(reads.includes("/director"), `nothing was counted for ${path}: a count of nothing proves nothing (${reads.join(" ")})`);
  return reads;
}

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0, "the board is not adopted");
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  first = await create("Une première carte");
  second = await create("Une seconde carte");
  const given = await fetch(`${instance.gatewayUrl}/director`, { method: "POST", headers: { "content-type": "application/json", connection: "close" }, body: JSON.stringify({ login: LOGIN, password: PASSWORD }) });   // not on the connection `until` pooled: the gateway closes it after 5 s idle, while the cards are made
  cookie = given.headers.getSetCookie()[0].split(";")[0];
  browser = await launched(chromium);
  counted = await consoleBehind();
}, { timeout: 900_000 });
after(stopAll);

test("596:T2 the server's render of a card reads no route twice", { timeout: 120_000 }, async () => {
  await readsOf(`/cards/${second}`);   // the first render warms what a build does once
  const reads = await readsOf(`/cards/${first}`);
  assert.ok(reads.some((r) => r.startsWith(`/cards/${first}`)), `the card itself is read: ${reads}`);
  const twice = reads.filter((r, i) => reads.indexOf(r) !== i);
  assert.deepEqual(twice, [], `routes read more than once in one render: ${reads.join(" ")}`);
});

// What the header reads: the capacity, the machine, the quota, the steward, the draft, the repository, the update. The server draws none of it.
const HEADER = [/^\/host/, /^\/sessions(\?|\/ceilings)/, /^\/account\//, /^\/instance\/draft/, /^\/instance\/update/, /^\/instance\/upkeep/, /^\/instance\/repository/, /^\/assignments\/[^/]+\/persona/];
const among = (reads, patterns) => reads.filter((r) => patterns.some((p) => p.test(r)));

// The Home is `ssr: false` (routeRules of nuxt.config.ts): the server draws none of it, so what it reads for the Home cannot be counted in a fetch of its HTML. `browserReads(…, onHome())` says it all the same.
test("596:T1a the server's render reads none of the header's routes", { timeout: 120_000 }, async () => {
  const reads = await readsOf(`/cards/${first}`);
  assert.deepEqual(among(reads, HEADER), [], `the header is read by the server: ${reads.join(" ")}`);
});

// What the sidebar counts and what one page draws (the Home, a tab of Observabilité) is not the frame's: a card's page reads none of it (but `/cards/awaiting`, which its pastille reads itself: ticket 3).
const COUNTS = [/^\/cards\/counts/, /^\/plan/, /^\/instance\/conversations/, /^\/instance\/shortcuts/, /^\/cards\/stats/, /^\/cards\?limit=1/, /^\/assignments\?limit=1/, /^\/queue\//];
test("596:T1b the server's render reads none of the sidebar's counts nor of another page's reads", { timeout: 120_000 }, async () => {
  const reads = await readsOf(`/cards/${first}`);
  assert.deepEqual(among(reads, COUNTS), [], `the sidebar or another page's reads are made by the server: ${reads.join(" ")}`);
});

// What a card's page may read before its first byte (card 596, criterion 1): the frame and the card. Its column and what awaits on its board are read in the browser.
test("596:T3 the server's render of a card reads its frame and the card, at most 8: its journal only on its tab", { timeout: 120_000 }, async () => {
  const all = await readsOf(`/cards/${first}`);
  const talk = [/^\/sessions\/[^/?]+(\/trace|\?steps=0)$/, new RegExp(`^/cards/${first}/delegations$`)];   // the card's own conversation with its handler: the page's content, not a region apart
  const reads = all.filter((r) => !talk.some((a) => a.test(r)));
  const allowed = [/^\/director(\/persona)?$/, /^\/instance$/, /^\/(styles|palettes)\b/, /^\/boards\?/, new RegExp(`^/cards/${first}$`)];
  assert.deepEqual(reads.filter((r) => !allowed.some((a) => a.test(r))), [], `reads beyond the frame and the card: ${reads.join(" ")}`);
  assert.deepEqual(reads.filter((r) => /^\/cards\/(board\/|awaiting)/.test(r)), [], "the column and what awaits are read by the server");
  assert.ok(reads.length <= 8, `${reads.length} reads: ${reads.join(" ")}`);
  assert.equal((await readsOf(`/cards/${first}?vue=journal`)).filter((r) => /^\/journal\b/.test(r)).length, 2, "its lines and their digest, on the tab that draws them");
});

/** A page of the console, loaded and hydrated: the messages the browser said that mention a hydration mismatch. */
async function hydrationOf(url, path) {
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url }]);
  const page = await context.newPage();
  const said = [];
  page.on("console", (m) => /Hydration/.test(m.text()) && said.push(m.text()));
  await page.goto(`${url}${path}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.locator(".topbar__tools [data-test=palette-open]").waitFor();
  await page.waitForTimeout(1500);   // the header's tools arrive after the page, and the first refresh of a read is the one that could differ
  await context.close();
  return said;
}

test("596:H1 a reload of each layer's page hydrates without a mismatch", { timeout: 120_000 }, async () => {
  const agents = JSON.parse((await until("the agents", () => instance.debussy("agent", "list", "--json"))).stdout).agents;
  const paths = [`/cards/${first}`, `/boards/${BOARD}`, "/instance", "/extensions", agents[0] ? `/agents/${agents[0].id}` : "/agents", "/plan", "/"];
  for (const path of paths) assert.deepEqual(await hydrationOf(instance.url, path), [], `${path} hydrates onto other text than the server's`);
});

test("596:D1 a slow upkeep holds no page", { timeout: 120_000 }, async () => {
  const { held, release } = gate();
  let late = () => held;
  const { url } = await consoleBehind(["/instance/upkeep", "/cards/stats", "/cards/board/", "/cards/awaiting"], () => late());
  const html = await fetch(`${url}/cards/${first}`, { headers: { cookie, connection: "close" }, signal: AbortSignal.timeout(60_000) });   // held for the upkeep, no page would come
  assert.equal(html.status, 200);
  await html.text();
  late = after3s;
  release();
  for (const path of [`/cards/${first}`, "/", "/instance", `/boards/${BOARD}`]) assert.deepEqual(await hydrationOf(url, path), [], `${path}: a slow gateway makes the page hydrate onto other text`);
});

test("a board's page asks for its team without waiting for the limits, and is drawn with both", { timeout: 120_000 }, async () => {
  const { held, release } = gate();
  const { url, asked } = await consoleBehind(["/limits"], () => held);
  const asks = async (route) => { for (let i = 0; i < 2000 && !asked.includes(route); i++) await new Promise((done) => setTimeout(done, 10)); return asked.includes(route); };
  let came = false;
  const drawn = fetch(`${url}/boards/${BOARD}`, { headers: { cookie, connection: "close" } }).then((r) => { came = true; return r.text(); });
  assert.ok(await asks("/limits"), "the page reads no limit");
  assert.ok(await asks(`/boards/${BOARD}/recruits`), `the team waits for the limits: ${asked.join(" ")}`);
  await new Promise((done) => setTimeout(done, 1000));   // the rest is answered by then: a page that did not wait for its limits would have come
  assert.equal(came, false, "the page came before its limits");
  release();
  assert.ok((await drawn).includes(`"limits":`), "the page is drawn without its limits");
});

test("596:N2 the sidebar's counts come with their first read, as the gateway says", { timeout: 120_000 }, async () => {
  const counts = await (await fetch(`${instance.url}/api/cards/counts`, { headers: { cookie, connection: "close" } })).json();
  const total = Object.values(counts.boards[BOARD] ?? {}).reduce((sum, n) => sum + n, 0);
  assert.ok(total >= 2, `the gateway counts the cards: ${JSON.stringify(counts)}`);
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url: instance.url }]);
  const page = await context.newPage();
  await page.goto(`${instance.url}/cards/${first}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);   // before, the button is only what the server drew: the click would be lost
  await page.getByRole("button", { name: "Déplier la barre" }).click();   // folded, the rail draws no hint
  const hint = page.locator(`[data-test=nav-board-${BOARD}-hint]`);
  await hint.waitFor({ timeout: 8_000 }).catch(async (e) => { throw new Error(`${e.message}\n${await page.locator("nav, aside").first().innerHTML()}`); });   // the criterion says 2 s, which a CI runner may not hold: here, before they are read again (10 s)
  assert.match(await hint.textContent(), new RegExp(`\\b${total}\\b`), "the sidebar says the gateway's total");
  await context.close();
});

test("596:B1 from the board, the card shows before its column", { timeout: 120_000 }, async () => {
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url: instance.url }]);
  const page = await context.newPage();
  await page.goto(`${instance.url}/boards/${BOARD}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);   // before it, the click waits for the page, and its wait is timed
  const link = page.locator('a.cardtile__title:has-text("Une seconde carte")').first();
  await link.waitFor();
  const { held, release } = gate();
  await context.route("**/api/cards/board/*", async (route) => { await held; await route.continue(); });
  await link.click();
  const title = page.locator("[data-test=card-title]");
  await title.waitFor();   // the criterion says 300 ms, which a CI runner does not hold (they are measured on medicis): here the column is held until the title is seen
  const box = await title.boundingBox();
  const place = page.locator("[data-test=card-column-place]");
  assert.equal(await place.count(), 0, "the column is not read yet");
  release();
  await place.waitFor();
  assert.deepEqual(await title.boundingBox(), box, "the title moved when the column came");
  await context.close();
});

test("656:C1 opening a card from its board reads it once", { timeout: 120_000 }, async () => {
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url: counted.url }]);
  await context.route("**/api/account/quota/probe", (r) => r.abort());   // its answer is an act: the tab reads everything again, maybe while the card opens
  const page = await context.newPage();
  await page.goto(`${counted.url}/boards/${BOARD}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);   // before it, the click would load the page again
  const link = page.locator('a.cardtile__title:has-text("Une seconde carte")').first();
  await link.waitFor();
  await page.waitForTimeout(1500);
  const from = counted.asked.length;
  await link.click();
  await page.locator("[data-test=card-title]").waitFor();
  await page.waitForTimeout(1500);   // a late second read counts too
  const reads = counted.asked.slice(from), at = counted.at.slice(from).filter((_, i) => reads[i] === `/cards/${second}`);
  assert.equal(at.filter((t) => t - at[0] < 2000).length, 1, `the card is not read exactly once: ${reads.join(" ")}`);   // from its first tick on (2 s), the page may read it again because the ledger moved
  await context.close();
});

test("596:N5 the sidebar's entries keep their box when the counts come", { timeout: 120_000 }, async () => {
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url: instance.url }]);
  const { held, release } = gate();
  await context.route("**/api/cards/counts*", async (route) => { await held; await route.continue(); });
  // What the server draws, with no script: the shift of a mount shows only against it.
  const still = await browser.newContext({ javaScriptEnabled: false });
  await still.addCookies([{ name, value: value.join("="), url: instance.url }]);
  const server = await still.newPage();
  await server.goto(`${instance.url}/boards/${BOARD}`, { waitUntil: "load" });
  const foot = (p) => p.locator("[data-test=nav-instance]").boundingBox();
  const drawn = await foot(server);
  await still.close();
  const page = await context.newPage();
  await page.goto(`${instance.url}/boards/${BOARD}`);
  const entry = page.locator(`[data-test=nav-board-${BOARD}]`);
  const below = page.locator("[data-test=nav-boards]");
  await entry.waitFor();
  const before = { entry: await entry.boundingBox(), below: await below.boundingBox() };
  assert.equal(await page.locator(`[data-test=nav-board-${BOARD}-hint]`).count(), 0, "the counts are not there yet");
  release();
  await page.locator(`[data-test=nav-board-${BOARD}-hint]`).waitFor();
  const after = { entry: await entry.boundingBox(), below: await below.boundingBox() };
  assert.deepEqual(after, before, "the entry or the one below it moved when the counts came");
  assert.deepEqual(await foot(page), drawn, "the instance's entry is not the size the server drew");
  const home = page.locator("[data-test=nav-home]");   // a one-line entry: a badge that comes must not make it grow
  const bare = (await home.boundingBox()).height;
  await home.evaluate((link) => link.insertAdjacentHTML("beforeend", '<span class="rail__badge">3</span>'));
  assert.equal((await home.boundingBox()).height, bare, "a badge makes the entry grow");
  await context.close();
});

test("a place in the instance's journal, which the browser reads after the page, is kept by Back", { timeout: 120_000 }, async () => {
  for (let i = 1; i <= 30; i++) assert.ok((await fetch(`${instance.gatewayUrl}/cards`, { method: "POST", headers: { cookie, "content-type": "application/json", connection: "close" }, body: JSON.stringify({ title: `Une ligne ${i}`, board: BOARD, type: "work" }) })).ok);   // a line each
  assert.deepEqual((await readsOf("/instance")).filter((r) => /^\/journal\b/.test(r)), [], "the server does not read it");
  const context = await browser.newContext({ viewport: { width: 1200, height: 400 } });
  await instance.signIn(context);
  const page = await context.newPage();
  const drawn = async () => { await page.locator("[data-test=journal-day]").first().waitFor(); await page.waitForTimeout(800); };
  const at = () => page.evaluate(() => Math.round(window.scrollY));
  await page.goto(`${instance.url}/instance`);
  await drawn();
  const empty = await page.evaluate(() => document.querySelector("[data-test=journal]").getBoundingClientRect().top + window.scrollY);
  await page.evaluate(() => window.scrollTo(0, document.scrollingElement.scrollHeight));
  await page.waitForTimeout(300);
  const place = await at();
  assert.ok(place > empty, `the page is long enough for its place to be in the journal (${place}, which starts at ${empty})`);
  await page.locator("#rail [data-test=nav-plan]").click();
  await page.locator("[data-test=plan-capture-open]").waitFor();
  await page.waitForFunction(() => window.scrollY === 0);   // gone back before the page left has had its own place, Nuxt gives that one to the page come back to
  await page.evaluate(() => { const { data } = window.useNuxtApp().payload; for (const key of Object.keys(data)) if (/journal/.test(key)) delete data[key]; });   // as after an act of the tab: read again
  await page.goBack();
  await drawn();
  const back = await at();
  assert.ok(Math.abs(back - place) <= 40, `back at ${back}, left at ${place}`);   // a few pixels less, as when the server drew it all
  await context.close();
});
