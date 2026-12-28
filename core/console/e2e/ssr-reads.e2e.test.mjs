// End to end, the guard of card 596: what the server reads to draw a page. The HTML of a card is fetched with the Director's cookie and no browser, so no hydration and no refresh
// runs: every read the gateway is asked during the fetch, counted by a proxy in front of it, comes from the server's render. Run alone: `node --test --test-force-exit e2e/ssr-reads.e2e.test.mjs` (through `debussy run`).
import { test as run, before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { declared, launched, onKilled } from "./env.mjs";
import { consoleOf, drawsHome, gatewayBehind, throwaway, LOGIN, PASSWORD } from "./instance.mjs";

// In parts, as `sessions` is, and for the same reason: each runs on an instance of its own, side by side (`scripts/e2e.mjs`).
const PART = Number(process.env.E2E_PART) || 0, elsewhere = () => {};
let test = PART > 1 ? elsewhere : run;   // node's own, so that it keeps each test's line
const part = (n) => { test = PART && PART !== n ? elsewhere : run; };

const BOARD = "ssrread", CLONED = "ssrclon";   // ids of the emitted form, which a new ledger adopts (ADR 0076); the second board has a repository, cloned here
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
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[routines]]
id = "revue"
label = "Revue"
every = "30m"
title = "Revue"
brief = "Relire."
on = false
`;
const SKILL = "relire", CONNECTOR = "agenda", LOT = "1.0";   // of the instance's own, for their pages

let instance, cookie, first, second, session, feature, browser, counted, loading = Promise.resolve();   // `loading`: what `/loading` waits for, of which `counted` holds the answer
const consoles = [];
const stopAll = async () => { await browser?.close(); for (const c of consoles) c.stop(); await instance?.stop(); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}
const createMany = async (n, title) => { for (let i = 1; i <= n; i++) assert.ok((await fetch(`${instance.gatewayUrl}/cards`, { method: "POST", headers: { cookie, "content-type": "application/json", connection: "close" }, body: JSON.stringify({ title: `${title} ${i}`, board: BOARD, type: "work" }) })).ok); };
const create = async (title) => JSON.parse((await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", title, "--type", "work", "--json"))).stdout).id;

const after3s = () => new Promise((done) => setTimeout(done, 3000));
/** What waits for `held` waits until `release` is called: an order the test decides, whatever the machine's pace. */
const gate = () => { let release; const held = new Promise((done) => { release = done; }); return { held, release }; };
/** Whether `asked` says `route`, from its rank `from` on: now, or before twenty seconds. */
const asksFor = async (asked, route, from = 0) => { for (let i = 0; i < 2000 && !asked.includes(route, from); i++) await new Promise((done) => setTimeout(done, 10)); return asked.includes(route, from); };

/** A console of its own behind a proxy to the gateway, which records what it is asked (`asked`), holds each answer of `late` until what `held` gives then resolves and changes those of `forced`; `said`, the errors its server wrote. */
async function consoleBehind(late = [], held) {
  const front = await gatewayBehind(instance.gatewayUrl, { late, held });
  consoles.push(front);
  const own = await consoleOf(front.url, process.env.E2E_CORE || undefined);
  consoles.push(own);
  return { url: own.url, asked: front.asked, forced: front.forced, said: own.said };
}

/** The routes the gateway was asked while the console drew `path` (the HTML, by `fetch`). */
async function readsOf(path) {
  let reads;
  for (let i = 0; i < 5 && !reads?.includes("/director"); i++) {   // the Home is left to the browser each time the gateway takes a second to say it is there, which on a busy machine it may
    if (path === "/") await drawsHome(counted.url, cookie);
    const from = counted.asked.length;
    const html = await fetch(`${counted.url}${path}`, { headers: { cookie, connection: "close" } });   // a new connection: one the console closed while idle would reset the first request
    assert.equal(html.status, 200, `${path} is not drawn`);
    await html.text();
    reads = counted.asked.slice(from);
  }
  assert.ok(reads.includes("/director"), `nothing was counted for ${path}: a count of nothing proves nothing (${reads.join(" ")})`);
  return reads;
}

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  mkdirSync(join(instance.instance, "skills", SKILL), { recursive: true });
  writeFileSync(join(instance.instance, "skills", SKILL, "SKILL.md"), `---\nname: ${SKILL}\ndescription: Relire avant de rendre.\n---\n`);
  writeFileSync(join(instance.instance, "mcp.toml"), `[${CONNECTOR}]\ncommand = "agenda-server"\n`);
  writeFileSync(join(instance.instance, "boards", `${CLONED}.toml`), TOML.replace("[[types]]", '[[repositories]]\nid = "demo"\nrepository = "acme/demo"\ndefault = true\n[[types]]'));
  const root = join(instance.instance, ".."), clone = join(root, "runtime", "clones", CLONED), git = (cwd, ...args) => execFileSync("git", ["-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "-c", "commit.gpgsign=false", ...args], { cwd });
  git(root, "init", "-q", "-b", "main", "demo.git");
  git(join(root, "demo.git"), "commit", "-q", "--allow-empty", "-m", "a");
  git(root, "clone", "-q", "demo.git", clone);
  git(clone, "branch", "essai");
  assert.equal(instance.adopt("board", BOARD, CLONED).status, 0, "the boards are not adopted");
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  await until("an agent of the instance's own", () => instance.debussy("agent", "create", "--name", "Satie"));
  first = await create("Une première carte");
  second = await create("Une seconde carte");
  await new Promise((done) => setTimeout(done, 100));   // these commands held the loop: a turn of it, for a connection the gateway closed meanwhile to be seen closed
  const given = await fetch(`${instance.gatewayUrl}/director`, { method: "POST", headers: { "content-type": "application/json", connection: "close" }, body: JSON.stringify({ login: LOGIN, password: PASSWORD }) });   // not on the connection `until` pooled: the gateway closes it after 5 s idle, while the cards are made
  cookie = given.headers.getSetCookie()[0].split(";")[0];
  const asks = async (path, body, method = body ? "POST" : "GET") => (await fetch(`${instance.gatewayUrl}${path}`, { method, headers: { cookie, "content-type": "application/json", connection: "close" }, body: body && JSON.stringify(body) })).json();
  for (let i = 0; i < 150 && !session; i++) { session = (await asks("/sessions?limit=1")).sessions[0]?.id; if (!session) await new Promise((done) => setTimeout(done, 200)); }   // a card's handler starts by itself
  assert.equal((await asks(`/boards/${BOARD}/lots`, { name: LOT, goal: "Plus vite" }, "PUT")).lots[0].name, LOT);
  feature = (await asks("/plan/features", { title: "Un chantier", destination: "Plus vite" })).key.split(":")[1];
  browser = await launched(chromium);
  counted = await consoleBehind(["/loading"], () => loading);
}, { timeout: 900_000 });
after(stopAll);

test("596:T2 the server's render of a card reads no route twice", { timeout: 120_000 }, async () => {
  await readsOf(`/cards/${second}`);   // the first render warms what a build does once
  const reads = await readsOf(`/cards/${first}`);
  assert.ok(reads.some((r) => r.startsWith(`/cards/${first}`)), `the card itself is read: ${reads}`);
  const twice = reads.filter((r, i) => reads.indexOf(r) !== i);
  assert.deepEqual(twice, [], `routes read more than once in one render: ${reads.join(" ")}`);
});

// What stands around every page (plugins/first.server.ts): what the header is drawn from, the keys, and what the sidebar counts.
const AROUND = ["/account/providers", "/account/quota", "/account/quota?harness=vibe", "/cards/counts", "/host", "/instance/conversations/counts", "/instance/draft", "/instance/repository", "/instance/shortcuts",
  "/instance/update", "/instance/upkeep", "/plan/counts", "/sessions/ceilings", "/sessions?limit=1"];
const among = (reads, patterns) => reads.filter((r) => patterns.some((p) => p.test(r)));
// The card's own conversation with its handler, who speaks in it included: the page's content, not a region apart.
const TALK = [/^\/sessions\/[^/?]+(\/trace|\?steps=0)$/, /^\/assignments\/assignment%3A[^/]+\/persona$/, /^\/cards\/\d+\/delegations$/];
const butTalk = (reads) => reads.filter((r) => !TALK.some((a) => a.test(r)));

test("596:T1a the server's render asks what stands around a page, once each, after what the page is opened for", { timeout: 120_000 }, async () => {
  const reads = await readsOf(`/cards/${first}`);
  assert.deepEqual(reads.filter((r) => AROUND.includes(r)).sort(), AROUND, `not once each: ${reads.join(" ")}`);
  assert.ok(reads.indexOf(`/cards/${first}`) < reads.findIndex((r) => AROUND.includes(r)), `before the card: ${reads.join(" ")}`);
});

// What one page draws (the Home, the plan, a tab of Observabilité) is not another's: a card's page reads none of it.
const ELSEWHERE = [/^\/plan(\?|$)/, /^\/instance\/conversations(\?|$)/, /^\/cards\/stats/, /^\/cards\?limit=1/, /^\/assignments\?limit=1/, /^\/queue\//];
test("596:T1b the server's render reads nothing of another page", { timeout: 120_000 }, async () => {
  const reads = await readsOf(`/cards/${first}`);
  assert.deepEqual(among(reads, ELSEWHERE), [], `another page's reads are made by the server: ${reads.join(" ")}`);
});

// What a card's page may read before its first byte (card 596, criterion 1): the frame, the card, its place on its board and what stands around.
test("596:T3 beside what stands around it, the server's render of a card reads its frame, the card, its column and what awaits there, at most 10: its journal only on its tab", { timeout: 120_000 }, async () => {
  const reads = butTalk(await readsOf(`/cards/${first}`)).filter((r) => !AROUND.includes(r));
  const allowed = [/^\/director(\/persona)?$/, /^\/instance$/, /^\/(styles|palettes)\b/, /^\/boards\?/, new RegExp(`^/cards/(${first}|board/${BOARD}|awaiting\\?board=${BOARD})$`)];
  assert.deepEqual(reads.filter((r) => !allowed.some((a) => a.test(r))), [], `reads beyond the frame and the card: ${reads.join(" ")}`);
  assert.ok(reads.length <= 10, `${reads.length} reads: ${reads.join(" ")}`);
  assert.equal((await readsOf(`/cards/${first}?vue=journal`)).filter((r) => /^\/journal\b/.test(r)).length, 2, "its lines and their digest, on the tab that draws them");
});

// What the first screen of the Home draws: the band's counters, the threads and the boards; its health, the quota and the instance's notices are the header's.
test("the server's render of the Home reads what its first screen draws and what stands around it, once each, and no more", { timeout: 120_000 }, async () => {
  const reads = (await readsOf("/")).filter((r) => r !== "/health");   // asked first: does the gateway answer (server/utils/warm.ts)?
  const frame = [/^\/director(\/persona)?$/, /^\/instance$/, /^\/(styles|palettes)\b/, /^\/boards\?/], screen = [/^\/cards\/awaiting/, /^\/cards\/stats/, /^\/instance\/conversations/, /^\/cards\/of-boards\?/, /^\/instance\/setup/];
  const own = reads.filter((r) => !AROUND.includes(r));
  assert.deepEqual(own.filter((r) => ![...frame, ...screen].some((a) => a.test(r))), [], `reads beyond the first screen: ${reads.join(" ")}`);
  assert.deepEqual(screen.map((s) => own.filter((r) => s.test(r)).length), screen.map(() => 1), `its own reads, once each: ${reads.join(" ")}`);
  assert.deepEqual(reads.filter((r, i) => reads.indexOf(r) !== i), [], `read more than once: ${reads.join(" ")}`);
});

/** A page of the console, loaded and hydrated: the messages the browser said that mention a hydration mismatch, heard until `whole` resolves and a moment more. */
async function hydrationOf(url, path, whole = async () => {}) {
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url }]);
  const page = await context.newPage();
  const said = [];
  page.on("console", (m) => /Hydration/.test(m.text()) && said.push(m.text()));
  await page.goto(`${url}${path}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.locator(".topbar__tools [data-test=palette-open]").waitFor();
  await whole();
  await page.waitForTimeout(1500);   // the first refresh of a read is the one that could differ
  await context.close();
  return said;
}

test("596:H1 a reload of each layer's page hydrates without a mismatch", { timeout: 120_000 }, async () => {
  const agents = JSON.parse((await until("the agents", () => instance.debussy("agent", "list", "--json"))).stdout).agents;
  await drawsHome(instance.url, cookie);
  const paths = [`/cards/${first}`, `/boards/${BOARD}`, "/instance", `/instance/boards/${BOARD}`, "/extensions", agents[0] ? `/agents/${agents[0].id}` : "/agents", "/plan", "/"];
  for (const path of paths) assert.deepEqual(await hydrationOf(instance.url, path), [], `${path} hydrates onto other text than the server's`);
});

test("a page's script waits for its first frame: no tag of Nuxt's own starts it before (server/utils/painted.ts)", { timeout: 120_000 }, async () => {
  const html = await (await fetch(`${counted.url}/boards/${BOARD}`, { headers: { cookie, connection: "close" } })).text();
  assert.deepEqual([html.match(/<script [^>]*src=[^>]*>/g), html.match(/=>import\("\/_nuxt\/[^"]+\.js"\);requestAnimationFrame\(/g)?.length], [null, 1]);
});

test("596:D1 nothing that stands around a page holds it, however slow: the browser reads each as soon as the page lives", { timeout: 120_000 }, async () => {
  const { held, release } = gate();
  let late = () => held;
  const { url, asked } = await consoleBehind([...AROUND, "/cards/stats", "/cards/board/", "/cards/awaiting"], () => late());
  const html = await fetch(`${url}/cards/${first}`, { headers: { cookie, connection: "close" }, signal: AbortSignal.timeout(60_000) });   // held for what stands around it, no page would come
  assert.equal(html.status, 200);
  await html.text();
  late = () => new Promise((done) => setTimeout(done, 200));   // more than the server waits, less than the browser's six connections need to ask them all while the page is looked at
  release();
  const slow = async (path, whole) => assert.deepEqual(await hydrationOf(url, path, whole), [], `${path}: a slow gateway makes the page hydrate onto other text`);
  const from = asked.length;
  const times = (route) => asked.slice(from).filter((r) => r === route).length;
  const byServerAlone = () => AROUND.filter((route) => times(route) < 2);
  let alone;
  await slow(`/cards/${first}`, async () => { for (let i = 0; i < 80 && (alone = byServerAlone()).length; i++) await new Promise((done) => setTimeout(done, 100)); });   // less than a poll's ten seconds, which would ask in its turn for what the page does not
  assert.deepEqual(alone, [], "asked by the server, which did not wait for it, and not by the browser");
  late = after3s;
  for (const path of [`/cards/${first}`, "/", "/instance", `/boards/${BOARD}`]) await slow(path);
  await drawsHome(url, cookie);
  await slow("/");   // drawn by the server too, once this console is warm
});

test("a board's page asks for its team without waiting for the limits, and is drawn with both", { timeout: 120_000 }, async () => {
  const { held, release } = gate();
  const { url, asked } = await consoleBehind(["/limits"], () => held);
  let came = false;
  const drawn = fetch(`${url}/boards/${BOARD}`, { headers: { cookie, connection: "close" } }).then((r) => { came = true; return r.text(); });
  assert.ok(await asksFor(asked, "/limits"), "the page reads no limit");
  assert.ok(await asksFor(asked, `/boards/${BOARD}/recruits`), `the team waits for the limits: ${asked.join(" ")}`);
  await new Promise((done) => setTimeout(done, 1000));   // the rest is answered by then: a page that did not wait for its limits would have come
  assert.equal(came, false, "the page came before its limits");
  release();
  assert.ok((await drawn).includes(`"limits":`), "the page is drawn without its limits");
});

test("596:N2 the sidebar's counts, as the gateway says them, and the header's tools come with the page", { timeout: 120_000 }, async () => {
  const counts = await (await fetch(`${instance.url}/api/cards/counts`, { headers: { cookie, connection: "close" } })).json();
  const total = Object.values(counts.boards[BOARD] ?? {}).reduce((sum, n) => sum + n, 0);
  assert.ok(total >= 2, `the gateway counts the cards: ${JSON.stringify(counts)}`);
  const context = await browser.newContext({ javaScriptEnabled: false });
  await instance.signIn(context);
  const page = await context.newPage(), hint = page.locator(`[data-test=nav-board-${BOARD}-hint]`), tools = ["capacity-pill", "steward-pill"].map((tool) => page.locator(`[data-test=${tool}]`));
  const whole = async () => (await Promise.all([hint, ...tools].map((part) => part.count()))).every(Boolean);
  for (let i = 0; i < 20 && !await whole(); i++) await page.goto(`${instance.url}/boards/${BOARD}`, { waitUntil: "load" });   // a page waits for a moment only, which a busy machine may pass
  assert.match(await hint.textContent(), new RegExp(`\\b${total}\\b`), "the sidebar says the gateway's total");
  assert.deepEqual(await Promise.all(tools.map((tool) => tool.count())), [1, 1], "the header without its tools");
  assert.ok(await page.locator("[data-test=rail-gutter] button").count() > 3, "the rail without its icons");
  await context.close();
});

test("a page's crumbs come with it, each by its name, and stay as the server drew them", { timeout: 120_000 }, async () => {
  const agent = JSON.parse((await until("the agents", () => instance.debussy("agent", "list", "--json"))).stdout).agents[0];
  const { page, close } = await tabAt("/agents");
  const read = (html) => html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
  for (const [path, said] of [
    [`/boards/${BOARD}`, "Les lectures"], [`/boards/${BOARD}/stats`, "Les lectures"], [`/instance/boards/${BOARD}`, "Instance Boards Les lectures"], [`/agents/${agent.id}`, `Agents ${agent.shown}`],
    [`/observability/sessions/${session}`, "Les lectures Une"], [`/plan/features/${feature}`, "Un chantier"], [`/cards/${first}?vue=metrics`, "Les lectures Une première carte Métriques"],
  ]) {
    let drawn;
    for (let i = 0; i < 5 && !drawn?.toLowerCase().includes(said.toLowerCase()); i++) {   // a page waits for a moment only, which a busy machine may pass
      const html = await (await fetch(`${counted.url}${path}`, { headers: { cookie, connection: "close" } })).text();
      drawn = read(html.match(/<nav[^>]*class="crumbs"[^]*?<\/nav>/)[0]);
    }
    assert.ok(drawn.toLowerCase().includes(said.toLowerCase()), `${path}: the server draws the crumbs « ${drawn} »`);
    await page.goto(`${counted.url}${path}`);
    await page.waitForTimeout(1000);
    assert.equal(read(await page.locator("nav.crumbs").innerHTML()), drawn, `${path}: the crumbs change once the page is there`);
  }
  await close();
});

test("a page that fails as the server draws it is said at once: its header waits for it no longer", { timeout: 120_000 }, async () => {
  const { url, forced } = await consoleBehind(), took = [];
  await drawsHome(url, cookie);
  forced[`/cards/${first}`] = (view) => ({ ...view, groups: undefined });   // the header draws itself on that, no page does
  for (let i = 0; i < 3; i++) {
    const from = performance.now(), html = await fetch(`${url}/cards/${first}`, { headers: { cookie, accept: "text/html", connection: "close" } });
    assert.deepEqual([html.status, (await html.text()).includes('data-test="page-error"')], [500, true]);
    took.push(performance.now() - from);
  }
  assert.ok(Math.min(...took) < 1000, `said after ${took.map(Math.round)} ms: the header waited for a page that would not come`);
});

part(2);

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

/** The Director's tab on `path`, hydrated, and what the gateway is asked from there on (`counted`). */
async function tabAt(path) {
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url: counted.url }]);
  const page = await context.newPage();
  await page.goto(`${counted.url}${path}`);
  return { page, close: () => context.close() };
}

// An address or more of each page that declares its reads (`reads` in its meta): one more where the query says what it reads.
const ADDRESSES = () => ({
  "/": ["/"],
  "/boards/:id()": [`/boards/${BOARD}`, `/boards/${BOARD}?q=carte`, `/boards/${BOARD}?view=journal`, `/boards/${CLONED}?view=clone`],
  "/boards/:id()/lots/:lot()": [`/boards/${BOARD}/lots/${LOT}`],
  "/cards/:id()": [`/cards/${first}`],
  "/agents": ["/agents"],
  "/agents/:id()": ["/agents/card-handler", "/agents/card-handler?page=1&size=25", "/agents/card-handler?view=versions&version=1", ...["skills", "documents", "costs", "costs&window=7"].map((view) => `/agents/card-handler?view=${view}`)],
  "/observability/assignments": ["/observability/assignments", "/observability/assignments?size=25"],
  "/observability/cards": ["/observability/cards", "/observability/cards?mine=1", "/observability/cards?frozen=1"],
  "/observability/sessions": ["/observability/sessions", "/observability/sessions?q=carte"],
  ...Object.fromEntries(["/account", "/observability/host", "/observability/quota", "/instance/shortcuts", "/extensions"].map((path) => [path, [path]])),
  "/observability/sessions/:key()": [`/observability/sessions/${session}`],
  "/observability/network": ["/observability/network"],
  "/plan": ["/plan", "/plan?vue=route&coupe=horizon:board"],
  "/plan/features/:id()": [`/plan/features/${feature}`],
  "/instance": ["/instance"],
  "/library/skills/:name()": [`/library/skills/${SKILL}`],
  "/library/connectors/:name()": [`/library/connectors/${CONNECTOR}`],
  ...Object.fromEntries(["skills", "connectors", "avatars", "agents", "personas", "boards", "skins", "sources", "updates"].map((view) => [`/library/${view}`, [`/library/${view}`]])),
});

test("what a page declares it reads, its composables read, key for key: nothing is asked ahead for nobody, and no read fails unseen", { timeout: 240_000 }, async () => {
  const { page, close } = await tabAt("/agents");
  const declaring = await page.evaluate(() => window.useNuxtApp().$router.getRoutes().filter((r) => r.meta.reads).map((r) => r.path));
  assert.ok(declaring.length, "no page declares its reads");
  const addresses = ADDRESSES();
  for (const path of declaring) {
    assert.ok(addresses[path], `${path} declares its reads: give this test an address of it`);
    for (const address of addresses[path]) {
      let reads;
      for (let i = 0; i < 4 && !reads?.every((read) => read.given); i++) {   // a page waits for a moment only, which a busy machine may pass
        await page.goto(`${counted.url}${address}`);
        reads = await declared(page);
      }
      assert.ok(reads.length, `${address} declares nothing`);
      assert.deepEqual(reads.filter((read) => !read.held || !read.given), [], `${address}: a key declared that no composable of the page holds, or that the server did not read`);
      assert.deepEqual(counted.said, [], `${address}: the console's server wrote an error as it drew the page, which came whole all the same`);   // a read made where Nuxt cannot note it is made again by the browser, and nobody sees it
    }
  }
  await close();
});

/** What stands in the window, by its name: the box it is seen in, and what it says or holds. */
const seenIn = (page) => page.evaluate(() => {
  const met = {}, seen = {};
  for (const e of document.querySelectorAll("[data-test], #nav-menu, #aside-menu, select, textarea, input, [data-test=rail-gutter] button")) {
    if (e.parentElement.closest("[data-later]")) continue;   // what the browser alone reads is drawn in the box kept for it, which alone is looked at
    const r = e.getBoundingClientRect(), [left, top, right, bottom] = [Math.max(r.left, 0), Math.max(r.top, 0), Math.min(r.right, innerWidth), Math.min(r.bottom, innerHeight)].map(Math.round);
    if (left >= right || top >= bottom || getComputedStyle(e).visibility === "hidden") continue;
    const name = e.dataset.test ?? (e.closest("[data-test=rail-gutter]") ? e.getAttribute("aria-label") : e.id || e.tagName), says = e.selectedOptions?.[0]?.textContent ?? (e.value || (e.children.length ? "" : e.textContent.trim()));
    seen[`${name} ${met[name] = (met[name] ?? 0) + 1}`] = `${left},${top} to ${right},${bottom}${says ? ` « ${says} »` : ""}`;
  }
  return seen;
});
/* What the browser alone knows or reads: the count of a diff (git), whose place is kept. */
const LATER = ["card-diff-tally 1"];

test("a page alive is what the server drew: nothing comes, goes, moves or says another thing", { timeout: 300_000 }, async () => {
  const paths = Object.values(ADDRESSES()).flat(), phone = ["/", `/cards/${first}`, `/boards/${BOARD}`, `/boards/${BOARD}?view=journal`, `/boards/${CLONED}?view=clone`, "/plan", "/agents", `/observability/sessions/${session}`, "/observability/network", "/library/skills"];
  const rails = [`/cards/${first}`, `/boards/${BOARD}`, "/plan?recrue=satie", "/agents/card-handler", "/observability/sessions", "/instance"];
  for (const [width, addresses, folded = false] of [[1440, paths], [1440, rails, true], [390, phone]]) {
    const context = await browser.newContext({ viewport: { width, height: 900 } });
    const [name, ...value] = cookie.split("=");
    await context.addCookies([{ name, value: value.join("="), url: counted.url }, { name: "debussy-aside-folded", value: `${folded}`, url: counted.url }]);
    const page = await context.newPage();
    let release;
    await page.route(/\/_nuxt\/.*\.js$/, async (route) => { await release.promise; await route.continue(); });   // the page does not live before it was looked at
    for (const path of addresses) {
      let late;
      for (let i = 0; i < 4 && late?.length !== 0; i++) {   // a page waits for a moment only, which a busy machine may pass, the ledger may move meanwhile, and a browser's first page has no width nor tab to say
        release = Promise.withResolvers();
        await page.goto(`${counted.url}${path}`, { waitUntil: "domcontentloaded" });
        await page.evaluate(() => document.fonts.ready);
        const drawn = await seenIn(page);
        release.resolve();
        await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
        await page.waitForTimeout(600);
        const alive = await seenIn(page);
        late = [...new Set([...Object.keys(drawn), ...Object.keys(alive)])].filter((k) => !LATER.includes(k) && drawn[k] !== alive[k]).map((k) => `${k}: ${drawn[k] ?? "nothing"} → ${alive[k] ?? "nothing"}`);
      }
      assert.deepEqual(late, [], `${path}, ${width} px wide${folded ? ", its rail folded" : ""}`);
    }
    await context.close();
  }
});

part(3);

test("the Home reached from another page is drawn once, whole", { timeout: 120_000 }, async () => {
  let halves;
  for (let i = 0; i < 4 && halves !== 0; i++) {   // it waits for its lists a moment only, which a busy machine may pass
    const { page, close } = await tabAt("/plan");
    await page.evaluate(() => { window.__halves = 0; new MutationObserver(() => { if (document.querySelector("[data-test=threads-loading], [data-test=home-boards-loading]")) window.__halves += 1; }).observe(document, { childList: true, subtree: true }); });
    await page.locator("#rail [data-test=nav-home]").click();
    await page.locator("[data-test=home-threads]").waitFor();
    await page.waitForTimeout(500);
    halves = await page.evaluate(() => window.__halves);
    await close();
  }
  assert.equal(halves, 0, "drawn while its lists were still read");
});

test("each weight of the console's fonts is there before the page that needs it, which would be drawn first in the system's face", { timeout: 120_000 }, async () => {
  const { page, close } = await tabAt("/plan");
  await page.waitForFunction(() => {
    const style = getComputedStyle(document.documentElement);
    return ["ui", "display", "mono", "read"].every((face) => [400, 600, 700].every((weight) => document.fonts.check(`${weight} 1em ${style.getPropertyValue(`--sk-font-${face}`)}`)));
  });
  await close();
});

test("the server asks the page's reads while it waits for who asks, and for the layout's", { timeout: 120_000 }, async () => {
  for (const late of ["/director", "/boards?"]) {
    let held = Promise.resolve();
    const { url, asked } = await consoleBehind([late], () => held);
    await drawsHome(url, cookie);
    for (const [path, read] of [["/", "/cards/awaiting"], [`/cards/${first}`, `/cards/${first}`], [`/boards/${BOARD}`, `/cards/board/${BOARD}`]]) {
      let from, waited, html;
      for (let i = 0, left = true; i < 5 && left; i++) {   // the Home may be left to the browser, as in `readsOf`: it comes, then, before anything is asked
        [from, waited] = [asked.length, gate()];
        held = waited.held;
        html = fetch(`${url}${path}`, { headers: { cookie, connection: "close" } }).then((r) => r.text());
        left = await Promise.race([asksFor(asked, read, from).then(() => false), html.then(() => !asked.includes(read, from))]);
      }
      assert.ok(asked.includes(read, from), `${read} waits for ${late}: ${asked.slice(from).join(" ")}`);
      waited.release();
      await html;
      assert.deepEqual(asked.slice(from).filter((r, i, all) => all.indexOf(r) !== i), [], "and no read twice");
    }
  }
});

/** The ledger's mark, once it stands still and the open pages have read again what its last move changed (their period: 2 s). It moves by itself: a quota probed, the machine's measures. */
async function still() {
  const mark = async () => (await fetch(`${instance.gatewayUrl}/instance`, { headers: { cookie, connection: "close" } })).headers.get("x-debussy-mark");
  for (let before = await mark(); ;) {
    await new Promise((done) => setTimeout(done, 2500));
    const now = await mark();
    if (now === before) return now;
    before = now;
  }
}

test("a page whose link the pointer rests on is read before the click, and once", { timeout: 120_000 }, async () => {
  for (const [from, link, to] of [[`/boards/${BOARD}`, 'a.cardtile__title:has-text("Une seconde carte")', `/cards/${second}`], [`/cards/${second}`, `a[href="/boards/${BOARD}"]:visible`, `/boards/${BOARD}`]]) {
    for (let mark, now; !now || now !== mark;) {   // a ledger that moved meanwhile had the page that is left read again
      const { page, close } = await tabAt(from);
      mark = await still();
      const before = counted.asked.length;
      await page.locator(link).first().hover();
      assert.ok(await asksFor(counted.asked, to, before), `${to} is not read as its link is pointed at: ${counted.asked.slice(before).join(" ")}`);
      await page.locator(link).first().click();
      await page.waitForURL(`**${to}`);
      await page.waitForTimeout(1500);   // a late second read counts too
      const reads = counted.asked.slice(before);
      now = await still();
      if (now === mark) assert.deepEqual(reads.filter((r, i) => reads.indexOf(r) !== i), [], `read twice by one arrival at ${to}: ${reads.join(" ")}`);
      await close();
    }
  }
});

test("656:C1 opening a card from its board reads it once", { timeout: 120_000 }, async () => {
  for (let mark, now; !now || now !== mark;) {   // a ledger that moved meanwhile has the card read again
    const { page, close } = await tabAt(`/boards/${BOARD}`);
    await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);   // before it, the click would load the page again
    const link = page.locator('a.cardtile__title:has-text("Une seconde carte")').first();
    await link.waitFor();
    mark = await still();
    const from = counted.asked.length;
    await link.click();
    await page.locator("[data-test=card-title]").waitFor();
    await page.waitForTimeout(1500);   // a late second read counts too
    const reads = counted.asked.slice(from);
    now = await still();
    if (now === mark) assert.equal(reads.filter((r) => r === `/cards/${second}`).length, 1, `the card is not read exactly once: ${reads.join(" ")}`);
    await close();
  }
});

test("596:N5 the sidebar's entries keep their box when the counts come late", { timeout: 120_000 }, async () => {
  const { held, release } = gate();
  const { url } = await consoleBehind(["/cards/counts"], () => held);
  const context = await browser.newContext();
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url }]);
  // What the server draws, with no script: the shift of a mount shows only against it.
  const still = await browser.newContext({ javaScriptEnabled: false });
  await still.addCookies([{ name, value: value.join("="), url }]);
  const server = await still.newPage();
  await server.goto(`${url}/boards/${BOARD}`, { waitUntil: "load" });
  const foot = (p) => p.locator("[data-test=nav-instance]").boundingBox();
  const drawn = await foot(server);
  await still.close();
  const page = await context.newPage();
  await page.goto(`${url}/boards/${BOARD}`);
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
  await createMany(30, "Une ligne");   // a line of the journal each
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

test("the cards of Observabilité are read as the reader goes down them, and Back and Forward find his place among them", { timeout: 120_000 }, async () => {
  await createMany(40, "Une carte de plus");
  assert.deepEqual((await readsOf("/observability/cards")).filter((r) => /^\/cards\?/.test(r)), ["/cards?limit=50"], "the server reads the latest fifty, and no more");
  const context = await browser.newContext({ viewport: { width: 1200, height: 600 } });
  await instance.signIn(context);
  const page = await context.newPage();
  const asked = new Set();   // how many cards a read asks: one asks as many again when the ledger moves, which the cards just made have it do
  page.on("request", (r) => { const { pathname, searchParams } = new URL(r.url()); if (pathname === "/api/cards") asked.add(Number(searchParams.get("limit"))); });
  const drawn = (n) => page.waitForFunction((n) => document.querySelectorAll("[data-test=card-row]").length === n, n);
  const at = () => page.evaluate(() => Math.round(window.scrollY));
  await page.goto(`${instance.url}/observability/sessions`);
  await page.locator('.tabs a[href="/observability/cards"]').click();
  await drawn(50);
  await page.waitForTimeout(800);
  assert.deepEqual([...asked], [50], "no more is read than what the reader comes near");
  const { total } = await (await fetch(`${instance.gatewayUrl}/cards?limit=1`, { headers: { cookie, connection: "close" } })).json();
  assert.ok(total > 60 && total <= 100, `${total} cards: the second read must bring them all, and enough of them`);
  await page.evaluate(() => window.scrollTo(0, document.scrollingElement.scrollHeight));
  await drawn(total);
  assert.deepEqual([...asked], [50, 100]);
  await page.evaluate(() => window.scrollTo(0, document.scrollingElement.scrollHeight));
  await page.waitForTimeout(300);
  const left = await at();
  const same = async (way) => { await drawn(total); await page.waitForTimeout(500); assert.ok(Math.abs(await at() - left) <= 40, `${way} at ${await at()}, left at ${left}`); };
  await page.locator("[data-test=card-row] a").last().click();
  await page.locator("[data-test=card-panel]").waitFor();
  await page.waitForFunction(() => window.scrollY === 0);
  await page.goBack();
  await same("back");
  await page.goBack();
  await page.waitForFunction(() => location.pathname === "/observability/sessions" && window.scrollY === 0);
  await page.waitForTimeout(500);
  await page.goForward();
  await same("forward");
  await context.close();
});

test("of what a page loaded at rest is drawn on, the browser asks again only what the machine said a moment ago", { timeout: 300_000 }, async () => {   // the runs of the cards made above end first
  const machine = ["/host", "/instance/repository", "/instance/update", "/instance/upkeep"];
  for (const path of [`/boards/${BOARD}`, "/instance"]) {
    let again;
    for (let i = 0; i < 5 && again?.length !== 0; i++) {   // a page waits for a moment only, which a busy machine may pass, and the ledger may move meanwhile
      await still();
      const drawn = await readsOf(path), from = counted.asked.length;
      const { page, close } = await tabAt(path);
      await page.waitForTimeout(1500);
      again = counted.asked.slice(from);
      await close();
      for (const read of drawn) again.splice(again.indexOf(read), 1);   // the server's own
      again = again.filter((r) => drawn.includes(r) && !machine.includes(r));
    }
    assert.deepEqual(again, [], `${path}: read again though nothing moved`);
  }
});

test("a page the browser takes from its own copy of it, as Back does, reads again all it draws: what it reads once is of now too, however late the page loads", { timeout: 120_000 }, async () => {
  const path = `/boards/${BOARD}/stats`, figuresOf = `/cards/board/${BOARD}/`;   // its figures are read once, never polled: nothing else would tell them
  await (await fetch(`${instance.gatewayUrl}${figuresOf}stats`, { headers: { cookie, connection: "close" } })).text();   // of now, for the page to be drawn so: on an answer of a moment ago, it reads them again anyway
  const { page, close } = await tabAt(path);
  const were = await page.locator("[data-test=stays-totals]").innerText();
  await page.evaluate((of) => Promise.all(["stats", "stays"].map((r) => fetch(`/api${of}${r}`).then((a) => a.text()))), figuresOf);   // the browser keeps a copy of these too, which it gives, unasked, to a page it comes back to and that has not loaded
  const { held, release } = gate();
  loading = held;
  await page.addInitScript(() => { if (location.pathname.endsWith("/stats")) new Image().src = "/api/loading"; });
  await page.goto("about:blank");
  await create("Une carte née pendant l'absence");
  const from = counted.asked.length;
  await page.goBack({ waitUntil: "commit" });
  await page.waitForFunction((former) => ![undefined, former].includes(document.querySelector("[data-test=stays-totals]")?.innerText), were);
  await page.waitForTimeout(1500);   // a late second read counts too
  assert.deepEqual(await page.evaluate(() => [performance.getEntriesByType("navigation")[0].transferSize, document.readyState]), [0, "interactive"], "the page came from the server, not from the browser's copy, or has loaded: this proves nothing");
  assert.deepEqual(counted.asked.slice(from).filter((r) => r.startsWith(figuresOf)).toSorted(), [`${figuresOf}stats`, `${figuresOf}stays`], "each is read again, once");
  release();
  await close();
});

// One pixel wide, then two: `naturalWidth` says which is drawn.
const IMAGES = ["iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR42mP4z8AAAAMBAQD3A0FDAAAAAElFTkSuQmCC", "iVBORw0KGgoAAAANSUhEUgAAAAIAAAABCAIAAAB7QOjdAAAADUlEQVR42mP4z8AARAAI/gH/GcBr5wAAAABJRU5ErkJggg=="];
// Where the console draws the Director: its header, their panel of the page Instance, a comment they write on a card, what they said in a conversation.
const HEADER = "[data-test=director-who]", PANEL = "[data-test=director-avatar]", COMMENT = "[data-test=source-note-queued]", SAID = ".chat__said[data-side=right]";
/** On the page Instance, the image `wide` pixels wide is set, or the one there removed at 0. */
const setImage = (page, wide) => (wide
  ? page.setInputFiles("[data-test=director-avatar-file]", { name: "directeur.png", mimeType: "image/png", buffer: Buffer.from(IMAGES[wide - 1], "base64") })
  : page.click("[data-test=director-avatar-remove]"));
/** Each of `places` draws the Director with the image `wide` pixels wide, without any at 0. */
const drawsImage = (page, wide, ...places) => page.waitForFunction(([of, to]) => of.every((place) => {
  const said = document.querySelector(place), image = said?.querySelector("img");
  return said && (to ? image?.naturalWidth === to : !image);
}), [places, wide]);

test("the Director's image, set, changed then removed, is at once the one the header, a card and a conversation draw, reached by a link or by Back: no page is loaded again", { timeout: 120_000 }, async () => {
  const asked = await fetch(`${instance.gatewayUrl}/cards`, { method: "POST", headers: { cookie, "content-type": "application/json", connection: "close" }, body: JSON.stringify({ title: "Une carte à relire", board: BOARD, type: "work" }) });
  const { id } = await asked.json();   // asked by the Director: the conversation of its session opens on their words
  const file = join(mkdtempSync(join(tmpdir(), "documents-")), "cadrage.md");
  writeFileSync(file, "# Le cadrage\n\n- Un point\n");
  await until("the framing", () => instance.debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", file));
  const { page, close } = await tabAt(`/cards/${id}?vue=framing`);
  const point = page.locator('[data-view=formatted] [data-from="3"]');
  await point.hover();
  await point.locator("[data-test=source-talk]").click();
  await page.fill("[data-test=source-composer] textarea", "À revoir");
  await page.click("[data-test=review-form-add]");
  await page.evaluate(() => { window.loaded = "once"; });
  for (const [was, now] of [[0, 1], [1, 2], [2, 0]]) {
    await drawsImage(page, was, HEADER, COMMENT);
    await page.click("[data-test=nav-instance]");
    await drawsImage(page, was, HEADER, PANEL);
    await setImage(page, now);
    await drawsImage(page, now, HEADER, PANEL);
    await page.goBack();
    await drawsImage(page, now, HEADER, COMMENT);
    await page.locator("[data-test=card-course-session]:visible").first().click();
    await drawsImage(page, now, HEADER, SAID);
    await page.goBack();
  }
  await drawsImage(page, 0, HEADER, COMMENT);
  assert.equal(await page.evaluate(() => window.loaded), "once", "a page was loaded again: this proves nothing");
  await close();
});

test("the browser keeps the Director's image from one page to the next, and never shows a Director another's who signed in from it", { timeout: 120_000 }, async () => {
  const { page, close } = await tabAt("/instance");
  const signsIn = async (door, body) => {
    const given = await fetch(`${instance.gatewayUrl}${door}`, { method: "POST", headers: { "content-type": "application/json", connection: "close" }, body: JSON.stringify(body) });
    const [name, ...value] = given.headers.getSetCookie()[0].split(";")[0].split("=");
    await page.context().addCookies([{ name, value: value.join("="), url: counted.url }]);
    await page.goto(`${counted.url}/instance`);
  };
  await setImage(page, 1);
  await drawsImage(page, 1, HEADER, PANEL);
  const from = counted.asked.length;
  await page.goto(`${counted.url}/boards/${BOARD}`);
  await drawsImage(page, 1, HEADER);
  assert.deepEqual(counted.asked.slice(from).filter((r) => r.startsWith("/director/avatar")), [], "the browser asks again for the image it has just drawn");
  await signsIn("/director/welcome", { secret: instance.invite("ada", "Ada"), password: PASSWORD });
  await drawsImage(page, 0, HEADER, PANEL);
  await setImage(page, 2);
  await drawsImage(page, 2, HEADER, PANEL);
  await signsIn("/director", { login: LOGIN, password: PASSWORD });
  await drawsImage(page, 1, HEADER, PANEL);
  await setImage(page, 0);   // the tests that follow know one Director, without an image
  await drawsImage(page, 0, HEADER, PANEL);
  assert.equal((await fetch(`${instance.gatewayUrl}/director/logins/ada/revoke`, { method: "POST", headers: { cookie, "x-debussy-at-hub": "1", connection: "close" } })).status, 200);
  await close();
});

test("the Director's image, once changed, is the new one on a page the browser takes from its own copy: a write has it drop the one it keeps of the address", { timeout: 120_000 }, async () => {
  const { page, close } = await tabAt("/instance");
  const width = (where) => page.evaluate((of) => document.querySelector(`${of} img`)?.naturalWidth, where);
  await setImage(page, 1);
  await drawsImage(page, 1, PANEL);
  await page.reload();
  assert.equal(await width(HEADER), 1, "the header does not draw it: the browser keeps no copy of it");
  await setImage(page, 2);
  await drawsImage(page, 2, PANEL);
  await page.goto("about:blank");
  await page.goBack();
  assert.deepEqual([await page.evaluate(() => performance.getEntriesByType("navigation")[0].transferSize), await width(HEADER), await width(PANEL)], [0, 2, 2]);
  await setImage(page, 0);   // the tests that follow know a Director without one
  await drawsImage(page, 0, PANEL);
  await close();
});

test("a page loaded while the ledger moves is drawn on what was answered a moment ago, and reads that again as soon as it lives; who acted is not shown the past", { timeout: 120_000 }, async () => {
  const board = `/boards/${BOARD}`;
  const html = async () => (await fetch(`${counted.url}${board}`, { headers: { cookie, connection: "close" } })).text();
  /** How many times a load asks what nothing polls, and what was read for the page, once `title` was written; nothing where the gateway had read the board again by itself, as it does every 20 s (`Kept.refresh`). */
  const loaded = async (title, why) => {
    await html();
    await create(title);   // written by another process, as an agent's work is
    assert.equal(instance.debussy("board", "routine", "off", "--id", BOARD, "--routine", "revue", "--why", why).status, 0);
    const drawn = await html();
    if (drawn.includes(title)) return undefined;
    assert.ok(drawn.includes(why), "what a page asks after a wait, a board's routines, is not of now: no read is known to ask it, so nothing would read it again");
    const from = counted.asked.length;
    const { page, close } = await tabAt(board);
    await page.getByText(title).first().waitFor();
    await page.waitForTimeout(1500);   // a late second read counts too
    await close();
    const times = (path) => counted.asked.slice(from).filter((r) => r === path).length;
    return times(`${board}/recruits`) > 1 ? [times(`${board}/recruits`), times("/instance")] : undefined;
  };
  const asked = await loaded("Une carte du dehors", "Rien à relire") ?? await loaded("Une autre carte du dehors", "Rien de neuf à relire");
  assert.deepEqual(asked, [2, 1], "the page waited for the board to be read again, or does not read again what nothing polls, or reads again what was read for it");
  await createMany(1, "Une carte du Directeur");
  assert.ok((await html()).includes("Une carte du Directeur"), "drawn on what was answered before the Director's act");
});

test("a card is drawn by the server with its place in its column, the document it opens on and the font it is read in; a long one comes once the page is there", { timeout: 120_000 }, async () => {
  const folder = mkdtempSync(join(tmpdir(), "documents-"));
  const opens = async (name, text, whole) => {
    writeFileSync(join(folder, name), text);
    const given = instance.debussy("card", "artifact", "--id", String(second), "--type", "framing", "--file", join(folder, name));
    assert.equal(given.status, 0, given.stderr);
    await createMany(1, `Le Directeur agit : ${name}`);   // who acted is not shown the past
    let image;
    for (let i = 0; i < 5 && !(image?.placed && image.drawn === whole); i++) {   // a page waits for a moment only, which a busy machine may pass
      const html = await (await fetch(`${counted.url}/cards/${second}?vue=framing`, { headers: { cookie, connection: "close" } })).text();
      image = { drawn: html.includes("Ce que veut ce cadrage"), fonts: [...html.matchAll(/<link rel="preload" as="font"[^>]* href="([^"]+)">/g)].length, placed: html.includes('data-test="card-column-place"') };
    }
    const { page, close } = await tabAt(`/cards/${second}?vue=framing`);
    await page.locator(".page__main").getByText("Ce que veut ce cadrage").first().waitFor();
    await close();
    return image;
  };
  const short = await opens("court.md", "# Cadrage\n\nCe que veut ce cadrage.\n", true);
  const long = await opens("long.md", `# Cadrage\n\nCe que veut ce cadrage.\n\n${"Une ligne de plus, pour voir.\n\n".repeat(2000)}`, false);
  rmSync(folder, { recursive: true });
  assert.deepEqual([short.drawn, long.drawn, short.fonts - long.fonts], [true, false, 1]);
  assert.deepEqual([short.placed, long.placed], [true, true]);
});

part(4);

test("what touches git, files or a session's stream holds a page for a moment only (app/utils/soon.ts): the browser reads it once the page is there", { timeout: 120_000 }, async () => {
  const coded = await create("Une carte qui touche du code");
  assert.equal(instance.debussy("card", "artifact", "--id", String(coded), "--type", "free:pull", "--url", "https://github.com/acme/livre/pull/1").status, 0);
  const slow = [["/instance", "/instance/repository"], ["/instance", "/instance/update"], [`/cards/${first}`, "/assignments/"], [`/cards/${coded}?vue=diff`, `/cards/${coded}/diff`],
    [`/boards/${BOARD}?view=clone`, `/cards/board/${BOARD}/clone`], ["/library/skills", "/skills"], ["/library/connectors", "/connectors"],
    ["/agents/card-handler?view=documents", "/agents/card-handler/documents"], ["/agents/card-handler?view=skills", "/agents/card-handler/skills/usage"]];
  let late = () => Promise.resolve();
  const { url, asked } = await consoleBehind(slow.map(([, read]) => read), () => late());
  await (await fetch(`${url}/plan`, { headers: { cookie, connection: "close" } })).text();   // the first render warms what a build does once
  for (const [path, read] of slow) {
    const { held, release } = gate(), from = asked.length;
    late = () => held;
    await (await fetch(`${url}${path}`, { headers: { cookie, connection: "close" }, signal: AbortSignal.timeout(60_000) })).text();   // held for it, no page would come
    assert.ok(asked.slice(from).some((r) => r.startsWith(read)), `${path} does not ask ${read} at the server: ${asked.slice(from).join(" ")}`);
    late = after3s;
    release();
    assert.deepEqual(await hydrationOf(url, path), [], `${path} hydrates onto other text than the server's`);
  }
});

/** What a page says: its texts and the names it gives, whatever its figures, which move by themselves, but that there is none. */
const words = (html) => [...html.replace(/<(script|style|svg)\b[^]*?<\/\1>/g, "").matchAll(/(?:aria-label|title|placeholder)="([^"]+)"|>([^<]+)</g)].map(([, name, text]) => (name ?? text).replace(/\d*[1-9]\d*/g, "N").replace(/\s+/g, " ").trim()).filter(Boolean);
/** What stands for what is not read yet: the words that say so, and « Claude », whoever speaks in a session. */
const UNREAD = /^[…–]$|^Lecture/, SPEAKER = /^Claude$|^Ce que reçoit Claude /;

test("what comes too late for a page is said to be read, or not said yet: never to be absent, nor refused", { timeout: 300_000 }, async () => {
  const late = [], { url, asked } = await consoleBehind(late, () => new Promise((done) => setTimeout(done, 200)));   // more than the server waits for what it can draw a page without
  await drawsHome(url, cookie);
  const says = async (path) => { const html = await fetch(`${url}${path}`, { headers: { cookie, connection: "close" } }), said = words(await html.text()); assert.equal(html.status, 200, `${path} without ${late}`); return said; };
  const whole = {}, readers = { "/": [] }, wrong = [];
  for (const path of [...Object.values(ADDRESSES()).flat(), `/library/skills?q=${SKILL}`, "/observability/queue", `/boards/${BOARD}/stats`, "/instance/boards", `/instance/boards/${BOARD}`]) {
    const from = asked.length;
    whole[path] = [...await says(path), ...await says(path)];
    for (const read of new Set(["/", ...asked.slice(from)])) (readers[read] ??= []).push(path);
  }
  const matter = ["/", `/cards/${first}`, "/instance", "/account", "/observability/host", "/observability/quota", "/instance/shortcuts", "/extensions"];   // whose matter is what stands around the others
  for (const [read, paths] of Object.entries(readers)) {   // all of them late, then each in turn
    late.splice(0, late.length, read);
    const short = await Promise.all((AROUND.includes(read) ? matter : paths).map(async (path) => [path, await says(path)]));
    late.length = 0;
    for (const [path, said] of short) {
      let only = said.filter((word, i) => !SPEAKER.test(word) && ![word, said[i + 1] ?? ""].some((w) => UNREAD.test(w)));   // its label neither
      for (let i = 0; i < 3 && (only = only.filter((word) => !whole[path].some((w) => w.startsWith(word)))).length; i++) whole[path].push(...await says(path));   // the ledger may have moved
      if (only.length) wrong.push(`${path} without ${read}: ${[...new Set(only)].join(" | ")}`);
    }
  }
  assert.deepEqual(wrong, []);
});

test("a finished card is drawn by the server with its recap, and with its costs on the tabs that show them", { timeout: 120_000 }, async () => {
  const id = await create("Une carte finie"), folder = mkdtempSync(join(tmpdir(), "recap-"));
  const archived = await fetch(`${instance.gatewayUrl}/cards/${id}/archive`, { method: "POST", headers: { cookie, "content-type": "application/json", connection: "close" }, body: "{}" });
  assert.equal(archived.status, 200);
  writeFileSync(join(folder, "recap.md"), "Ce que la carte a livré.\n");
  const given = instance.debussy("card", "recap", "--id", String(id), "--file", join(folder, "recap.md"));
  rmSync(folder, { recursive: true });
  assert.equal(given.status, 0, given.stderr);
  await createMany(1, "Le Directeur agit");   // who acted is not shown the past
  /** Whether the server draws the card's page so, leaving out what it hands the browser. A page waits for a moment only, which a busy machine may pass. */
  const draws = async (query, so) => {
    for (let i = 0; i < 4; i++) {
      const html = await (await fetch(`${counted.url}/cards/${id}${query}`, { headers: { cookie, connection: "close" } })).text();
      if (so(html.split('<script type="application/json"')[0])) return true;
    }
    return false;
  };
  assert.ok(await draws("", (page) => page.includes("Ce que la carte a livré.")), "without its recap");
  assert.ok(await draws("?vue=timeline", (page) => page.includes('data-test="card-cost"')), "the Timeline without its costs");
  assert.ok(await draws("?vue=metrics", (page) => !page.includes("Lecture du coût")), "the Metrics still read their cost");
});
