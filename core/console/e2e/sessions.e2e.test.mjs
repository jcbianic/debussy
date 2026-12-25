// Everything is started by `debussy start` (ledger, the console built unless a build of its sources for this gateway is there, gateway, console) with a fake `claude`, a fake `gh` and a real browser, and stopped by `debussy stop`.
// Prerequisites: `uv sync` in core/ and `pnpm install` here. Run: `pnpm e2e` (`E2E_KEEP=1` keeps the instance's folders, to read its ledger and logs).
// It is long, so it is cut in parts (`part(2);` opens the second), which `pnpm e2e` runs side by side, each on an instance of its own: a test relies on what the tests of its part
// left, never on those of another. `node --test e2e/sessions.e2e.test.mjs` runs them all in order on one instance, and `E2E_PART=2` that part alone.
import { test as run, before, beforeEach, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawn, spawnSync } from "node:child_process";
import http from "node:http";
import zlib from "node:zlib";
import { appendFileSync, existsSync, globSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { answered, cleanEnv, e2ePorts, ended, freePort, launched, metaKey, onKilled, pressed, putAway, up } from "./env.mjs";
import { consoleOf, drawsHome } from "./instance.mjs";
import { warm } from "./warm.mjs";

// Each test's own limit, given in place so that node keeps its line: `scripts/e2e.mjs` bounds a whole file, or a whole part of this one; `before` has its own.
const EACH = { timeout: 300_000 };   // for a test that hangs, not for a slow machine: the longest takes half a minute on the CI, a minute on a slow runner

const PART = Number(process.env.E2E_PART) || 0;   // 0: every part
const elsewhere = () => {};
let test = PART > 1 ? elsewhere : run;   // node's own, so that it keeps each test's line; a test of another part is left out
/** Opens part `n`: the tests below are its own, and the part above ends on its `closing`. */
const part = (n) => { closing(n - 1); test = PART && PART !== n ? elsewhere : run; };

const here = dirname(fileURLToPath(import.meta.url));
const consoleDir = join(here, "..");
const core = join(consoleDir, "..");
const { gateway: GATEWAY, console: CONSOLE } = await e2ePorts("E2E");
const BASE = `http://127.0.0.1:${CONSOLE}`;
// The version of Debussy that runs, as the console's header shows it: its package's, read from the tag of the commit it was built from
// (tools/version.py; ADR 0015 C2: 0.2.0.dev3 is 0.2.0-nightly.3), `0.0.0+untagged` on a checkout without its tags. Asked of the package
// `debussy start` runs, never written in a file.
const VERSION = execFileSync("uv", ["run", "python", "-c", "from debussy.kernel.instance import debussy_version; print(debussy_version())"],
  { cwd: core, encoding: "utf8" }).trim();
// The test repositories ignore the machine's signing config (`tag.gpgsign`, `commit.gpgsign` in the global gitconfig).
const NO_SIGN = ["-c", "tag.gpgsign=false", "-c", "commit.gpgsign=false"];
const RUNNING = `${VERSION}+${execFileSync("git", ["-C", core, "rev-parse", "--short", "HEAD"], { encoding: "utf8" }).trim()}`;

const procs = [];
/** The browser forgets the Director's session: its cookie is the only httpOnly one. */
const forgetTheSession = async () => page.context().clearCookies({ name: (await page.context().cookies()).find((c) => c.httpOnly).name });

let tmp, aside, instance, env, browser, page, errors, key, cookie, running = "", serviceOutput = "", mistralMode;
// The boards the instance holds from the start: files at ids of the emitted form, which a new ledger adopts (ADR 0076); a word would be left aside.
const SELF = "sefbrd", DRAFT = "brw1nn";
let fluxId;
let debussy, python;   // what a test types (warm.mjs)
// The gateway answers only whoever presents the Director's session (ADR 0027): the tests that speak to it directly carry its cookie.
// A synchronous `debussy` holds the event loop: a kept-alive socket may outlive the gateway's keep-alive meanwhile, and the next request
// finds it closed before any answer (UND_ERR_SOCKET), which nothing retries for a POST. That one request is asked again, on a new socket.
const gateway = async (path, init = {}) => {
  const ask = () => fetch(`http://127.0.0.1:${GATEWAY}${path}`, { ...init, headers: { ...init.headers, cookie } });
  try { return await ask(); } catch (e) { if (e?.cause?.code !== "UND_ERR_SOCKET") throw e; return ask(); }
};
const json = { "content-type": "application/json" };

before(async () => {
  tmp = mkdtempSync(join(tmpdir(), "debussy-e2e-"));
  execFileSync("git", ["init", "-q", "-b", "e2e-branch"], { cwd: tmp });
  execFileSync("git", ["remote", "add", "origin", "https://github.com/example/demo.git"], { cwd: tmp });
  // An instance « Démo » (its debussy.toml) and a repository of Debussy that published two versions (its tags), which `update check` queries in place of the real one.
  aside = mkdtempSync(join(tmpdir(), "debussy-e2e-aside-"));
  instance = join(aside, "demo");
  const upstream = join(aside, "upstream");
  mkdirSync(instance);
  // It chooses one shortcut of the console (ADR 0031): « g d » goes to its page, in place of « g i ».
  writeFileSync(join(instance, "debussy.toml"),
    '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.3.0"\nproduct = "acme/demo"\n\n[extensions.probe]\n\n[extensions.ghost]\n\n[shortcuts]\ngo.instance = "g d"\n');
  // It turns on an extension, « probe » (e2e/probe: a fake one that brings a console layer): its package is « installed » by the PYTHONPATH below.
  // Its board « Auto-amélioration », a file of the instance at an id of the emitted form (boards/<SELF>.toml), which a new ledger adopts (ADR 0076):
  // the engine's pass registers it at start.
  mkdirSync(join(instance, "boards"));
  writeFileSync(join(instance, "boards", `${SELF}.toml`),
    '[board]\nname = "Auto-amélioration"\nself = true\nicon = "rocket"\ncolor = "teal"\n[[states]]\nid = "draft"\nlabel = "Brouillon"\n[[states]]\nid = "on-hold"\nlabel = "En attente"\n'
    + '[[types]]\nid = "carte"\nlabel = "Carte"\n[[types.artifacts]]\nid = "pr"\nlabel = "La PR"\nform = "link"\n'
);
  writeFileSync(join(instance, "boards", `${DRAFT}.toml`), "[board]\nname = 'sans états'\n");
  execFileSync("git", ["init", "-q", upstream]);
  execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "--allow-empty", "-m", "v"], { cwd: upstream });
  for (const tag of ["v0.0.0", "v99.0.0"]) execFileSync("git", [...NO_SIGN, "tag", tag], { cwd: upstream });   // 99.0.0: above any version that runs
  // Its Product, acme/demo: a local repository git finds in place of github.com/acme/ (its config, through the environment).
  const product = join(aside, "github", "acme", "demo.git");
  execFileSync("git", ["init", "-q", "-b", "main", product]);   // its trunk named here, not by the machine's init.defaultBranch
  execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "--allow-empty", "-m", "p"], { cwd: product });
  // Mistral's billing API, played (e2e/fake-mistral.py): the mode it plays is the content of `mistralMode`, which a test writes.
  mistralMode = join(tmp, "mistral-mode");
  const mistralPort = await freePort();
  procs.push(spawn("python3", [join(here, "fake-mistral.py"), String(mistralPort), mistralMode], { stdio: "inherit" }));
  // The state (the ledger, the runs' logs) goes into a throwaway folder; the code stays the repository's.
  env = {
    ...cleanEnv(process.env), TZ: "UTC", DEBUSSY_RUNTIME: join(tmp, "runtime"), DEBUSSY_CLAUDE: join(here, "fake-claude.py"), DEBUSSY_VIBE: join(here, "fake-vibe.py"), DEBUSSY_GH: join(here, "fake-gh.py"),
    DEBUSSY_MISTRAL_API: `http://127.0.0.1:${mistralPort}/v1`, DEBUSSY_INSTANCE: instance, DEBUSSY_UPSTREAM: upstream, PYTHONPATH: [join(here, "probe"), process.env.PYTHONPATH].filter(Boolean).join(delimiter),
    GIT_CONFIG_COUNT: "1", GIT_CONFIG_KEY_0: `url.file://${join(aside, "github", "acme")}/.insteadOf`, GIT_CONFIG_VALUE_0: "https://github.com/acme/",
  };
  ({ debussy, python } = warm(core, env));
  // `debussy start` refuses without the Director's login (typed on a terminal): here, the same login set through the domain
  const login = python("from debussy.kernel.settings import Settings; Settings.from_env().directors.found('jc', 'jc', 'un mot de passe')");
  assert.equal(login.status, 0, login.stderr);
  const started = spawn("uv", ["run", "debussy", "start", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: ["ignore", "pipe", "pipe"] });
  for (const [stream, out] of [[started.stdout, process.stdout], [started.stderr, process.stderr]]) stream.on("data", (chunk) => { serviceOutput += chunk; out.write(chunk); });   // seen, and kept: a test reads what the services said
  procs.unshift(started);   // the first: `debussy stop` ends it, and the last test waits for it (the fake Mistral above is not the start)
  await up(started, `http://127.0.0.1:${GATEWAY}/health`, BASE);
  // The boards and agents the tests write by hand at a word (`boards/livraison.toml`), read from this file, inscribed in the registry once as a
  // fixture would (ADR 0076): a file at an id nothing emitted is left aside. The two the instance starts with are adopted by the new ledger;
  // `boardNamed` and `agentNamed` ask the system for an id.
  const source = readFileSync(fileURLToPath(import.meta.url), "utf8");
  const written = (kind) => [...new Set([...source.matchAll(new RegExp(`"${kind}", "([a-z0-9-]+)\\.toml"`, "g"))].map((m) => m[1]))].join(",");
  const adopted = python("import sys; from debussy.ids import Ids; from debussy.kernel.settings import Settings; from debussy.schema import open_ledger; "
    + "ids = Ids(open_ledger(Settings.from_env().ledger)); [ids.adopt([x for x in a.split(',') if x], k) for a, k in zip(sys.argv[1:], ('board', 'agent'))]", written("boards"), written("agents"));
  assert.equal(adopted.status, 0, adopted.stderr);
  key = readFileSync(join(tmp, "runtime", "director.key"), "utf8").trim();   // made by `debussy start`, before the gateway
  const given = await fetch(`http://127.0.0.1:${GATEWAY}/director`, { method: "POST", headers: json, body: JSON.stringify({ login: "jc", password: "un mot de passe" }) });
  cookie = given.headers.getSetCookie()[0].split(";")[0];
  // The gateway's first pass registers the instance's board, a while after `/health` answers; a page that asked for it earlier says « not found » for good.
  for (let i = 0; (await gateway(`/boards/${SELF}`)).status !== 200; i++) {
    assert.ok(i < 300, `the board ${SELF} was never registered`);
    await new Promise((r) => setTimeout(r, 200));
  }
  browser = await launched(chromium);
  page = await browser.newPage({ viewport: { width: 1200, height: 800 }, locale: "fr-FR" });   // the door speaks the browser's language (ADR 0082, D3 amended)
  // The browser's own full screen resizes a headless window to a screen of its own and then refuses to be resized, for every test after: the viewer's full screen is
  // played here without it (the CSS alone, as on an iPhone, where Escape is the frame's); its calls to the API are proven by the unit tests, which simulate it.
  await page.addInitScript(() => { Element.prototype.requestFullscreen = () => Promise.reject(new Error("no browser full screen in the e2e")); });
  if (PART > 1) await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);   // the first part signs in by the door, which it tests
  errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  // A failed resource says its address, so that an error in the console is traced to the request that caused it.
  page.on("console", (m) => m.type() === "error" && errors.push((m.location().url ? `${m.text()} (${m.location().url})` : m.text()) + (/Hydration/.test(m.text()) ? ` [during: ${running}]` : "")));
}, { timeout: 600_000 });   // the first `debussy start` builds the console

// A hydration mismatch says which test was running (the page's own timing is not touched). The motion is put back before each test: one that fails leaves what it asked of the page.
// The page goes from test to test, and the browser clears what the earlier ones left when it sees fit: asked to every fourth test, a part weighs 190 MB less at its peak.
let begun = 0;
beforeEach(async (t) => { running = t.name; if (begun++ % 4 === 0) await page.requestGC(); await page.emulateMedia({ reducedMotion: null }); });

// What the run leaves is put away when it ends and when it is killed (`onKilled`: `after` does not run then); once, whichever comes first.
let tidying;
const teardown = () => (tidying ??= (async () => {
  await browser?.close();
  for (const c of consoles) c.stop();
  for (const p of procs) if (p.exitCode === null) p.kill("SIGINT");   // Ctrl-C: the start command stops what it started
  // `debussy stop`, in the e2e's environment, for what the Ctrl-C did not reach: bounded to 3 s, the supervisor's grace being 5 s
  if (env) spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env, timeout: 3000, stdio: "ignore" });
  await ended(procs);
  // E2E_KEEP=1 keeps the instance's folders, to read the gateway's log and the runs' after a failure
  if (process.env.E2E_KEEP) console.log(`kept: ${tmp} ${aside}`);
  else for (const dir of [tmp, aside]) if (dir) await putAway(dir);
})());
onKilled(teardown);
after(teardown);

// The server draws `/` as it draws the other pages, unless the console has just started or its gateway does not answer: then the browser draws it, behind the curtain
// (server/utils/warm.ts). A test of that cold start has a console of its own, on the same build, beside the instance's.
const consoles = [];
const ownConsole = async (gatewayUrl) => { const own = await consoleOf(gatewayUrl); consoles.push(own); return own.url; };
/** A console that has just started: the first `/` asked of it is a cold start's, the next ones may not be. */
const justStarted = () => ownConsole(`http://127.0.0.1:${GATEWAY}`);
let silent;
/** A console whose gateway does not answer: each `/` is a cold start's. */
const unanswered = () => (silent ??= ownConsole("http://127.0.0.1:9"));

const unfold = async () => { await page.locator("[data-test=preamble] summary").first().click(); };   // what a start told before the text is folded above it
const said = (text) => page.locator("[data-test=chat]").getByText(text);
/** A run held at work until the test releases it (`[tenu:<path>]`, fake-claude.py), whatever the machine's pace: `words` stand in what it is told. */
const heldRun = (name) => { const gate = join(tmp, `tenue-${name}`); return { words: `[tenu:${gate}]`, release: () => writeFileSync(gate, "") }; };
/** Wait for the page of the session named `name`: its link follows its id, never its name (sessionPath), and it is read by its name. */
async function atSession(name) {
  let session;
  for (let i = 0; i < 600 && !session; i++) {   // the session may be started a moment after the click that asks for it
    session = (await (await gateway(`/sessions/${name}`)).json()).session;
    if (!session) await new Promise((r) => setTimeout(r, 100));
  }
  await page.waitForURL(`**/observability/sessions/${session.id}`);
  return session.id;
}
/** The session « demo », which the first part creates from the page: made here for the tests of another part that write in a conversation. */
const demoSession = async () => {
  if ((await gateway("/sessions/demo")).status !== 404) return;
  assert.ok((await gateway("/sessions", { method: "POST", headers: json, body: JSON.stringify({ name: "demo", text: "bonjour", start: { cwd: tmp } }) })).ok);
};
const keys = (...ks) => pressed(page, ...ks);
// The row of the session named `name`: by its link, whole. Never by a substring of the row, which a sub-session's « sous-session de demo » would match too.
const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
// The Compte page opens empty on a new instance: a test of a provider's section adds it first, if the instance has not yet (the ledger keeps it).
async function addProvider(harness) {
  const section = page.locator(`[data-test=provider-region][data-provider=${harness}]`);
  await page.locator("[data-test=provider-region], [data-test=providers-empty], [data-test=providers-adder]").first().waitFor();
  if (!(await section.count())) {
    await page.click("[data-test=provider-add]");
    await page.click(`[data-test=provider-pick-${harness}]`);
  }
  await section.locator("[data-test=provider-foot]").waitFor();   // drawn once the account is read: until then the section says « … »
}
/** Wait until what moves has stopped: the next frame drawn, then every animation and transition that ends (the curtain's scene loops) ended. */
const atRest = () => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
  .then(() => Promise.all(document.getAnimations().filter((a) => a.effect?.getComputedTiming().endTime !== Infinity).map((a) => a.finished.catch(() => undefined)))));
// A card's views, in the bar of the artifacts. `goTab` clicks a tool as the Director clicks it, and fails when the tool is not there: a tab that vanishes by regression is not made up for by the address.
const goTab = async (tab) => {
  await page.locator(`[data-test=card-artifact-bar] [data-test=card-tab-${tab}]`).click();
  await page.locator(`[data-test=card-tab-${tab}][aria-selected=true]`).waitFor({ state: "attached" });
};
// A piece has no tab (the rail lists them), so the address opens it. That is said here, not hidden in `goTab`, which is for the bar's tools.
const openPiece = async (tab) => { const u = new URL(page.url()); u.searchParams.set("vue", tab); await page.goto(u.toString()); await hydrated(); };
const openDiff = async () => { const u = new URL(page.url()); u.searchParams.set("vue", "diff"); await page.goto(u.toString()); await hydrated(); };
const row = (name) => page.locator("[data-test=session-row]").filter({ has: page.getByRole("link", { name, exact: true }) });
const choose = (r) => r.click({ position: { x: 4, y: 4 } });
const tab = (label) => page.locator("[data-test=session-tab] button", { hasText: label });
// A section of a card's rail, opened when it is folded (Réglages, Sessions and Demandes start folded); the rail first, when the page folded it
// for room (a board whose columns need the width, AppPage's `needs`).
// A card on an artifact is in focus: its rail is a gutter there. What the rail shows (its buffer, its agents) is read once the Director unfolds it, as he does.
const unfoldRail = async () => {
  await hydrated();
  const fold = page.locator("[data-test=aside-fold]");
  await fold.waitFor();
  if ((await fold.getAttribute("aria-expanded")) === "false") await fold.click();
  await page.locator("[data-test=aside-fold][aria-expanded=true]").waitFor();
};
const openFold = async (title) => {
  await hydrated();
  const head = page.locator(".fold__head", { hasText: title }).first();
  await head.waitFor({ state: "attached" });   // the page that holds the section is there: the rail is its own, not that of the page left
  const folded = page.locator("[data-test=aside-fold][aria-expanded=false]");
  if (await folded.count()) {   // below 1100 px there is no such button
    await folded.click();
    await page.locator("[data-test=aside-fold][aria-expanded=true]").waitFor();
  }
  if ((await head.getAttribute("aria-expanded")) === "false") await head.click();
};

/** The ids the system emitted, as the CLI lists them: the boards and the agents of the instance, those of a word (a file of the former ids) apart. */
const emittedIds = () => {
  const emitted = /^[a-hjkmnp-tv-z][0-9a-hjkmnp-tv-z]{5}$/;
  const boards = JSON.parse(debussy("board", "list", "--json").stdout).boards.map((b) => b.id);
  const agents = JSON.parse(debussy("agent", "list", "--json").stdout).agents.map((a) => a.id);
  return [...new Set([...boards, ...agents])].filter((id) => emitted.test(id));
};
/** The page open at `path` reads none of the `ids` (ADR 0076). */
const readsNoId = async (path, ids) => {
  // The text a person reads, the sessions' and assignments' labels included.
  const seen = await page.evaluate(() => {
    const body = document.body.cloneNode(true);
    body.querySelectorAll("script, style").forEach((e) => e.remove());   // the page's payload is data, not text
    // An agent's brief, the system instructions of a run or the first message that opens with a Markdown title, is where it reads the
    // addresses it is given (`board show --id …`): it is written for it, and the guard reads what is written for the Director.
    body.querySelectorAll("[data-test=preamble]").forEach((e) => e.remove());
    body.querySelectorAll("[data-test=board-editor]").forEach((e) => e.remove());   // the board's file in its editor: the text the Director edits, which writes the ids its `recruits` take (the guard reads what the console says, not the file)
    body.querySelectorAll("[data-test=bubble]").forEach((e) => { if (/^(Réponse à : )?## /.test(e.textContent)) e.remove(); });
    body.querySelectorAll("[data-test=thread-said], [data-test=work]").forEach((e) => e.remove());   // what an agent last said, drawn above the reply, and what it says as it works: its words, not the console's (the fake claude repeats the brief it was given, which names the board)
    const said = [...body.querySelectorAll("[title], [aria-label]")].map((e) => `${e.getAttribute("title") ?? ""} ${e.getAttribute("aria-label") ?? ""}`)
      .filter((t) => !/Copier l'identifiant|\.toml/.test(t))   // tooltips and names for readers, but the addresses that say they are: the copy button, a file's path
      .map((t) => t.replace(/\S*\/runtime\/boards\/\S+/g, ""));   // and the path of the folder a conversation on a board runs in: it alone, the rest of what says it is read
    return `${document.title} ${body.textContent} ${said.join(" ")}`;   // the tab of the browser too
  });
  for (const id of ids) {
    const at = new RegExp(`(^|[^0-9a-z])${id}([^0-9a-z]|$)`).exec(seen);
    assert.ok(!at, `${path} shows the id ${id}: « ${at && seen.slice(Math.max(0, at.index - 400), at.index + 120).replace(/\s+/g, " ")} »`);
  }
};
/** What part `n` ends on, but the last, which holds the guards of the file, « no error reached the browser's console » and « the console shows no emitted id » (a test after them is read by
 *  neither): its own errors, and the pages that list what its tests left. */
const closing = (n) => test(`part ${n} left no error in the browser's console, and no emitted id on the pages that list what it made`, EACH, async () => {
  assert.deepEqual(errors.splice(0), []);
  const ids = emittedIds();
  for (const path of ["/", "/agents", "/instance", "/observability/sessions?size=50", "/observability/assignments?size=100", "/observability/queue", "/observability/network"]) {   // as many as a page lists, not the latest alone
    await page.goto(`${BASE}${path}`);
    await hydrated();
    await page.waitForLoadState("networkidle");
    await readsNoId(path, ids);
  }
});

test("`debussy start` created the ledger in the runtime folder", EACH, () => {
  assert.ok(existsSync(join(tmp, "runtime", "debussy.sqlite")));
});

test("the console opens to the Director's login: its door gives the browser a session of a day", EACH, async () => {
  for (const url of [`http://127.0.0.1:${GATEWAY}/sessions`, `${BASE}/api/sessions`]) assert.equal((await fetch(url)).status, 401, url);
  await page.goto(`${BASE}/observability/sessions`);
  await page.waitForURL(/\/login\?then=(%2F|\/)observability(%2F|\/)sessions$/);
  await page.locator("[data-test=director-door]").waitFor();
  assert.equal(await page.locator("#rail").count(), 0);   // outside the shell: its header and sidebar would read the gateway
  await hydrated();
  await page.fill("[data-test=director-login]", "jc");
  await page.fill("[data-test=director-password]", "un mot de passe");
  await page.click("[data-test=director-give]");
  await page.waitForURL((u) => u.pathname === "/observability/sessions");
  const kept = (await page.context().cookies()).find((c) => c.httpOnly && c.name.startsWith("debussy-"));
  assert.ok(kept && kept.value !== "un mot de passe", "the browser keeps a session, not the password, in a cookie no script reads");
  assert.ok(Math.abs(kept.expires - (Date.now() / 1000 + 24 * 3600)) < 120, "for a day");
});

test("the door is served on the curtain's scene: the first bytes carry both, and no shell", EACH, async () => {
  const html = await (await fetch(`${BASE}/login?then=%2Fobservability%2Fsessions`)).text();
  assert.match(html, /data-test="curtain"/);
  assert.match(html, /data-test="director-door"/);
  assert.doesNotMatch(html, /id="rail"/);
});

test("413:C7, 651:C9 the door asks the Director's login, and the key founds nothing once one exists", EACH, async () => {
  const keyRefused = await fetch(`${BASE}/api/director/found`, { method: "POST", headers: json, body: JSON.stringify({ key, login: "bob", password: "un mot de passe" }) });
  assert.deepEqual([keyRefused.status, (await keyRefused.json()).code], [409, "EXISTS"]);
  const before = errors.length;
  await forgetTheSession();
  await page.goto(`${BASE}/observability/sessions`);
  await page.waitForURL(/\/login\?then=(%2F|\/)observability(%2F|\/)sessions$/);
  await hydrated();
  await page.locator("[data-test=director-login]").waitFor();
  assert.equal(await page.locator("[data-test=found-key]").count(), 0);
  const posts = [];
  const onRequest = (r) => r.method() === "POST" && r.url().endsWith("/api/director") && posts.push(r.url());
  page.on("request", onRequest);
  await page.fill("[data-test=director-login]", "jc");
  await page.click("[data-test=director-give]");
  assert.equal(await page.evaluate(() => document.activeElement?.getAttribute("data-test")), "director-password");
  await page.locator("[role=alert]", { hasText: "Saisissez votre mot de passe." }).waitFor();
  assert.equal(posts.length, 0);
  await page.fill("[data-test=director-password]", "pas le bon");
  await page.click("[data-test=director-give]");
  await page.locator("[role=alert]", { hasText: "Identifiant ou mot de passe incorrect." }).waitFor();
  page.off("request", onRequest);
  assert.equal(posts.length, 1);
  assert.equal(await page.locator("[data-test=curtain-hub]").count(), 0, "a refused password opens no lake");
  assert.equal(await page.evaluate(() => document.activeElement?.getAttribute("data-test")), "director-password");
  assert.equal(await page.inputValue("[data-test=director-login]"), "jc");
  await page.fill("[data-test=director-password]", "un mot de passe");
  await page.click("[data-test=director-give]");
  await page.waitForURL(/\/observability\/sessions$/);
  await page.getByText("Aucune session.").waitFor();
  errors.splice(before).forEach((e) => assert.match(e, /401/));
});

test("651:C3 an invitation: the Director chooses their password at /welcome, and the console opens under their login, name and image", EACH, async () => {
  // `debussy director invite` needs the hub's terminal (3 without one): the same verb, through the domain
  const invited = python("from debussy.kernel.settings import Settings; print(Settings.from_env().directors.invite('bob', 'Bob'))");
  assert.equal(invited.status, 0, invited.stderr);
  const secret = invited.stdout.trim();
  const context = await browser.newContext();
  const visit = await context.newPage();
  await visit.goto(`${BASE}/welcome#${secret}`);
  await visit.locator("[data-test=director-welcome]").waitFor();
  await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);   // typed before hydration, the form would be drawn again empty
  await visit.fill("[data-test=welcome-password]", "le mot de passe de bob");
  await visit.fill("[data-test=welcome-again]", "le mot de passe de bob");
  await visit.click("[data-test=welcome-give]");
  await visit.locator("[data-test=director-who]", { hasText: "Bob" }).waitFor();
  await visit.locator("[data-test=hub-resume]").waitFor();
  await visit.keyboard.press("Escape");
  await visit.locator("[data-test=curtain-hub]").waitFor({ state: "detached" });
  await visit.locator("h1.page-title", { hasText: "Accueil" }).waitFor();
  const again = await fetch(`${BASE}/api/director/welcome`, { method: "POST", headers: json, body: JSON.stringify({ secret, password: "le mot de passe de bob" }) });
  assert.equal(again.status, 401);
  await context.close();
  // bob goes: with jc alone active, the terminal's `debussy` signs as jc, as the tests after this one expect (cli/common.py)
  const revoked = python("from debussy.kernel.settings import Settings; Settings.from_env().directors.revoke('bob')");
  assert.equal(revoked.status, 0, revoked.stderr);
});

test("449:C1 the Logins region lists the logins as the terminal does, and the console says the browser is at the hub", EACH, async () => {
  const listed = python("import json; from debussy.kernel.settings import Settings; print(json.dumps([[x.login, x.name, x.state] for x in Settings.from_env().directors.logins()]))");
  assert.equal(listed.status, 0, listed.stderr);
  const terminal = JSON.parse(listed.stdout);
  assert.ok(terminal.some(([login, , state]) => login === "jc" && state === "active"));
  // The server's own rendering carries the fact: at the hub, the page is drawn with the region and without its « hors siège » notice.
  const html = await (await fetch(`${BASE}/instance`, { headers: { cookie } })).text();
  assert.match(html, /data-test="logins"/);
  assert.doesNotMatch(html, /data-test="logins-away"/);
  // A browser cannot say it is at the hub: the console overwrites the header, so a raw request from the loopback that says 0 is still at the hub.
  const forged = await (await fetch(`${BASE}/api/director/logins`, { headers: { cookie, "x-debussy-at-hub": "0" } })).json();
  assert.equal(forged.manages, true);
  assert.deepEqual(forged.logins.map((x) => [x.login, x.name, x.state]), terminal);
  assert.equal(forged.you, "jc");
  const [badge, ...value] = cookie.split("=");
  await page.context().addCookies([{ name: badge, value: value.join("="), url: BASE, httpOnly: true }]);   // the badge, for a browser that has none (run alone)
  await page.goto(`${BASE}/instance`);
  await page.locator("[data-test=logins]").waitFor();
  assert.deepEqual(await page.locator("[data-test^=logins-row-]").evaluateAll((rows) => rows.map((r) => r.getAttribute("data-test").slice("logins-row-".length))), terminal.map(([login]) => login));
  assert.equal(await page.locator("[data-test=logins-away]").count(), 0);
});

test("449:C2 the Logins region invites erin; her link, opened in another browser, chooses her password once", EACH, async () => {
  const [badge, ...value] = cookie.split("=");
  await page.context().addCookies([{ name: badge, value: value.join("="), url: BASE, httpOnly: true }]);
  await page.goto(`${BASE}/instance`);
  await page.locator("[data-test=logins]").waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.fill("[data-test=invite-login]", "erin");
  await page.fill("[data-test=invite-name]", "Erin");
  await page.click("[data-test=invite-submit]");
  const link = await page.locator("[data-test=invite-link]").inputValue();
  assert.match(link, new RegExp(`^${BASE}/welcome#[\\w-]{40,}$`));
  await page.locator("[data-test=logins-row-erin]", { hasText: "Invité" }).waitFor();
  const context = await browser.newContext();
  const visit = await context.newPage();
  await visit.goto(link);
  await visit.locator("[data-test=director-welcome]").waitFor();
  await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await visit.fill("[data-test=welcome-password]", "le mot de passe d'erin");
  await visit.fill("[data-test=welcome-again]", "le mot de passe d'erin");
  await visit.click("[data-test=welcome-give]");
  await visit.locator("[data-test=director-who]", { hasText: "Erin" }).waitFor();
  const secret = link.split("#")[1];
  const again = await fetch(`${BASE}/api/director/welcome`, { method: "POST", headers: json, body: JSON.stringify({ secret, password: "le mot de passe d'erin" }) });
  assert.equal(again.status, 401);
  await context.close();
  // erin goes: with jc alone active, the terminal's `debussy` signs as jc, as the tests after this one expect (cli/common.py)
  const revoked = python("from debussy.kernel.settings import Settings; Settings.from_env().directors.revoke('erin')");
  assert.equal(revoked.status, 0, revoked.stderr);
});

test("449:C3/C4 the Logins region revokes carl, whose next request leads back to the door; jc, the only active login, is refused", EACH, async () => {
  const py = (code) => {
    const r = python(`from debussy.kernel.settings import Settings; d = Settings.from_env().directors; ${code}`);
    assert.equal(r.status, 0, r.stderr);
    return r.stdout.trim();
  };
  const secret = py("print(d.invite('carl', 'Carl'))");
  const welcomed = await fetch(`${BASE}/api/director/welcome`, { method: "POST", headers: json, body: JSON.stringify({ secret, password: "le mot de passe de carl" }) });
  assert.equal(welcomed.status, 204);
  const carl = welcomed.headers.getSetCookie()[0].split(";")[0];
  assert.equal((await fetch(`${BASE}/api/director`, { headers: { cookie: carl } })).status, 200);
  const [badge, ...value] = cookie.split("=");
  await page.context().addCookies([{ name: badge, value: value.join("="), url: BASE, httpOnly: true }]);
  await page.goto(`${BASE}/instance`);
  await page.locator("[data-test=logins]").waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  // jc is not the only active login while carl is: revoking carl asks first, then closes his badges
  await page.click("[data-test=logins-row-carl] [data-test=logins-revoke]");
  await page.locator("[data-test=logins-confirm]").waitFor();
  await page.click("[data-test=logins-confirm-yes]");
  await page.locator("[data-test=logins-row-carl][data-state=revoked]").waitFor();
  assert.equal((await fetch(`${BASE}/api/sessions`, { headers: { cookie: carl } })).status, 401, "carl's badge is refused at the next request");
  const context = await browser.newContext();
  await context.addCookies([{ name: carl.split("=")[0], value: carl.split("=").slice(1).join("="), url: BASE, httpOnly: true }]);
  const visit = await context.newPage();
  await visit.goto(`${BASE}/instance`);
  await visit.locator("[data-test=director-door]").waitFor();
  await context.close();
  assert.deepEqual(JSON.parse(py("import json; print(json.dumps([x.state for x in d.logins() if x.login == 'carl']))")), ["revoked"]);
  await page.click("[data-test=logins-row-jc] [data-test=logins-revoke]");
  await page.locator("[data-test=logins-last]").waitFor();
  assert.equal(await page.locator("[data-test=logins-confirm-yes]").count(), 0);
  assert.equal(py("print([x.state for x in d.logins() if x.login == 'jc'][0])"), "active");
  assert.equal((await fetch(`${BASE}/api/director`, { headers: { cookie } })).status, 200);
});

// What a browser forbids a page to write (`Host`, `Origin`), said by a raw request to the console as served (ADR 0107 D7): the check runs
// before the relay to the gateway, so /api answers 403 and the gateway never sees the request.
const rawGet = (path, headers) => new Promise((resolve, reject) => {
  http.get({ host: "127.0.0.1", port: CONSOLE, path, headers }, (res) => { res.resume(); res.on("end", () => resolve(res.statusCode)); }).on("error", reject);
});

test("the console refuses a foreign Host or Origin on /api before it relays it", EACH, async () => {
  const host = `127.0.0.1:${CONSOLE}`;
  assert.equal(await rawGet("/api/director", { Host: host }), 200, "its own Host, no Origin: relayed");
  assert.equal(await rawGet("/api/director", { Host: host, Origin: `http://${host}` }), 200, "its own Origin: relayed");
  assert.equal(await rawGet("/api/director", { Host: "evil.example" }), 403, "a foreign Host");
  assert.equal(await rawGet("/api/director", { Host: host, Origin: "http://evil.example" }), 403, "a foreign Origin");
  assert.equal(await rawGet("/api/director", { Host: host, Origin: `http://127.0.0.1:${CONSOLE + 1}` }), 403, "a card's server, another port");
  assert.equal(await rawGet("/login", { Host: "evil.example" }), 403, "and a page");
});

/** The headers the console answers a raw request with: what it sends on the wire, before a client decodes it. */
const rawHeaders = (path, headers) => new Promise((resolve, reject) => {
  http.get({ host: "127.0.0.1", port: CONSOLE, path, headers }, (res) => { res.resume(); res.on("end", () => resolve(res.headers)); }).on("error", reject);
});

test("the console's assets travel compressed as the browser accepts, and are kept for good", EACH, async () => {
  const html = await (await fetch(`${BASE}/`)).text();
  const assets = [html.match(/href="(\/_nuxt\/entry\.[^"]+\.css)"/)[1], html.match(/import\("(\/_nuxt\/[^"]+\.js)"\)/)[1]];   // its script, which starts once the page is painted
  for (const asset of assets) {
    for (const [accepted, encoding] of [["gzip, deflate, br", "br"], ["gzip", "gzip"], ["identity", undefined]]) {
      const answer = await rawHeaders(asset, { "accept-encoding": accepted });
      assert.equal(answer["content-encoding"], encoding, `${asset}, accepting ${accepted}`);
      assert.match(answer["vary"] ?? "", /accept-encoding/i, `${asset}: a cache keeps one answer per encoding`);
      assert.match(answer["cache-control"], /immutable/, `${asset}: its name changes with its content`);
    }
  }
});

test("the console's build writes no source map of its server, which nothing reads", EACH, () => {
  assert.deepEqual(globSync("server/index.mjs*", { cwd: join(consoleDir, ".output") }), ["server/index.mjs"]);
});

test("at the hub, a page and the relay of /api travel as they were written: the loopback gains nothing by compressing them", EACH, async () => {
  for (const path of ["/login", "/api/director"]) assert.equal((await rawHeaders(path, { "accept-encoding": "gzip, deflate, br" }))["content-encoding"], undefined, path);
});

test("the console's faces cover what French and English write, and no other script", EACH, async () => {
  const html = await (await fetch(`${BASE}/`)).text();
  const css = await (await fetch(`${BASE}${html.match(/href="(\/_nuxt\/entry\.[^"]+\.css)"/)[1]}`)).text();
  // A face's `unicode-range`, as [first, last] code points (`U+??` is U+00-FF; a range has no `?` but there).
  const ranges = [...css.matchAll(/@font-face\s*\{[^}]*unicode-range:\s*([^;}]+)/g)].map(([, r]) => r.split(",").map((u) => {
    const [first, last = first] = u.trim().slice(2).split("-");
    return [parseInt(first.replaceAll("?", "0"), 16), parseInt(last.replaceAll("?", "F"), 16)];
  }));
  assert.ok(ranges.length, "the console declares its faces");
  const covered = (char) => ranges.some((face) => face.some(([a, b]) => a <= char.codePointAt(0) && char.codePointAt(0) <= b));
  for (const char of "aéœ«’€łŒ") assert.ok(covered(char), `${char} is drawn in the console's faces`);
  for (const char of "ЖΩạ") assert.ok(!covered(char), `no face is declared for ${char}: a script the console never writes`);
});

test("the catalogue a browser reads is kept for a year: its address changes with its content", EACH, async () => {
  const context = await browser.newContext();
  const visit = await context.newPage();
  const cold = await justStarted();
  const [catalogue] = await Promise.all([
    visit.waitForResponse((r) => /^\/_i18n\/\w+\/\w+\/messages\.json$/.test(new URL(r.url()).pathname)),
    visit.goto(cold),   // drawn in the browser: it asks for its catalogue
  ]);
  assert.match(catalogue.headers()["cache-control"], /\bmax-age=31536000\b/);
  await context.close();
  // At the address of another build, the catalogue is not kept there: the browser is sent to this build's.
  const own = new URL(catalogue.url()).pathname;
  const other = await fetch(`${BASE}${own.replace(/^\/_i18n\/\w+\//, "/_i18n/deadbeef/")}`, { headers: { cookie }, redirect: "manual" });
  assert.equal(other.status, 307);
  assert.equal(other.headers.get("location"), own);
  assert.match(other.headers.get("cache-control"), /\bno-store\b/);
});

test("a page fetches no page it only links to, until the pointer comes to the link", EACH, async () => {
  assert.doesNotMatch(await (await fetch(`${BASE}/agents`, { headers: { cookie } })).text(), /rel="prefetch"/, "the first bytes prefetch nothing");
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await context.addCookies([{ name: cookie.split("=")[0], value: cookie.split("=").slice(1).join("="), url: BASE, httpOnly: true }]);
  const visit = await context.newPage();
  // The routes whose page the browser fetched, but the one shown (already loaded: no import left): a route's loader names its page's chunk
  // first, whatever the shape the bundler gives the import around it. Were none named, the hover below would find none: red, never green.
  const fetched = () => visit.evaluate(() => {
    const files = new Set(performance.getEntriesByType("resource").map((e) => new URL(e.name).pathname.split("/").pop()));
    return window.useNuxtApp().$router.getRoutes().filter((r) => files.has(String(r.components?.default).match(/[\w-]+\.js\b/)?.[0])).map((r) => r.path);
  });
  await visit.goto(`${BASE}/agents`);
  await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await visit.waitForLoadState("networkidle");
  assert.deepEqual(await fetched(), [], "the sidebar links to every page, and none was fetched");
  await visit.hover("[data-test=nav-plan]");
  for (let i = 0; i < 600 && !(await fetched()).includes("/plan"); i++) await visit.waitForTimeout(100);
  assert.deepEqual(await fetched(), ["/plan"], "the page under the pointer is fetched before the click");
  await context.close();
});

test("the door with no gateway behind it: the scene says it does not answer, never a form, and « Réessayer » opens the door once it does", EACH, async () => {
  const context = await browser.newContext();
  const visit = await context.newPage();
  const refuse = (route) => route.abort("connectionrefused");
  await visit.route("**/api/director", refuse);
  await visit.goto(await justStarted());   // drawn in the browser, which cannot ask whether it has a session: the page draws itself
  await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await visit.evaluate(() => window.useNuxtApp().$router.push("/login?then=%2Fobservability%2Fsessions"));   // the door was never read here: the browser asks, and no one answers
  await visit.locator("[data-test=curtain-failed]").waitFor();
  assert.equal(await visit.locator("[data-test=director-door]").count(), 0, "no form that cannot succeed");
  assert.equal(await visit.locator("[data-test=found-key]").count(), 0, "and not the founding's key field either");
  await visit.unroute("**/api/director", refuse);
  await visit.click("[data-test=curtain-retry]");
  await visit.locator("[data-test=director-door]").waitFor();
  assert.equal(await visit.locator("[data-test=curtain-failed]").count(), 0);
  assert.equal(await visit.locator("[data-test=director-login]").count(), 1, "the login is asked, as the gateway said");
  await context.close();
});

// Frame by frame, from the moment it is called: is the scene there, is the page asked for there (its title)? Neither at once would be a bare page.
const watchFrames = (target) => target.addInitScript(() => {
  window.__frames = [];
  window.__risen = false;   // heard from the first byte: a moon may be up before the page listens
  addEventListener("animationend", (e) => { window.__risen ||= e.animationName === "curtain-rise"; });
  window.__rising = () => [...document.querySelectorAll("[data-test=curtain] .curtain__layer--rise")].some((e) => e.getAnimations().some((a) => a.playState === "running"));
  window.__watch = () => {
    const scene = !!document.querySelector("[data-test=curtain]"), title = !!document.querySelector("h1.page-title");
    window.__frames.push({ scene, title, rising: window.__rising() });
    requestAnimationFrame(window.__watch);
  };
});

// The instance's scene: a file of its repository, named by `[instance] curtain`, read at each ask; the browser keeps what it read.
const SCENE_FILE = 'curtain.svg';
const sceneOf = (role) => `<svg class="curtain__layer" viewBox="0 0 480 300" style="--sk-x:0;--sk-y:0;--sk-w:480;--sk-h:300" aria-hidden="true"><path class="curtain__${role}" d="M1 1h4"/></svg>\n`;
async function withScene(text, body) {
  const file = join(instance, "debussy.toml");
  const written = readFileSync(file, "utf8");
  writeFileSync(join(instance, SCENE_FILE), text);
  writeFileSync(file, written.replace('version = "0.3.0"', `version = "0.3.0"\ncurtain = "${SCENE_FILE}"`));
  try { await body(); } finally { writeFileSync(file, written); rmSync(join(instance, SCENE_FILE), { force: true }); }
}
/** The page loaded, then the server cut: reads fail until the curtain stands. */
async function loadThenCut(visit) {
  await visit.goto(`${BASE}/observability/sessions`);
  await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await visit.waitForFunction(() => localStorage.getItem("debussy-curtain-kept"));
  await answered(visit);
  await visit.route("**/api/**", (route) => route.abort("connectionrefused"));
  await visit.evaluate(() => window.useNuxtApp().$router.push("/observability/sessions?cut=1"));
  await visit.locator("[data-test=curtain] .curtain__world").waitFor();
}

test("the waiting screen draws the instance's scene when the server is cut, the file read again at each load, the lake when it is refused", EACH, async () => {
  await withScene(sceneOf("moon"), async () => {
    const { context, page: visit } = await visitor();
    try {
      await loadThenCut(visit);
      assert.equal(await visit.locator(".curtain__world .curtain__moon").count(), 1, "the instance's scene");
      assert.equal(await visit.locator(".curtain__world .curtain__haze").count(), 0, "not the lake");
      await visit.unroute("**/api/**");
      writeFileSync(join(instance, SCENE_FILE), sceneOf("star"));
      await visit.reload();
      await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      await visit.waitForFunction(() => (localStorage.getItem("debussy-curtain-kept") ?? "").includes("curtain__star"));
      await loadThenCut(visit);
      assert.equal(await visit.locator(".curtain__world .curtain__star").count(), 1, "the new scene");
      await visit.unroute("**/api/**");
      writeFileSync(join(instance, SCENE_FILE), '<script>alert(1)</script>\n');
      await visit.reload();
      await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      await visit.waitForFunction(() => JSON.parse(localStorage.getItem("debussy-curtain-kept") ?? "{}").scene === null);
      await loadThenCut(visit);
      assert.equal(await visit.locator(".curtain__world .curtain__haze").count() > 0, true, "the lake");
    } finally { await context.close(); }
  });
});

test("the waiting screen names the instance and the Debussy that runs it, in the reader's language", EACH, async () => {
  const { context, page: visit } = await visitor();
  try {
    await loadThenCut(visit);
    const cartouche = visit.locator("[data-test=curtain] .curtain__cartouche").first();
    assert.equal(await visit.locator("[data-test=curtain] [role=status]").first().textContent(), "Démo redémarre…");
    assert.equal(await cartouche.locator(".curtain__name").first().textContent(), "Démo", "an accent is not in the pixel font: the text fallback");
    assert.match(await cartouche.locator(".curtain__by").first().textContent(), /propulsé par Debussy v\S+/);
    await visit.unroute("**/api/**");
    await context.addCookies([{ name: "debussy-lang-demo", value: "en", url: BASE }]);
    await visit.reload();
    await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await visit.waitForFunction(() => JSON.parse(localStorage.getItem("debussy-curtain-kept") ?? "{}").language === "en");
    await loadThenCut(visit);
    assert.equal(await visit.locator("[data-test=curtain] [role=status]").first().textContent(), "Démo is restarting…");
    assert.match(await visit.locator("[data-test=curtain] .curtain__by").first().textContent(), /powered by Debussy v\S+/);
  } finally { await context.close(); }
});

// The waiting screen's mode: Animated, Still, Bare, the reader's, kept by the browser alone.
const chooseCurtain = async (page, name) => {
  if (!(await page.locator("[data-test=appearance-curtain]").isVisible())) await page.locator("#rail [data-test=appearance]").click();
  await page.locator("[data-test=appearance-curtain]").getByRole("button", { name }).click();
  await page.keyboard.press("Escape");
};

test("Still survives a reload and applies to the curtain; another browser stays Animated", EACH, async () => {
  const { context, page: visit } = await visitor();
  const other = await visitor();
  try {
    await visit.goto(`${BASE}/observability/sessions`);
    await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await chooseCurtain(visit, "Fixe");
    await visit.reload();
    assert.equal(await visit.locator("html").getAttribute("data-curtain"), "still");
    await loadThenCut(visit);
    assert.equal(await visit.locator("[data-test=curtain] .curtain__layer--rise").first().evaluate((e) => getComputedStyle(e).animationName), "none", "nothing moves");
    await other.page.goto(`${BASE}/observability/sessions`);
    assert.equal(await other.page.locator("html").getAttribute("data-curtain"), "animated");
  } finally { await context.close(); await other.context.close(); }
});

test("Bare, with the server cut, shows the cartouche and « Réessayer » without the world", EACH, async () => {
  const { context, page: visit } = await visitor();
  try {
    await visit.clock.install();   // time runs; it is moved on below, past the 3 minutes after which the wait turns into a failure
    await visit.goto(`${BASE}/observability/sessions`);
    await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await chooseCurtain(visit, "Sans décor");
    await visit.reload();
    await answered(visit);
    await visit.route("**/api/**", (route) => route.abort("connectionrefused"));
    await visit.evaluate(() => window.useNuxtApp().$router.push("/observability/sessions?cut=1"));
    await visit.locator("[data-test=curtain] [role=status]").first().waitFor();
    await visit.clock.fastForward(181_000);   // « Réessayer » is the failure's, not the wait's
    await visit.locator("[data-test=curtain-failed]").waitFor();
    assert.equal(await visit.locator("[data-test=curtain] .curtain__world").first().isVisible(), false, "no world");
    assert.equal(await visit.locator("[data-test=curtain-failed]").isVisible(), true, "the cartouche stays");
    assert.equal(await visit.locator("[data-test=curtain-failed] [data-test=curtain-retry]").isVisible(), true, "Réessayer is offered");
  } finally { await context.close(); }
});

test("the door in a browser that never signed in shows the lake", EACH, async () => {
  await withScene(sceneOf("moon"), async () => {
    const { context, page: fresh } = await visitor({ login: false });
    try {
      await fresh.goto(`${BASE}/login`);
      await fresh.locator("[data-test=director-door]").waitFor();
      await fresh.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      assert.equal(await fresh.locator('.curtain__world path[d="M1 1h4"]').count(), 0, "not the instance's scene");
      assert.equal(await fresh.locator(".curtain__world .curtain__haze").count() > 0, true);
      assert.equal((await fetch(`http://127.0.0.1:${GATEWAY}/instance/curtain`)).status, 401, "the route is behind the door");
    } finally { await context.close(); }
  });
});

test("the door's player, a page of Spotify, is refused at once to the e2e's browser: it reaches this machine alone", EACH, async () => {
  const { context, page: fresh } = await visitor({ login: false });
  try {
    const refused = fresh.waitForEvent("requestfailed", (r) => r.url().startsWith("https://open.spotify.com/"));
    await fresh.goto(`${BASE}/login`);
    assert.equal((await refused).failure().errorText, "net::ERR_PROXY_CONNECTION_FAILED");
  } finally { await context.close(); }
});

test("651:C6 the door gives way to the lake over the page asked for: the scene fades over it, no frame is bare, the moon does not rise again, and the scene ends detached", EACH, async () => {
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  const door = await context.newPage();
  try {
    await watchFrames(door);
    await door.goto(`${BASE}/login?then=%2Fobservability%2Fsessions`);
    await door.locator("[data-test=director-door]").waitFor();
    await door.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await door.waitForFunction(() => window.__risen && !window.__rising());   // the door's moon is up
    await door.fill("[data-test=director-login]", "jc");
    await door.fill("[data-test=director-password]", "un mot de passe");
    await door.evaluate(() => { window.__frames = []; window.__watch(); });
    await door.click("[data-test=director-give]");
    await door.waitForURL(/\/observability\/sessions$/);
    await door.locator("h1.page-title").waitFor();
    await door.locator("[data-test=director-door]").waitFor({ state: "detached" });
    await door.locator("[data-test=hub-resume]").waitFor();
    await door.waitForTimeout(500);   // past the instance's name, which writes the drawing again
    await door.keyboard.press("Escape");
    await door.locator("[data-test=curtain]").waitFor({ state: "detached" });
    const frames = await door.evaluate(() => window.__frames);
    assert.ok(frames.every((f) => f.scene || f.title), `a frame had neither the scene nor the title: ${JSON.stringify(frames)}`);
    assert.ok(frames.some((f) => f.scene && f.title), "the scene faded over the page already drawn");
    assert.equal(frames.filter((f) => f.rising).length, 0, "the moon rose again");
  } finally {
    await context.close();
  }
});

test("651:C6 an instance's scene without a loop: its moon, once up, does not rise again from the door to the lake", EACH, async () => {
  await withScene(sceneOf("moon").replace('class="curtain__layer"', 'class="curtain__layer curtain__layer--rise"'), async () => {
    const { context, page: door } = await visitor();
    try {
      await watchFrames(door);
      await door.goto(`${BASE}/observability/sessions`);
      await door.waitForFunction(() => (localStorage.getItem("debussy-curtain-kept") ?? "").includes("curtain__layer--rise"));
      await context.clearCookies();
      await door.goto(`${BASE}/login`);
      await door.locator("[data-test=director-door]").waitFor();
      await door.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      await door.locator('[data-test=curtain] .curtain__layer--rise path[d="M1 1h4"]').waitFor({ state: "attached" });
      await door.waitForFunction(() => !window.__rising());   // the instance's moon is up: nothing of the scene runs any more
      await door.fill("[data-test=director-login]", "jc");
      await door.fill("[data-test=director-password]", "un mot de passe");
      await door.evaluate(() => { window.__frames = []; window.__watch(); });
      await door.click("[data-test=director-give]");
      await door.locator("[data-test=hub-resume]").waitFor();
      await door.waitForTimeout(500);
      assert.equal(await door.locator("[data-test=curtain-hub] .curtain__world .curtain__haze").count(), 0, "the instance's scene, not the lake");
      assert.equal(await door.evaluate(() => window.__frames.filter((f) => f.rising).length), 0, "the moon rose again");
    } finally {
      await context.close();
    }
  });
});

test("a session that ends on a page leads to the door on the scene, and the door leads back to that page", EACH, async () => {
  const { context, page: open } = await visitor();
  try {
    await open.goto(`${BASE}/observability/sessions`);
    await open.locator("h1.page-title").waitFor();
    await open.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await context.clearCookies({ name: cookie.split("=")[0] });
    await open.evaluate(() => window.useNuxtApp().$router.push("/observability/assignments"));
    await open.waitForURL(/\/login\?then=/);
    await open.locator("[data-test=director-door]").waitFor();
    await open.locator("#rail").waitFor({ state: "detached" });
    await open.fill("[data-test=director-login]", "jc");
    await open.fill("[data-test=director-password]", "un mot de passe");
    await open.evaluate(() => { window.__frames = []; const watch = () => { window.__frames.push({ scene: !!document.querySelector("[data-test=curtain]"), title: !!document.querySelector("h1.page-title") }); requestAnimationFrame(watch); }; watch(); });
    await open.click("[data-test=director-give]");
    await open.waitForURL(/\/observability\/assignments$/);
    await open.locator("h1.page-title").waitFor();
    await open.click("[data-test=hub-resume]");
    await open.locator("[data-test=curtain]").waitFor({ state: "detached" });
    const frames = await open.evaluate(() => window.__frames);
    assert.ok(frames.every((f) => f.scene || f.title), `a frame had neither the scene nor the title: ${JSON.stringify(frames)}`);
  } finally {
    await context.close();
  }
});

test("the instance's language is the page's for a browser with no cookie that asks for neither, a cookie keeps its own, and a reload changes it without a restart", EACH, async () => {
  const file = join(instance, "debussy.toml");
  const written = readFileSync(file, "utf8");
  const open = () => fetch(`http://127.0.0.1:${GATEWAY}/director`).then((r) => r.json());
  const reload = async () => (await (await gateway("/instance/reload", { method: "POST" })).json()).applied.map((c) => c.field);
  const context = await browser.newContext({ locale: "de-DE" });
  const door = await context.newPage();
  const seen = [];
  door.on("pageerror", (e) => seen.push(e.message));
  door.on("console", (m) => m.type() === "error" && seen.push(m.text()));
  // The door is there as soon as the server has drawn it: the language is read once the browser has hydrated it (and a next visit does not interrupt it).
  const lang = async () => { await door.goto(`${BASE}/login`); await door.locator("[data-test=director-door]").waitFor(); await door.waitForFunction(() => window.useNuxtApp?.().isHydrating === false); return door.locator("html").getAttribute("lang"); };
  try {
    assert.deepEqual(await open(), { director: false, login: "", asks: "login", instance: "demo", language: "fr" });
    assert.equal(await lang(), "fr");
    writeFileSync(file, written.replace('version = "0.3.0"', 'version = "0.3.0"\nlanguage = "en"'));
    assert.deepEqual(await reload(), ["language"]);
    assert.equal((await open()).language, "en");
    assert.equal(await lang(), "en");
    await context.addCookies([{ name: "debussy-lang-demo", value: "fr", url: BASE }]);
    assert.equal(await lang(), "fr");
  } finally {
    writeFileSync(file, written);
    await reload();
  }
  await context.clearCookies();
  assert.equal(await lang(), "fr");
  assert.deepEqual(seen.filter((e) => !/401/.test(e)), [], "no hydration error");
  await context.close();
});

test("a cookie written while the browser still waits for its catalogue does not change the language the server drew: no hydration mismatch", EACH, async () => {
  const file = join(instance, "debussy.toml");
  const written = readFileSync(file, "utf8");
  const reload = async () => (await (await gateway("/instance/reload", { method: "POST" })).json()).applied.map((c) => c.field);
  const context = await browser.newContext();
  const door = await context.newPage();
  const seen = [];
  door.on("pageerror", (e) => seen.push(e.message));
  door.on("console", (m) => m.type() === "error" && seen.push(m.text()));
  let delayed = 0;
  // The catalogue is slow (500 ms): the browser's script waits for it, and the reader's choice (French) is written meanwhile, as another tab does.
  await door.route("**/_i18n/**", async (route) => {
    delayed++;
    await context.addCookies([{ name: "debussy-lang-demo", value: "fr", url: BASE }]);
    await new Promise((r) => setTimeout(r, 500));
    await route.continue().catch(() => {});   // the page may have left in the meantime
  });
  try {
    writeFileSync(file, written.replace('version = "0.3.0"', 'version = "0.3.0"\nlanguage = "en"'));
    assert.deepEqual(await reload(), ["language"]);
    await door.goto(`${BASE}/login`);
    await door.locator("[data-test=director-door]").waitFor();
    await door.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    assert.ok(delayed > 0, "the catalogue was not asked for through /_i18n/: the route does not delay it");
    assert.equal(await door.locator("html").getAttribute("lang"), "en");   // the server's language, kept: the cookie came after it drew the page
    assert.deepEqual(seen.filter((e) => !/401/.test(e)), [], "no hydration error");
  } finally {
    writeFileSync(file, written);
    await reload();
    await context.close();
  }
});

// The console in English, page by page, as a reader whose browser says « en »: each page names what it shows in English (`says`) and carries no
// word of French from its list (`never`, sentinels of what the page said in French before). Small groups, no board: the pages of a bare instance.
const ENGLISH_PAGES = [
  { group: "home, the palette", path: "/", says: /Home/, never: /Accueil|À traiter|Rien à traiter|Aujourd'hui/ },
  { group: "the instance", path: "/instance", says: /Definition|Director/, never: /Définition|Directeur de|Redémarrer|Mettre à jour/ },
  { group: "the instance", path: "/instance/shortcuts", says: /Shortcuts|Go to/, never: /Raccourcis|Aller à/ },
  { group: "the instance", path: "/extensions", says: /Extensions/, never: /Aucune extension|Activer/ },
  { group: "the account", path: "/account", says: /Account|Claude Code/, never: /Compte|Connexion|déconnecter/ },
  { group: "the machine and the queue", path: "/observability/host", says: /Machine|Load|Processor/i, never: /Charge de|Processeur|Mémoire vive|Aucun/ },
  { group: "the machine and the queue", path: "/observability/queue", says: /Queue|Jobs/i, never: /File d'attente|Travaux en|Aucun travail/ },
  { group: "the agents", path: "/agents", says: /\d+ agents · \d+ departments/, never: /leurs postes|Aucun agent|Affectations|Départements/ },   // « Agents » is the same word in both languages: the meta is what tells which one is drawn
  { group: "the sessions", path: "/observability/sessions", says: /Sessions/, never: /Aucune session|Archivées|Statut/ },
];

for (const group of [...new Set(ENGLISH_PAGES.map((p) => p.group))]) {
  test(`the console is in English on ${group}: what it says is English, and no sentinel of French is left`, EACH, async () => {
    const context = await browser.newContext();
    await context.addCookies([
      { name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true },
      { name: "debussy-lang-demo", value: "en", url: BASE },
    ]);
    const walk = await context.newPage();
    const seen = [];
    walk.on("pageerror", (e) => seen.push(e.message));
    walk.on("console", (m) => m.type() === "error" && seen.push(m.text()));
    try {
      for (const p of ENGLISH_PAGES.filter((x) => x.group === group)) {
        await walk.goto(`${BASE}${p.path}`);
        await walk.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
        await walk.locator("main, [role=main], body").first().waitFor();
        await walk.waitForFunction(() => document.documentElement.lang === "en").catch(() => {});   // on a page drawn in the browser (`/`, cold start), the tag follows the language a moment after hydration
        assert.equal(await walk.locator("html").getAttribute("lang"), "en", p.path);
        const text = await walk.locator("body").innerText();
        assert.match(text, p.says, `${p.path} says what it shows in English`);
        assert.doesNotMatch(text, p.never, `${p.path} has no French left`);
      }
      if (group === "home, the palette") {
        await walk.goto(BASE);
        await walk.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
        await walk.keyboard.press(`${metaKey()}+k`);
        await walk.getByRole("option", { name: /Go to the instance|Open the Instance page|Instance/ }).first().waitFor();
        assert.doesNotMatch(await walk.locator("[role=dialog]").innerText(), /Aller à|Ouvrir|Recherche/);
        await walk.keyboard.press("Escape");
      }
      assert.deepEqual(seen.filter((e) => !/401/.test(e)), [], "no page error");
    } finally {
      await context.close();
    }
  });
}

test("by a slow gateway a click answers at once: the sidebar and the crumbs go there, then the page's frame, then the page; a badge lost leads to the door", EACH, async () => {
  const before = errors.length;
  await page.goto(`${BASE}/agents`);
  await hydrated();
  const asked = [];
  let answer; const held = new Promise((r) => { answer = r; });
  const slow = async (r) => { const url = new URL(r.request().url()); asked.push(url.pathname); if (!url.pathname.endsWith("/changes")) await held; await r.continue().catch(() => {}); };
  await page.route("**/api/**", slow);
  try {
    await page.evaluate(() => { void window.useNuxtApp().$router.push("/observability/queue"); });
    const frame = page.locator("[data-test=arrival]");
    await frame.waitFor();   // nothing has answered yet
    assert.match(await page.locator("header").first().innerText(), /File/);
    assert.match(await frame.innerText(), /File/);
    assert.ok(!asked.includes("/api/director"), "the door is not asked again");
    answer();
    await frame.waitFor({ state: "detached" });
    assert.equal(new URL(page.url()).pathname, "/observability/queue");
  } finally { answer(); await page.unroute("**/api/**", slow); }
  await page.evaluate(() => { void window.useNuxtApp().$router.push("/agents"); });
  await page.waitForURL(/\/agents$/);
  await forgetTheSession();
  await page.evaluate(() => { void window.useNuxtApp().$router.push("/observability/queue"); });
  await page.waitForURL(/\/login\?then=/);
  await hydrated();
  await page.fill("[data-test=director-login]", "jc");
  await page.fill("[data-test=director-password]", "un mot de passe");
  await page.click("[data-test=director-give]");
  await page.waitForURL((u) => u.pathname !== "/login");
  errors.splice(before);   // the reads refused, looked for here
});

test("the old address of the sessions redirects, its query with it, and so does the return of the login", EACH, async () => {
  const before = errors.length;
  await forgetTheSession();
  await page.goto(`${BASE}/sessions/demo?view=tree`);   // the redirection comes before the door: `then` is already the new address
  await page.waitForURL(/\/login\?then=(%2F|\/)observability(%2F|\/)sessions(%2F|\/)demo(%3F|\?)view(%3D|=)tree$/);
  // a `then` written before the move, followed in the browser by the login itself (a rule of the server would not read it)
  await page.goto(`${BASE}/login?then=%2Fsessions%2Fdemo%3Fview%3Dtree`);
  await hydrated();   // the door is drawn by the server: a click before the page is hydrated does nothing
  await page.fill("[data-test=director-login]", "jc");
  await page.fill("[data-test=director-password]", "un mot de passe");
  await page.click("[data-test=director-give]");
  await page.waitForURL(/\/observability\/sessions\/demo\?view=tree$/);
  await page.getByText("Session introuvable : demo").waitFor();   // its reads, refused, are all in before it is said
  errors.splice(before).forEach((e) => assert.match(e, /40[14]/));
});

test("the old address of the agents, /organisation, is permanent: its query and its hash go with it, for the server and for the browser's own navigation", EACH, async () => {
  for (const [from, to] of [["/organisation", "/agents"], ["/organisation/card-handler?view=costs", "/agents/card-handler?view=costs"]]) {
    const asked = await fetch(`${BASE}${from}`, { redirect: "manual" });
    assert.equal(asked.status, 301, from);
    assert.equal(new URL(asked.headers.get("location"), BASE).pathname + new URL(asked.headers.get("location"), BASE).search, to);
  }
  await page.goto(`${BASE}/organisation?view=list#bas`);
  await page.waitForURL(`${BASE}/agents?view=list#bas`);
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  const before = errors.length;
  await page.evaluate(() => window.useNuxtApp().$router.push("/organisation/card-handler?view=costs#x"));
  await page.waitForURL(`${BASE}/agents/card-handler?view=costs#x`);
  await page.getByText("Agent introuvable : card-handler").waitFor();   // no agent has that id yet: it and its costs are asked ahead of its page, and once more by it if the ledger moved meanwhile
  await expected(404, "/api/agents/card-handler/costs");
  await answered(page);
  errors.splice(before).forEach((e) => assert.match(e, /404.*\/api\/agents\/card-handler(\/costs)?\)$/));
});

test("the home page is the Director's: it redirects nowhere, shows the health band, and the brand leads back to it", EACH, async () => {
  await page.goto(BASE);
  await page.locator("[data-test=home-health]").waitFor();
  assert.equal(new URL(page.url()).pathname, "/");
  assert.deepEqual(await page.locator("#rail nav a[aria-current=page]").evaluateAll((links) => links.map((a) => a.dataset.test)), ["nav-home"]);
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.locator("#rail [data-test=brand]").click();
  await page.waitForURL(`${BASE}/`);
  await page.locator("[data-test=home-health]").waitFor();
});

test("the index is empty at first, with the shell of the V2: sidebar and header", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await page.getByText("Aucune session.").waitFor();
  assert.match(await page.locator("[data-test=capacity]").innerText(), /0\/4 en cours/);
  await page.locator("#rail").waitFor();
  assert.deepEqual(await page.locator("#rail nav h2").evaluateAll((h) => h.map((e) => e.dataset.test)), ["nav-section-boards", "nav-section-operation"]);
  assert.deepEqual(await page.locator("#rail nav h2").allInnerTexts(), ["BOARDS", "OPÉRATION"]);   // innerText follows the header's uppercase
  assert.deepEqual(await page.locator("#rail nav a:not([data-test^=nav-board-]) b").allInnerTexts(), ["Accueil", "Sonde", "Planification", "Gérer les boards", "Agents", "Bibliothèque", "Observabilité", "Instance Steward"]);   // « Sonde »: the probe extension's own entry, after the Accueil
  assert.equal(await page.locator("#rail nav a").first().getAttribute("data-test"), "nav-home");
  assert.equal(await page.locator("[data-test=nav-home]").getAttribute("aria-current"), null);   // not the page: no path below the root is the home
  assert.equal(await page.locator("[data-test=tab-count-Sessions]").count(), 0);
  await page.locator("#rail .rail__foot [data-test=nav-instance] b", { hasText: /^Démo$/ }).waitFor();
  assert.deepEqual(await page.locator("#rail .rail__foot a").evaluateAll((links) => links.map((a) => a.dataset.test)), ["nav-instance", "nav-extensions", "account-link"]);
  assert.equal(await page.locator("[data-test=brand-tag]").count(), 0);
  assert.equal(await page.locator("[data-test=brand-name]").textContent(), "Démo");
  assert.equal(await page.title(), "Sessions · Observabilité · Démo");
  assert.deepEqual(await page.locator("link[rel=icon]").evaluateAll((l) => l.map((e) => e.getAttribute("href"))), ["/debussy.svg"]);
  assert.match(page.url(), /\/observability\/sessions$/);
  assert.match(await page.locator("nav[aria-label=\"Fil d'Ariane\"]").innerText(), /^Observabilité\s+Sessions$/);
  await page.locator("[data-test=nav-observability][aria-current=page]").waitFor();
});

test("creating a session lands on its page and the answer comes", EACH, async () => {
  await page.click("[data-test=new-session]");
  assert.equal(await page.locator("button[type=submit]:has-text('Démarrer')").isDisabled(), true);
  await page.fill("textarea", "bonjour la session");
  await page.getByText("Plus d'options").click();
  await page.fill("[data-test=name]", "demo");
  await page.fill("input[placeholder=\"/chemin/du/projet\"]", tmp);
  await page.fill("input[placeholder=facultatif]", "fil-1");
  await page.click("button[type=submit]:has-text('Démarrer')");
  await atSession("demo");
  await said("Réponse à : bonjour la session").waitFor();
  assert.match(await page.locator("nav.crumbs").innerText(), /Observabilité[\s\S]*Sessions[\s\S]*Demo/);
  assert.equal(await page.title(), "demo · Démo");
  assert.match(await page.locator("[data-test=status]").innerText(), /terminée/);
  assert.match(await page.locator("[data-test=meta] [data-test=copy-id]").getAttribute("title"), /[0-9a-f-]{36}$/);
  const head = await page.locator("[data-test=meta]").innerText();
  assert.match(head, /Directeur/);   // whom it is for, by name; the CLI's own word is not shown
  assert.match(head, /fil fil-1/);
  // the Director's session has no agent: its provider speaks, by its logo and name
  assert.match(await page.locator(".chat__agent .persona__head").first().innerText(), /^Claude/);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "persona-provider.png") });   // for a demo, not a check
  assert.equal(await page.locator(".chat__said").first().getAttribute("data-side"), "right");
  assert.match(await page.locator("nav[aria-label=\"Fil d'Ariane\"]").innerText(), /Observabilité\s+Sessions\s+Demo/);
});

test("a page left lets its reads go and keeps their answers: seen again once the ledger has moved, it draws them at once and reads them again behind", EACH, async () => {
  const id = new URL(page.url()).pathname.split("/").pop();
  const before = errors.length;
  await hydrated();
  await page.evaluate(() => window.useNuxtApp().$router.push("/observability/sessions"));
  await page.waitForURL((u) => u.pathname === "/observability/sessions");
  // its read (Nuxt's entry, which holds the page it drew) is let go, its answer kept
  await page.waitForFunction((k) => !(k in window.useNuxtApp()._asyncData) && window.useNuxtApp().payload.data[k] !== undefined, `session-${id}`);
  // The mark moves and nothing the page says does: a file of the instance it stamps is touched. The tab heard it once an answer it asked for says the new one.
  const heard = new Set(), hear = (r) => heard.add(r.headers()["x-debussy-mark"]);
  const mark = async () => (await gateway("/health")).headers.get("x-debussy-mark");
  const was = await mark();
  page.on("response", hear);
  utimesSync(join(instance, "debussy.toml"), new Date(), new Date());
  for (let i = 0; i < 100 && ((await mark()) === was || ![...heard].some((m) => m && m !== was)); i++) await new Promise((r) => setTimeout(r, 100));
  page.off("response", hear);
  assert.ok([...heard].some((m) => m && m !== was), "the tab never heard that the mark moved");
  let release;
  const held = new Promise((r) => { release = r; });
  const reads = `**/api/sessions/${id}**`;   // its detail and its trace, held until the page has drawn
  await page.route(reads, async (r) => { await held; await r.continue(); });
  try {
    await page.goBack();
    await said("Réponse à : bonjour la session").waitFor();
    assert.equal(await page.evaluate((k) => window.useNuxtApp()._asyncData[k].status.value, `session-${id}`), "pending", "its read again is under way");
  } finally { release(); }   // held after a failure, they would starve this session's page in every test after this one
  await page.waitForFunction((k) => window.useNuxtApp()._asyncData[k].status.value === "success", `session-${id}`);
  await page.unroute(reads);
  assert.deepEqual(errors.slice(before), []);
});

test("a session's page has two tabs in its header: the conversation, and the tree, flat and saying so while there is no sub-session", EACH, async () => {
  assert.equal(await tab("Conversation").getAttribute("aria-pressed"), "true");
  assert.equal(await tab("Arbre").innerText(), "Arbre");
  await tab("Arbre").click();
  await page.waitForURL(/\/observability\/sessions\/[^/?]+\?view=tree$/);
  await page.locator("[data-test=tree-empty]").waitFor();
  await page.locator("[data-test=sequence]").waitFor();
  assert.equal(await page.locator("[data-test=column]").count(), 2, "flat: the Director's column and the session's own");
  assert.equal(await page.locator("[data-test=chat]").count(), 0);
  await page.reload();
  await page.locator("[data-test=tree-empty]").waitFor();
  await tab("Conversation").click();
  await page.waitForURL(/\/observability\/sessions\/[^/?]+$/);
  await said("Réponse à : bonjour la session").waitFor();
});

test("the old address of a session leads to its page, its tab kept; `g s` and the tab Sessions go to the sessions", EACH, async () => {
  const id = /\/sessions\/([^/?]+)/.exec(page.url())[1];
  await page.goto(`${BASE}/sessions/${id}?view=tree`);
  await page.waitForURL(`${BASE}/observability/sessions/${id}?view=tree`);
  await page.locator("[data-test=tree-empty]").waitFor();
  await page.goto(`${BASE}/sessions`);
  await page.waitForURL(`${BASE}/observability/sessions`);
  await page.goto(`${BASE}/observability`);
  await page.waitForURL(`${BASE}/observability/sessions`);
  assert.equal(await page.locator("[data-test=tab-Sessions]").getAttribute("aria-current"), "page");
  await page.goto(`${BASE}/instance`);
  await hydrated();
  await keys("g", "s");   // go.sessions, its id and its keys kept by the tab that moved
  await page.waitForURL(`${BASE}/observability/sessions`);
});

test("« Gérer les boards » goes to the boards' page; the Instance Steward, to the instance's sessions by `g m`, and is never the current page", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.locator("[data-test=nav-boards]").click();
  await page.waitForURL(`${BASE}/instance/boards`);
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await keys("g", "m");
  await page.waitForURL(`${BASE}/instance#instance-sessions`);
  await page.locator("[data-test=instance-sessions]").waitFor();
  await page.locator("[data-test=nav-instance][aria-current=page]").waitFor();   // the Instance at the foot is the current page…
  assert.equal(await page.locator("[data-test=nav-instance-steward]").getAttribute("aria-current"), null);   // …the Steward, which goes to the same page, never
  await page.goto(`${BASE}/instance`);
  await page.locator("[data-test=nav-instance][aria-current=page]").waitFor();
  assert.equal(await page.locator("[data-test=nav-instance-steward]").getAttribute("aria-current"), null);   // by its path alone, as the link of the foot
});

test("folded, the sidebar keeps its section headers in the page, drawn as a rule", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.getByRole("button", { name: "Replier la barre" }).click();
  await page.waitForSelector("#rail[data-slim]");
  const h = page.locator("[data-test=nav-section-operation]");
  assert.equal(await h.count(), 1);
  assert.equal(await h.textContent(), "Opération");   // for a screen reader
  assert.equal(await h.evaluate((e) => getComputedStyle(e).height), "1px");
  await page.getByRole("button", { name: "Déplier la barre" }).click();   // unfolded again: what the next cases expect
  await page.waitForSelector("#rail:not([data-slim])");
});

test("the index shows the session's characteristics: thread, whom it is for, model, cost; its row, chosen, shows the rest in the rail", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  const r = row("demo");
  await r.waitFor();
  const text = await r.innerText();
  assert.match(text, /terminée/);
  assert.match(text, /fil-1/);
  assert.match(text, /sonnet/);
  assert.match(text, /0,03\s\$US/);
  assert.match(await r.locator("[data-test=duration]").innerText(), /\d+ s/);
  assert.match(await page.locator("[data-test=state]").innerText(), /terminée\s+1/);
  await choose(r);
  const peek = page.locator("[data-test=peek]");
  assert.match(await peek.locator("[data-test=copy-id]").getAttribute("title"), /[0-9a-f-]{36}$/);
  assert.match(await peek.innerText(), /Pour\s+Directeur/);
  assert.match(await peek.innerText(), /Demandée par\s+jc/);   // the Director who asked, by their name (here the same word as their login)
  await page.click("[data-test=peek-close]");
  await page.locator("[data-test=state]").waitFor();
});

test("the search and the status filter narrow the table", EACH, async () => {
  await page.fill("[data-test=search]", "inconnu");
  await page.getByText("Aucune session ne correspond.").waitFor();
  await page.fill("[data-test=search]", "fil-1");
  await row("demo").waitFor();
  await page.click("button:has-text('En cours')");
  await page.getByText("Aucune session ne correspond.").waitFor();
  await page.click("button:has-text('Terminées')");
  await row("demo").waitFor();
  await page.fill("[data-test=search]", "");
  await page.click("button:has-text('Toutes')");
});

test("a sub-session is under its owner, which unfolds; flat, it says whose it is; the rail lists it", EACH, async () => {
  const r = await gateway(`/sessions`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name: "aide", text: "aide-moi", start: { cwd: tmp, owner: "session:demo" } }) });
  assert.equal(r.status, 201);
  for (let i = 0; i < 100 && (await (await gateway(`/sessions/aide`)).json()).session.status !== "done"; i++) await new Promise((ok) => setTimeout(ok, 200));
  // its end is told to its owner, which is woken: demo's second run, read before going on
  const woken = async () => { const d = await (await gateway(`/sessions/demo`)).json(); return d.runs.length === 2 && d.session.status === "done"; };
  for (let i = 0; i < 100 && !(await woken()); i++) await new Promise((ok) => setTimeout(ok, 200));
  assert.ok(await woken(), "demo is woken by the end of its sub-session");
  await page.goto(`${BASE}/observability/sessions`);
  const owner = row("demo");
  await owner.waitFor();
  assert.equal(await page.locator("[data-test=session-row]").count(), 1);
  assert.equal(await owner.locator("[data-test=sub-sessions]").innerText(), "1");
  await choose(owner);
  await page.getByRole("button", { name: "Les afficher dans la table" }).click();
  await page.locator("[data-test=page-rail] [data-test=sub-sessions] li", { hasText: "aide" }).waitFor();
  await page.locator("[data-test=session-row][data-depth='1']", { hasText: "aide" }).waitFor();
  await page.click("[data-test=peek-close]");
  await owner.locator("[data-test=fold]").click();
  await row("aide").waitFor({ state: "detached" });
  await owner.locator("[data-test=fold]").click();
  await row("aide").waitFor();
  await owner.locator("[data-test=fold]").click();
  await page.fill("[data-test=search]", "aide");
  await page.waitForURL(/q=aide/);
  assert.match(await row("aide").innerText(), /sous-session de demo/);
  await page.fill("[data-test=search]", "");
  await page.waitForFunction(() => !location.search.includes("q="));
});

test("the rail filters the table by a status, and the headers sort it", EACH, async () => {
  await page.locator("[data-test=state] button", { hasText: "terminée" }).click();
  await page.waitForURL(/status=done/);
  await page.waitForFunction(() => document.querySelectorAll("[data-test=session-row]").length === 2);
  await page.locator("[data-test=state] button", { hasText: "terminée" }).click();
  await page.waitForFunction(() => !location.search.includes("status="));
  await page.getByRole("button", { name: "Nom", exact: true }).click();
  await page.waitForURL(/sort=name&asc=1/);
  await page.getByRole("button", { name: "Nom", exact: true }).click();
  await page.waitForURL((u) => u.search.includes("sort=name") && !u.search.includes("asc="));
  await page.goto(`${BASE}/observability/sessions`);
});

test("a message sent from the detail page is answered by a new run", EACH, async () => {
  await row("demo").locator("a").click();
  await atSession("demo");
  await page.fill("[data-test=message]", "deuxième message");
  await page.click("button[type=submit][aria-label='Envoyer']");
  await said("Réponse à : deuxième message").waitFor();
  assert.equal(await page.locator("[data-test=bubble]").count(), 6);
});

test("what every run did is folded beside the agent, and unfolds on a click: its words and its tools, in order", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  const all = page.locator("[data-test=work]");
  await all.first().waitFor();
  assert.equal(await all.count(), 3);   // demo has three runs: each keeps its own steps, not only the latest
  const work = all.last();
  assert.match(await work.textContent(), /1 remarque · 5 outils · 1 échec/);
  assert.match(await work.textContent(), /Read, Skill, Edit, Write, Bash/);
  assert.equal(await work.locator("[data-test=tool]").count(), 0);
  await work.getByRole("button", { name: /Travail/ }).click();
  assert.equal(await work.locator("[data-test=tool]").count(), 5);
  await work.getByText(/^Je lis : /).waitFor();
  await work.locator("[data-test=tool]").first().getByRole("button").click();
  await work.getByText("/work/notes.md").last().waitFor();
  await work.getByText("contenu de notes.md").waitFor();
  const bash = work.locator("[data-test=tool]").last();
  assert.match(await bash.textContent(), /échec/);
  await bash.getByRole("button").first().click();
  await work.getByText("boom").waitFor();
});

test("the thread opens on the latest message, and the run bar jumps between runs", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  await page.locator("[data-test=runnav]").waitFor();
  await hydrated();
  const gap = (of = page) => of.evaluate(() => { const e = document.querySelector("[data-test=chat]"); return e.scrollHeight - e.scrollTop - e.clientHeight; });
  await page.waitForFunction(() => document.querySelector("[data-test=runnav] .runnav__now b")?.textContent === "run 3");
  assert.ok(await gap() < 40, "the latest message is at the bottom");
  const { context, page: bare } = await visitor();
  try {
    await bare.route("**/_nuxt/**/*.js", (route) => route.abort());
    await bare.goto(`${BASE}/observability/sessions/demo`, { waitUntil: "load" });
    assert.ok(await gap(bare) < 40, "and it was before the page lived: it does not jump there under the reader's eyes");
  } finally { await context.close(); }
  await page.locator("[data-test=runnav] .runnav__now").click();
  await page.locator("[data-test=runnav] [role=option]").last().click();   // the list is newest first: the last is run 1
  await page.waitForFunction(() => document.querySelector("[data-test=runnav] .runnav__now b")?.textContent === "run 1");
});

test("the rail says where the session works, how full its context is, its permissions and its skills", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  const env = page.locator("[data-test=env]");
  await env.waitFor();
  assert.match(await env.innerText(), /Dossier\s+\S/);   // the folder it works in; its repository and branch are the agent's to say
  assert.doesNotMatch(await env.innerText(), /e2e-branch/);   // Debussy asks git nothing of it (ADR 0063)
  assert.match(await page.locator("[data-test=context]").innerText(), /50 %/);
  assert.match(await env.innerText(), /Modèle\s+Opus 5\.5/);   // the model served (its init: claude-opus-5-5), not the alias asked
  assert.match(await page.locator("[data-test=access]").innerText(), /toutes permissions/);
  assert.match(await page.locator("[data-test=access]").innerText(), /Bash/);
  assert.match(await page.locator("[data-test=skills]").innerText(), /tdd/);
  await page.getByRole("button", { name: /Connecteurs/ }).click();
  assert.match(await page.locator("[data-test=connectors]").innerText(), /github/);
  assert.match(await page.locator("[data-test=connectors]").innerText(), /non utilisé/);
});

test("the files the session changed are listed and unfold into their diff", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  const changes = page.locator("[data-test=changes]");
  await changes.waitFor();
  assert.match(await changes.innerText(), /notes\.md/);
  assert.match(await changes.innerText(), /new\.txt/);
  assert.equal(await page.locator(".diff").count(), 0);
  await page.locator("[data-test=change]").first().getByRole("button").first().click();
  await page.locator(".diff [data-kind=add]").first().waitFor();
  assert.match(await page.locator(".diff").first().innerText(), /\+nouveau/);
  assert.match(await page.locator(".diff").first().innerText(), /-ancien/);
});

test("the rail folds as a whole and section by section", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  await page.locator("[data-test=env]").waitFor();
  assert.match(await page.locator("[data-test=metrics]").innerText(), /coût/i);
  await page.getByRole("button", { name: "Tout replier" }).click();
  await page.locator("[data-test=env]").waitFor({ state: "hidden" });
  await page.locator("[data-test=metrics]").waitFor({ state: "hidden" });
  await page.getByRole("button", { name: "Environnement" }).click();
  await page.locator("[data-test=env]").waitFor();
  assert.equal(await page.locator("[data-test=metrics]").isVisible(), false);
  await page.getByRole("button", { name: "Tout déplier" }).click();
  await page.locator("[data-test=metrics]").waitFor();
});

test("a page opened while a run is live hydrates without error and shows the run going", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  await hydrated();
  const run = heldRun("live");
  await page.fill("[data-test=message]", `un run un peu long ${run.words}`);
  await page.click("button[type=submit][aria-label='Envoyer']");
  await page.locator(".bubble__typing").waitFor();
  const before = errors.length;
  await page.reload();   // the duration of a live run is computed from the clock: server and browser must agree
  await page.locator(".bubble__typing").waitFor();
  await page.waitForTimeout(1500);
  assert.deepEqual(errors.slice(before), []);
  // Only the dots move, a bounded number of times (they wave three times, then stay still): the bubble's glass is off (a blur redone each frame), nothing loops, and the dots' three animations are of opacity and transform.
  assert.equal(await page.locator(".bubble:has(> .bubble__typing)").evaluate((el) => getComputedStyle(el).backdropFilter), "none");
  const dots = () => page.evaluate(() => document.getAnimations()
    .filter((a) => a.effect.target.matches(".bubble__typing i"))
    .map((a) => ({ times: a.effect.getComputedTiming().iterations, props: [...new Set(a.effect.getKeyframes().flatMap((k) => Object.keys(k)))].filter((k) => !["offset", "easing", "composite", "computedOffset"].includes(k)).sort() })));
  await page.emulateMedia({ reducedMotion: "reduce" });
  assert.equal(await page.locator(".bubble__typing i").count(), 3);
  assert.deepEqual(await dots(), []);
  await page.emulateMedia({ reducedMotion: null });   // they wave again from here: the wave the page began with may be over
  const waving = await dots();
  assert.equal(waving.length, 3);
  assert.ok(waving.every((a) => Number.isFinite(a.times)));
  assert.ok(waving.every((a) => a.props.join() === "opacity,transform"));
  await page.goto(`${BASE}/observability/host`);
  assert.equal(await page.locator("[data-test=tab-count-Sessions]").innerText(), "1");
  assert.equal(await page.locator("[data-test=tab-count-Sessions]").getAttribute("title"), "1 session en cours");
  run.release();
  await page.locator("[data-test=tab-count-Sessions]").waitFor({ state: "detached" });
  await page.goto(`${BASE}/observability/sessions/demo`);
  await said("Réponse à : un run un peu long").waitFor();
  await page.locator(".bubble__typing").waitFor({ state: "hidden" });
  assert.deepEqual(await dots(), []);   // the answer is in: the dots are gone, and their animations with them
});

test("stopping interrupts the run and keeps the session; archiving takes it off the index", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  await hydrated();
  await page.fill("[data-test=message]", `encore un ${heldRun("stopped").words}`);
  await page.click("button[type=submit][aria-label='Envoyer']");
  await page.click("button:has-text('Arrêter')");
  await page.waitForSelector("[data-test=status]:has-text('arrêtée')");
  assert.equal(await page.locator("button:has-text('Arrêter')").count(), 0);
  await said("arrêté : arrêtée depuis la console").waitFor();
  await page.click("button:has-text('Archiver')");
  await page.waitForURL(`${BASE}/observability/sessions`);
  await page.getByText("Aucune session.").waitFor();
  await page.locator("[data-test=show-archived]").check();
  await row("demo").waitFor();
  assert.match(await row("demo").innerText(), /archivée/);
});

test("a session's page fits the window: the last bubble is whole above the composer, and a failed one says why and when", EACH, async () => {
  const wide = page.viewportSize();
  const settled = async (n) => { for (let i = 0; i < 150; i++) { const d = await (await gateway("/sessions/panne")).json(); if (d.runs?.length === n && !["running", "starting"].includes(d.session.status)) return d; await new Promise((ok) => setTimeout(ok, 200)); } throw new Error(`run ${n} of panne did not end`); };
  const long = Array.from({ length: 30 }, (_, i) => `ligne ${i + 1}`).join("\n");
  assert.ok((await gateway("/sessions", { method: "POST", headers: json, body: JSON.stringify({ name: "panne", text: long, start: { cwd: tmp } }) })).ok);
  await settled(1);
  assert.ok((await gateway("/sessions/panne/messages", { method: "POST", headers: json, body: JSON.stringify({ text: `${long}\n[échec]` }) })).ok);
  const { session } = await settled(2);
  assert.equal(session.status, "failed");
  try {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${BASE}/observability/sessions/${session.id}`);
    await hydrated();
    const last = page.locator("[data-test=chat] [data-test=bubble]").last();
    await last.getByText("API Error: 529").waitFor();
    await page.waitForTimeout(400);   // the thread goes to its end once the page is drawn
    const [bubble, foot, thread] = [await last.boundingBox(), await page.locator(".chat__footer").boundingBox(), await page.locator("[data-test=chat]").boundingBox()];
    assert.ok(bubble.y >= thread.y && bubble.y + bubble.height <= foot.y, `the last bubble ends at ${bubble.y + bubble.height}, the composer starts at ${foot.y}`);
    assert.ok(foot.y + foot.height <= 900, `the composer ends at ${foot.y + foot.height}, under the window`);
    assert.match(await page.locator("[data-test=session-failure]").innerText(), /^Le dernier run a échoué à (\d\d\/\d\d )?\d\d:\d\d : API Error: 529 overloaded_error\. Un message relance un run\.$/);   // with its day, once midnight has passed
    assert.match(await page.locator("[data-test=metrics]").innerText(), /Ouverte depuis[\s\S]*Temps de run/i);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "session-failed.png") });   // for a demo, not a check
  } finally {
    await page.setViewportSize(wide);
    await gateway(`/sessions/${session.id}/archive`, { method: "POST", headers: json, body: "{}" });
  }
});

test("the table of sessions shows its cost and its start whole at 1440 px, the rail open", EACH, async () => {
  const wide = page.viewportSize();
  try {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${BASE}/observability/sessions?archived=1`);
    await hydrated();
    await page.locator("[data-test=session-row]").first().waitFor();
    await page.locator("[data-test=page-rail]").waitFor();
    const main = await page.locator(".page__main").boundingBox();
    const scroller = await page.locator("[data-test=sessions]").evaluate((t) => { let e = t; while (e && getComputedStyle(e).overflowX === "visible") e = e.parentElement; return e?.scrollLeft ?? 0; });
    assert.equal(scroller, 0);
    for (const name of ["Coût", "Démarrée"]) {
      const head = await page.locator("[data-test=sessions] th", { hasText: name }).boundingBox();
      assert.ok(head.x >= main.x && head.x + head.width <= main.x + main.width, `« ${name} » ends at ${head.x + head.width}, the page at ${main.x + main.width}`);
    }
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "sessions-table.png") });   // for a demo, not a check
  } finally { await page.setViewportSize(wide); }
});

test("an archived session is woken by a message, and stays archived", EACH, async () => {
  await row("demo").locator("a").click();
  await atSession("demo");
  await page.fill("[data-test=message]", "réveille-toi");
  await page.click("button[type=submit][aria-label='Envoyer']");
  await said("Réponse à : réveille-toi").waitFor();
  assert.equal(await page.locator("button:has-text('Archiver')").count(), 0);
});

test("a file joined to a message is drawn in the conversation, and the run is told where it is", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/demo`);
  await hydrated();
  await page.locator("[data-test=message]").waitFor();
  const png = solid(240, 140, [30, 120, 160]);
  await page.setInputFiles("[data-test=picker]", [{ name: "photo.png", mimeType: "image/png", buffer: png }, { name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("des notes") }]);
  assert.equal(await page.locator("[data-test=chip]").count(), 2);
  await page.fill("[data-test=message]", "regarde ceci");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "composer-files.png") });   // for a demo, not a check
  await page.click("button[type=submit][aria-label='Envoyer']");
  await said("Réponse à : regarde ceci").waitFor();
  assert.equal(await page.locator("[data-test=chip]").count(), 0, "the files are sent, the chips gone");
  await page.waitForFunction(() => document.querySelector("[data-test=file-image] img")?.naturalWidth === 240);   // the gateway serves the image: its box is drawn before it is read
  assert.match(await page.locator("[data-test=file-link]").first().textContent(), /notes\.txt/);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "conversation-files.png") });   // for a demo, not a check
});

test("the sidebar folds and remembers it", EACH, async () => {
  await page.getByRole("button", { name: "Replier la barre" }).click();
  await page.waitForSelector(".shell[data-slim]");
  await page.reload();
  await page.waitForSelector(".shell[data-slim]");
  await hydrated();   // before, the button is only what the server drew: the click would be lost
  await page.getByRole("button", { name: "Déplier la barre" }).click();
  await page.waitForSelector(".shell:not([data-slim])");
});

test("above 1100 px the rail folds into a gutter: its button, and an icon per section that opens it alone in a popover; every page remembers it", EACH, async () => {
  const rail = page.locator("[data-test=page-rail]");
  const fold = page.locator("[data-test=aside-fold]");
  const gutter = page.locator("[data-test=rail-gutter] button");
  const width = (sel) => page.evaluate((s) => document.querySelector(s).getBoundingClientRect().width, sel);
  const clear = () => page.evaluate(() => {
    const box = (s) => document.querySelector(s).getBoundingClientRect();
    const meet = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
    const rail = box("[data-test=page-rail]");
    const buttons = [...document.querySelectorAll("[data-test=aside-fold], [data-test=rail-gutter] button")].map((b) => b.getBoundingClientRect()).filter((r) => r.width);
    const shown = (r) => { const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!top?.closest("#page-rail button"); };
    return { onTop: buttons.every(shown), inRail: buttons.every((r) => r.left >= rail.left && r.right <= rail.right && r.bottom <= rail.bottom),
      apart: buttons.every((r, i) => buttons.every((o, j) => i === j || !meet(r, o))), content: meet(rail, box(".page__main")), header: meet(rail, box(".topbar")) };
  });
  const CLEAR = { onTop: true, inRail: true, apart: true, content: false, header: false };
  try {
    for (const w of [1120, 1280, 1600]) {
      await page.setViewportSize({ width: w, height: 800 });
      await page.goto(`${BASE}/observability/sessions/demo`);
      await page.locator("[data-test=chat]").waitFor();
      await rail.getByText("Environnement").waitFor();
      assert.equal(await page.locator("[data-test=aside-open]").isVisible(), false);
      assert.equal(await gutter.first().isVisible(), false);
      assert.deepEqual(await clear(), CLEAR, `${w} px, unfolded`);
      await rail.getByRole("button", { name: "Métriques" }).click();
      await page.locator("[data-test=metrics]").waitFor({ state: "hidden" });
      const before = await width(".page__main");
      await fold.click();
      await rail.getByText("Environnement").waitFor({ state: "hidden" });
      assert.ok(await width(".page__main") > before + 250);
      assert.equal(await fold.getAttribute("aria-label"), "Déplier le panneau");
      assert.equal(await page.evaluate(() => document.activeElement?.dataset.test), "aside-fold");
      assert.deepEqual(await gutter.evaluateAll((bs) => bs.map((b) => b.getAttribute("aria-label"))),
        await rail.locator(".fold__title").evaluateAll((ss) => ss.map((s) => s.textContent)));
      assert.ok((await gutter.count()) >= 3);
      assert.deepEqual(await clear(), CLEAR, `${w} px, folded`);
      const main = await page.evaluate(() => JSON.stringify(document.querySelector(".page__main").getBoundingClientRect()));
      await page.locator("[data-test=rail-gutter]").getByRole("button", { name: "Métriques" }).click();
      await page.locator("[data-test=rail-peek] [data-test=metrics]").waitFor();
      assert.equal(await page.evaluate(() => document.activeElement?.textContent), "Métriques");
      assert.equal(await page.evaluate(() => document.activeElement?.id), "page-rail-peek-title");
      assert.equal(await fold.getAttribute("aria-expanded"), "false");
      assert.equal(await page.evaluate(() => JSON.stringify(document.querySelector(".page__main").getBoundingClientRect())), main);
      await page.keyboard.press("Escape");
      await page.locator("[data-test=rail-peek]").waitFor({ state: "hidden" });
      assert.equal(await page.evaluate(() => document.activeElement?.getAttribute("aria-label")), "Métriques");
      assert.equal(await fold.getAttribute("aria-expanded"), "false");
      await page.goto(`${BASE}/observability/sessions`);
      await page.locator("[data-test=rail-gutter]").getByRole("button", { name: "Capacité" }).waitFor();
      await page.reload();
      await page.locator("[data-test=rail-gutter]").getByRole("button", { name: "Capacité" }).waitFor();
      await rail.locator("[data-test=capacity]").waitFor({ state: "hidden" });
      assert.deepEqual(await clear(), CLEAR, `${w} px, index folded`);
      await page.getByRole("button", { name: "Déplier le panneau" }).click();
      await rail.locator("[data-test=capacity]").waitFor();
    }
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("on a wide screen the page takes the whole main column, beside the sidebar and with its rail", EACH, async () => {
  await page.setViewportSize({ width: 2400, height: 900 });
  const gap = () => page.evaluate(() => {
    const main = document.querySelector("#main").getBoundingClientRect();
    return main.right - document.querySelector(".page").getBoundingClientRect().right;
  });
  try {
    await page.goto(`${BASE}/observability/sessions/demo`);
    await page.locator("[data-test=chat]").waitFor();
    assert.equal(await gap(), 0);
    await page.goto(`${BASE}/observability/sessions`);
    await page.locator("[data-test=capacity]").waitFor();
    assert.equal(await gap(), 0);
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("on a phone the rail is a panel: hidden, opened from the header, closed by its cross, the scrim or Escape", EACH, async () => {
  await page.setViewportSize({ width: 390, height: 844 });
  const rail = page.locator("[data-test=page-rail]");
  const open = page.locator("[data-test=aside-open]");
  try {
    await page.goto(`${BASE}/observability/sessions/demo`);
    await page.locator("[data-test=chat]").waitFor();
    await rail.waitFor({ state: "hidden" });
    await open.click();
    await rail.waitFor({ state: "visible" });
    assert.equal(await open.getAttribute("aria-expanded"), "true");
    await rail.getByText("Environnement").waitFor();
    await rail.getByRole("button", { name: "Fermer le panneau" }).click();
    await rail.waitFor({ state: "hidden" });
    await open.click();
    await page.locator(".page__scrim").click({ position: { x: 10, y: 400 } });
    await rail.waitFor({ state: "hidden" });
    await open.click();
    await rail.waitFor({ state: "visible" });
    await page.keyboard.press("Escape");
    await rail.waitFor({ state: "hidden" });
    await page.goto(`${BASE}/observability/sessions`);
    await open.waitFor();
    await rail.waitFor({ state: "hidden" });
    await open.click();
    await rail.locator("[data-test=capacity]").waitFor();
    await page.keyboard.press("Escape");
    await rail.waitFor({ state: "hidden" });
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  await page.goto(`${BASE}/observability/sessions/demo`);
  await rail.waitFor({ state: "visible" });
  assert.equal(await open.isVisible(), false);
});

test("the palette, the style and the mode are chosen at the foot of the sidebar, not in the header, and remembered; a browser with no choice has Orbite, dark", EACH, async () => {
  const dataset = (key) => page.evaluate((k) => document.documentElement.dataset[k], key);
  const dark = () => page.evaluate(() => document.documentElement.classList.contains("dark"));
  assert.equal(await page.locator(".topbar [data-test=appearance-palette], .topbar [data-test=appearance-style], .topbar [data-test=appearance-mode]").count(), 0);
  assert.equal(await dataset("palette"), "orbite");
  assert.equal(await dataset("style"), "orbite");
  assert.equal(await dark(), true);
  const choose = async (group, name) => {
    if (!(await page.locator(`[data-test=appearance-${group}]`).isVisible())) await page.locator("#rail [data-test=appearance]").click();
    await page.locator(`[data-test=appearance-${group}]`).getByRole("button", { name }).click();
  };
  const offered = (group) => page.locator(`[data-test=appearance-${group}]`).getByRole("button").allInnerTexts();
  if (!(await page.locator("[data-test=appearance-palette]").isVisible())) await page.locator("#rail [data-test=appearance]").click();
  await page.locator("[data-test=appearance-palette]").waitFor();   // allInnerTexts waits for nothing: the menu may not be drawn yet
  assert.deepEqual((await offered("palette")).sort(), ["Contraste", "Orbite"]);   // the core ships Orbite, and Contraste for the accessibility
  assert.deepEqual(await offered("style"), ["Orbite"]);
  await choose("palette", "Contraste");   // the two are chosen apart: the style stays
  await page.waitForFunction(() => document.documentElement.dataset.palette === "contraste");
  assert.equal(await dataset("style"), "orbite");
  await choose("mode", "Clair");
  await page.waitForFunction(() => !document.documentElement.classList.contains("dark"));
  await page.reload();
  await page.locator("#rail").waitFor();
  assert.equal(await dataset("palette"), "contraste");
  assert.equal(await dataset("style"), "orbite");
  assert.equal(await dark(), false);
  const ground = await page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor);
  assert.notEqual(ground, "rgba(0, 0, 0, 0)");
  await choose("palette", "Orbite");   // back to the default: the next tests begin from it
  await choose("style", "Orbite");
  await choose("mode", "Sombre");
  await page.waitForFunction(() => document.documentElement.classList.contains("dark") && document.documentElement.dataset.palette === "orbite" && document.documentElement.dataset.style === "orbite");
  await page.keyboard.press("Escape");
});

test("a remembered choice the core no longer ships opens on Orbite, with no error", EACH, async () => {
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  try {
    await context.addCookies([{ name: "debussy-palette", value: "strip", url: BASE }, { name: "debussy-style", value: "estampe", url: BASE }, { name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
    const old = await context.newPage();
    const errors = [];
    old.on("pageerror", (e) => errors.push(e.message));
    old.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await old.goto(`${BASE}/observability/sessions`);
    await old.locator("#rail").waitFor();
    assert.equal(await old.evaluate(() => document.documentElement.dataset.palette), "orbite");
    assert.equal(await old.evaluate(() => document.documentElement.dataset.style), "orbite");
    assert.deepEqual(errors, []);
  } finally {
    await context.close();
  }
});

test("a session created without a name gets one, with the chosen model and effort", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.click("[data-test=new-session]");
  await page.fill("textarea", "sans nom");
  await page.locator("[data-test=model]").getByRole("button", { name: "Opus" }).click();
  await page.locator("[data-test=effort]").getByRole("button", { name: "Haut", exact: true }).click();
  await page.click("button[type=submit]:has-text('Démarrer')");
  await page.waitForURL(/\/observability\/sessions\/[0-9a-f-]{36}$/);
  await said("Réponse à : sans nom").waitFor();
  assert.match(await page.locator("nav.crumbs").innerText(), /Session-[0-9a-f]+/);
  assert.match(await page.locator("[data-test=env]").innerText(), /Opus 5\.5 · high/);   // asked opus: the model served and the effort are in the rail
});

test("a session that delegates shows its tree: the sequence, and the exact brief in the panel beside it", EACH, async () => {
  await page.setViewportSize({ width: 1800, height: 900 });   // the rail takes its share: the tree is wide enough for the panel beside it
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.click("[data-test=new-session]");
  await page.fill("textarea", "Pilote.\nDELEGATE name=sous-a title=Partie A : le store role=writer brief=Écris la partie A : le store, avec ses tests.\nMerci.");
  await page.getByText("Plus d'options").click();
  await page.fill("[data-test=name]", "mere");
  await page.fill("input[placeholder=\"/chemin/du/projet\"]", tmp);
  await page.click("button[type=submit]:has-text('Démarrer')");
  await atSession("mere");
  await tab("Arbre").click();
  await page.locator("[data-test=session-tab] button", { hasText: "Arbre · 2" }).waitFor();
  assert.equal(await tab("Arbre").innerText(), "Arbre · 2");
  assert.equal(await page.locator("[data-test=column]").count(), 3);
  // what each column draws: its text, not the <title> inside it (the full name, a tooltip)
  const names = await page.locator("[data-test=column] .seq__name").evaluateAll((els) => els.map((e) => [...e.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE).map((n) => n.textContent).join("")));
  assert.deepEqual(names, ["Directeur", "mere", "sous-a"]);
  assert.match(await page.locator("[data-test=sequence]").textContent(), /Partie A : le store/);
  await page.locator("[data-test=arrow]", { hasText: "Écris la partie A" }).locator(".seq__label").click();
  assert.equal(await page.locator("[data-test=link-title]").innerText(), "mere ⇄ sous-a");
  const chosen = page.locator("[data-test=link-item][data-selected] [data-test=link-body]");
  assert.equal(await chosen.innerText(), "Écris la partie A : le store, avec ses tests.");
  const [seq, panel] = await Promise.all([page.locator("[data-test=sequence]").boundingBox(), page.locator("[data-test=link-panel]").boundingBox()]);
  assert.ok(panel.x >= seq.x + seq.width - 1 && Math.abs(panel.y - seq.y) < 40);
  // every column is in view: the diagram tightens its columns to the room the panel leaves
  const svg = await page.locator("[data-test=sequence] svg").boundingBox();
  assert.ok(svg.width <= seq.width + 1, `the sequence fits (${svg.width} ≤ ${seq.width})`);
  await page.getByText("Réponse à : Écris la partie A : le store, avec ses tests.", { exact: true }).waitFor();
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("on a narrow screen the link panel is a sheet that a click opens and Escape closes", EACH, async () => {
  await page.setViewportSize({ width: 600, height: 800 });
  await page.goto(`${BASE}/observability/sessions/mere?view=tree`);
  await page.locator("[data-test=tree]").waitFor();
  assert.equal(await page.locator("[data-test=link-panel]").isVisible(), false);
  await page.locator("[data-test=arrow]", { hasText: "Écris la partie A" }).locator(".seq__label").click();
  await page.locator("[data-test=link-panel]").waitFor({ state: "visible" });
  assert.match(await page.locator("[data-test=link-body]").first().innerText(), /Écris la partie A/);
  await page.keyboard.press("Escape");
  await page.locator("[data-test=link-panel]").waitFor({ state: "hidden" });
  await page.locator("[data-test=arrow]", { hasText: "Écris la partie A" }).locator(".seq__label").click();
  await page.locator("[data-test=close]").click();
  await page.locator("[data-test=link-panel]").waitFor({ state: "hidden" });
  await page.setViewportSize({ width: 1200, height: 800 });
});

// A column of the tree by the name it draws (its <title>, the full name, is inside its text: a filter on the text would read both).
const column = (name) => page.locator("[data-test=column] .seq__name").filter({ has: page.locator("title", { hasText: new RegExp(`^${name}$`) }) });

test("a click on a sub-session's column inspects it beside the tree: its conversation, its page one click away, Escape closes it", EACH, async () => {
  await page.setViewportSize({ width: 1800, height: 900 });
  await page.goto(`${BASE}/observability/sessions/mere?view=tree`);
  await page.locator("[data-test=tree]").waitFor();
  await column("Directeur").click();   // the Director has no session to enter
  assert.equal(await page.locator("[data-test=inspect]").count(), 0);
  await column("sous-a").click();
  await page.locator("[data-test=inspect]").waitFor();
  assert.equal(await page.locator("[data-test=inspect-name]").innerText(), "sous-a");
  await page.getByText("Écris la partie A : le store, avec ses tests.").first().waitFor();
  assert.equal(await page.locator("[data-test=link-panel]").count(), 0, "the inspector takes the link's place");
  assert.match(await page.locator("[data-test=inspect-open]").getAttribute("href"), /\/observability\/sessions\/[0-9a-f-]{36}$/);
  await page.keyboard.press("Escape");
  await page.locator("[data-test=inspect]").waitFor({ state: "detached" });
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("the title is edited from the page header and the tree shows the new one", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions/sous-a`);
  await hydrated();
  assert.equal(await page.locator("[data-test=title-text]").innerText(), "Partie A : le store");
  await page.click("[data-test=title-edit]");
  await page.fill("[data-test=title-input]", "Partie A, revue");
  await page.click("[data-test=title-save]");
  await page.waitForFunction(() => document.querySelector("[data-test=title-text]")?.textContent === "Partie A, revue");
  await tab("Arbre").click();
  await page.locator("[data-test=tree]").waitFor();
  await page.locator("[data-test=sequence]", { hasText: "Partie A, revue" }).waitFor();   // the tree is read again after the header
  await page.click("[data-test=title-edit]");
  await page.fill("[data-test=title-input]", "");
  await page.click("[data-test=title-save]");
  await page.getByText("sans titre").waitFor();
});

test("the table is paged by the gateway, and the page, the search and the size live in the URL", EACH, async () => {
  for (let i = 1; i <= 12; i++) {   // more than a page of 10 (the gateway holds what the cap does not let run)
    const r = await gateway(`/sessions`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name: `pg-${String(i).padStart(2, "0")}`, text: "page", start: { cwd: tmp } }) });
    assert.equal(r.status, 201);
  }
  const { total } = await (await gateway(`/sessions?limit=1&roots=true`)).json();
  assert.ok(total > 10);
  const rows = page.locator("[data-test=session-row]");
  const range = page.locator("[data-test=range]");
  await page.goto(`${BASE}/observability/sessions?size=10`);
  await hydrated();
  await range.waitFor();
  assert.equal((await range.innerText()).trim(), `1–10 sur ${total}`);
  assert.equal(await rows.count(), 10);
  await page.getByRole("button", { name: "Page suivante" }).click();
  await page.waitForURL(/page=2/);
  await page.waitForFunction((t) => document.querySelector("[data-test=range]")?.textContent?.trim().startsWith("11–") && document.querySelectorAll("[data-test=session-row]").length === Math.min(10, t - 10), total);
  await page.reload();
  await page.waitForFunction(() => document.querySelector("[data-test=range]")?.textContent?.trim().startsWith("11–"));
  await page.fill("[data-test=search]", "pg-07");
  await page.waitForURL(/q=pg-07/);
  assert.ok(!page.url().includes("page="));
  await page.waitForFunction(() => document.querySelectorAll("[data-test=session-row]").length === 1);
  assert.equal((await range.innerText()).trim(), "1–1 sur 1");
  await page.fill("[data-test=search]", "");
  await page.waitForFunction(() => !location.search.includes("q="));
  await page.locator(".pager__size select").selectOption("50");
  await page.waitForURL(/size=50/);
  await page.waitForFunction((t) => document.querySelectorAll("[data-test=session-row]").length === t, total);
});

test("the header says on every page which Debussy runs and that a newer one is published; its popover checks, and leads to the instance's page", EACH, async () => {
  await page.goto(`${BASE}/observability/cards`);   // nobody checked: the gateway did, on its own, at start
  const pill = page.locator("[data-test=update-pill]");
  await page.locator("[data-test=update-pill][data-tone=warn]").waitFor();   // the browser draws the pill, then reads what is published
  assert.equal(await pill.getAttribute("aria-label"), `Debussy ${RUNNING} : Debussy 99.0.0 disponible`);
  assert.equal(await pill.getAttribute("data-tone"), "warn");
  await pill.click();
  const pop = page.locator("[data-test=update-pop]");
  assert.match(await pop.locator("[data-test=update-verdict]").innerText(), /1 version en retard : 99\.0\.0\./);
  await pop.locator("[data-test=check]").click();
  await pop.locator(".instance-pop__hint", { hasText: "Vérifié à l'instant" }).waitFor();
  assert.equal(await pop.locator("[data-test=apply]").count(), 0);   // a checkout is never updated by the console (ADR 0064 D2)
  await pop.locator("[data-test=update-pop-link]").click();
  await page.waitForURL(/\/instance$/);
  assert.match(await page.locator("[data-test=verdict]").innerText(), /1 version en retard : 99\.0\.0\./);
});

test("the instance's page says which instance runs, on which Debussy, and what waits for the Director", EACH, async () => {
  await page.goto(BASE);
  await page.locator("#rail [data-test=nav-instance]").click();
  await page.waitForURL(/\/instance$/);
  const identity = await page.locator("[data-test=identity]").innerText();
  assert.match(identity, /instance 0\.3\.0[\s\S]*acme\/demo[\s\S]*Debussy/);
  assert.ok(identity.includes(`Debussy ${RUNNING} · checkout`));   // the e2e runs Debussy from its checkout
  assert.equal(await page.locator("[data-test=product]").getAttribute("href"), "https://github.com/acme/demo");
  assert.match(await page.locator("[data-test=definition]").innerText(), /appliquée[\s\S]*Nom\s+Démo[\s\S]*Product\s+acme\/demo/);
  // What waits, the most pressing first: Debussy is behind (a checkout, which the console never updates), the instance has no session yet, and its
  // steward holds a post with no file (a template to pull).
  assert.deepEqual(await page.locator("[data-test=attention] li").evaluateAll((li) => li.map((l) => l.dataset.test)), ["attention-behind", "attention-no_session", "attention-unfilled"]);
  assert.match(await page.locator("[data-test=attention-unfilled]").innerText(), /instance agents pull --template instance-steward/);
  assert.match(await page.locator("[data-test=attention-behind]").innerText(), /Debussy 99\.0\.0 est publié/);
  assert.equal(await page.locator("[data-test=attention-act-update]").count(), 0);   // a checkout is never updated by the console (ADR 0064 D2)
  assert.equal(await page.locator("[data-test=apply]").count(), 0);
  await page.click("[data-test=check]");
  assert.match(await page.locator("[data-test=verdict]").innerText(), /1 version en retard : 99\.0\.0\./);
  assert.match(await page.locator("[data-test=rail-engine]").innerText(), /Suit\s+…\/debussy-e2e-aside-\w+\/upstream/);
  assert.match(await page.locator("[data-test=rail-repo]").innerText(), /Id\s+demo[\s\S]*…\/debussy-e2e-aside-\w+\/demo/);
  assert.match(await page.locator("[data-test=rail-state]").innerText(), /Pause\s+non/);
});

test("the keyboard goes everywhere: g and a letter, u a level up, / to the search, ⌘K or ? the palette; the instance chooses its keys", EACH, async () => {
  await page.goto(`${BASE}/observability/queue`);   // not the page « g o » goes to: its address says when it got there
  await hydrated();
  await answered(page);   // the keys are the default ones until the instance's are read, which come with the page unless they are late
  await keys("g", "o");
  await page.waitForURL(/\/observability\/sessions$/);
  await keys("g", "i");   // the instance gave its page « g d »: « g i » no longer goes there
  await page.waitForTimeout(1000);   // longer than the wait between two keys
  assert.match(page.url(), /\/observability\/\w+$/);
  await keys("g", "d");
  await page.waitForURL(/\/instance$/);
  assert.equal(await page.locator("[data-test=instance-shortcuts-said]").innerText(), "1 commande aux touches choisies par l'instance");
  const palette = page.locator("[data-test=palette]");
  await keys("?");
  await palette.waitFor();
  assert.match(await palette.innerText(), /Aller à\s*Accueil[\s\S]*Sessions[\s\S]*Console[\s\S]*Palette/);   // the Accueil heads « Aller à » (the list is windowed: the foot's pages are not all drawn, « Compte » is found below by typing)
  await page.keyboard.type("Compte");
  await page.waitForFunction(() => /Compte/.test(document.querySelector("[data-test=palette] [role=option]")?.textContent ?? ""));
  await keys("Enter");
  await page.waitForURL(/\/account$/);
  await palette.waitFor({ state: "detached" });
  await keys(`${metaKey()}+k`);
  await palette.waitFor();
  await keys("Escape");
  await palette.waitFor({ state: "detached" });
  assert.equal(await page.locator("[data-test=palette-open] kbd").count(), 2);
  await page.click("[data-test=palette-open]");
  await palette.waitFor();
  await keys("Escape");
  await palette.waitFor({ state: "detached" });
  await keys("g", "h");
  await page.waitForURL(`${BASE}/`);
  // « / » puts the focus on the page's search, where a key is a letter, not a command; ⌘B folds the sidebar, even there
  await keys("g", "s");
  await page.waitForURL(/\/observability\/sessions/);
  const search = page.locator("[data-test=search]");
  await search.waitFor();   // the address changes before the page is drawn
  await keys("/");
  assert.ok(await search.evaluate((el) => el === document.activeElement));
  await keys("g", "o");
  assert.equal(await search.inputValue(), "go");
  await search.fill("");
  await keys(`${metaKey()}+b`);
  await page.waitForSelector(".shell[data-slim]");
  await keys(`${metaKey()}+b`);
  await page.waitForSelector(".shell:not([data-slim])");
  await page.goto(`${BASE}/instance/boards/${SELF}`);
  await page.locator("nav[aria-label=\"Fil d'Ariane\"] a", { hasText: "Boards" }).waitFor({ state: "attached" });   // squeezed by a long name, it is there
  await hydrated();
  await keys("u");
  await page.waitForURL(/\/instance\/boards$/);
});

const cardRow = (title) => page.locator("[data-test=card-row]", { hasText: title });
const fileMode = () => page.locator("[data-test=board-mode] button", { hasText: "Fichier" }).click();
const crumbs = () => page.locator("nav[aria-label=\"Fil d'Ariane\"]");

test("every card is explored from a tab of Observabilité, none at first", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await page.click("#rail nav a:has-text('Observabilité')");
  await page.click("[data-test=tab-Cartes]");
  await page.waitForURL(/\/observability\/cards$/);
  await page.getByText("Aucune carte.").waitFor();
  await page.locator("[data-test=nav-observability][aria-current=page]").waitFor();
  assert.match(await crumbs().innerText(), /^Observabilité\s+Cartes$/);
  assert.equal(await page.locator("[data-test=new-card]").count(), 0);
});

test("a card is created in its board and seen there: what is asked, its state as a plain word, its journal", EACH, async () => {
  await page.locator(`#rail nav a[data-test=nav-board-${SELF}]`).click();
  await page.waitForURL(new RegExp(`/boards/${SELF}$`));
  await page.click("[data-test=board-new-card]");
  assert.equal(await page.locator("button:has-text('Créer la carte')").isDisabled(), true);
  await page.fill("[data-test=board-new-card-title]", "Le tableau des cartes");
  await page.fill("[data-test=board-new-card-brief]", "Une page qui liste les cartes.\nEt une autre pour en voir une.\n\n## Détails\n\n" + Array.from({ length: 10 }, (_, i) => `- le point **${i + 1}** de la demande`).join("\n"));
  await page.click("button:has-text('Créer la carte')");
  await page.locator("[data-test=board-state-draft] [data-test=board-card] a", { hasText: "Le tableau des cartes" }).click();
  await page.waitForURL("**/cards/1");
  await page.locator("[data-test=card-meta]", { hasText: "n° 1" }).waitFor();
  assert.equal(await page.locator(".page-head [data-test=card-brief-toggle]").count(), 0);
  assert.equal(await page.locator(".card-dash [data-test=card-brief]").count(), 0);
  const brief = page.locator("[data-test=card-brief]");   // open by default, held to about four lines
  assert.equal(await page.locator(".fold[data-open] .fold__title", { hasText: "Description" }).count(), 1);
  assert.match(await brief.innerText(), /Une page qui liste les cartes\.\nEt une autre/);
  const clamp = brief.locator(".clamp__box");
  assert.ok((await clamp.evaluate((el) => el.scrollHeight - el.clientHeight)) > 0, "the long description is cut");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-brief-1-folded.png") });   // for a demo, not a check
  await brief.locator("[data-test=clamp-toggle]").click();
  assert.equal(await brief.locator("h4", { hasText: "Détails" }).count(), 1);
  assert.equal(await brief.locator("li strong").count(), 10);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-brief-2-unfolded.png") });
  await brief.locator("[data-test=clamp-toggle]").click();
  assert.equal(await page.locator("[data-test=card-state]").first().evaluate((e) => e.title || e.textContent.trim()), "draft");
  const metaBox = page.locator(".page-head [data-test=card-meta]");
  assert.match(await metaBox.innerText(), /^n° 1$/);   // at 1200 px the header's container is under 900 px: the meta gives up its type and its Director, which the rail repeats
  const meta = await metaBox.evaluate((el) => el.textContent.trim());   // all three are in the page all the same
  assert.match(meta, /^n° 1\s*Carte\s*Directeur : jc$/);
  assert.doesNotMatch(meta, /board|créée par/);
  await goTab("journal");
  await page.locator("[data-test=journal] li").first().waitFor();
  assert.equal(await page.locator("[data-test=journal] li").count(), 2);
  await crumbs().locator("[aria-current=page]", { hasText: "Journal" }).waitFor();
  assert.match(await crumbs().innerText(), /Auto-amélioration\s+Le tableau des cartes\s+Journal/);
  await openDiff();
  await crumbs().locator("[aria-current=page]", { hasText: "Diff" }).waitFor();
  await goTab("journal");
  await crumbs().locator("[aria-current=page]", { hasText: "Journal" }).waitFor();
  await page.locator(`[data-test=nav-board-${SELF}][aria-current=page]`).waitFor();
});

test("the reader's time zone is the browser's from the first render: Tokyo's hours from a Debussy in UTC, and no hydration warning", EACH, async () => {
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 }, timezoneId: "Asia/Tokyo" });
  const jar = [{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }];
  const tokyo = (iso) => new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Tokyo", hourCycle: "h23", hour: "2-digit", minute: "2-digit" }).format(new Date(iso));
  const times = (html) => [...html.matchAll(/<time[^>]*datetime="([^"]+)"[^>]*>(\d\d:\d\d)/g)].map(([, at, shown]) => [at, shown]);
  try {
    await context.addCookies(jar);
    const visit = await context.newPage();
    const problems = [];
    visit.on("console", (m) => m.type() === "error" && problems.push(m.text()));
    visit.on("pageerror", (e) => problems.push(e.message));
    await visit.goto(`${BASE}/boards/${SELF}/cards/1?vue=journal`);
    await visit.locator("[data-test=journal] time").first().waitFor();
    await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    // (a) the browser's zone is kept, once the page is hydrated
    await visit.waitForFunction(() => document.cookie.includes("debussy-zone="));   // useCookie encodes the value: « Asia%2FTokyo »
    assert.equal(decodeURIComponent((await context.cookies()).find((c) => c.name === "debussy-zone")?.value ?? ""), "Asia/Tokyo");
    const shownNow = await visit.locator("[data-test=journal] time").evaluateAll((els) => els.map((e) => [e.getAttribute("datetime"), e.textContent.slice(0, 5)]));
    assert.ok(shownNow.length > 0);
    for (const [at, shown] of shownNow) assert.equal(shown, tokyo(at), at);
    // (b) the server's own HTML, asked with the cookie the browser now holds, already draws Tokyo's hours
    const html = await (await context.request.get(`${BASE}/boards/${SELF}/cards/1?vue=journal`)).text();
    const drawn = times(html);
    assert.ok(drawn.length > 0, "the server draws the journal's times");
    for (const [at, shown] of drawn) assert.equal(shown, tokyo(at), `server: ${at}`);
    // (c) a reload draws the same on both sides: no hydration mismatch
    await visit.reload();
    await visit.locator("[data-test=journal] time").first().waitFor();
    await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    assert.deepEqual(problems.filter((m) => /hydrat|mismatch/i.test(m)), []);
    assert.equal(await visit.locator("[data-test=journal] time").first().innerText().then((t) => t.slice(0, 5)), tokyo(await visit.locator("[data-test=journal] time").first().getAttribute("datetime")));
  } finally {
    await context.close();
  }
});

// For a demo, not a check (E2E_SHOTS, E2E_SHOT_PREFIX): the screens a browser in Tokyo reads, drawn by a Debussy in UTC.
test("demo: the card's journal and the machine, read from Tokyo", { ...EACH, skip: !process.env.E2E_SHOTS }, async () => {
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 }, timezoneId: "Asia/Tokyo" });
  try {
    await context.addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
    const shot = await context.newPage();
    for (const [screen, path, ready] of [["carte", `/boards/${SELF}/cards/1`, "[data-test=journal] time"], ["hote", "/observability/host", "text=relevé le"]]) {
      await shot.goto(`${BASE}${path}`);
      await shot.locator(ready).first().waitFor();
      await shot.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      await new Promise((r) => setTimeout(r, 1000));   // the zone is applied after hydration
      await shot.screenshot({ path: join(process.env.E2E_SHOTS, `demo-73-${process.env.E2E_SHOT_PREFIX}-${screen}.png`) });
    }
  } finally {
    await context.close();
  }
});

test("the rail offers no move: the state is changed by the CLI, as a handler does, and the journal says so", EACH, async () => {
  await openFold("Réglages");
  assert.equal(await page.locator("[data-test=card-move]").count(), 0);
  assert.equal(debussy("card", "state", "--id", "1", "--to", "on-hold").status, 0);
  await page.reload();
  await page.waitForFunction(() => ((e) => e?.title || e?.textContent.trim())(document.querySelector("[data-test=card-state]")) === "on-hold");
  await goTab("journal");
  await page.waitForFunction(() => document.querySelectorAll("[data-test=journal] li").length === 3);
  await page.locator("[data-test=journal] li", { hasText: /jc a passé la carte à En attente/ }).waitFor();
});

test("the sessions a card owns are in its rail", EACH, async () => {
  const r = await gateway(`/sessions`, {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ name: "orch-1", text: "au travail", start: { owner: "card:1", cwd: tmp } }),
  });
  assert.equal(r.status, 201);
  // Its sessions are listed under the agents that intervened, a session of no agent under the last entry, « Sans agent ».
  await openFold("Conversations");
  await page.locator("[data-test=rail-agents] .rail-agent-row", { hasText: "Sans agent" }).locator("[data-test=sessions-toggle-]").click();
  await page.locator("[data-test=sessions-of-] a", { hasText: "orch-1" }).click();
  await page.waitForURL(/\/observability\/sessions\//);
  // A session of a card is drawn under it, under its board: Board › Carte › Session, and the card's crumb leads back to it.
  await crumbs().locator("[aria-current=page]", { hasText: "orch-1" }).waitFor();
  // the page's own crumbs (Sessions › orch-1) stand until the card's trail is read, in the browser: wait for it, not for its name
  await crumbs().locator("a", { hasText: "Le tableau des cartes" }).waitFor();
  assert.match(await crumbs().innerText(), /Auto-amélioration\s+Le tableau des cartes\s+Orch-1/);
  await crumbs().locator("a", { hasText: "Le tableau des cartes" }).click();
  await page.waitForURL("**/cards/1");
});

test("the list shows the cards, each opening in its board; a card is archived in two steps, leaves its board and keeps its page", EACH, async () => {
  await page.goto(`${BASE}/observability/cards`);
  await cardRow("Le tableau des cartes").waitFor();
  // its state, then what it is doing (any word: Table.test.ts says which), then its board by its name, never its id
  assert.match(await cardRow("Le tableau des cartes").innerText(), /on-hold\t[^\t]+\tAuto-amélioration/);
  await cardRow("Le tableau des cartes").locator("a").click();
  await page.waitForURL("**/cards/1");
  await page.goto(`${BASE}/boards/${SELF}`);
  // The board's journal, in its rail, folded (read and drawn once opened): its cards' lines, each naming its card; a state keeps those written while a card was there.
  await openFold("Journal");
  const journal = page.locator("[data-test=page-rail] [data-test=journal]");
  await journal.locator("[data-test=journal-owner]", { hasText: "n° 1 · Le tableau des cartes" }).first().waitFor();
  await hydrated();
  await page.selectOption("[data-test=board-journal-state]", "on-hold");
  await page.waitForFunction(() => document.querySelectorAll("[data-test=page-rail] [data-test=journal] li").length === 1);
  await journal.locator("li", { hasText: /jc a passé la carte à En attente/ }).waitFor();
  await page.selectOption("[data-test=board-journal-state]", "");
  // « Incidents » keeps the lines of that kind only (`kind=incident` on the read); a session writes one (the Director cannot: ADR 0065 D6), the page finds it
  // on its next tick; the filter shows it alone, the state's filter beside it combines, and « Tout » gives all the lines back.
  const writer = JSON.parse(debussy("session", "list", "--json").stdout).sessions[0];
  const flagged = spawnSync("uv", ["run", "debussy", "board", "incident", "--id", SELF, "--cause", "env", "--card", "1", "Le port est pris"], { cwd: core, env: { ...env, DEBUSSY_SESSION_ID: writer.id }, encoding: "utf8" });
  assert.equal(flagged.status, 0, flagged.stderr);
  const all = await journal.locator("li").count();
  const asked = [];
  const onRead = (req) => { if (req.url().includes("/api/journal?")) asked.push(new URL(req.url()).searchParams); };
  page.on("request", onRead);
  await page.selectOption("[data-test=journal-kinds]", "incidents");
  await page.waitForFunction(() => document.querySelectorAll("[data-test=page-rail] [data-test=journal] li").length === 1);
  await journal.locator("li", { hasText: /a signalé un incident \(env\) sur la carte 1 : Le port est pris/ }).waitFor();
  assert.ok(asked.some((q) => q.getAll("kind").join() === "incident"), "the read carries kind=incident");
  await page.selectOption("[data-test=board-journal-state]", "on-hold");
  await page.waitForFunction(() => document.querySelectorAll("[data-test=page-rail] [data-test=journal] li").length === 0);
  assert.ok(asked.some((q) => q.get("state") === "on-hold" && q.getAll("kind").join() === "incident"), "the state and the kind combine");
  await journal.getByText("Aucune ligne de ce genre.").waitFor();
  await page.selectOption("[data-test=board-journal-state]", "");
  await page.selectOption("[data-test=journal-kinds]", "");
  await page.waitForFunction((n) => document.querySelectorAll("[data-test=page-rail] [data-test=journal] li").length >= n, all);
  page.off("request", onRead);
  await page.click("[data-test=board-new-card]");
  await page.fill("[data-test=board-new-card-title]", "Une carte de trop");
  await page.click("button:has-text('Créer la carte')");
  const search = page.locator("[data-test=board-search]");
  await page.locator("[data-test=board-card]", { hasText: "Une carte de trop" }).waitFor();
  await search.fill("tableau");
  await page.waitForURL(new RegExp(`/boards/${SELF}\\?q=tableau$`));
  await page.locator("[data-test=board-card]", { hasText: "Une carte de trop" }).waitFor({ state: "detached" });
  assert.equal(await page.locator("[data-test=board-card]").count(), 1);
  await search.fill("#2");
  await page.locator("[data-test=board-card]", { hasText: "Le tableau des cartes" }).waitFor({ state: "detached" });
  assert.equal(await page.locator("[data-test=board-card]", { hasText: "Une carte de trop" }).count(), 1);
  await search.fill("zzz");
  await page.locator("[data-test=board-no-match]").waitFor();
  await search.fill("");
  await page.waitForURL(new RegExp(`/boards/${SELF}$`));
  await page.waitForFunction(() => document.querySelectorAll("[data-test=board-card]").length === 2);
  await page.locator("[data-test=board-card] a", { hasText: "Une carte de trop" }).click();
  await page.waitForURL("**/cards/2");
  await page.locator("[data-test=card-meta]", { hasText: "n° 2" }).waitFor();
  await openFold("Réglages");
  await page.click("[data-test=archive]");
  await page.locator("[data-test=archive-reason]").fill("en double");
  await page.press("[data-test=archive-reason]", "Enter");
  await page.waitForURL(new RegExp(`/boards/${SELF}$`));
  await page.locator("[data-test=board-card]", { hasText: "Le tableau des cartes" }).waitFor();
  assert.equal(await page.locator("[data-test=board-card]", { hasText: "Une carte de trop" }).count(), 0);
  await page.goto(`${BASE}/observability/cards`);
  await cardRow("Le tableau des cartes").waitFor();
  assert.equal(await page.locator("[data-test=tab-count-Missions]").count(), 0);   // a badge counts what asks for attention, never a total
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "observability-badges.png") });   // for a demo, not a check
  await page.goto(`${BASE}/cards/2?vue=journal`);
  await page.waitForURL("**/cards/2?vue=journal");
  await page.locator("[data-test=card-archived]").waitFor();
  await page.locator("[data-test=journal] li", { hasText: /jc a archivé la carte\s*:\s*en double/ }).waitFor();
  assert.equal(await page.locator("[data-test=archive]").count(), 0);
  assert.match(debussy("card", "show", "--id", "2").stdout, /archived\s+en double/);
});

test("the archived cards are listed apart; one is unarchived from its page and is back on its board", EACH, async () => {
  await page.goto(`${BASE}/observability/cards`);
  await page.locator("[data-test=card-filters]").getByRole("button", { name: "Archivées", exact: true }).click();
  await page.waitForURL("**/observability/cards?archived=1");
  await cardRow("Une carte de trop").waitFor();
  assert.equal(await cardRow("Le tableau des cartes").count(), 0);
  await cardRow("Une carte de trop").locator("a").click();
  await page.waitForURL("**/cards/2");
  await openFold("Réglages");
  await page.click("[data-test=card-unarchive]");
  await goTab("journal");
  await page.locator("[data-test=archive]").waitFor();
  assert.equal(await page.locator("[data-test=card-archived]").count(), 0);
  await page.locator("[data-test=journal] li", { hasText: /jc a désarchivé la carte/ }).waitFor();
  await page.goto(`${BASE}/boards/${SELF}`);
  await page.locator("[data-test=board-card]", { hasText: "Une carte de trop" }).waitFor();
});

test("a card with no board is seen among the cards, and archived leads back to them", EACH, async () => {
  const r = await gateway(`/cards`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title: "Une carte sans board" }),
  });
  assert.equal(r.status, 201);
  const { id } = await r.json();
  await page.goto(`${BASE}/cards/${id}`);
  await page.locator("[data-test=card-meta]", { hasText: `n° ${id}` }).waitFor();
  assert.doesNotMatch(await page.locator("[data-test=card-meta]").innerText(), /board/);
  assert.equal(await page.locator("[data-test=card-state]").first().innerText(), "sans état");
  // On a phone, in the panel: cancelling and Escape archive nothing and leave it open, the block fits, and a reason of spaces is none.
  await page.setViewportSize({ width: 390, height: 844 });
  try {
    const rail = page.locator("#page-rail");
    const focused = (name) => page.waitForFunction((n) => document.activeElement?.dataset.test === n, name);
    await page.click("[data-test=aside-open]");
    await openFold("Réglages");
    for (const cancel of [() => page.click("[data-test=archive-cancel]"), () => page.keyboard.press("Escape")]) {
      await page.click("[data-test=archive]");
      await focused("archive-reason");
      await cancel();
      await focused("archive");
      assert.equal(await rail.isVisible(), true);
    }
    await page.click("[data-test=archive]");
    await focused("archive-reason");
    assert.equal(await page.locator("[data-test=archive-reason]").evaluate((e) => getComputedStyle(e).fontSize), "16px");   // under it, iOS zooms
    assert.equal(await rail.evaluate((e) => e.scrollWidth <= e.clientWidth), true);
    for (const name of ["archive-reason", "archive-confirm", "archive-cancel"]) {
      const box = await page.locator(`[data-test=${name}]`).boundingBox();
      assert.ok(box.x >= 0 && box.x + box.width <= 390, name);
    }
    await archiveWithinReach("on a phone");
    await page.keyboard.type("   ");
    await page.click("[data-test=archive-confirm]");
    await page.waitForURL(/\/observability\/cards$/);
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  await page.goto(`${BASE}/cards/${id}?vue=journal`);
  const line = page.locator("[data-test=journal] li", { hasText: /jc a archivé la carte/ });
  await line.waitFor();
  assert.doesNotMatch(await line.innerText(), /a archivé la carte\s*:/);
});

// Within reach: what a click at its top and at its foot would hit is the control itself, not what covers it.
const reachable = (locator) => locator.evaluate((e) => {
  const r = e.getBoundingClientRect();
  return [r.top + 2, r.bottom - 2].every((y) => e.contains(document.elementFromPoint(r.x + r.width / 2, y)));
});
const archiveWithinReach = async (when) => {
  for (const name of ["archive-reason", "archive-confirm", "archive-cancel"]) assert.ok(await reachable(page.locator(`[data-test=${name}]`)), `${name}, ${when}`);
};

test("667:C1 at the foot of the rail, the whole archiving block is within reach, opened and refused", EACH, async () => {
  const r = await gateway(`/cards`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title: "Une carte au pied du rail", board: SELF }) });
  assert.equal(r.status, 201);
  const { id } = await r.json();
  const route = `**/api/cards/${id}/archive`;
  await page.setViewportSize({ width: 1280, height: 800 });
  try {
    await page.goto(`${BASE}/cards/${id}`);
    await openFold("Réglages");
    const button = page.locator("[data-test=archive]");
    await button.waitFor();
    // « Archiver » just above the strip that stays at the rail's foot.
    await button.evaluate((e) => {
      const rail = e.closest("#page-rail");
      rail.scrollTop += e.getBoundingClientRect().bottom - (rail.getBoundingClientRect().bottom - parseFloat(getComputedStyle(rail, "::after").height));
    });
    assert.ok(await reachable(button));
    await button.click();
    await page.waitForFunction(() => document.activeElement?.dataset.test === "archive-reason");
    await archiveWithinReach("opened");
    await page.route(route, (q) => q.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ detail: "la carte est au travail" }) }));
    await page.press("[data-test=archive-reason]", "Enter");
    const refusal = page.locator("#page-rail [role=alert]", { hasText: "au travail" });
    await refusal.waitFor();
    await page.waitForFunction(() => document.activeElement?.dataset.test === "archive-reason");
    await archiveWithinReach("refused");
    assert.ok(await reachable(refusal), "the refusal is within reach");
    await expected(409, `/cards/${id}/archive`);
  } finally {
    debussy("card", "archive", "--id", String(id));   // off the board for the tests that follow
    await page.unroute(route);
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("a pull request deposited on a card is seen on it with its state read from GitHub, opens in another tab, and is read again on demand", EACH, async () => {
  const url = "https://github.com/acme/demo/pull/12";
  const deposited = debussy("card", "artifact", "--id", "1", "--type", "pr", "--url", url, "--title", "Le tableau des cartes (PR)");
  assert.equal(deposited.status, 0, deposited.stderr);
  await page.goto(`${BASE}/boards/n-importe-quoi/cards/1?vue=pr`);   // the old address leads to /cards/1, whatever its board, the tab kept
  await page.waitForURL("**/cards/1?vue=pr");
  const row = page.locator("[data-test=card-panel] .card-linkrow");
  assert.match(await row.locator(".card-linkrow__title").innerText(), /Le tableau des cartes \(PR\)/);
  await row.locator("[data-test=card-link-state]", { hasText: "Ouverte" }).waitFor();
  assert.equal(await row.locator(".card-linkrow__source").innerText(), "PR GitHub");
  const open = row.locator("[data-test=card-link-open]");
  assert.deepEqual([await open.getAttribute("href"), await open.getAttribute("target")], [url, "_blank"]);
  writeFileSync(join(tmp, "runtime", "pr-state"), "MERGED");   // GitHub moved on: the page says so only when asked
  await page.click("[data-test=card-links-refresh]");
  await row.locator("[data-test=card-link-state]", { hasText: "Fusionnée" }).waitFor();
});

const boardCard = (title) => page.locator("[data-test=board-card]", { hasText: title });
// A refusal the test asks for reaches the browser as a failed request to `route`: it is taken off the errors, once. The browser may
// say it a moment after the page shows the refusal: it is waited for (30 s at most).
async function expected(status, route) {
  const at = () => errors.findIndex((e) => e.includes(`status of ${status}`) && e.endsWith(`${route})`));
  for (let i = 0; i < 1500 && at() < 0; i++) await new Promise((r) => setTimeout(r, 20));
  if (at() >= 0) errors.splice(at(), 1);
}

part(2);

test("the boards are a page of the instance: it lists them, says which files are none, and searches", EACH, async () => {
  await page.goto(`${BASE}/instance`);
  await hydrated();
  await page.click("[data-test=instance-boards-link]");
  await page.waitForURL("**/instance/boards");
  await page.locator("[data-test=board-row]", { hasText: "Auto-amélioration" }).waitFor();   // by its name: its id is copied, never read
  assert.match(await page.locator("[data-test=board-row]").innerText(), /Auto-amélioration[\s\S]*2 états, de Brouillon à En attente/);   // the course is a phrase, its chain the tip (UX 90)
  assert.match(await page.locator("[data-test=board-unloaded]").innerText(), new RegExp(`${DRAFT}\\.toml\\s+— .*au moins un état`));
  await page.fill("[data-test=board-search]", "zzz");
  await page.getByText("Aucun board ne correspond.").waitFor();
  await page.fill("[data-test=board-search]", "AUTO");
  await page.locator("[data-test=board-row]", { hasText: "Auto-amélioration" }).waitFor();
  assert.match(await crumbs().innerText(), /Instance\s+Boards/);
});

test("a board's row opens its configuration; its entry in the sidebar opens its cards, with the board's rail", EACH, async () => {
  await page.locator("[data-test=board-row] td", { hasText: "Brouillon" }).click();
  await page.waitForURL(`**/instance/boards/${SELF}`);
  await fileMode();
  await page.locator("[data-test=board-editor]").waitFor();
  await page.locator(`#rail nav a[data-test=nav-board-${SELF}]`, { hasText: "Auto-amélioration" }).click();
  await page.waitForURL(new RegExp(`/boards/${SELF}$`));
  await page.locator(`[data-test=nav-board-${SELF}][aria-current=page]`).waitFor();   // at the click: the page left is still there
  await page.locator("[data-test=board-columns]").waitFor();
  assert.equal(await page.locator(`[data-test=nav-board-${SELF}-mark]`).getAttribute("data-tint"), "teal");
  await page.locator("[data-test=board-mark][data-tint=teal][data-size=l]").waitFor();
  const tile = await page.locator("[data-test=board-mark]").evaluate((m) => [getComputedStyle(m).backgroundColor, m.querySelector(".mark__icon").getBoundingClientRect().width]);
  assert.notEqual(tile[0], "rgba(0, 0, 0, 0)");
  assert.ok(tile[1] > 0);
  await page.locator("[data-test=page-rail] [data-test=board-definition-link]").waitFor();
  await page.locator(".page-head [data-test=board-steward-pill]").waitFor();
  assert.equal(await page.locator("[data-test=page-rail] [data-test=board-conversation-new]").count(), 0);
  assert.equal(await page.locator("[data-test=page-rail] [data-test=board-recruits]").count(), 0);
  assert.equal(await page.locator("[data-test=page-rail] [data-test=board-tell]").count(), 0);
  await page.click("[data-test=board-more]");
  await page.click("[data-test=board-configure]");
  await page.waitForURL(`**/instance/boards/${SELF}`);
  await page.goto(`${BASE}/instance/boards`);
});

test("a board's configuration draws its workflow in its section États, with its states' table, and a draft redraws it and its facts lead to the draft's line; the file's mode holds the file alone, and says at once why a draft does not read", EACH, async () => {
  await page.goto(`${BASE}/instance/boards/${SELF}`);
  await hydrated();
  assert.equal(await page.locator("[data-test=board-settings-states]").getAttribute("data-open"), null);
  await page.click("[data-test=board-tile-states]");
  await page.locator("[data-test=board-settings-states] [data-test=board-flow-state-on-hold]").waitFor();
  assert.equal(await page.locator("[data-test=board-settings-states] [data-test=board-flow-facts]").count(), 0);
  const facts = page.locator("[data-test=page-rail] [data-test=board-rail-workflow] [data-test=board-flow-facts]");
  assert.ok(await page.locator("[data-test=board-settings-states] tr[data-test=board-state-on-hold]").count());
  assert.equal(await page.locator("[data-test=board-settings-states] [data-test=board-state-capacity]").count(), 0);
  await page.locator("[data-test=board-settings-states] [data-test=board-flow-state-on-hold]").click();
  assert.match(await facts.innerText(), /On y vient de partout/);
  await page.goto(`${BASE}/instance/boards/${SELF}?vue=fichier`);
  await hydrated();
  await page.locator("[data-test=board-editor]").waitFor();
  assert.equal(await page.locator("[data-test=board-flow-state-on-hold]").count(), 0);
  assert.equal(await page.locator("[data-test=board-groups]").count(), 0);
  assert.equal(await page.locator("[data-test=board-clone-block]").count(), 0);
  const text = await page.inputValue("[data-test=board-editor]");
  await page.fill("[data-test=board-editor]", text + '[[states]]\nid = "review"\nlabel = "Revue"\nfrom = ["on-hold", "done"]\n[[states]]\nid = "done"\nlabel = "Fini"\nfrom = ["review"]\nwhen = { artifact = "pr" }\nend = "success"\n'
    + '[[states]]\nid = "dropped"\nlabel = "Abandonné"\nfrom = ["draft", "on-hold", "review"]\nend = "failure"\n');
  await page.waitForTimeout(1500);   // the typing pauses: the draft is asked of the check, nothing saved
  await page.locator("[data-test=board-mode] button", { hasText: "Vue" }).click();
  await page.waitForURL(/\/instance\/boards\/[^?]+$/);
  await page.click("[data-test=board-tile-states]");
  await page.locator("[data-test=board-settings-states] [data-test=board-flow-state-done]").waitFor();
  await page.locator("[data-test=board-settings-states] [data-test=board-flow-state-done]").click();
  assert.match(await facts.innerText(), /par le handler\nLa PR\nune pièce déposée/);
  await page.click("[data-test=board-flow-reveal]");
  await page.locator("[data-test=board-editor]").waitFor();
  await page.waitForFunction(() => document.activeElement === document.querySelector("[data-test=board-editor]"));
  await page.fill("[data-test=board-editor]", text + "[[states]]\n");
  await page.locator("[data-test=board-flow-problem]").waitFor();
  await expected(422, "/api/boards/check");
  await page.goto(`${BASE}/instance/boards`);
});

test("a draft edited in the file mode shows on the view as a banner: the view keeps the active definition, and going back to the file clears it", EACH, async () => {
  await page.goto(`${BASE}/instance/boards/${SELF}`);
  await hydrated();
  await page.locator("[data-test=board-health]").waitFor();
  assert.equal(await page.locator("[data-test=board-editor]").count(), 0);
  assert.equal(await page.locator("[data-test=board-health-draft]").count(), 0);
  await fileMode();
  await page.waitForURL(/\?vue=fichier$/);
  await page.fill("[data-test=board-editor]", `${await page.inputValue("[data-test=board-editor]")}\n# un brouillon\n`);
  await page.locator("[data-test=board-mode] button", { hasText: "Vue" }).click();
  await page.waitForURL(/\/instance\/boards\/[^?]+$/);
  assert.match(await page.locator("[data-test=board-health-draft]").innerText(), /Brouillon non enregistré : la vue montre la définition active/);
  await page.click("[data-test=board-health-reset]");
  await page.locator("[data-test=board-health-draft]").waitFor({ state: "detached" });
  await page.goto(`${BASE}/instance/boards`);
});

test("the view opens on a grid of tiles and its contents, a tile leads to its section, and on a phone the grid is one column and the contents scroll on their own", EACH, async () => {
  await page.setViewportSize({ width: 1200, height: 800 });
  await page.goto(`${BASE}/instance/boards/${SELF}`);
  await hydrated();
  await page.locator("[data-test=board-grid-file]").waitFor();
  assert.equal(await page.locator("[data-test=board-grid-file] a[data-test^=board-tile-]").count(), 13);
  assert.equal(await page.locator("[data-test=board-grid-elsewhere] a[data-test^=board-tile-]").count(), 3);
  assert.equal(await page.locator("[data-test=board-toc] a").count(), 16);
  assert.match(await page.locator("[data-test=board-health-tally]").innerText(), /13 sections · \d+ réglées · \d+ par défaut/);
  assert.equal(await page.locator("[data-test=board-toc]").evaluate((n) => getComputedStyle(n).opacity), "0");
  assert.ok(await page.locator("[data-grammar='[[states]]'][data-declared=true]").count() > 0);
  await page.click("[data-test=board-settings-all]");
  await page.click("[data-test=board-tile-targets]");
  assert.equal(await page.locator("[data-test=board-settings-targets]").isVisible(), true);
  await page.waitForFunction(() => document.querySelector("[data-test=board-toc]").hasAttribute("data-shown"));
  await page.waitForFunction(() => document.querySelector("[data-test=board-toc-targets]").getAttribute("aria-current") === "true").catch(async (e) => {
    const seen = await page.evaluate(() => ({ current: [...document.querySelectorAll("[data-test^=board-toc-][aria-current]")].map((c) => c.dataset.test), tops: ["targets", "routines"].map((id) => Math.round(document.querySelector(`[data-test=board-settings-${id}]`).getBoundingClientRect().top)), line: Math.round(parseFloat(getComputedStyle(document.querySelector(".board-toc-wrap")).top)), y: Math.round(scrollY), max: document.documentElement.scrollHeight - innerHeight }));
    throw new Error(`the chip of the section on screen is not current: ${JSON.stringify(seen)} (${e.message})`);
  });
  assert.ok((await page.locator("[data-test=board-toc]").boundingBox()).y >= (await page.locator(".page-head").boundingBox()).y);
  await page.setViewportSize({ width: 375, height: 800 });
  // The page's own header at 375 px (the topbar, the actions) is the mobile pass's, not asserted here.
  await page.waitForFunction(() => { const box = document.querySelector("[data-test=board-settings]"); return box.scrollWidth <= box.clientWidth && box.getBoundingClientRect().right <= document.documentElement.clientWidth; });
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector("[data-test=board-grid-file]")).gridTemplateColumns.split(" ").length), 1);
  assert.equal(await page.evaluate(() => { const toc = document.querySelector("[data-test=board-toc]"); return toc.scrollWidth > toc.clientWidth && getComputedStyle(toc).overflowX === "auto"; }), true);
  await page.setViewportSize({ width: 1200, height: 800 });
  await page.goto(`${BASE}/instance/boards`);
});

test("the link of a setting on the view leads to its line in the file: the file's mode, the editor focused on `name =`", EACH, async () => {
  await page.goto(`${BASE}/instance/boards/${SELF}`);
  await hydrated();
  await page.click("[data-test=board-tile-board]");
  await page.locator("[data-key='board.name'] [data-test=board-setting-reveal]").click();
  await page.waitForURL("**/instance/boards/**vue=fichier");
  await page.locator("[data-test=board-editor]").waitFor();
  await page.waitForFunction(() => { const box = document.querySelector("[data-test=board-editor]"); return document.activeElement === box && box.value.slice(box.selectionStart, box.selectionEnd).startsWith("name ="); });
  await page.goto(`${BASE}/instance/boards`);
});

test("the rail of a board's configuration holds its steward and its conversations, its posts and its definition folded; the repository and its clone, the recipes, the pace and the groups are sections of the view", EACH, async () => {
  await page.goto(`${BASE}/instance/boards/${SELF}`);
  await hydrated();
  const rail = page.locator("[data-test=page-rail]");
  const steward = rail.locator("[data-test=board-rail-steward]");
  assert.equal(await steward.getAttribute("data-open"), null);
  await steward.locator(".fold__head").click();
  await steward.locator("[data-test=board-steward], [data-test=board-conversation-new]").first().waitFor();
  for (const gone of ["board-definition-link", "board-repository", "board-clone-block", "board-recipes"]) assert.equal(await rail.locator(`[data-test=${gone}]`).count(), 0, gone);
  const definition = rail.locator("[data-test=board-rail-definition]");
  assert.equal(await definition.getAttribute("data-open"), null);
  await definition.locator(".fold__head").click();
  await rail.locator("[data-test=board-facts]").waitFor();
  assert.match(await rail.locator("[data-test=board-facts]").innerText(), /Fichier/);
  assert.equal(await rail.locator("[data-test=board-rail-posts]").getAttribute("data-open"), null);
  await page.click("[data-test=board-tile-repositories]");
  const repositories = page.locator("[data-test=board-settings-repositories]");
  await repositories.locator("[data-key='repositories.repository']").first().waitFor();
  assert.ok(await repositories.locator("[data-test=board-clone-block] [data-test=board-clone-path]").count() > 0);
  await page.click("[data-test=board-tile-presets]");
  const pace = page.locator("[data-test=board-settings-presets]");
  for (const key of ["capacity", "paused", "preset"]) {
    const row = pace.locator(`[data-test=board-pace-${key}]`);
    assert.match(await row.innerText(), /cette machine/);
    assert.equal(await row.locator("a").getAttribute("href"), `/boards/${SELF}`);
  }
  await page.click("[data-test=board-tile-groups]");
  await page.locator("[data-test=board-settings-groups] [data-test=board-group-add-fold] summary").click();
  await page.locator("[data-test=board-settings-groups] [data-test=board-group-set]").waitFor();
  await page.goto(`${BASE}/instance/boards`);
});

test("asking for a board starts its Board Steward in the instance's repository, and the board is pending", EACH, async () => {
  await page.fill("[data-test=board-search]", "");
  await page.click("[data-test=new-board]");
  assert.equal(await page.locator("[data-test=new-board-id]").count(), 0);   // no id is asked: the system emits it
  await page.fill("[data-test=new-board-name]", "Le flux");
  await page.fill("[data-test=new-board-brief]", "Trois états : à faire, en cours, fait.");
  await page.getByText("Dépôt et clone").click();
  await page.fill("[data-test=new-board-repository]", "acme/flux");
  await page.click("button:has-text('Demander')");
  for (let i = 0; i < 600 && !fluxId; i++) {   // the board is pending as soon as it is asked for: its id is the one the list gives
    fluxId = (await (await gateway("/boards")).json()).pending[0]?.id;
    if (!fluxId) await new Promise((r) => setTimeout(r, 100));
  }
  assert.match(fluxId, /^[a-hjkmnp-tv-z][0-9a-hjkmnp-tv-z]{5}$/);
  await atSession(`steward-${fluxId}`);
  await unfold();
  await said("Trois états : à faire, en cours, fait.").first().waitFor();
  await said('repository = "acme/flux"').first().waitFor();   // its repository is not the Product: its steward writes it
  await page.goto(`${BASE}/instance/boards`);
  // no name yet, and its id is copied, never read; its steward's session by its label
  assert.match(await page.locator("[data-test=board-pending]").innerText(), /Board sans nom encore\s+— son Steward\s+board-steward · steward\s+écrit son fichier/);
});

test("once its file is written, the pass registers the board: its sidebar entry, the starter's columns, empty", EACH, async () => {
  // What its steward does (the fake `claude` writes nothing): the file, in the instance's repository.
  writeFileSync(join(instance, "boards", `${fluxId}.toml`), '[board]\nname = "Le flux"\n[[states]]\nid = "todo"\nlabel = "À faire"\nfrom = ["doing"]\n'
    + '[[states]]\nid = "doing"\nlabel = "En cours"\nfrom = ["todo", "done"]\n[[states]]\nid = "done"\nlabel = "Fait"\nfrom = ["doing"]\n'
    + '[[types]]\nid = "carte"\nlabel = "Carte"\n');
  await page.locator("[data-test=board-row]", { hasText: "flux" }).waitFor();
  assert.equal(await page.locator("[data-test=board-pending]").count(), 0);
  await page.locator("[data-test=board-row] a", { hasText: "Le flux" }).click();
  await page.waitForURL(`**/instance/boards/${fluxId}`);
  await fileMode();
  await page.locator("[data-test=board-editor]").waitFor();
  await crumbs().locator("[aria-current=page]", { hasText: "Le flux" }).waitFor();
  assert.match(await crumbs().innerText(), /Instance\s+Boards\s+Le flux/);
  await page.locator("[data-test=page-rail] [data-test=board-rail-steward] .fold__head").click();
  await page.locator("[data-test=page-rail] [data-test=board-conversation-new]").waitFor();
  await page.locator(`[data-test=nav-board-${fluxId}]`, { hasText: "Le flux" }).click();
  await page.waitForURL(new RegExp(`/boards/${fluxId}$`));
  await page.locator("[data-test=board-columns] .columns__head b", { hasText: "Fait" }).waitFor();
  assert.deepEqual(await page.locator("[data-test=board-columns] .columns__head b").allInnerTexts(), ["À faire", "En cours", "Fait"]);
});

test("a click on a board in the sidebar draws its page once its cards are read (532): the page it leaves stays until then", EACH, async () => {
  await page.goto(`${BASE}/`);
  let release;
  const held = new Promise((ok) => { release = ok; });
  const cards = new RegExp(`/api/cards/board/${fluxId}$`);
  const matched = (url) => cards.test(url.pathname);
  const hold = async (route) => { await held; await route.continue().catch(() => {}); };   // released as the route is removed, the page may be gone: nothing left to continue
  await page.route(matched, hold);   // its cards, held back (unrouted by the same two: a route left on keeps the browser's cache off)
  try {
    await page.locator(`[data-test=nav-board-${fluxId}]`).click();
    await page.waitForURL(new RegExp(`/boards/${fluxId}$`));
    // The page is drawn whole, its cards read (what draws its geometry is awaited before the first draw, the browser's too): while they are held, the address is the board's and the page it leaves stays, with no half-drawn board in its place.
    await page.waitForTimeout(1500);
    assert.equal(await page.locator(".page-title", { hasText: "Le flux" }).count(), 0, "no board page before its cards");
    assert.equal(await page.locator("[data-test=board-reading]").count(), 0, "no « reading » placeholder: the page waits whole");
    assert.equal(await page.locator("[data-test=board-columns]").count(), 0);
  } finally {
    release();
    await page.unroute(matched, hold);
  }
  await page.locator(".page-title", { hasText: "Le flux" }).waitFor();
  await page.locator("[data-test=board-columns] .columns__head b", { hasText: "Fait" }).waitFor();
  assert.equal(await page.locator("[data-test=board-reading]").count(), 0);
});

test("on a wide screen the board's three columns share the whole width beside its rail, and take its width when it folds", EACH, async () => {
  await page.goto(`${BASE}/boards/${fluxId}`);
  await hydrated();
  const fold = page.locator("[data-test=aside-fold]");
  const rules = page.locator("[data-test=page-rail] [data-test=board-facts]");
  const measure = () => page.evaluate(() => {
    const row = document.querySelector("[data-test=board-columns]");
    const box = row.getBoundingClientRect();
    const cols = [...row.querySelectorAll(".columns__column")].map((c) => c.getBoundingClientRect());
    return { widths: cols.map((c) => c.width), start: cols[0].left - box.left, end: box.right - cols.at(-1).right, scrolls: row.scrollWidth > row.clientWidth,
      main: (() => { const m = document.querySelector(".page__main"), c = getComputedStyle(m); return m.getBoundingClientRect().width - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight); })(), row: box.width };
  });
  try {
    await page.setViewportSize({ width: 2400, height: 900 });
    await page.locator("[data-test=aside-fold][aria-expanded=true]").waitFor();   // folded for want of room, the rail unfolds by itself: a click meanwhile would fold it
    await openFold("Définition");
    await rules.waitFor();
    const open = await measure();
    assert.equal(open.widths.length, 3);
    assert.ok(Math.abs(open.row - open.main) < 1, JSON.stringify(open));
    assert.ok(Math.abs(open.start) < 1 && Math.abs(open.end) < 1 && !open.scrolls, JSON.stringify(open));
    assert.ok(Math.max(...open.widths) - Math.min(...open.widths) < 1, JSON.stringify(open));
    assert.ok(open.widths[0] > 500, JSON.stringify(open));
    await fold.click();
    await rules.waitFor({ state: "hidden" });
    const folded = await measure();
    assert.ok(folded.widths.every((w) => w > open.widths[0] + 80), JSON.stringify(folded));
    assert.ok(Math.abs(folded.end) < 1 && !folded.scrolls, JSON.stringify(folded));
    await page.setViewportSize({ width: 1440, height: 900 });
    await fold.click();
    await openFold("Définition");
    await rules.waitFor();
    assert.equal((await measure()).scrolls, false);
  } finally {
    if ((await fold.getAttribute("aria-expanded")) === "false") await fold.click();
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("a card is put on the board in its first state, and moved by the CLI to a state its board allows, as its handler does", EACH, async () => {
  await page.click("[data-test=board-new-card]");
  await page.fill("[data-test=board-new-card-title]", "Une carte du flux");
  await page.click("button:has-text('Créer la carte')");
  await page.locator("[data-test=board-state-todo] [data-test=board-card]", { hasText: "Une carte du flux" }).waitFor();
  const href = await boardCard("Une carte du flux").locator("a").first().getAttribute("href");
  assert.equal(debussy("card", "state", "--id", href.split("/").at(-1), "--to", "doing").status, 0);
  await page.reload();
  await page.locator("[data-test=board-state-doing] [data-test=board-card]", { hasText: "Une carte du flux" }).waitFor();
  assert.equal((await page.locator("[data-test=board-open-count]").innerText()).trim(), "1 ouverte");
});

test("a board's header floats at the dock under the bar; its rail is a column of the page, docked at the bar with no box", EACH, async () => {
  const looks = await page.evaluate(() => {
    const css = (sel) => getComputedStyle(document.querySelector(sel));
    const bar = css(".page__rail").position && getComputedStyle(document.documentElement).getPropertyValue("--sk-bar-h").trim();
    const rail = css(".page__rail");
    return { bar, head: css(".page-head").top, rail: rail.top, box: [rail.borderTopWidth, rail.borderTopLeftRadius, rail.boxShadow] };
  });
  assert.equal(looks.rail, looks.bar, "the rail is docked at the bar, as a column of the page");
  assert.notEqual(looks.head, looks.rail, "the header keeps its own dock, under the bar");
  assert.deepEqual(looks.box, ["0px", "0px", "none"], "the rail has no box");
});

test("the definition is edited on its configuration: a mistake is refused with its place, a valid one reshapes the board", EACH, async () => {
  await page.click("[data-test=board-more]");
  await page.click("[data-test=board-configure]");
  await page.waitForURL(`**/instance/boards/${fluxId}`);
  await fileMode();
  const editor = page.locator("[data-test=board-editor]");
  assert.match(await editor.inputValue(), /name = "Le flux"/);
  // A draft that does not read is refused twice: by the check that draws it (once the typing pauses), then by the save.
  await editor.fill('[board]\nname = "Le flux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["nowhere"]\n');
  await page.locator("[data-test=board-flow-problem]", { hasText: "states[1].from" }).waitFor();
  await expected(422, "/api/boards/check");
  await page.click("[data-test=board-save]");
  await page.locator("[data-test=board-save-error]", { hasText: "states[1].from" }).waitFor();
  await expected(422, `/api/boards/${fluxId}/definition`);
  await editor.fill('[board]\nname = "Le flux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nwhen = { artifact = "proof" }\n');
  await page.locator("[data-test=board-flow-problem]", { hasText: "'proof'" }).waitFor();
  await expected(422, "/api/boards/check");
  await page.click("[data-test=board-save]");
  await page.locator("[data-test=board-save-error]", { hasText: "states[1].when.artifact : 'proof' n'est pas un type d'artefact" }).waitFor();
  await expected(422, `/api/boards/${fluxId}/definition`);
  await editor.fill('[board]\nname = "Le flux v2"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "doing"\nlabel = "En cours"\n'
    + '[[states]]\nid = "done"\nlabel = "Fait"\nfrom = ["todo"]\n'
    + '[[columns]]\nid = "all"\nlabel = "Tout"\nstates = ["todo", "doing", "done"]\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  await page.click("[data-test=board-save]");
  await page.locator("h1", { hasText: "Le flux v2" }).waitFor();
  await page.click("[data-test=board-open]");
  await page.waitForURL(new RegExp(`/boards/${fluxId}$`));
  await page.locator("[data-test=board-columns] .columns__head b", { hasText: "Tout" }).waitFor();
  assert.deepEqual(await page.locator("[data-test=board-columns] .columns__head b").allInnerTexts(), ["Tout"]);
});

test("the stats fold of a board leads to its stays by state: the table, one row per state in the board's order, and the board's name in the crumb", EACH, async () => {
  await page.goto(`${BASE}/boards/${fluxId}`);
  await hydrated();
  await page.click("[data-test=board-stats-stays]");
  await page.waitForURL(`**/boards/${fluxId}/stats`);
  await page.locator("[data-test=stays-table]").waitFor();
  const states = (await (await gateway(`/boards/${fluxId}`)).json()).board.states.filter((x) => !x.end).map((x) => x.label);
  assert.deepEqual(await page.locator("[data-test=stays-table] tbody tr td:first-child").allInnerTexts(), states);
  assert.match(await page.locator("nav[aria-label=\"Fil d'Ariane\"]").innerText(), /Le flux[\s\S]*Séjours par état/);
  await page.locator("[data-test=stays-no-target]").waitFor();   // no state has a target: said once, no column of « sans cible »
  const types = (await (await gateway(`/cards/board/${fluxId}/stats`)).json()).by_type;
  const blocks = page.locator("[data-test=board-stats-types] > li");
  assert.equal(await blocks.count(), types.length);
  assert.equal(await page.locator("[data-test=board-stats-types] [data-test=type-spread]").count(), types.length * 2);
  assert.equal(await page.locator("[data-test=board-stats-types] [data-test=type-median]").count(), types.length * 2);
  assert.equal(await page.locator("[data-test=board-stats-types] [data-miss]").count(), 0);
});

test("the board's steward, born with the board, is told in its panel opened from the rail of its configuration", EACH, async () => {
  await page.goto(`${BASE}/boards/${fluxId}`);
  await hydrated();
  await page.click("[data-test=board-more]");
  await page.click("[data-test=board-configure]");
  await page.waitForURL(`**/instance/boards/${fluxId}`);   // the cards' rail leads to the steward too: wait for the configuration's
  await fileMode();
  await page.locator("[data-test=board-editor]").waitFor();
  await page.locator("[data-test=page-rail] [data-test=board-rail-steward] .fold__head").click();
  await page.locator("[data-test=board-conversation]").first().click();   // the conversation that wrote its file, its one (shown by its label)
  const panel = page.locator("[data-test=board-talk-docked]");   // above 1100 px, a column beside the drawing, no panel over it
  await panel.locator("[data-test=board-talk]").fill("Où en est le flux ?");
  await panel.locator("button[type=submit][aria-label='Dire au Steward']").click();
  await panel.locator("[data-test=talk-head-close]").click();
  await panel.waitFor({ state: "detached" });
  await page.locator("[data-test=board-steward] a").waitFor();
  await page.locator("[data-test=board-steward] a").click();
  await atSession(`steward-${fluxId}`);
  await said("Où en est le flux ?").first().waitFor();
});

test("a board's steward has its crowned pill first in the header of its page, which stays at the top: its panel shows the talk and tells it, and `s` opens it", EACH, async () => {
  await page.goto(`${BASE}/boards/${fluxId}`);
  await hydrated();
  const pill = page.locator(".page-head [data-test=board-steward-pill]");
  await pill.locator("[data-test=board-steward-presence]").waitFor();
  assert.match(await pill.locator("[data-test=board-steward-presence]").innerText(), /^(au travail|au repos)$/);
  assert.match(await pill.getAttribute("title"), /Board Steward/);
  assert.equal(await page.locator("header.topbar [data-test=board-steward-pill]").count(), 0);
  assert.equal(await page.locator("[data-test=board-stewards] [data-test=board-steward-pill]").count(), 0);
  assert.equal(await page.locator(".page-head").evaluate((el) => getComputedStyle(el).position), "sticky");
  await pill.click();
  const panel = page.getByRole("dialog", { name: /^Conversation avec le Steward de / });   // by its name: below 1024 px the side drawers are dialogs too
  await panel.locator("[data-test=chat]").getByText("Où en est le flux ?").first().waitFor();
  assert.equal(await panel.locator("[data-test=board-talk-row]").count(), 0);
  await panel.locator("[data-test=board-talks-toggle]", { hasText: "Conversations (1)" }).waitFor();   // a read of its own, beside the conversation's
  assert.equal(await panel.locator("[data-test=board-talks-toggle]").getAttribute("aria-expanded"), "false");
  await panel.locator("[data-test=board-talk-new]").waitFor();
  await panel.locator("[data-test=board-talk]").fill("Et la revue ?");
  await panel.locator("button[type=submit][aria-label='Dire au Steward']").click();
  await panel.locator("[data-test=chat]").getByText("Et la revue ?").first().waitFor();
  await panel.locator("[data-test=board-steward-page]").waitFor();
  assert.match(await panel.locator("[data-test=talk-head-agent]").getAttribute("href"), /^\/agents\//);
  assert.match(await panel.locator("[data-test=talk-head-state]").innerText(), /^(au travail|silencieux)$/);
  // a 900 px window: the head holds on one line, the menu ⋯ holds what left it; then the size is put back
  const size = page.viewportSize();
  await page.setViewportSize({ width: 900, height: size.height });
  try {
    await panel.locator("[data-test=talk-head-more]").waitFor();
    const [who, close] = await Promise.all([panel.locator("[data-test=talk-head-agent]").boundingBox(), panel.locator("[data-test=talk-head-close]").boundingBox()]);
    assert.ok(Math.abs(who.y + who.height / 2 - (close.y + close.height / 2)) < 8);
  } finally { await page.setViewportSize(size); }
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "detached" });
  await page.locator("h1.page-title").click();
  await page.keyboard.press("s");
  await panel.locator("[data-test=board-talk]").waitFor();
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "detached" });
  await page.goto(`${BASE}/instance/boards/${fluxId}`);
  await page.locator("[data-test=board-steward-pill]").waitFor();
  await page.goto(`${BASE}/boards/${SELF}`);   // another board's: its first message not yet told
  await page.locator(".page-head [data-test=board-steward-pill]", { hasText: "à démarrer" }).waitFor();
});

test("a board's steward has several conversations: a new one is begun, each is read apart, one is archived and found again", EACH, async () => {
  await page.goto(`${BASE}/boards/${fluxId}`);
  await hydrated();
  await page.locator("[data-test=board-steward-pill]").click();
  const panel = page.locator("[role=dialog]:not([data-test=rail-peek])");
  const row = (name) => panel.locator("[data-test=board-talk-row]", { has: page.locator("small", { hasText: new RegExp(`^${name.replaceAll(".", "\\.")}$`) }) });
  const pick = (name) => row(name).locator("[data-test=board-talk-pick]");
  await panel.locator("[data-test=board-talk-new]").click();
  await panel.locator("[data-test=board-talk]").fill("Un autre sujet.");
  await panel.locator("button[type=submit][aria-label='Dire au Steward']").click();
  await panel.locator("[data-test=chat]").getByText("Un autre sujet.").first().waitFor();
  await row(`steward-${fluxId}.2`).waitFor();
  await pick(`steward-${fluxId}`).click();
  await panel.locator("[data-test=chat]").getByText("Et la revue ?").first().waitFor();
  assert.equal(await panel.locator("[data-test=chat]").getByText("Un autre sujet.").count(), 0);
  await pick(`steward-${fluxId}.2`).click();
  await row(`steward-${fluxId}.2`).locator("[data-test=board-talk-done]").click();
  await row(`steward-${fluxId}.2`).waitFor({ state: "detached" });
  await panel.locator("[data-test=board-talk-archived]").check();
  await row(`steward-${fluxId}.2`).locator(".board-talks__tag", { hasText: "faite" }).waitFor();
  const [list, chat] = await Promise.all([panel.locator("[data-test=board-talks]").boundingBox(), panel.locator("[data-test=chat]").boundingBox()]);
  assert.ok(chat.x >= list.x + list.width);
  assert.ok((await panel.boundingBox()).width >= 0.7 * page.viewportSize().width);
  await page.keyboard.press("Escape");
});

// The tabs of a board are in its header, or, once the page has scrolled and the header is compact, in its compact copy: the one in view.
// Scrolling one into view may turn the header compact under the click, which then waits on a copy now hidden: the one in view is asked again.
const showTab = async (name) => {
  for (let i = 0; ; i++) {
    try { return await page.locator("[data-test=board-tab], [data-test=board-tab-compact]").locator("button:visible", { hasText: name }).first().click({ timeout: 3000 }); }
    catch (e) { if (i === 3) throw e; }
  }
};

test("a board's journal, a view of its page, is the frieze of what happened to it and to its cards, and the Director writes nothing in it himself", EACH, async () => {
  await page.goto(`${BASE}/boards/${fluxId}`);
  await showTab("Journal");
  await page.waitForURL(new RegExp(`/boards/${fluxId}\\?view=journal$`));
  const journal = page.locator("[data-test=journal]");
  await journal.locator("[data-test=journal-episode]").first().waitFor();
  assert.equal(await page.locator("[data-test=journal]").count(), 1);   // the tab holds it; the rail's fold is for the cards' view
  const boardLine = journal.locator("li", { hasText: "a dit au Steward : Où en est le flux ?" });
  await boardLine.first().waitFor();
  assert.match(await journal.locator("li", { hasText: /a enregistré le board « Le flux »/ }).first().innerText(), /engine:sweep/);
  assert.ok(await boardLine.first().locator("xpath=ancestor::article//time").count() > 0);
  const cardLine = journal.locator("[data-test=journal-owner]", { hasText: "Une carte du flux" }).first();
  await cardLine.waitFor();
  assert.match(await cardLine.getAttribute("href"), /^\/cards\/\d+$/);
  await journal.getByRole("button", { name: "Le Directeur" }).click();
  await journal.locator("li", { hasText: "a dit au Steward : Où en est le flux ?" }).first().waitFor();
  await page.waitForFunction(() => ![...document.querySelectorAll("[data-test=journal] li")].some((l) => /a enregistré le board/.test(l.textContent)));
  await journal.getByRole("button", { name: "Tout", exact: true }).click();
  await journal.locator("li", { hasText: /a enregistré le board/ }).first().waitFor();
  // the state filter narrows the tab, and the rail's fold, the same read, gives the same lines
  const all = await journal.locator("li").count();
  await page.selectOption("[data-test=board-journal-state]", "doing");
  await page.waitForFunction((n) => document.querySelectorAll("[data-test=journal] li").length < n, all);
  const narrowed = await journal.locator("li").count();
  await showTab("Cartes");
  await page.locator("[data-test=board-columns]").waitFor();
  await openFold("Journal");
  await page.locator("[data-test=page-rail] [data-test=journal] li").first().waitFor();
  assert.equal(await page.locator("[data-test=page-rail] [data-test=journal] li").count(), narrowed);
  await showTab("Journal");
  await page.selectOption("[data-test=board-journal-state]", "");
  // a fold opens: the progress note the card's handler writes is a trace, folded in its episode (it fails if nothing is folded)
  const cardId = (await cardLine.getAttribute("href")).split("/").at(-1);
  assert.equal(debussy("card", "progress", "--id", cardId, "Je", "range", "le", "flux.").status, 0);
  const fold = journal.locator("[data-test=journal-fold]").first();
  await fold.waitFor({ timeout: 20_000 });   // heard: a page reads again by itself every 30 s only
  await fold.locator("button").click();
  await fold.locator(".journal-fold__toggle[aria-expanded=true]").waitFor();
  assert.match(await fold.innerText(), /Je range le flux\./);
  const episodes = await journal.locator("[data-test=journal-episode]").all();
  for (const e of episodes) assert.equal(await e.locator("time").count(), 1);
  assert.equal(await page.locator("[data-test=journal] form").count(), 0);   // his lines are what his acts leave (ADR 0065)
  const told = await gateway(`/boards/${fluxId}/steward`, { method: "POST", headers: json, body: JSON.stringify({ text: "Une ligne qui arrive." }) });
  assert.ok(told.ok, `tell: ${told.status}`);
  await journal.locator("li", { hasText: "Une ligne qui arrive." }).waitFor({ timeout: 20_000 });
  await showTab("Cartes");
  await page.locator("[data-test=board-columns]").waitFor();
});

test("a message told to a board's steward is a line in the journal of its board, and the page then reads only what is newer", EACH, async () => {
  const reads = [];
  const listen = (req) => { const u = new URL(req.url()); if (u.pathname === "/api/journal") reads.push(u.searchParams); };
  page.on("request", listen);
  try {
    await page.goto(`${BASE}/boards/${fluxId}`);
    await openFold("Journal");
    const journal = page.locator("[data-test=page-rail] [data-test=journal]");
    await journal.locator("li", { hasText: "jc a dit au Steward : Et la revue ?" }).waitFor();
    assert.ok(await journal.locator("li[data-role=says] .journal-line__icon").count() > 0);
    // a line written while the page is open is heard, well before the page would read again by itself (30 s), and comes by a read `after`, the page not read again
    const before = reads.length;
    const told = await gateway(`/boards/${fluxId}/steward`, { method: "POST", headers: json, body: JSON.stringify({ text: "Une ligne en cours de route." }) });
    assert.ok(told.ok, `tell: ${told.status}`);
    await journal.locator("li", { hasText: "Une ligne en cours de route." }).waitFor({ timeout: 20_000 });
    // the read that brought it may have been on its way as it was written: none was whole since, and one at least came `after`
    assert.ok(reads.some((q) => q.get("after")) && reads.slice(before).every((q) => q.get("after")), `only reads after: ${reads.map(String)}`);
    assert.ok(reads.filter((q) => !q.get("after")).length <= 1, `the page is read once whole, then only after: ${reads.map(String)}`);
  } finally { page.off("request", listen); }
  const all = await gateway("/journal?scope=*");
  assert.equal(all.status, 200, await all.clone().text());
  await page.goto(`${BASE}/instance`);
  await page.locator("[data-test=instance-journal] li", { hasText: "jc a dit au Steward : Et la revue ?" }).waitFor();
});

test("a journal sticks under the header's real bottom, in a short window: a day's header while it scrolls, and the day a click on the rhythm brings, whole", EACH, async () => {
  await page.setViewportSize({ width: 1280, height: 600 });
  for (let i = 0; i < 15; i++) {   // enough lines for the page to scroll past where the day's header sticks
    const told = await gateway(`/boards/${fluxId}/steward`, { method: "POST", headers: json, body: JSON.stringify({ text: `Une ligne pour allonger le journal, la ${i + 1}e.` }) });
    assert.ok(told.ok, `tell: ${told.status}`);
  }
  const settle = () => page.waitForFunction(() => new Promise((done) => {   // the scroll has stopped, and the header with it
    let last = [-1, -1], still = 0;
    const tick = () => {
      const now = [scrollY, document.querySelector(".page-head")?.getBoundingClientRect().bottom ?? 0];
      still = now[0] === last[0] && now[1] === last[1] ? still + 1 : 0;
      last = now;
      still >= 8 ? done(true) : requestAnimationFrame(tick);
    };
    tick();
  }));
  const headBottom = () => page.locator(".page-head").evaluate((el) => el.getBoundingClientRect().bottom);
  for (const [where, open] of [
    ["[data-test=journal]", async () => { await page.goto(`${BASE}/boards/${fluxId}`); await showTab("Journal"); await page.waitForURL(new RegExp(`/boards/${fluxId}\\?view=journal$`)); }],
    ["[data-test=instance-journal]", async () => { await page.goto(`${BASE}/instance`); }],
  ]) {
    await open();
    // the header grows past its minimum, as when its pills wrap: its foot is below the compact dock (108px)
    await page.addStyleTag({ content: ".page-head { min-height: 170px !important; }" });
    const journal = page.locator(where);
    const day = journal.locator("[data-test=journal-day]").first();
    await day.locator("[data-test=journal-episode]").first().waitFor();
    const dayTop = await day.evaluate((el) => el.getBoundingClientRect().top + scrollY);
    await page.evaluate((y) => scrollTo(0, y), dayTop + 40);
    await settle();
    const stuck = await day.locator(".journal__dayhead").boundingBox();
    assert.ok(await headBottom() > 108 + 4, `${where}: the header (${await headBottom()}) is not taller than the compact dock: this proves nothing`);
    assert.ok(stuck.y >= (await headBottom()) - 1, `${where}: the day's header (${stuck.y}) is under the page header (${await headBottom()})`);
    // a click on the rhythm, from the top of the page where the header is whole
    await page.evaluate(() => scrollTo(0, 0));
    await settle();
    const rhythm = page.locator("[data-test=journal-rhythm-day]:not([disabled])").first();
    await rhythm.waitFor();
    const target = journal.locator(`[data-test=journal-day][data-day="${await rhythm.getAttribute("data-day")}"]`);
    await rhythm.click();
    await settle();
    const [head, first] = [await target.locator(".journal__dayhead").boundingBox(), await target.locator("[data-test=journal-episode]").first().boundingBox()];
    const bottom = await headBottom();
    assert.ok(head.y >= bottom - 1, `${where}: the day's header (${head.y}) is under the page header (${bottom}) after the jump`);
    assert.ok(first.y >= bottom - 1 && first.y + first.height <= page.viewportSize().height, `${where}: the first line (${first.y}, ${first.height}) is not whole in the window under ${bottom}`);
  }
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a card's journal, which scrolls in its panel, starts under the page header: a day's header never covers the first line", EACH, async () => {
  const { id } = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Un journal qui défile", board: SELF }) })).json();
  for (let i = 0; i < 15; i++) assert.equal(debussy("card", "state", "--id", String(id), "--to", i % 2 ? "draft" : "on-hold").status, 0);
  // 1280x720 fills the window (min-height 700): the panel scrolls by itself, below the header, and a day's header must not be pushed down into the lines
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto(`${BASE}/cards/${id}?vue=journal`);
  const day = page.locator("[data-test=journal-day]").first();
  await day.locator("[data-test=journal-episode]").first().waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  const geo = () => page.evaluate(() => {
    const box = (el) => { const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom }; };
    const panel = document.querySelector("[data-test=journal]").closest(".card-panel");
    const day = document.querySelector("[data-test=journal-day]");
    return { head: box(document.querySelector(".page-head")), panel: box(panel), dayhead: box(day.querySelector(".journal__dayhead")), first: box(day.querySelector("[data-test=journal-episode]")), scrolls: panel.scrollHeight > panel.clientHeight };
  });
  const g = await geo();
  assert.ok(g.panel.top >= g.head.bottom - 1, `the panel (${g.panel.top}) is under the page header (${g.head.bottom})`);
  assert.ok(g.dayhead.bottom <= g.first.top + 1, `the day's header (${g.dayhead.top}-${g.dayhead.bottom}) covers the first line (${g.first.top}): it is stuck ${g.dayhead.top - g.panel.top}px down its panel`);
  assert.ok(g.scrolls, "the journal is longer than its panel");
  await page.locator("[data-test=journal]").evaluate((el) => { const p = el.closest(".card-panel"); p.scrollTop = p.scrollHeight; });
  await page.waitForTimeout(300);
  const s = await geo();   // scrolled, the day's header sticks at the panel's top edge, neither below it nor gone with its lines
  assert.ok(Math.abs(s.dayhead.top - s.panel.top) < 8, `a day's header sticks ${s.dayhead.top - s.panel.top}px below the panel's top edge`);
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a board with two card types: a card is put on it of the type chosen, and framing changes its type from its page", EACH, async () => {
  writeFileSync(join(instance, "boards", "deux.toml"), '[board]\nname = "Deux types"\n[[states]]\nid = "todo"\nlabel = "À faire"\n'
    + '[[states]]\nid = "conception"\nlabel = "Conception"\n[[states]]\nid = "done"\nlabel = "Fait"\nend = "success"\n'
    + '[[types]]\nid = "rapide"\nlabel = "Rapide"\nstates = ["todo", "done"]\n'
    + '[[types]]\nid = "conception"\nlabel = "Avec conception"\nstates = ["todo", "conception", "done"]\n');
  await page.goto(`${BASE}/instance/boards`);
  await page.locator("[data-test=board-row]", { hasText: "Deux types" }).waitFor();
  await page.goto(`${BASE}/boards/deux`);
  await hydrated();
  await page.click("[data-test=board-new-card]");
  await page.fill("[data-test=board-new-card-title]", "Une carte à concevoir");
  await page.click("[data-test=board-new-card-type] button:has-text('Avec conception')");
  await page.click("button:has-text('Créer la carte')");
  await page.locator("[data-test=board-state-todo] [data-test=board-card] a", { hasText: "Une carte à concevoir" }).click();
  await openFold("Réglages");
  await page.locator("[data-test=card-facts]", { hasText: "Avec conception" }).waitFor();
  await page.selectOption("[data-test=card-retype]", "rapide");
  await page.click("[data-test=card-retype-submit]");
  await page.locator("[data-test=card-facts]", { hasText: "Rapide" }).waitFor();
  await goTab("journal");
  await page.locator("[data-test=journal] li", { hasText: "a changé le type de la carte : rapide" }).waitFor();
  assert.equal(debussy("card", "state", "--id", new URL(page.url()).pathname.split("/").at(-1), "--to", "done").status, 0);   // as its handler would
  await page.reload();
  await openFold("Réglages");
  await page.locator("[data-test=card-facts]", { hasText: "finie, réussie" }).waitFor();
});

test("a framing's contract shows its grid from the deposit; a card whose type declares none has no Contrat line", EACH, async () => {
  const type = (id, contract) => `[[types]]\nid = "${id}"\nstates = ["todo", "done"]\n[[types.artifacts]]\nid = "framing"\nlabel = "Cadrage"\nform = "file"\n${contract ? 'contract = "Critères d\'acceptation"\n' : ""}`;
  writeFileSync(join(instance, "boards", "grille.toml"), '[board]\nname = "Grille"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "done"\nlabel = "Fait"\nend = "success"\n' + type("avec", true) + type("sans", false));
  for (let i = 0; i < 100 && (await gateway("/boards/grille")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const create = async (kind) => (await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: `Une carte ${kind}`, board: "grille", type: kind }) })).json()).id;
  const [avec, sans] = [await create("avec"), await create("sans")];
  const framing = join(tmp, "cadrage.md");
  writeFileSync(framing, "# Cadrage\n\n## Critères d'acceptation\n\n- [C1: test, capture] La grille se lit au dépôt\n- [C2: structure] Le cœur ne nomme aucun type\n- [C3: test] Rien n'est écrit sur un refus\n");
  for (const id of [avec, sans]) assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", framing).status, 0);
  await page.goto(`${BASE}/cards/${avec}`);
  await hydrated();
  await goTab("contract");
  await page.locator("[data-test=card-contract-row]").first().waitFor();
  assert.deepEqual(await page.locator("[data-test=card-contract-row]").evaluateAll((r) => r.map((e) => e.dataset.criterion)), ["C1", "C2", "C3"]);
  assert.deepEqual(await page.locator("[data-test=card-contract-text]").allInnerTexts(), ["La grille se lit au dépôt", "Le cœur ne nomme aucun type", "Rien n'est écrit sur un refus"]);
  const state = (c, p) => page.locator(`[data-criterion=${c}] [data-test=card-contract-cell-${p}]`).getAttribute("data-state");
  assert.deepEqual([await state("C1", "test"), await state("C1", "capture"), await state("C1", "structure")], ["promised", "promised", "none"]);
  assert.match(await page.locator("[data-criterion=C1] [data-test=card-contract-cell-test]").innerText(), /promis/);
  assert.equal((await page.locator("[data-criterion=C1] [data-test=card-contract-cell-structure]").innerText()).trim(), "–");
  assert.equal((await page.locator("[data-test=card-tab-contract] .card-line__meta").innerText()).trim(), "3");
  const shown = debussy("card", "show", "--id", String(avec));
  assert.match(shown.stdout, /contract: 3 criteria · 4 proofs promised/);
  await page.goto(`${BASE}/cards/${sans}`);
  await hydrated();
  await page.locator("[data-test=card-line-framing]").waitFor({ state: "attached" });
  assert.equal(await page.locator("[data-test=card-tab-contract]").count(), 0);
  assert.doesNotMatch(debussy("card", "show", "--id", String(sans)).stdout, /contract:/);
});

test("459 a card on an artifact is in focus from the first render, `f` unfolds, and what the Director unfolds holds while he moves between artifacts", EACH, async () => {
  const type = '[[types]]\nid = "focus"\nstates = ["todo", "done"]\n[[types.artifacts]]\nid = "framing"\nlabel = "Cadrage"\nform = "file"\n[[types.artifacts]]\nid = "plan"\nlabel = "Plan"\nform = "file"\n';
  writeFileSync(join(instance, "boards", "focus.toml"), '[board]\nname = "Focus"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "done"\nlabel = "Fait"\nend = "success"\n' + type);
  for (let i = 0; i < 100 && (await gateway("/boards/focus")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const create = async (title) => (await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board: "focus", type: "focus" }) })).json()).id;
  const [one, other] = [await create("Une carte en focus"), await create("Une autre carte")];
  const note = join(tmp, "focus.md");
  writeFileSync(note, "# Une note\n\nDu texte.\n");
  for (const id of [one, other]) for (const kind of ["framing", "plan"]) assert.equal(debussy("card", "artifact", "--id", String(id), "--type", kind, "--file", note).status, 0);
  await page.setViewportSize({ width: 1440, height: 900 });
  const root = () => page.locator(".page[data-rail]");
  const focused = async () => (await root().getAttribute("data-focus")) !== null;
  const course = () => page.locator("[data-test=card-course]");
  const vue = () => new URL(page.url()).searchParams.get("vue");
  // the server's own HTML carries the mode and the gutter, so the three columns are never drawn.
  const html = await (await fetch(`${BASE}/cards/${one}?vue=framing`, { headers: { cookie } })).text();
  const frame = /<div[^>]*class="page"[^>]*>/.exec(html)?.[0] ?? "";
  assert.match(frame, /data-focus/);
  assert.match(frame, /data-folded/);
  await page.goto(`${BASE}/cards/${one}?vue=framing`);
  await hydrated();
  assert.equal(await focused(), true);
  assert.equal(await course().isVisible(), true, "the rail stays: the same in focus and out of it (523)");
  await page.goto(`${BASE}/cards/${one}?vue=echange`);
  await hydrated();
  assert.equal(await focused(), false);
  assert.equal(await course().isVisible(), true);
  await openPiece("framing");
  await page.waitForFunction(() => document.querySelector(".page[data-rail]")?.hasAttribute("data-focus"));
  await page.keyboard.press("f");
  await page.waitForFunction(() => !document.querySelector(".page[data-rail]").hasAttribute("data-focus"));
  assert.equal(await course().isVisible(), true);
  await page.keyboard.press("]");
  await page.waitForFunction(() => new URL(location.href).searchParams.get("vue") !== "framing");
  assert.ok(!["echange", "journal", "timeline", "metrics"].includes(vue()), `\`]\` stays on the artifacts (${vue()})`);
  assert.equal(await focused(), false, "the Director's unfold holds");
  await page.keyboard.press("f");
  await page.waitForFunction(() => document.querySelector(".page[data-rail]")?.hasAttribute("data-focus"));
  assert.equal(await focused(), true);
  // a piece of the rail leads to another view and the screen stays in focus, the rail beside it; there is no « Parcours ▾ ».
  assert.equal(await page.locator("[data-test=card-course-toggle]").count(), 0);
  await openPiece("framing");
  await page.waitForFunction(() => new URL(location.href).searchParams.get("vue") === "framing");
  assert.equal(await focused(), true);
  assert.equal(await course().isVisible(), true);
  await page.keyboard.press("f");
  await page.goto(`${BASE}/cards/${other}?vue=plan`);
  await hydrated();
  assert.equal(await focused(), true);
});

test("650:C10 at 390 px the index folds under « Pièces N »: unfolded, a piece is chosen, it folds again and the piece is shown", EACH, async () => {
  const type = '[[types]]\nid = "index"\nstates = ["todo", "done"]\n[[types.artifacts]]\nid = "framing"\nlabel = "Cadrage"\nform = "file"\n[[types.artifacts]]\nid = "plan"\nlabel = "Plan"\nform = "file"\n';
  writeFileSync(join(instance, "boards", "index.toml"), '[board]\nname = "Index"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "done"\nlabel = "Fait"\nend = "success"\n' + type);
  for (let i = 0; i < 100 && (await gateway("/boards/index")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const id = (await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte sur un téléphone", board: "index", type: "index" }) })).json()).id;
  const note = join(tmp, "index.md");
  writeFileSync(note, "# Une note\n\nDu texte.\n");
  for (const kind of ["framing", "plan"]) assert.equal(debussy("card", "artifact", "--id", String(id), "--type", kind, "--file", note).status, 0);
  await page.setViewportSize({ width: 390, height: 844 });
  try {
    await page.goto(`${BASE}/cards/${id}?vue=framing`);
    await hydrated();
    const fold = page.locator("[data-test=card-fold]");
    const line = page.locator("[data-test=card-line-plan]");
    assert.match(await fold.innerText(), /Pièces\s*2/);
    assert.equal(await line.isVisible(), false, "folded");
    await fold.click();
    await line.click();
    await page.waitForFunction(() => new URL(location.href).searchParams.get("vue") === "plan");
    await line.waitFor({ state: "hidden" });
    assert.equal(await fold.getAttribute("aria-expanded"), "false");
    await page.click("[data-test=card-bar-prev]");   // the bar changes the piece without unfolding the index
    await page.waitForFunction(() => new URL(location.href).searchParams.get("vue") === "framing");
    assert.equal((await page.locator("[data-test=card-bar-open]").innerText()).trim(), "Cadrage");
    const panel = await page.locator("[data-test=card-panel]").boundingBox();
    assert.ok(panel.height > 100, `the panel is shown (${panel.height} px)`);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "nothing overflows");
  } finally {
    await page.setViewportSize({ width: 1440, height: 900 });
  }
});

test("459 T2 the bar of the artifacts: the name of the piece open, ‹ › and n / N, « Revue » in a popover, « Déplier », a note centred on its measure", EACH, async () => {
  // Its board names a repository: without one its cards move no code forward, and have no Diff (UX 50).
  const type = '[[types]]\nid = "barre"\nstates = ["todo", "done"]\n[[types.artifacts]]\nid = "framing"\nlabel = "Cadrage"\nform = "file"\n[[types.artifacts]]\nid = "plan"\nlabel = "Plan"\nform = "file"\n';
  writeFileSync(join(instance, "boards", "barre.toml"), '[board]\nname = "Barre"\n[[repositories]]\nid = "demo"\nrepository = "acme/demo"\ndefault = true\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "done"\nlabel = "Fait"\nend = "success"\n' + type);
  for (let i = 0; i < 100 && (await gateway("/boards/barre")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const id = (await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte à barre", board: "barre", type: "barre" }) })).json()).id;
  const note = join(tmp, "barre.md");
  writeFileSync(note, "# Une note\n\n" + "Du texte qui court sur la ligne, et qui doit se replier à la mesure de lecture. ".repeat(12) + "\n");
  for (const kind of ["framing", "plan"]) assert.equal(debussy("card", "artifact", "--id", String(id), "--type", kind, "--file", note).status, 0);
  await page.setViewportSize({ width: 1440, height: 900 });
  const root = () => page.locator(".page[data-rail]");
  const focused = async () => (await root().getAttribute("data-focus")) !== null;
  const vue = () => new URL(page.url()).searchParams.get("vue");
  const bar = page.locator("[data-test=card-artifact-bar]");
  const pos = () => page.locator("[data-test=card-bar-pos]").innerText().then((t) => t.replace(/\s+/g, " ").trim());
  await page.goto(`${BASE}/cards/${id}?vue=framing`);
  await hydrated();
  assert.equal(await bar.isVisible(), true);
  assert.deepEqual(await bar.locator("[role=tab]").evaluateAll((els) => els.map((e) => e.getAttribute("data-test"))), ["card-tab-diff", "card-tab-metrics", "card-tab-journal", "card-tab-timeline"], "no tab of a piece: the card's tools alone, the Diff first");
  const open = () => page.locator("[data-test=card-bar-open]").innerText();
  assert.equal(await open(), "Cadrage");
  assert.equal(await pos(), "Artefact 1 sur 2");
  assert.equal(await page.locator("[data-test=card-bar-prev]").isDisabled(), true);
  await page.click("[data-test=card-bar-next]");
  await page.waitForFunction(() => new URL(location.href).searchParams.get("vue") === "plan");
  assert.equal(await pos(), "Artefact 2 sur 2");
  assert.equal(await focused(), true);
  await page.click("[data-test=card-line-framing]");
  await page.waitForFunction(() => new URL(location.href).searchParams.get("vue") === "framing");
  assert.equal(vue(), "framing");
  assert.equal(await focused(), true);
  // the note keeps a reading measure (about 76 characters) and is centred in the panel.
  // The sheet of a framing is wider than its column by the margin of the threads: the column, a paragraph, is what is measured, and the sheet is centred.
  const text = page.locator(".card-doc--md, .source[data-view=formatted]").first();
  const sheet = await text.boundingBox();
  const [t, p] = [await text.locator("p:not(.source__hint)").first().boundingBox(), await page.locator("[data-test=card-panel]").boundingBox()];
  assert.ok(t.width > 400 && t.width < 900, `the measure is ${t.width}px`);
  assert.ok(Math.abs((sheet.x - p.x) - (p.x + p.width - sheet.x - sheet.width)) < 4, "centred");
  await page.click("[data-test=card-bar-review]");
  await page.locator("[data-test=rail-peek]").waitFor({ state: "visible" });
  assert.match(await page.locator("#page-rail-peek-title").innerText(), /revue/i, "the popover holds the review's section");
  assert.equal(await focused(), true);
  await page.keyboard.press("Escape");
  assert.equal(await focused(), true, "Escape closes the popover and leaves the focus");
  await page.click("[data-test=card-bar-unfold]");
  await page.waitForFunction(() => !document.querySelector(".page[data-rail]").hasAttribute("data-focus"));
  assert.equal(await bar.isVisible(), true, "the bar is the same out of focus");
  assert.equal(await page.locator("[data-test=card-bar-unfold]").isVisible(), false, "« Déplier » is the focus's");
  assert.equal(await page.locator("[data-test=card-course]").isVisible(), true);
  // the page of an artifact is in focus from the server's HTML, draws the bar with its own tab open, and `f` toggles the focus on a note.
  const at = `${BASE}/cards/${id}/artifacts/framing/1`;
  assert.match(/<div[^>]*class="page"[^>]*>/.exec(await (await fetch(at, { headers: { cookie } })).text())?.[0] ?? "", /data-focus/);
  await page.goto(at);
  await hydrated();
  assert.equal(await focused(), true);
  assert.equal(await bar.isVisible(), true);
  assert.equal(await page.locator("[data-test=card-tab-framing]").getAttribute("aria-selected"), "true");
  await page.click("[data-test=card-tab-plan]");
  await page.waitForURL(`**/cards/${id}/artifacts/plan/1`);
  await page.locator("[data-test=card-tab-plan][aria-selected=true]").waitFor();   // its page is drawn, and puts itself in focus: the keys are for it
  await page.keyboard.press("f");
  await page.waitForFunction(() => !document.querySelector(".page[data-rail]").hasAttribute("data-focus"));
  await page.keyboard.press("f");
  await page.waitForFunction(() => document.querySelector(".page[data-rail]").hasAttribute("data-focus"));
});

test("523:C1 the rail is the same in focus and out of it, the bar is above the panel in both, and the artifact page draws its bar in focus only", EACH, async () => {
  const type = '[[types]]\nid = "rail"\nstates = ["todo", "done"]\n[[types.artifacts]]\nid = "framing"\nlabel = "Cadrage"\nform = "file"\n';
  writeFileSync(join(instance, "boards", "rail.toml"), '[board]\nname = "Rail"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "done"\nlabel = "Fait"\nend = "success"\n' + type);
  for (let i = 0; i < 100 && (await gateway("/boards/rail")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const id = (await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte à rail", board: "rail", type: "rail" }) })).json()).id;
  const note = join(tmp, "rail.md");
  writeFileSync(note, "# Une note\n\nDu texte.\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", note).status, 0);
  await page.setViewportSize({ width: 1440, height: 900 });
  const root = page.locator(".page[data-rail]");
  const focused = async () => (await root.getAttribute("data-focus")) !== null;
  const shape = async () => page.evaluate(() => {
    const box = (s) => document.querySelector(s)?.getBoundingClientRect();
    const rail = box("[data-test=card-course]"), bar = box("[data-test=card-artifact-bar]"), panel = box("[data-test=card-panel]");
    return { rail: !!rail && rail.width <= 240 && rail.width > 0, beside: !!rail && !!bar && rail.right <= bar.left, above: !!bar && !!panel && bar.bottom <= panel.top, popover: !!document.querySelector("[data-test=card-course-toggle]") };
  });
  await page.goto(`${BASE}/cards/${id}?vue=framing`);
  await hydrated();
  const first = await focused();
  assert.deepEqual(await shape(), { rail: true, beside: true, above: true, popover: false }, `the rail beside the bar, the bar above the panel (focus ${first})`);
  await page.keyboard.press("f");
  await page.waitForFunction((was) => (document.querySelector(".page[data-rail]")?.getAttribute("data-focus") !== null) !== was, first);
  assert.deepEqual(await shape(), { rail: true, beside: true, above: true, popover: false }, `the same in the other mode (focus ${!first})`);
  await page.goto(`${BASE}/cards/${id}/artifacts/framing/1`);
  await hydrated();
  if (!(await focused())) await page.keyboard.press("f");
  await page.waitForFunction(() => document.querySelector(".page[data-rail]")?.getAttribute("data-focus") !== null);
  assert.equal(await page.locator("[data-test=card-artifact-bar]").isVisible(), true, "in focus the artifact page has its bar");
  await page.keyboard.press("f");
  await page.waitForFunction(() => document.querySelector(".page[data-rail]")?.getAttribute("data-focus") === null);
  assert.equal(await page.locator("[data-test=card-artifact-bar]").isVisible(), false, "out of focus it has none");
});

test("a board without a card type takes no card: it asks its steward for one", EACH, async () => {
  writeFileSync(join(instance, "boards", "nu.toml"), '[board]\nname = "Sans type"\n[[states]]\nid = "todo"\n');
  await page.goto(`${BASE}/instance/boards`);
  await page.locator("[data-test=board-row]", { hasText: "Sans type" }).waitFor();
  await page.goto(`${BASE}/boards/nu`);
  await hydrated();
  await page.locator("[data-test=board-no-type]").waitFor();
  assert.equal(await page.locator("[data-test=board-new-card]").count(), 0);
  await page.click("[data-test=board-new-type]");
  await page.fill("[data-test=board-new-type-id]", "carte");
  await page.fill("[data-test=board-new-type-brief]", "De todo à todo.");
  await page.click("button:has-text('Demander au Steward')");
  await page.waitForURL("**/observability/sessions/**");
  await said("De todo à todo.").first().waitFor();
});

test("an unknown board says so, on its cards and on its configuration", EACH, async () => {
  await page.goto(`${BASE}/boards/absent`);
  await page.getByText("Board introuvable : absent").waitFor();
  await page.goto(`${BASE}/instance/boards/absent`);
  await page.getByText("Board introuvable : absent").waitFor();
});

/** The confirmation of a board's deletion, open: it says what goes, and its button waits for the board's exact name. */
async function confirmDeletion(name, counts) {
  const says = page.locator("[data-test=board-remove-says]");
  await says.getByText(counts).waitFor();
  const confirm = page.locator("[data-test=board-remove-confirm]");
  assert.equal(await confirm.isDisabled(), true);
  const field = page.locator("[data-test=board-remove-name]");
  for (const wrong of [name.toLowerCase(), `${name} `, name.slice(0, -1)]) { await field.fill(wrong); assert.equal(await confirm.isDisabled(), true, wrong); }
  await field.fill(name);
  await confirm.click({ trial: true });
  await answered(page, "[data-test=board-remove-confirm]");
  await page.waitForURL(`${BASE}/instance/boards`);
}

test("a board is deleted from its page's actions, with its cards, once its name is typed exactly", EACH, async () => {
  const file = join(instance, "boards", "ephemere.toml");
  writeFileSync(file, '[board]\nname = "Éphémère"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  await page.goto(`${BASE}/instance/boards`);
  await page.locator("[data-test=board-row]", { hasText: "Éphémère" }).waitFor();
  const card = await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte qui part", board: "ephemere" }) }).then((r) => r.json());
  await page.goto(`${BASE}/boards/ephemere`);
  await hydrated();
  await page.locator("[data-test=board-more]").click();
  const remove = page.locator("[data-test=board-more-menu] [data-test=board-remove-open]");
  await remove.waitFor();
  assert.equal(await page.locator("[data-test=page-rail] [data-test=board-remove-open]").count(), 0);
  await remove.click();
  await confirmDeletion("Éphémère", "1 carte");
  await page.locator("[data-test=board-row]", { hasText: "Éphémère" }).waitFor({ state: "detached" });
  assert.equal(existsSync(file), false);   // its file went: the pass would register it again
  assert.equal((await gateway("/boards/ephemere")).status, 404);
  assert.equal((await gateway(`/cards/${card.id}`)).status, 404);
  await page.locator("[data-test=nav-board-ephemere]").waitFor({ state: "detached" });
});

test("a board is deleted from « Gérer les boards » by its row's trash, and from the palette on its page", EACH, async () => {
  const text = (name) => `[board]\nname = "${name}"\n[[states]]\nid = "todo"\nlabel = "À faire"\n`;
  writeFileSync(join(instance, "boards", "rangee.toml"), text("Rangée"));
  writeFileSync(join(instance, "boards", "palette.toml"), text("Palette"));
  await page.goto(`${BASE}/instance/boards`);
  const row = page.locator("[data-test=board-row]", { hasText: "Rangée" });
  await row.waitFor();
  await page.locator("[data-test=board-row]", { hasText: "Palette" }).waitFor();
  await hydrated();
  await row.locator("[data-test=board-remove-open]").click();
  await confirmDeletion("Rangée", "aucune carte");
  await row.waitFor({ state: "detached" });
  assert.equal(existsSync(join(instance, "boards", "rangee.toml")), false);
  await page.goto(`${BASE}/boards/palette`);
  await hydrated();
  await page.keyboard.press(`${metaKey()}+k`);
  const palette = page.locator("[data-test=palette]");
  await palette.waitFor();
  await page.keyboard.type("Supprimer le board");
  await palette.getByText("Accueil").waitFor({ state: "detached" });   // filtered: the first choice is no longer the Accueil, which Enter would take
  await page.keyboard.press("Enter");
  await confirmDeletion("Palette", "aucune carte");
  assert.equal((await gateway("/boards/palette")).status, 404);
});

test("an unknown card says so", EACH, async () => {
  const before = errors.length;
  await page.goto(`${BASE}/cards/99`);
  await page.getByText("Carte introuvable : 99").waitFor();
  await page.goto("about:blank");   // its page reads it again every 2 s, a 404 the browser logs each time, until it is left
  errors.splice(before).forEach((e) => assert.match(e, /status of 404/));
});

const LIVRAISON = `[board]
name = "Livraison"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "questions"
label = "Questions"
group = "Cadrage"
form = "questionnaire"
[[types.artifacts]]
id = "demo"
label = "La démo"
group = "Revue"
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]
[[states]]
id = "review"
label = "En revue"
[[states]]
id = "delivered"
label = "Livrée"
when = { decision = "validation" }
[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
`;
/** The same board, whose cards move code forward: without a repository of its own a board's cards have no Diff (UX 50). */
const coding = (board) => board.replace("[[types]]", '[[repositories]]\nid = "demo"\nrepository = "acme/demo"\ndefault = true\n[[types]]');
const PIXEL = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
/** A real restart, with no rebuild, leaves the gateway and the console away for about a second and a half: less than two polls of the page.
 *  So that the curtain has an outage to draw over, the browser too cannot reach `/api` for `ms` (a refused connection, as a server that is
 *  down answers it): the restart really happens underneath. */
async function blackout(ms) {
  const refuse = (route) => route.abort("connectionrefused");
  await page.route("**/api/**", refuse);
  setTimeout(() => page.unroute("**/api/**", refuse).catch(() => {}), ms);
}
/** The sub-cards of `mother` born in order, of type `work`; their ids. */
const subCards = (board, mother, titles) => titles.map((title) => {
  const born = debussy("card", "create", "--board", board, "--type", "work", "--parent", String(mother), "--title", title, "--json");
  assert.equal(born.status, 0, born.stderr);
  return JSON.parse(born.stdout).id;
});
/** An agent asked for by its name, as ADR 0076 wants: the system emits its id, and its file carries the name (`extra` is added to it). */
const agentNamed = (name, extra = "") => {
  const made = debussy("agent", "create", "--name", name, "--json");
  assert.equal(made.status, 0, `debussy agent create --name ${name}: exit ${made.status}\nstdout: ${made.stdout}\nstderr: ${made.stderr}`);   // a failure says what the CLI said, not a JSON error
  const id = JSON.parse(made.stdout).id;
  if (extra) appendFileSync(join(instance, "agents", `${id}.toml`), extra);
  return id;
};
/** A board asked for by its name: the system emits its id; its definition (a function of that id) is written to `boards/<id>.toml`, and the pass registers it. */
const boardNamed = async (name, definition) => {
  const id = (await (await gateway("/boards", { method: "POST", headers: json, body: JSON.stringify({ name, brief: "Un board pour l'essai." }) })).json()).board;
  writeFileSync(join(instance, "boards", `${id}.toml`), definition(id));
  let read;
  for (let n = 0; n < 100 && (read = await gateway(`/boards/${id}`)).status !== 200; n++) await new Promise((r) => setTimeout(r, 200));   // the pass registers the file: a page that finds no board is not read again
  assert.equal(read.status, 200, `the pass did not register « ${name} »: is its definition valid?`);
  return id;
};

test("a card's handler deposits a demo, the Director decides on it from the card's page, and the green decision opens the way", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), coding(LIVRAISON));
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const r = await gateway(`/cards`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title: "Une démo à valider", board: "livraison" }),
  });
  const { id } = await r.json();
  const demo = join(tmp, "demo.png");
  writeFileSync(demo, PIXEL);
  const schema = join(tmp, "schema.svg");
  writeFileSync(schema, '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="white"/></svg>');
  const deposit = debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo, "--file", schema);
  assert.equal(deposit.status, 0, deposit.stderr);
  await page.goto(`${BASE}/boards/livraison/cards/${id}`);
  await unfoldRail();
  await page.locator(`[data-test=rail-agent-card-handler]`).waitFor();
  if (process.env.E2E_SHOTS) await page.locator("[data-test=page-rail]").screenshot({ path: join(process.env.E2E_SHOTS, "card-23-carte-rail-agents.png") });   // for a demo, not a check
  assert.match(await page.locator("[data-test=card-type]").innerText(), /work/);
  assert.equal(await page.locator("[data-test=card-line-demo]").getAttribute("aria-current"), "true");
  await page.waitForFunction(() => document.querySelector("[data-test=card-versions] img[alt='demo.png']")?.naturalWidth === 1);   // its box is drawn before it is read
  // The console is dark by default: an SVG, drawn for a light page, is inverted there (hues kept); a raster never is.
  assert.equal(await page.evaluate(() => document.documentElement.classList.contains("dark")), true);
  const filter = (alt) => page.locator(`[data-test=card-versions] img[alt='${alt}']`).evaluate((img) => getComputedStyle(img).filter);
  assert.equal(await filter("schema.svg"), "invert(1) hue-rotate(180deg)");
  assert.equal(await filter("demo.png"), "none");
  assert.equal(await page.locator("[data-test=card-piece-demo]").count(), 0);
  assert.equal((await page.locator("[data-test=card-bar-open]").innerText()).trim(), "La démo");   // no tab of the piece: the bar names it
  await page.locator("[data-test=card-course] [data-test=card-line-demo] .card-chip[data-k=you]").waitFor();   // the awaited decision is marked on the piece it judges
  assert.match(await page.locator("[data-test=card-line-demo]").getAttribute("title"), /à trancher/);
  assert.match(await page.locator("[data-test=card-rail-next]").innerText(), /À vous\s+1/);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-verdict-pieces.png") });   // for a demo, not a check
  // The verdict banner is in the flow and opaque, whatever the style: it does not cover the panel (no overlap), and its ground is opaque.
  // Orbite, then Orbite with the extremes of the grammar written as variables on <html>, as the console does for a pulled style.
  const EXTREMES = "--sk-elevation:0 6px 0 0 var(--sk-cast);--sk-key-depth:4px;--sk-stroke:3px;--sk-panel-radius:32px;--sk-density:1.4;--sk-title-size:40px;";
  for (const [style, extremes] of [["orbite", ""], ["extremes", EXTREMES]]) {
    await page.evaluate(([css]) => { document.documentElement.dataset.style = "orbite"; document.documentElement.style.cssText = css; }, [extremes]);
    const ask = page.locator("[data-test=card-decisions]");
    await ask.scrollIntoViewIfNeeded();
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `card-verdict-banner-${style}.png`) });   // for a demo, not a check
    const [panel, band] = await page.evaluate(() => ["[data-test=card-panel]", "[data-test=card-decisions]"].map((q) => { const r = document.querySelector(q).getBoundingClientRect(); return { top: r.top, bottom: r.bottom }; }));
    assert.ok(panel.bottom <= band.top + 0.5, `${style}: the banner does not cover the piece (piece ends ${panel.bottom}, banner starts ${band.top})`);
    assert.equal(await ask.evaluate((el) => /^rgb\(/.test(getComputedStyle(el).backgroundColor) || /, 1\)$/.test(getComputedStyle(el).backgroundColor)), true, `${style}: its ground is opaque`);
  }
  await page.evaluate(() => { delete document.documentElement.dataset.style; document.documentElement.style.cssText = ""; });
  await openDiff();
  await page.locator("[data-test=card-changes] [data-test=card-repo-notice]").waitFor();
  assert.equal(await page.locator("[data-test=card-change]").count(), 0);
  assert.equal(await page.locator("[data-test=card-tab-talk]").count(), 0);
  await unfoldRail();
  await page.click("[data-test=rail-agent-card-handler]");
  await page.locator("[data-test=thread]").waitFor();
  {
    const course = (await page.locator("[data-test=card-course]").boundingBox());
    const bar = (await page.locator("[data-test=card-artifact-bar]").boundingBox());
    const panel = (await page.locator("[data-test=card-panel]").boundingBox());
    assert.ok(course.width <= 240, "the rail is at most 240 px");
    assert.ok(bar.x >= course.x + course.width && panel.x >= course.x + course.width, "the bar and the panel are at the right of the rail");
    assert.ok(panel.y >= bar.y + bar.height, "the panel is under the bar");
  }
  {   // the composer stays whole in the main column: never under the rail, unfolded, folded to its gutter, or a drawer under 1100 px
    const fold = page.locator("[data-test=aside-fold]");
    const spill = () => page.evaluate(() => {
      const foot = document.querySelector(".chat__footer").getBoundingClientRect();
      const rail = document.querySelector("[data-test=page-rail]").getBoundingClientRect();
      const limit = rail.left < window.innerWidth ? rail.left : window.innerWidth;   // a drawer is out of the screen: the window is the limit
      return Math.round(foot.right - limit);
    });
    try {
      for (const w of [1200, 1600, 1000]) {
        await page.setViewportSize({ width: w, height: 800 });
        await atRest();   // under 1100 px the rail slides away into its drawer: measured once it is there
        assert.ok(await spill() <= 0, `${w} px, the composer runs under the rail`);
      }
      await page.setViewportSize({ width: 1200, height: 800 });
      await fold.click();
      await atRest();
      assert.ok(await spill() <= 0, "folded to the gutter, the composer runs under the rail");
    } finally {
      await page.setViewportSize({ width: 1200, height: 800 });
      if ((await fold.getAttribute("aria-expanded")) === "false") await fold.click();
    }
  }
  assert.equal(await page.locator("[data-test=card-tell]").count(), 1);
  await page.fill("[data-test=card-tell]", "Où en es-tu, handler ?");
  await page.getByRole("button", { name: "Dire au handler" }).click();
  await page.locator("[data-test=chat]", { hasText: "Où en es-tu, handler ?" }).waitFor();
  {
    const note = page.locator("[data-test=card-note-validation]");
    await note.fill(Array.from({ length: 14 }, (_, n) => `Une ligne de la note, la ${n + 1}.`).join("\n"));
    const [thread, foot] = await page.evaluate(() => [".chat__scroll", ".chat__footer"].map((q) => { const r = document.querySelector(q).getBoundingClientRect(); return { top: r.top, bottom: r.bottom }; }));
    assert.ok(foot.top >= thread.bottom - 1, `the field (${foot.top}) sits under the thread (${thread.bottom}), it does not cover it`);
    await note.fill("");
    await note.blur();
  }
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-talk-tab.png") });   // for a demo, not a check
  if (process.env.E2E_SHOTS) {
    await page.setViewportSize({ width: 800, height: 900 });
    await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-talk-tab-narrow.png") });   // for a demo, not a check
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  const dropped = await page.evaluateHandle(() => { const dt = new DataTransfer(); dt.items.add(new File(["des notes"], "glisse.txt", { type: "text/plain" })); return dt; });
  await page.locator("[data-test=composer]", { has: page.locator("[data-test=card-tell]") }).dispatchEvent("drop", { dataTransfer: dropped });
  await page.locator("[data-test=chip]", { hasText: "glisse.txt" }).waitFor();
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-drop-chip.png") });   // for a demo, not a check
  {   // 628:C6: the touch size holds from 900 px down, where the conversation's buttons are 44 px
    await page.setViewportSize({ width: 800, height: 900 });
    await atRest();
    const [chip] = await chips(page.locator("[data-test=composer]", { has: page.locator("[data-test=card-tell]") }));
    assert.deepEqual([chip.height, chip.cross, chip.held, chip.whole], [32, [44, 44], true, true], `800 px: ${JSON.stringify(chip)}`);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-drop-chip-800.png") });   // for a demo, not a check
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  await page.getByRole("button", { name: "Dire au handler" }).click();
  await page.locator("[data-test=file-link]", { hasText: "glisse.txt" }).waitFor();
  assert.equal(await page.locator("[data-test=chip]").count(), 0, "sent: the chip is gone");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-drop-sent.png") });   // for a demo, not a check
  await openPiece("demo");
  await page.locator("[data-test=card-course] [data-test=card-progress-now]", { hasText: "En revue" }).waitFor({ state: "attached" });
  await page.locator("[data-test=card-decision-since]").waitFor();
  await page.locator("[data-test=card-decisions]").waitFor();   // the handler has treated the message sent above: while it works, the Gate is held and a line written now races it
  await openFold("Réglages");
  await page.fill("[data-test=card-line]", "Montre-moi d'abord la démo.");
  await Promise.all([page.waitForResponse((r) => r.request().method() === "POST" && /\/api\/cards\/\d+\/journal$/.test(r.url())), page.click("button[type=submit][aria-label='Écrire : Réponse']")]);   // answered once the handler is told: the Gate is held from then on
  await goTab("journal");
  await page.locator("[data-test=journal] li", { hasText: "Réponse : Montre-moi d'abord la démo." }).waitFor();
  await openPiece("demo");
  await page.locator("[data-test=card-decisions]").waitFor();   // a Gate is passable once receivable: the handler has treated the message sent above, then the decision replaces « Validation non recevable » at the foot
  for (const [palette, style] of [["orbite", "orbite"], ["contraste", "orbite"], ["contraste", "extremes"]]) {
    const pair = `${palette}+${style}`;
    await page.evaluate(([p, s]) => {
      document.documentElement.dataset.palette = p; document.documentElement.dataset.style = "orbite";
      document.documentElement.style.cssText = s === "extremes" ? "--sk-stroke:3px;--sk-panel-radius:32px;--sk-density:1.4;--sk-title-size:40px;" : "";
    }, [palette, style]);
    const gap = await page.evaluate(() => innerHeight - document.querySelector(".card-foot").getBoundingClientRect().bottom);
    assert.ok(gap >= 0 && gap <= 24, `${pair}: the foot is docked at the bottom of the screen (${gap}px)`);
    assert.match(await page.evaluate(() => getComputedStyle(document.querySelector("[data-test=card-decisions]")).backgroundColor), /^rgb\(/, `${pair}: opaque`);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `bandeau-${palette}-${style}.png`) });   // for a demo, not a check
  }
  await page.evaluate(() => { document.documentElement.dataset.palette = "orbite"; document.documentElement.dataset.style = "orbite"; document.documentElement.style.cssText = ""; });
  const bandOpen = () => page.locator("[data-test=card-decisions]").getAttribute("data-open");
  const field = page.locator("[data-test=card-note-validation]");
  assert.ok(await page.locator("[data-test=card-option-validation-fix]").isEnabled());   // « Corriger » asks for a note, but it is not disabled
  assert.equal(await bandOpen(), "true");
  assert.ok(await field.isVisible(), "the note's field is there as soon as the band is drawn, unfolded");
  await page.click("[data-test=card-decision-toggle]");
  assert.equal(await bandOpen(), "false");
  assert.ok(await field.isVisible(), "…and folded");
  await page.click("[data-test=card-decision-toggle]");
  assert.equal(await bandOpen(), "true");
  assert.equal(await page.locator("[data-test=card-option-validation-ok]").getAttribute("class").then((c) => /bg-primary/.test(c ?? "")), true);
  if (process.env.E2E_SHOTS) await page.locator("[data-test=card-decisions]").screenshot({ path: join(process.env.E2E_SHOTS, "decision-1-no-note.png") });   // for a demo, not a check
  await page.click("[data-test=card-option-validation-fix]");
  await page.locator("[data-test=card-note-required-validation]", { hasText: "Note requise" }).waitFor();
  assert.ok(await field.evaluate((el) => el === document.activeElement), "the focus is in the field");
  assert.equal(await bandOpen(), "true");
  assert.equal(await page.locator("[data-test=card-decisions]").count(), 1);
  // A click in the field does not fold the band; the mentions' list opens above it and is not cut by the band.
  await field.click();
  assert.equal(await bandOpen(), "true");
  await page.fill("[data-test=card-note-validation]", "@");
  const list = page.locator("[data-test=mentions]");
  await list.waitFor();
  await page.waitForFunction(() => {   // the list is on top of the band at its centre (the page may still be settling under it for a moment)
    const el = document.querySelector("[data-test=mentions]"); if (!el) return false;
    const r = el.getBoundingClientRect(); const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return !!hit && el.contains(hit);
  });
  await page.fill("[data-test=card-note-validation]", "Trop petit.");
  await page.waitForFunction(() => /bg-primary/.test(document.querySelector("[data-test=card-option-validation-fix]")?.className ?? ""));
  assert.equal(await page.locator("[data-test=card-note-required-validation]").count(), 0);
  if (process.env.E2E_SHOTS) { await page.mouse.move(0, 0); await page.waitForTimeout(500); await page.locator("[data-test=card-decisions]").screenshot({ path: join(process.env.E2E_SHOTS, "decision-2-note.png") }); }   // for a demo, not a check
  await page.click("[data-test=card-option-validation-fix]");
  await page.locator("[data-test=card-version-meta]", { hasText: "Validation : Corriger" }).waitFor();
  await goTab("journal");
  await page.locator("[data-test=journal] li", { hasText: "a décidé : Validation : Corriger" }).waitFor();
  assert.equal(await page.locator("[data-test=card-decisions]").count(), 0);
  const early = debussy("card", "state", "--id", String(id), "--to", "delivered");   // as its handler would: its board refuses it
  assert.equal(early.status, 3);
  assert.match(early.stdout + early.stderr, /Validation/);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo).status, 0);
  await page.locator("[data-test=card-option-validation-ok]").waitFor();   // awaited again, read on the next poll
  await page.fill("[data-test=card-note-validation]", "Bien reçu.");
  // The new demo came by a read of the ledger, not one the Director made: the verdict is refused STALE and said, the note kept (ADR 0102)…
  await page.click("[data-test=card-option-validation-ok]");
  await page.locator("[data-test=card-stale]").waitFor();
  await expected(409, `/api/cards/${id}/decisions`);
  await page.click("[data-test=card-option-validation-ok]");
  await page.locator("[data-test=journal] li", { hasText: "a décidé : Validation : Validé" }).waitFor();
  const kept = (await (await gateway(`/cards/${id}`)).json()).decisions.at(-1);
  assert.equal(kept.option, "ok");
  assert.equal(kept.note, "Bien reçu.");
  assert.equal(debussy("card", "state", "--id", String(id), "--to", "delivered").status, 0);
  await page.reload();
  await page.waitForFunction(() => ((e) => e?.title || e?.textContent.trim())(document.querySelector("[data-test=card-state]")) === "delivered");
  await goTab("timeline");
  await page.locator("[data-test=card-timeline-summary]").waitFor();
  assert.deepEqual(await page.locator("[data-test=card-phase] .timeline__head b").allInnerTexts(), ["En revue", "Livrée"]);
  await page.locator("[data-test=card-row][data-kind=wait]", { hasText: "Attente du Directeur : Validation" }).first().waitFor();
  await page.locator("[data-test=card-row]", { hasText: "jc a décidé : Validation : Corriger" }).waitFor();
  assert.match(await page.locator("[data-test=card-friction]").innerText(), /1 décision pas verte/);   // « Corriger » is not green
  assert.equal(await page.locator("[data-test=card-timeline-wait_s] b").count(), 1);

  const questions = join(tmp, "questions.toml");
  writeFileSync(questions, "[[questions]]\nid = 'tri'\ntext = 'Quel tri par défaut ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\noptions = [{id = 'a', label = 'Activité'}, {id = 'c', label = 'Création'}]\nrecommend = 'a'\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "questions", "--file", questions).status, 0);
  await page.locator("[data-test=card-course] [data-test=card-line-questions][title*='1 question ouverte']").waitFor();   // an open question, read on the next poll: said by its line (the piece opens by its address below)
  await openPiece("questions");
  await page.click("[data-test=card-answer-tri-a]");   // a choice stays on the question; « Récapitulatif » leads on, nothing is sent before it
  await page.click("[data-test=card-next]");
  await page.locator("[data-test=card-recap]").waitFor();
  await page.click("[data-test=card-send]");
  await page.locator("[data-test=card-done]").waitFor();
  await page.locator("[data-test=card-answered-tri]", { hasText: "jc a répondu : Activité" }).waitFor();
  assert.equal(await page.locator("[data-test=card-send]").count(), 0);
  await page.locator("[data-test=card-line-questions] .card-chip[data-k=you]").waitFor({ state: "detached" });   // answered: nothing waits on it any more
});

test("« Autre… » opens its field right below it, with the caret: what is typed enters it, and the text stays when an option is chosen", EACH, async () => {
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un autre choix", board: "livraison" }) })).json();
  const file = join(tmp, `other-${id}.toml`);
  writeFileSync(file, "[[questions]]\nid = 'tri'\ntext = 'Quel tri par défaut ?'\ncontext = 'Le tri de la liste.'\noptions = [{id = 'a', label = 'Activité'}, {id = 'c', label = 'Création'}]\nrecommend = 'a'\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "questions", "--file", file).status, 0);
  await page.goto(`${BASE}/cards/${id}?vue=questions`);
  await page.locator("[data-test=card-question-tri]").waitFor();
  await hydrated();
  await page.click("[data-test=card-answer-other-tri]");
  await page.keyboard.type("Par priorité");   // no click in the field: the caret is already there
  const field = page.locator("[data-test=card-answer-free-tri]");
  assert.equal(await field.inputValue(), "Par priorité");
  assert.equal(await page.evaluate(() => document.activeElement?.dataset.test), "card-answer-free-tri");
  const [row, box, next] = await Promise.all(["label:has([data-test=card-answer-other-tri])", "[data-test=card-answer-free-tri]", "[data-test=card-next]"].map((q) => page.locator(q).boundingBox()));
  assert.ok(box.y >= row.y + row.height - 1 && box.y + box.height <= next.y, "the field is under « Autre… » and above the footer");
  await page.click("[data-test=card-answer-tri-a]");
  await page.click("[data-test=card-answer-other-tri]");
  assert.equal(await field.inputValue(), "Par priorité");   // the option took none of the text
});

test("a mission a card owns shows « #<id> <title> » in the Missions table and leads to the card", EACH, async () => {
  // the card above's handler: a mission born for the card (a session given by hand to a card is no mission)
  await page.goto(`${BASE}/observability/assignments`);
  const owner = page.locator("[data-test=assignment-owner] a", { hasText: /^#\d+ Une démo à valider$/ }).first();
  await owner.waitFor();
  const id = (await owner.innerText()).match(/^#(\d+)/)[1];
  await owner.click();
  await page.waitForURL(`**/cards/${id}`);
});

test("the Missions table is paged by the address: a page beyond the last comes back, a page is read by its size alone, and « retour » keeps the size", EACH, async () => {
  const reads = [];
  const spy = (r) => { if (/\/api\/assignments(\?|$)/.test(r.url())) reads.push(new URL(r.url()).searchParams); };
  await page.goto("about:blank");   // the test before leaves its Missions page drawn until the card's page has loaded: it reads its own page, of 50, every 2 s until it is left
  page.on("request", spy);
  await page.goto(`${BASE}/observability/assignments?page=999&size=25`);
  await page.locator("[data-test=assignment-owner]").first().waitFor();
  await page.waitForFunction(() => !location.search.includes("page=999"));   // brought back to the last page (or the first, with one page)
  assert.match(new URL(page.url()).search, /size=25/);
  await page.locator("[data-test=range]").waitFor();
  assert.deepEqual([...new Set(reads.map((q) => q.get("limit")))], ["25"], "only the page shown is read, never 200");
  await page.locator("[data-test=assignment-owner] a").first().click();
  await page.waitForURL(/\/cards\//);
  await page.goBack();
  await page.locator("[data-test=assignment-owner]").first().waitFor();
  assert.match(new URL(page.url()).search, /size=25/);
  page.off("request", spy);
});

test("a question's wider context is folded, unfolds by a click or `c` on the card and on the artifact's page, and `c` is « Nouvelle carte » where there is none", EACH, async () => {
  const card = async (title) => (await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title, board: "livraison" }) })).json()).id;
  const deposit = (id, file, text) => {
    const path = join(tmp, file);
    writeFileSync(path, text);
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "questions", "--file", path).status, 0);
  };
  const options = "options = [{id = 'a', label = 'Activité'}, {id = 'c', label = 'Création'}]\n";
  const id = await card("Des questions à contexte élargi");
  deposit(id, "wide.toml", `[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\ncontext = 'Le tri par défaut de la liste.'\nbackground = "# Détail\\n\\nLe **contexte** large."\n${options}[[questions]]\nid = 'nu'\ntext = 'Quel nom ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\n${options}`);
  const fold = page.locator("[data-test=card-context-tri] button");
  const body = page.locator("[data-test=card-context-tri] .disclosure__body");
  await page.goto(`${BASE}/boards/livraison/cards/${id}?vue=questions`);
  await page.locator("[data-test=card-question-tri]").waitFor();
  assert.equal(await fold.getAttribute("aria-expanded"), "false");
  assert.equal(await fold.getAttribute("aria-keyshortcuts"), "c");
  assert.equal(await body.count(), 0);
  await fold.click();
  await page.locator("[data-test=card-context-tri] h4", { hasText: "Détail" }).waitFor();
  await fold.click();
  await body.waitFor({ state: "detached" });
  await page.keyboard.press("c");
  await body.waitFor();
  const focused = await page.evaluate(() => document.activeElement?.tagName);
  await page.keyboard.press("c");
  await body.waitFor({ state: "detached" });
  assert.equal(await page.evaluate(() => document.activeElement?.tagName), focused);   // the focus does not move
  await page.click("[data-test=card-answer-other-tri]");   // in the field of « Autre… », the letter is typed
  await page.keyboard.press("c");
  assert.equal(await page.locator("[data-test=card-answer-free-tri]").inputValue(), "c");
  assert.equal(await page.locator("[data-test=board-new-card-title]").count(), 0);
  await page.click("[data-test=card-next]");
  assert.equal(await page.locator("[data-test=card-question-nu] .disclosure").count(), 0);
  // The artifact's page: `c` unfolds there, and creates no card.
  await page.goto(`${BASE}/boards/n-importe-quoi/cards/${id}/artifacts/questions/1`);
  await page.waitForURL(`**/cards/${id}/artifacts/questions/1`);
  await page.locator("[data-test=card-context-tri]").waitFor();
  await hydrated();
  await page.keyboard.press("c");
  await body.waitFor();
  assert.equal(await page.locator("[data-test=board-new-card-title]").count(), 0);
  const plain = await card("Des questions sans contexte élargi");
  deposit(plain, "plain.toml", `[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\ncontext = 'Ce qui est demandé, et ce qui change selon l option.'\n${options}`);
  await page.goto(`${BASE}/boards/livraison/cards/${plain}?vue=questions`);
  await page.locator("[data-test=card-question-tri]").waitFor();
  await hydrated();
  await page.keyboard.press("c");
  await page.locator("[data-test=board-new-card-title]").waitFor();
  await page.keyboard.press("Escape");
});

test("a card whose handler ran opens on its talk until it is read, when no verdict has anything to show", EACH, async () => {
  const r = await gateway(`/cards`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title: "Un message à lire", board: "livraison" }),
  });
  const { id } = await r.json();
  for (let i = 0; i < 100 && ((await (await gateway(`/cards/${id}`)).json()).handler?.runs ?? 0) < 1; i++) await new Promise((r) => setTimeout(r, 200));
  await page.goto(`${BASE}/boards/livraison/cards/${id}`);
  await page.locator(".card-split[data-talk]").waitFor();
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-unread-talk.png") });   // for a demo, not a check
  await page.goto(`${BASE}/boards/livraison/cards/${id}`);   // read since: it still opens on the talk, never on the journal
  await page.locator("[data-test=card-bar-talk][aria-pressed=true]").waitFor({ state: "attached" });
});

test("on its board, a card says what it is doing: its last progress, then the Director's turn, decided from its page", EACH, async () => {
  const run = heldRun("progress");
  const r = await gateway(`/cards`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title: "Une carte qui avance", board: "livraison", brief: run.words }),
  });
  const { id } = await r.json();
  assert.equal(debussy("card", "progress", "--id", String(id), "Je", "lis", "la", "carte.").status, 0);
  await page.goto(`${BASE}/boards/livraison`);
  const tile = boardCard("Une carte qui avance");
  await tile.locator("[data-test=board-card-message]", { hasText: "Je lis la carte." }).waitFor();
  run.release();   // its progress is said while it works: once its run is over, the tile says what its handler owes
  const demo = join(tmp, "demo.png");
  writeFileSync(demo, PIXEL);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo).status, 0);
  await tile.locator("[data-test=board-decide]").waitFor();   // the Director's turn, read on the next poll
  assert.equal(await tile.getAttribute("data-activity"), "awaits");
  assert.match(await tile.locator("[data-test=board-card-message]").innerText(), /attend : Validation/);
  await tile.locator("[data-test=board-decide]").click();
  await page.waitForURL(`**/cards/${id}`);
  await page.locator("[data-test=card-option-validation-ok]").waitFor();
});

test("640: a click on « Suit » makes the followed card stand out, in columns and in a folded lane, and opens the page of one the board does not draw", EACH, async () => {
  const states = (name) => () => `[board]\nname = "${name}"\n${["todo", "plan", "build", "review"].map((id) => `[[states]]\nid = "${id}"\n`).join("")}[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "carte"\nlabel = "Carte"\n[[types]]\nid = "work"\nhandler = "card-handler"\n`;
  const suivi = await boardNamed("Suivi", states("Suivi"));
  const ailleurs = await boardNamed("Ailleurs", states("Ailleurs"));
  const made = async (title, board, more = {}) => (await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board, ...more }) })).json()).id;
  for (const name of ["1.0", "1.1"]) assert.equal((await gateway(`/boards/${suivi}/lots`, { method: "PUT", headers: json, body: JSON.stringify({ name }) })).status, 200);
  const carrying = async (id, to = "1.0") => assert.equal((await gateway(`/cards/${id}/lot`, { method: "POST", headers: json, body: JSON.stringify({ to }) })).status, 200);
  const gate = join(tmp, "tenue-640");   // the follower's handler is held at work until this file is put
  const follower = await made("La carte qui suit", suivi, { type: "work", brief: `Suis. [tenu:${gate}]` });
  await carrying(follower, "1.1");
  for (let i = 1; i <= 8; i++) await carrying(await made(`Avant ${i}`, suivi));   // the followed card is born below the fold,
  const followed = await made("La carte suivie", suivi);
  await carrying(followed);
  for (let i = 1; i <= 6; i++) await carrying(await made(`Après ${i}`, suivi));   // with cards under it: the page can scroll past it
  const far = await made("La carte d'à côté", ailleurs);
  for (const on of [followed, far]) assert.equal(debussy("card", "follow", "--id", String(follower), "--on", String(on)).status, 0);
  const [badge, ...value] = cookie.split("=");
  await page.context().addCookies([{ name: badge, value: value.join("="), url: BASE, httpOnly: true }]);   // the badge, for a browser that has none (run alone)
  const tile = (title) => page.locator("[data-test=board-card]", { has: page.locator(".cardtile__title", { hasText: title }) });
  const line = tile("La carte qui suit").locator(".cardtile__follow > span > a");
  const more = tile("La carte qui suit").locator(".cardtile__follow .cardtile__more");
  /** The followed card stands out: ringed, and once the scroll is over (still for sixty frames: a tile counts in frames too) entire on screen, its title focused, on the same address. */
  const stoodOut = async (address) => {
    await page.waitForFunction(() => window.ringed.delete("La carte suivie"));
    const [top, entire] = await tile("La carte suivie").evaluate(async (el) => {
      for (let still = 0, last; still < 60; await new Promise(requestAnimationFrame)) {
        const top = Math.round(el.getBoundingClientRect().top);
        still = top === last ? still + 1 : 0;
        last = top;
      }
      const r = el.getBoundingClientRect();
      return [Math.round(r.top), [[r.left + 12, r.top + 12], [r.right - 12, r.bottom - 12]].every(([x, y]) => el.contains(document.elementFromPoint(x, y)))];
    });
    assert.ok(entire, `the followed card arrives entire on screen, its top at ${top} px`);
    assert.equal(await page.evaluate(() => document.activeElement?.textContent.trim()), "La carte suivie");
    assert.equal(page.url(), address);
  };
  const board = `${BASE}/boards/${suivi}`;
  await page.goto(board);
  await hydrated();
  await page.evaluate(() => {   // the tiles ringed since, each noted as it is: a ring lasts 1.8 s, less than a slow page may be busy
    window.ringed = new Set();
    new MutationObserver((changes) => { for (const { target } of changes) if (target.matches("[data-test=board-card][data-flash]")) window.ringed.add(target.querySelector(".cardtile__title").textContent.trim()); })
      .observe(document.body, { subtree: true, attributeFilter: ["data-flash"] });
  });
  await tile("La carte qui suit").scrollIntoViewIfNeeded();   // far down its column, a tile is its title alone until it comes near the screen
  await line.waitFor();
  const address = page.url();
  await line.click();
  await stoodOut(address);
  // From the « +1 » list: the focus goes to the card, not back to the button.
  await page.locator("[data-test=board-card][data-flash]").waitFor({ state: "detached" });
  await page.evaluate(() => scrollTo(0, 0));
  await more.click();
  await page.locator(".followlist a", { hasText: "La carte suivie" }).click();
  await stoodOut(address);
  await page.locator(".followlist").waitFor({ state: "detached" });
  assert.equal(await page.evaluate(() => document.activeElement?.textContent.trim()), "La carte suivie");
  // In lanes, its lane folded: it opens, and Enter does what a click does.
  const byLot = async () => {   // docked, the header hides its tools; back at the top it unfolds, and a click that finds it moving would scroll the page for its next try, which docks it again
    await page.evaluate(() => scrollTo(0, 0));
    await page.click("[data-test=board-by-lot]", { scroll: "none" });
  };
  await byLot();
  const fold = page.locator('[data-lane-head="1.0"] [data-test=lane-fold]');
  await fold.click();
  await tile("La carte suivie").waitFor({ state: "detached" });
  await line.press("Enter");
  await stoodOut(address);
  assert.equal(await fold.getAttribute("aria-expanded"), "true");
  // Folded in a narrow column, with its lot's marks: « Déplier » stays in the tile and takes its click.
  await byLot();
  const narrow = tile("La carte qui suit");
  await narrow.scrollIntoViewIfNeeded();
  await page.locator('[data-test=board-card][data-activity=running]', { hasText: "La carte qui suit" }).waitFor();
  await narrow.locator("button[aria-expanded=true]").dispatchEvent("click");   // not the pointer: unfolded, the band of so narrow a tile is already too full (not this card's)
  const unfoldIt = narrow.locator(".cardtile__row > .cardtile__fold");
  await unfoldIt.scrollIntoViewIfNeeded();
  const out = await unfoldIt.evaluate((b) => Math.round(b.getBoundingClientRect().right - b.closest("article").getBoundingClientRect().right));
  assert.ok(out <= 0, `the unfold button sticks out of its tile by ${out} px`);
  // With its lot's marks and a session at work, the signals are more than the line holds: the marker stays whole and takes its click.
  const seen = await narrow.locator(".cardtile__follow-to").evaluate((a) => {
    a.closest("article").scrollIntoView({ block: "center" });
    const icon = a.querySelector(".iconify"), r = icon.getBoundingClientRect(), box = a.closest("article").getBoundingClientRect();
    const under = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return { inside: r.left >= box.left && r.right <= box.right && r.width >= 10, hit: a.contains(under) || `${under?.className} at ${Math.round(r.left)},${Math.round(r.top)} w${Math.round(r.width)}` };
  });
  assert.deepEqual(seen, { inside: true, hit: true }, "the « Suit » marker of a narrow folded tile is seen and pressed");
  await unfoldIt.click();
  writeFileSync(gate, "");
  // A folded tile that follows nothing holds its title and its signals: two lines at most.
  const plain = tile("Avant 1");
  await plain.scrollIntoViewIfNeeded();
  await plain.locator("button[aria-expanded=true]").dispatchEvent("click");
  const height = await plain.evaluate((el) => { el.scrollIntoView({ block: "center" }); return Math.round(el.getBoundingClientRect().height); });
  assert.ok(height <= 64, `a folded tile that follows nothing is ${height} px high`);
  // Another board's card: its page.
  await page.evaluate(() => scrollTo(0, 0));
  await more.click();
  await page.locator(".followlist a", { hasText: "La carte d'à côté" }).click();
  await page.waitForURL(`**/cards/${far}`);
  // A search that leaves the followed card out: the arrow says so, the click opens its page.
  await page.goto(`${board}?q=${encodeURIComponent("qui suit")}`);
  await line.locator("[class*='arrow-up-right']").waitFor();
  await hydrated();
  await line.click();
  await page.waitForURL(`**/cards/${followed}`);
});

test("above 1100 px an icon of the folded rail opens its section alone, on a card and on a board: the rail never unfolds, the page does not move", EACH, async () => {
  const fold = page.locator("[data-test=aside-fold]");
  const gutter = page.locator("[data-test=rail-gutter]");
  const peek = page.locator("[data-test=rail-peek]");
  const icons = gutter.locator("button");
  const names = () => icons.evaluateAll((bs) => bs.map((b) => b.getAttribute("aria-label")));
  const mainBox = () => page.evaluate(() => JSON.stringify(document.querySelector(".page__main").getBoundingClientRect()));
  // Folded by the Director's own choice (the one the shell remembers), not for the page's focus (a card on an artifact opens in it): unfolded first when it is, then folded.
  const folded = async () => {
    await hydrated();
    await fold.waitFor();
    if ((await fold.getAttribute("aria-expanded")) === "false") { await fold.click(); await page.locator("[data-test=aside-fold][aria-expanded=true]").waitFor(); }
    await fold.click();
    await gutter.waitFor();
  };
  const stillFolded = async (why) => assert.equal(await fold.getAttribute("aria-expanded"), "false", why);
  const distinct = async (what) => {
    const drawn = await icons.evaluateAll((bs) => bs.map((b) => b.querySelector("[class*='i-lucide']")?.className ?? ""));
    assert.ok(drawn.every(Boolean) && new Set(drawn).size === drawn.length, `${what}: the icons are distinct, two by two: ${drawn.join(", ")}`);
  };
  const r = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte au rail replié", board: "livraison" }) });
  const { id } = await r.json();
  const demo = join(tmp, "demo-peek.png");
  writeFileSync(demo, PIXEL);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo).status, 0);
  await page.setViewportSize({ width: 1440, height: 900 });
  try {
    await page.goto(`${BASE}/boards/livraison/cards/${id}`);
    await folded();
    await distinct("card");
    const running = gutter.getByRole("button", { name: /^En cours/ });   // by name: « Conversations » awaits too once the card's agent has handed back
    await running.locator("[data-kind=awaits]").waitFor({ state: "attached" });
    assert.equal(await running.getAttribute("aria-label"), "En cours · vous attend");
    const main = await mainBox();
    const settings = (await names()).findIndex((n) => n.startsWith("Réglages"));
    assert.ok(settings >= 0, (await names()).join(", "));
    await icons.nth(settings).click();
    await peek.waitFor();
    assert.equal(await mainBox(), main, "the page does not move");
    await stillFolded("opened alone");
    await peek.locator("[data-test=card-line]").fill("Ligne écrite du popover.");
    await peek.locator("button[type=submit]").first().click();
    await goTab("journal");   // the main column: the popover closes with the navigation
    await peek.waitFor({ state: "hidden" });
    await page.locator("[data-test=journal] li", { hasText: "Ligne écrite du popover." }).waitFor();
    await stillFolded("after a gesture in the popover");
    await icons.nth(0).click();
    await peek.waitFor();
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "rail-137-card-popover.png") });   // for a demo, not a check
    await page.keyboard.press("Escape");
    await peek.waitFor({ state: "hidden" });
    assert.equal(await page.evaluate(() => document.activeElement?.getAttribute("aria-label")), (await names())[0]);
    await stillFolded("after Escape");
    await page.reload();
    await gutter.waitFor();
    await stillFolded("after a reload");
    await icons.nth(0).click();
    await peek.waitFor();
    await icons.nth(0).click();
    await peek.waitFor({ state: "hidden" });
    await icons.nth(0).click();
    await peek.waitFor();
    const first = await peek.locator("#page-rail-peek-title").innerText();
    await icons.nth(1).click();
    await page.waitForFunction((t) => document.querySelector("#page-rail-peek-title")?.textContent !== t, first);
    await page.mouse.click(300, 600);
    await peek.waitFor({ state: "hidden" });
    await stillFolded("the whole course");
    if (process.env.E2E_SHOTS) {   // folded, popover, unfolded: light and dark, for a demo, not a check
      for (const mode of ["light", "dark"]) {
        await page.evaluate((m) => { document.documentElement.classList.toggle("dark", m === "dark"); document.documentElement.classList.toggle("light", m === "light"); }, mode);
        await page.screenshot({ path: join(process.env.E2E_SHOTS, `rail-137-card-folded-${mode}.png`) });
        await icons.nth(0).click();
        await peek.waitFor();
        await page.screenshot({ path: join(process.env.E2E_SHOTS, `rail-137-card-popover-${mode}.png`) });
        await page.keyboard.press("Escape");
        await fold.click();
        await page.locator("[data-test=page-rail] .fold__title").first().waitFor();
        await page.screenshot({ path: join(process.env.E2E_SHOTS, `rail-137-card-unfolded-${mode}.png`) });
        await fold.click();
      }
    }
    await page.goto(`${BASE}/boards/livraison`);
    await folded();
    await distinct("board");
    const waiting = (await names()).findIndex((n) => n.startsWith("En attente"));
    assert.ok(waiting >= 0, `an icon for « En attente »: ${(await names()).join(", ")}`);
    await icons.nth(waiting).click();
    await peek.waitFor();
    await page.keyboard.press("Escape");
    await peek.waitFor({ state: "hidden" });
    await stillFolded("on the board");
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
    await page.goto(`${BASE}/boards/livraison`);
    await unfoldRail();   // the fold is remembered from a test to the next
  }
});

test("a board's journal opens on the glance: a verdict given meanwhile moves the boxes and ends the wait, with no reload", EACH, async () => {
  const r = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte au coup d'œil", board: "livraison" }) });
  const { id } = await r.json();
  const demo = join(tmp, "demo-glance.png");
  writeFileSync(demo, PIXEL);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo).status, 0);
  await page.goto(`${BASE}/boards/livraison?view=journal`);
  const box = (name) => page.locator(`[data-test=journal-today-${name}]`);
  const count = async (name) => Number((await box(name).locator("b").innerText()).trim());
  await box("waiting").locator("a", { hasText: `n° ${id}` }).waitFor();
  assert.match(await box("waiting").innerText(), /depuis/);
  const waiting = await count("waiting");
  const verdicts = await count("verdicts");
  await page.locator("[data-test=journal-episode][data-wait=open]", { hasText: "Une carte au coup d'œil" }).first().waitFor();
  assert.match(await page.locator("[data-test=journal-wait]").first().innerText(), /vous attend depuis/);
  const seen = (await (await gateway(`/cards/${id}`)).json()).seen;   // a decision is taken on a reading (ADR 0102)
  const verdict = await gateway(`/cards/${id}/decisions`, { method: "POST", headers: json, body: JSON.stringify({ decision: "validation", option: "ok", seen }) });
  assert.ok(verdict.ok, `decide: ${verdict.status}`);
  await page.waitForFunction(([n]) => Number(document.querySelector("[data-test=journal-today-verdicts] b")?.textContent) === n, [verdicts + 1], { timeout: 20_000 });   // heard: a page reads again by itself every 30 s only
  assert.equal(await box("verdicts").locator("[data-tone=ok] a", { hasText: `n° ${id}` }).count(), 1);
  await page.waitForFunction(([n]) => Number(document.querySelector("[data-test=journal-today-waiting] b")?.textContent) === n, [waiting - 1], { timeout: 20_000 });
  assert.equal(await box("waiting").locator("a", { hasText: `n° ${id}` }).count(), 0);
  const today = page.locator("[data-test=journal-rhythm-day]").first();
  await today.waitFor();
  await today.click();
  await page.locator("[data-test=journal-day][data-day]").first().waitFor();
  await box("verdicts").locator("a", { hasText: `n° ${id}` }).click();
  await page.waitForURL(new RegExp(`/cards/${id}$`));
  await page.locator("[data-test=journal-today]").waitFor({ state: "detached" });
  await goTab("journal");
  await page.locator("[data-test=journal]").waitFor();
  assert.equal(await page.locator("[data-test=journal-rhythm]").count(), 0);
});

test("the header leads to the next card that awaits the Director, and so does a decision", EACH, async () => {
  const demo = join(tmp, "demo.png");
  writeFileSync(demo, PIXEL);
  const awaiting = () => JSON.parse(debussy("card", "awaiting", "--json").stdout).cards;
  for (const a of awaiting()) {   // a clean list: the verdicts are decided, the answers owed (a card asks) are left behind by archiving the card
    if (a.word === "awaits") debussy("card", "decide", "--id", String(a.card.id), "--seen", String(JSON.parse(debussy("card", "show", "--id", String(a.card.id), "--json").stdout).seen), "--decision", "validation", "--option", "ok");
    else debussy("card", "archive", "--id", String(a.card.id));
  }
  const open = async (title) => {
    const r = await gateway(`/cards`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title, board: "livraison" }) });
    const { id } = await r.json();
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo).status, 0);
    return id;
  };
  const first = await open("Première à décider");
  const second = await open("Seconde à décider");
  await page.goto(`${BASE}/boards/livraison/cards/${second}`);
  const link = page.locator("[data-test=card-awaiting]", { hasText: "À vous : 2" });   // what the terminal has just done, the page may say a moment after it is drawn (ADR 0126, D4)
  await link.waitFor();
  assert.equal(await link.getAttribute("href"), `/cards/${first}`);
  await page.click("[data-test=card-option-validation-ok]");
  await page.waitForURL(`**/cards/${first}`);
  await page.locator("[data-test=card-option-validation-ok]").waitFor();
  await page.locator("[data-test=card-awaiting]", { hasText: "À vous : 1" }).waitFor();
  assert.equal(await page.locator("[data-test=card-awaiting]").getAttribute("href"), null);
  await page.click("[data-test=card-option-validation-ok]");
  await page.locator("[data-test=journal], [data-test=card-version-meta]", { hasText: /Validation : Validé/ }).first().waitFor();
  assert.ok(page.url().endsWith(`/cards/${first}`));
  assert.deepEqual(awaiting(), []);
});

test("the boards a Director hides leave their own sidebar alone, drawn by the server and hydrated", EACH, async () => {
  // X is « Livraison »; a card of jc waits on it. clara, a second Director, is invited as bob was; jc opens a second browser (a context of its own).
  const X = "livraison", entry = `[data-test=nav-board-${X}]`;
  const demo = join(tmp, "demo.png");
  writeFileSync(demo, PIXEL);
  writeFileSync(join(instance, "boards", `${X}.toml`), LIVRAISON);   // as the earlier tests write it: the pass registers it once
  for (let i = 0; i < 100 && (await gateway(`/boards/${X}`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const card = (await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Attend jc sur un board masqué", board: X }) })).json()).id;
  assert.equal(debussy("card", "artifact", "--id", String(card), "--type", "demo", "--file", demo).status, 0);
  for (let i = 0; i < 300 && !(await (await gateway("/cards/awaiting")).json()).cards.some((c) => c.card.id === card); i++) await new Promise((r) => setTimeout(r, 200));
  const invited = python("from debussy.kernel.settings import Settings; print(Settings.from_env().directors.invite('clara', 'Clara'))");
  assert.equal(invited.status, 0, invited.stderr);
  const secret = invited.stdout.trim();
  const opened = [];   // every context this test opens, closed whatever happens
  const faults = [];   // the errors of the pages of the other browsers: no « Hydration » among them
  const browserOf = async () => {
    const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
    opened.push(context);
    const visit = await context.newPage();
    visit.on("pageerror", (e) => faults.push(e.message));
    visit.on("console", (m) => m.type() === "error" && faults.push(m.text()));
    return visit;
  };
  const hydratedIn = (visit) => visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  /** What the server drew (the HTML before any script) and what the page says once hydrated, for the entry of X. */
  const seen = async (visit, path) => {
    const badge = (await visit.context().cookies()).map((c) => `${c.name}=${c.value}`).join("; ");
    const served = path === "/" ? await drawsHome(BASE, badge) : await (await visit.context().request.get(`${BASE}${path}`)).text();
    await visit.goto(`${BASE}${path}`);
    await hydratedIn(visit);
    await visit.locator("[data-test=nav-boards]").waitFor();
    return { served: served.includes(`data-test="nav-board-${X}"`), hydrated: (await visit.locator(entry).count()) === 1 };
  };
  const before = errors.length;
  try {
    const clara = await browserOf();
    await clara.goto(`${BASE}/welcome#${secret}`);
    await clara.locator("[data-test=director-welcome]").waitFor();
    await hydratedIn(clara);
    await clara.fill("[data-test=welcome-password]", "le mot de passe de clara");
    await clara.fill("[data-test=welcome-again]", "le mot de passe de clara");
    await clara.click("[data-test=welcome-give]");
    await clara.locator("[data-test=director-who]", { hasText: "Clara" }).waitFor();
    const signIn = async (visit) => {
      await visit.goto(`${BASE}/login`);
      await visit.locator("[data-test=director-login]").waitFor();
      await hydratedIn(visit);
      await visit.fill("[data-test=director-login]", "jc");
      await visit.fill("[data-test=director-password]", "un mot de passe");
      await visit.click("[data-test=director-give]");
      await visit.locator("[data-test=nav-boards]").waitFor();
    };
    const other = await browserOf();
    await signIn(other);
    if (!(await page.context().cookies()).some((c) => c.httpOnly && c.name.startsWith("debussy-"))) await signIn(page);   // run alone: this browser has no session yet

    await page.goto(`${BASE}/`);
    await page.locator("[data-test=home-band]:not([aria-busy])").waitFor();   // what it counts is read, and its badge with it
    const home = (await page.locator("[data-test=nav-home]").innerText()).trim();
    await page.locator(entry).waitFor();
    assert.equal(await page.locator("[data-test=nav-boards]").innerText(), "Gérer les boards");
    await page.goto(`${BASE}/instance/boards`);
    await hydrated();
    assert.match(await page.locator("[data-test=boards] th", { hasText: "Dans ma barre" }).innerText(), /Pour vous seul/);
    const bar = (id) => page.locator(`[data-test=board-row]:has(a[href$="/${id}"]) [data-test=board-bar]`);
    const navigations = [];
    page.on("framenavigated", (f) => f === page.mainFrame() && navigations.push(f.url()));
    await bar(X).getByRole("button", { name: "Masqué" }).click();
    await page.locator(entry).waitFor({ state: "detached" });
    await page.locator("[data-test=nav-boards]", { hasText: "1 masqué" }).waitFor();
    assert.deepEqual(navigations, [], "no navigation: the page was not reloaded");
    assert.equal(await bar(X).locator("button[aria-pressed=true]").innerText(), "Masqué");
    assert.equal(await page.locator(`[data-test=board-row]:has(a[href$="/${X}"])`).evaluate((row) => getComputedStyle(row).opacity), "1");   // never dimmed

    assert.deepEqual(await seen(clara, "/instance/boards"), { served: true, hydrated: true });
    assert.deepEqual(await seen(other, "/instance/boards"), { served: false, hydrated: false });
    assert.deepEqual(await seen(clara, "/"), { served: true, hydrated: true });
    assert.deepEqual(await seen(other, "/"), { served: false, hydrated: false });

    // The list is read under one key (`boards:`) for every Director, and each is shown their own choice, never the other's: the table's « Dans ma barre » for X, in the HTML the server writes (the three Directors' browsers interleaved, so that a shared payload would show), then in the page once hydrated.
    const pressedInHtml = async (visit) => {
      const html = await (await visit.context().request.get(`${BASE}/instance/boards`)).text();
      const row = html.slice(html.indexOf(`href="/instance/boards/${X}"`));
      const seg = row.slice(0, row.indexOf("</tr>")).match(/aria-pressed="true"[^>]*>([\s\S]*?)<\/button>/);
      return seg ? seg[1].replace(/<[^>]*>/g, "").trim() : null;
    };
    const asked = [[clara, "Affiché"], [other, "Masqué"], [page, "Masqué"]];
    for (let round = 0; round < 3; round++) {
      const answers = await Promise.all(asked.map(([visit]) => pressedInHtml(visit)));
      assert.deepEqual(answers, asked.map(([, word]) => word), "the server draws each Director's own choice");
    }
    for (const [visit, word] of asked) {
      await visit.goto(`${BASE}/instance/boards`);
      await hydratedIn(visit);
      assert.equal(await visit.locator(`[data-test=board-row]:has(a[href$="/${X}"]) [data-test=board-bar] button[aria-pressed=true]`).innerText(), word, "and so does the page once hydrated");
    }

    // X stays reachable: by its address, « Gérer les boards », its card's link, the palette, and the Accueil
    await page.goto(`${BASE}/boards/${X}`);
    await hydrated();
    await page.locator("[data-test=board-columns]").waitFor();
    await page.goto(`${BASE}/instance/boards`);
    await hydrated();
    await page.locator("[data-test=board-row] a", { hasText: "Livraison" }).first().waitFor();
    await page.goto(`${BASE}/cards/${card}`);
    await hydrated();
    await page.locator("[data-test=card-option-validation-ok]").waitFor();
    await page.goto(`${BASE}/observability/sessions`);
    await hydrated();
    await page.keyboard.press(`${metaKey()}+k`);
    const palette = page.locator("[data-test=palette]");
    await palette.waitFor();
    await page.keyboard.type("Livraison");
    await palette.locator("[role=option]", { hasText: "Livraison" }).first().waitFor();
    await page.keyboard.press("Enter");
    await page.waitForURL(new RegExp(`/boards/${X}$`));
    await page.goto(`${BASE}/`);
    await page.locator("[data-test=home-band]:not([aria-busy])").waitFor();
    assert.equal((await page.locator("[data-test=nav-home]").innerText()).trim(), home, "the Accueil's badge does not move");
    assert.ok((await (await page.request.get(`${BASE}/api/cards/awaiting`)).json()).cards.some((c) => c.card.id === card), "its card still waits for jc");

    assert.deepEqual(faults.filter((e) => /Hydration/.test(e)), [], "no hydration mismatch in the other browsers");
    assert.deepEqual(errors.slice(before).filter((e) => /Hydration/.test(e)), [], "nor in jc's");
  } finally {
    await gateway(`/boards/${X}/hidden`, { method: "DELETE" });   // as it was found
    await gateway(`/cards/${card}/archive`, { method: "POST", headers: json, body: "{}" });
    for (const context of opened) await context.close();
  }
});

part(3);

test("on a board, « Trancher » and the header's pill open the card's page, where the verdict is taken", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), coding(LIVRAISON));
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const demo = join(tmp, "demo.png");
  writeFileSync(demo, PIXEL);
  const awaiting = () => JSON.parse(debussy("card", "awaiting", "--json").stdout).cards;
  for (const a of awaiting()) {
    if (a.word === "awaits") debussy("card", "decide", "--id", String(a.card.id), "--seen", String(JSON.parse(debussy("card", "show", "--id", String(a.card.id), "--json").stdout).seen), "--decision", "validation", "--option", "ok");
    else debussy("card", "archive", "--id", String(a.card.id));
  }
  const open = async (title) => {
    const r = await gateway(`/cards`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title, board: "livraison" }) });
    const { id } = await r.json();
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo).status, 0);
    return id;
  };
  const first = await open("Trancher, la première");
  await open("Trancher, la seconde");
  await page.goto(`${BASE}/boards/livraison`);
  await boardCard("Trancher, la seconde").locator("[data-test=board-decide]").click();
  await page.waitForURL(/\/cards\/\d+$/);
  assert.ok(!page.url().includes("decide="));
  await page.locator("[data-test=card-option-validation-ok]").waitFor();
  await page.goto(`${BASE}/boards/livraison`);
  await page.locator("[data-test=board-to-decide]").click();
  await page.waitForURL(`**/cards/${first}`);
  await page.locator("[data-test=card-option-validation-ok]").waitFor();
});

const ECRANS = `[board]
name = "Écrans"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "screens"
label = "Les écrans"
form = "captures"
axes = { device = ["mobile", "desktop"] }
[[states]]
id = "review"
label = "En revue"
`;
function solid(w, h, [r, g, b]) {
  const rows = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const stripe = y > h / 2 - 8 && y < h / 2 + 8, o = y * (w * 3 + 1) + 1 + x * 3;
    rows.set(stripe ? [255, 255, 255] : [r, g, b], o);
  }
  const chunk = (type, data) => {
    const head = Buffer.alloc(8), t = Buffer.from(type);
    head.writeUInt32BE(data.length); t.copy(head, 4);
    const crc = Buffer.alloc(4); crc.writeUInt32BE(zlib.crc32(Buffer.concat([t, data])));
    return Buffer.concat([head, data, crc]);
  };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w); ihdr.writeUInt32BE(h, 4); ihdr.set([8, 2, 0, 0, 0], 8);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(rows)), chunk("IEND", Buffer.alloc(0))]);
}
const MANIFEST = `commit = "c0ffee1"
[[shots]]
file = "avant-mobile.png"
key = "board"
description = "Le board, sur mobile"
expect = "La colonne Activité tient sans déborder."
config = "device=mobile"
side = "before"
ref = "v5"
[[shots]]
file = "apres-mobile.png"
key = "board"
description = "Le board, sur mobile"
expect = "La colonne Activité tient sans déborder."
config = "device=mobile"
side = "after"
ref = "card-8"
[[shots]]
file = "apres-desktop.png"
key = "board"
description = "Le board, sur grand écran"
expect = "La colonne Activité tient sans déborder."
config = "device=desktop"
side = "after"
ref = "card-8"
`;

test("the captures fill the window in full screen: the stage scrolls, the curtain's grip stays in sight from 150 to 400 %, f and Échap toggle it", EACH, async () => {
  writeFileSync(join(instance, "boards", "ecrans.toml"), ECRANS);
  for (let i = 0; i < 100 && (await gateway(`/boards/ecrans`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Des écrans en grand", board: "ecrans" }) })).json();
  const dir = join(tmp, "grand");
  mkdirSync(dir, { recursive: true });
  const files = [["avant-mobile.png", [200, 80, 60]], ["apres-mobile.png", [60, 160, 90]], ["apres-desktop.png", [60, 90, 160]]].map(([n, rgb]) => { const f = join(dir, n); writeFileSync(f, solid(600, 1400, rgb)); return f; });
  const manifest = join(dir, "manifeste.toml");
  writeFileSync(manifest, MANIFEST);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "screens", "--file", manifest, ...files.flatMap((f) => ["--file", f])).status, 0);
  const shot = async (name) => { if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, name) }); };   // for a demo, not a check
  try {
    await page.goto(`${BASE}/boards/ecrans/cards/${id}/artifacts/screens/1`);
    const captures = page.locator("[data-test=card-captures]");
    await captures.waitFor();
    await hydrated();
    await page.locator("[data-test=capture-tile]").first().click();
    await page.click("button:has-text('Balayage')");
    const frame = page.locator("[data-test=card-sweep-frame]");
    await frame.waitFor();
    assert.notEqual(await page.locator(".page[data-rail]").getAttribute("data-focus"), null, "459:C10 the page of an artifact is in focus");
    await page.keyboard.press("f");
    await page.waitForSelector("[data-test=card-captures][data-full]");
    assert.notEqual(await page.locator(".page[data-rail]").getAttribute("data-focus"), null, "459:C10 f on a viewer is the full screen and leaves the focus as it was");
    assert.deepEqual(await captures.evaluate((el) => { const r = el.getBoundingClientRect(); return [r.width, r.height].map(Math.round); }), await page.evaluate(() => [innerWidth, innerHeight]));
    assert.ok(await page.evaluate(() => document.activeElement?.matches("[data-test=card-captures]")), "the frame has the focus: the arrows reach it");
    assert.match(await page.locator("[data-test=card-captures] [data-test=review-finish]").evaluate((el) => String(el.getBoundingClientRect().bottom <= innerHeight)), /true/);
    const box = await frame.boundingBox();
    await page.mouse.click(box.x + box.width / 2, box.y + 40);
    assert.equal(await frame.evaluate((el) => el.style.getPropertyValue("--sk-sweep")), "50%");
    await shot("captures-full-sweep.png");
    const shots = page.locator("[data-test=card-shots]");
    for (const zoom of [1, 2, 3, 4, 5]) {   // 100, 150, 200, 300, 400 %
      if (zoom > 1) await page.click("[data-test=viewer-zoom-in]");
      await shots.evaluate((el) => { el.scrollTop = el.scrollHeight / 2; });
      const grip = await page.locator("[data-test=card-sweep-grip]").boundingBox();
      const stage = await shots.boundingBox();
      assert.ok(grip.y >= stage.y - 1 && grip.y + grip.height <= stage.y + stage.height + 1, `the grip is in sight at ${await page.locator("[data-test=viewer-zoom-level]").innerText()}: ${JSON.stringify({ grip, stage })}`);
    }
    await page.keyboard.press("ArrowRight");
    assert.ok(await captures.getAttribute("data-full") !== null);
    await page.keyboard.press("Escape");   // back to the sheet first (card 649)
    await page.waitForSelector("[data-test=capture-sheet]");
    assert.ok(await captures.getAttribute("data-full") !== null);
    await page.keyboard.press("Escape");   // no browser full screen here: the frame's own Escape
    await page.waitForSelector("[data-test=card-captures]:not([data-full])");
    await page.keyboard.press("f");
    await page.waitForSelector("[data-test=card-captures][data-full]");
    await page.click("[data-test=viewer-full]");
    await page.waitForSelector("[data-test=card-captures]:not([data-full])");
    await page.setViewportSize({ width: 390, height: 844 });
    await page.click("[data-test=viewer-full]");
    await page.waitForSelector("[data-test=card-captures][data-full]");
    await shot("captures-full-390.png");
    await page.click("[data-test=viewer-full]");
  } finally {   // a window left narrow would fail the next tests
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("with 40 keys the foot bar stays one row at 1280 and 390 px, a jump to the last key brings its segment into the track, and the image starts as low as with 3 keys", EACH, async () => {
  writeFileSync(join(instance, "boards", "ecrans.toml"), ECRANS);
  for (let i = 0; i < 100 && (await gateway(`/boards/ecrans`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Quarante clés", board: "ecrans" }) })).json();
  const dir = join(tmp, "quarante");
  mkdirSync(dir, { recursive: true });
  const png = solid(40, 60, [90, 120, 160]);
  const names = Array.from({ length: 40 }, (_, i) => `cle-${i}.png`);
  for (const n of names) writeFileSync(join(dir, n), png);
  const manifest = join(dir, "manifeste.toml");
  writeFileSync(manifest, `commit = "c0ffee2"\n${names.map((n, i) => `[[shots]]\nfile = "${n}"\nkey = "k${i}"\ndescription = "Clé numéro ${i + 1}"\nexpect = ""\nconfig = "device=desktop"\nside = "after"\nref = "card-8"\n`).join("")}`);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "screens", "--file", manifest, ...names.flatMap((n) => ["--file", join(dir, n)])).status, 0);
  const bar = page.locator("[data-test=card-progress]");
  const oneRow = async () => (await bar.boundingBox()).height;
  // the same screens on three keys: what sits above the first image must not depend on how many keys there are
  const three = (await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Trois clés", board: "ecrans" }) })).json()).id;
  const dir3 = join(tmp, "trois");
  mkdirSync(dir3, { recursive: true });
  for (const n of names.slice(0, 3)) writeFileSync(join(dir3, n), png);
  const manifest3 = join(dir3, "manifeste.toml");
  writeFileSync(manifest3, `commit = "c0ffee3"\n${names.slice(0, 3).map((n, i) => `[[shots]]\nfile = "${n}"\nkey = "k${i}"\ndescription = "Clé numéro ${i + 1}"\nexpect = ""\nconfig = "device=desktop"\nside = "after"\nref = "card-8"\n`).join("")}`);
  assert.equal(debussy("card", "artifact", "--id", String(three), "--type", "screens", "--file", manifest3, ...names.slice(0, 3).flatMap((n) => ["--file", join(dir3, n)])).status, 0);
  const above = async () => { await page.locator("[data-test=card-shots] img").first().waitFor(); return page.evaluate(() => Math.round(document.querySelector("[data-test=card-shots] img").getBoundingClientRect().top - document.querySelector("[data-test=card-captures]").getBoundingClientRect().top)); };
  const gaps = async (card, full) => {
    await page.goto(`${BASE}/boards/ecrans/cards/${card}/artifacts/screens/1`);
    await page.locator("[data-test=card-captures]").waitFor();
    await hydrated();
    await page.locator("[data-test=capture-tile]").first().click();
    if (full) { await page.keyboard.press("f"); await page.waitForSelector("[data-test=card-captures][data-full]"); }
    return above();
  };
  try {
    for (const width of [1280, 390]) {
      await page.setViewportSize({ width, height: 844 });
      for (const full of [false, true]) {
        const [a, b] = [await gaps(three, full), await gaps(id, full)];
        assert.ok(Math.abs(a - b) <= 1, `at ${width} px${full ? ", full screen" : ""} the image starts ${a} px below the frame with 3 keys and ${b} px with 40`);
      }
    }
    for (const width of [1280, 390]) {
      await page.setViewportSize({ width, height: 844 });
      await page.goto(`${BASE}/boards/ecrans/cards/${id}/artifacts/screens/1`);
      await bar.waitFor();
      await hydrated();
      await page.locator("[data-test=capture-tile]").first().click();
      assert.ok(await oneRow() <= 60, `the bar is one row at ${width} px: ${await oneRow()} px`);
      if (width === 1280) {
        const shown = await page.evaluate(() => { const t = document.querySelector(".card-progress__track").getBoundingClientRect(); return [...document.querySelectorAll(".card-progress__track [data-test^=card-seg-]")].filter((e) => { const r = e.getBoundingClientRect(); return r.left >= t.left - 1 && r.right <= t.right + 1; }).length; });
        assert.ok(shown >= 12, `the track shows at least 12 segments at 1280 px with 40 keys (${shown})`);
      }
      await page.click("[data-test=card-progress-list]");
      await page.click("[data-test=card-keys-row-k39]");
      await page.locator("[data-test=card-seg-39][aria-current=step]").waitFor();
      const [seg, track] = await Promise.all([page.locator("[data-test=card-seg-39]").boundingBox(), page.locator(".card-progress__track").boundingBox()]);
      assert.ok(seg.x >= track.x - 1 && seg.x + seg.width <= track.x + track.width + 1, `the last segment is in the track at ${width} px: ${JSON.stringify({ seg, track })}`);
      assert.ok(await oneRow() <= 60, `still one row after the jump at ${width} px`);
    }
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("a zone is traced with the mouse, noted, kept across a reload, sent in the review as one line with its place, and drawn neutral once sent", EACH, async () => {
  writeFileSync(join(instance, "boards", "ecrans.toml"), ECRANS);
  for (let i = 0; i < 100 && (await gateway(`/boards/ecrans`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Des zones", board: "ecrans" }) })).json();
  const dir = join(tmp, "zones");
  mkdirSync(dir, { recursive: true });
  const files = [["avant-mobile.png", [200, 80, 60]], ["apres-mobile.png", [60, 160, 90]], ["apres-desktop.png", [60, 90, 160]]].map(([n, rgb]) => { const f = join(dir, n); writeFileSync(f, solid(300, 500, rgb)); return f; });
  const manifest = join(dir, "manifeste.toml");
  writeFileSync(manifest, MANIFEST);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "screens", "--file", manifest, ...files.flatMap((f) => ["--file", f])).status, 0);
  const url = `${BASE}/boards/ecrans/cards/${id}/artifacts/screens/1#shot=1:board:device%3Dmobile`;
  const after = "[data-test=card-shot-after]";
  const open = async () => { await page.goto(url); await page.locator("[data-test=card-captures]").waitFor(); await hydrated(); await page.locator(`${after} img`).waitFor(); };
  await open();
  await page.click("[data-test=card-zone]");
  const box = await page.locator(`${after} [data-test=zone-layer]`).boundingBox();
  await page.mouse.move(box.x + box.width * 0.2, box.y + box.height * 0.2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.4, { steps: 5 });
  await page.mouse.up();
  await page.fill("[data-test=zone-note]", "Le bouton déborde.");
  await page.keyboard.press("Enter");
  await page.locator(`${after} [data-test=zone][data-state=pending]`).waitFor();
  assert.equal(await page.locator(".card-config[aria-pressed=true]").getAttribute("data-test"), "card-config-0", "the config shown does not change");
  await page.reload();
  await hydrated();
  await page.locator(`${after} [data-test=zone][data-state=pending]`).waitFor();
  assert.equal(await page.locator("[data-test=zone-row][data-state=pending]").count(), 1);
  await page.click(".page-head [data-test=review-finish]");
  await page.click("[data-test=review-finish-pop] [data-test=card-buffer-send]");
  await page.locator(`${after} [data-test=zone][data-state=sent]`).waitFor();
  const journal = debussy("journal", "--scope", `card:${id}`);
  assert.equal(journal.status, 0, journal.stderr);
  const lines = journal.stdout.split("\n").filter((l) => / comment /.test(l));
  assert.equal(lines.length, 1, journal.stdout);
  assert.match(lines[0], /après, zone 20–60 % × 20–40 % : Le bouton déborde\./);
  await open();
  await page.locator(`${after} [data-test=zone][data-state=sent]`).waitFor();
  assert.equal(await page.locator("[data-test=zone-row][data-state=sent]").count(), 1);
  await page.click("[data-test=zone-row] [data-test=zone-thumb]");
  await page.locator(`${after} [data-test=zone][data-flash]`).waitFor();
  assert.equal(await page.locator("[data-test=card-captures]").getAttribute("data-zoom"), "150");
});

test("649:C1 649:C9 649:C11 a demo of 24 screens opens on the reference, asks for no image of its foot before a scroll, comes back from a tile at the same place, and has no sideways scroll at 390 px", EACH, async () => {
  writeFileSync(join(instance, "boards", "planche.toml"), ECRANS.replace('name = "Écrans"', 'name = "Planche"').replace('axes = { device = ["mobile", "desktop"] }', 'axes = { device = ["desktop", "mobile"], theme = ["light", "dark"] }'));
  for (let i = 0; i < 100 && (await gateway(`/boards/planche`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "La planche", board: "planche" }) })).json();
  const dir = join(tmp, "planche");
  mkdirSync(dir, { recursive: true });
  const png = solid(400, 300, [90, 120, 160]);
  const shots = Array.from({ length: 24 }, (_, i) => ["device=desktop,theme=light", "device=mobile,theme=dark"].map((config, c) => ({ file: `p${i}-${c}.png`, i, config }))).flat();
  for (const x of shots) writeFileSync(join(dir, x.file), png);
  const manifest = join(dir, "manifeste.toml");
  writeFileSync(manifest, `commit = "c0ffee4"\n${shots.map((x) => `[[shots]]\nfile = "${x.file}"\nkey = "k${x.i}"\ndescription = "Écran ${x.i + 1}"\nexpect = ""\nconfig = "${x.config}"\nside = "after"\nref = "card-8"\n`).join("")}`);
  const deposit = debussy("card", "artifact", "--id", String(id), "--type", "screens", "--file", manifest, ...shots.flatMap((x) => ["--file", join(dir, x.file)]));
  assert.equal(deposit.status, 0, deposit.stderr);
  const asked = [];
  const listen = (r) => asked.push(new URL(r.url()).pathname);
  page.on("request", listen);
  try {
    await page.setViewportSize({ width: 390, height: 844 });   // one column: the foot is far past the margin a lazy image is asked within
    await page.goto(`${BASE}/boards/planche/cards/${id}/artifacts/screens/1`);
    const tiles = page.locator("[data-test=capture-tile]");
    await tiles.first().waitFor();
    await hydrated();
    assert.equal(await tiles.count(), 24, "the reference alone");
    assert.match(await page.locator("[data-test=capture-choice]").innerText(), /24 écartées/);
    const foot = await tiles.last().locator("img").getAttribute("src");
    await tiles.first().locator("img").evaluate((el) => el.decode());
    assert.ok(!asked.includes(foot), "the foot's image is not asked for before the scroll");
    await tiles.last().scrollIntoViewIfNeeded();
    const top = () => page.evaluate(() => Math.round(document.querySelector("[data-test=capture-tile]").getBoundingClientRect().top));
    const before = await top();
    await tiles.last().click();
    await page.locator("[data-test=card-shots]").waitFor();
    await page.keyboard.press("Escape");
    await page.locator("[data-test=capture-sheet]").waitFor();
    await page.waitForFunction(() => document.activeElement?.matches("[data-test=capture-tile][aria-current=true]"));
    assert.ok(Math.abs((await top()) - before) <= 1, `the same place: ${before} then ${await top()}`);
    await page.click("[data-test=capture-choice]");
    await page.locator("[data-test=capture-choice-theme-dark]").waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "no sideways scroll, the choice open");
  } finally {
    page.off("request", listen);
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

const ECRANS_VALIDATION = `${ECRANS.replace('label = "En revue"\n', 'label = "En revue"\n[[states]]\nid = "delivered"\nlabel = "Livrée"\nwhen = { decision = "validation" }\n').replace('[[states]]', '[[types.decisions]]\nid = "validation"\nlabel = "Validation"\non = ["screens"]\noptions = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]\n[[states]]')}`;

test("560:C3 a zone « à ajuster » on the demo a decision awaits: the review leads to the band, « Corriger » on an empty note is one decision with the zone as its comment, and the card no longer awaits the Director", EACH, async () => {
  writeFileSync(join(instance, "boards", "ecrans.toml"), ECRANS_VALIDATION);
  for (let i = 0; i < 100 && (await gateway(`/boards/ecrans`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une démo à corriger", board: "ecrans" }) })).json();
  const dir = join(tmp, "retour");
  mkdirSync(dir, { recursive: true });
  const files = [["avant-mobile.png", [200, 80, 60]], ["apres-mobile.png", [60, 160, 90]], ["apres-desktop.png", [60, 90, 160]]].map(([n, rgb]) => { const f = join(dir, n); writeFileSync(f, solid(300, 500, rgb)); return f; });
  const manifest = join(dir, "manifeste.toml");
  writeFileSync(manifest, MANIFEST);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "screens", "--file", manifest, ...files.flatMap((f) => ["--file", f])).status, 0);
  for (let i = 0; i < 300 && !JSON.parse(debussy("card", "awaiting", "--json").stdout).cards.some((c) => c.card.id === id); i++) await new Promise((r) => setTimeout(r, 200));
  assert.ok(JSON.parse(debussy("card", "awaiting", "--json").stdout).cards.some((c) => c.card.id === id), "the demo's decision awaits the Director");
  const after = "[data-test=card-shot-after]";
  await page.goto(`${BASE}/boards/ecrans/cards/${id}/artifacts/screens/1#shot=1:board:device%3Dmobile`);
  await page.locator("[data-test=card-captures]").waitFor();
  await hydrated();
  await page.locator(`${after} img`).waitFor();
  await page.click("[data-test=card-zone]");
  const box = await page.locator(`${after} [data-test=zone-layer]`).boundingBox();
  await page.mouse.move(box.x + box.width * 0.2, box.y + box.height * 0.2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.4, { steps: 5 });
  await page.mouse.up();
  await page.fill("[data-test=zone-note]", "Le bouton déborde.");
  await page.keyboard.press("Enter");
  await page.locator(`${after} [data-test=zone][data-state=pending]`).waitFor();
  const decisions = [];
  page.on("request", (r) => { if (r.method() === "POST" && /\/cards\/\d+\/(decisions|comments)$/.test(r.url())) decisions.push(r.url().split("/").pop()); });
  assert.equal(await page.locator(".page-head [data-test=review-finish]").count(), 0, "a verdict waits: the review has no send of its own");
  await page.click(".page-head [data-test=verdict-link]");   // the artifact's page draws no band: it leads to the card's page, where the band is open
  await page.locator("[data-test=card-decisions]").waitFor();
  assert.match(await page.locator("[data-test=card-carried]").innerText(), /1 commentaire partira avec votre verdict/);
  await hydrated();
  await page.click("[data-test=card-option-validation-fix]");   // an empty note: the comment says what the note would
  await page.waitForFunction((card) => !location.pathname.endsWith(`/cards/${card}`) || !document.querySelector("[data-test=card-decisions]"), id);   // its band goes, and another card that awaits brings its own a moment later
  assert.deepEqual(decisions, ["decisions"], "one send, one decision, no comments request");
  await page.waitForFunction(() => !Object.keys(sessionStorage).some((k) => /:feedback$/.test(k)));   // the buffer is empty once the verdict went: its band may go before, by a read of the card
  const journal = debussy("journal", "--scope", `card:${id}`);
  assert.equal(journal.status, 0, journal.stderr);
  assert.match(journal.stdout, /après, zone 20–60 % × 20–40 % : Le bouton déborde\./);
  assert.match(journal.stdout, /Corriger/);
  assert.equal(JSON.parse(debussy("card", "awaiting", "--json").stdout).cards.some((c) => c.card.id === id), false, "the card left « À vous »");
});

const PRODUIT = '[board]\nname = "Produit"\n[[states]]\nid = "framing"\nlabel = "Cadrage"\n[[states]]\nid = "build"\n[[types]]\nid = "carte"\n';

test("a board's issue group is set on its configuration, not in its file", EACH, async () => {
  writeFileSync(join(instance, "boards", "produit.toml"), PRODUIT);
  for (let i = 0; i < 100 && (await gateway(`/boards/produit`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  await page.goto(`${BASE}/instance/boards/produit`);
  await hydrated();
  await page.click("[data-test=board-tile-groups]");
  await page.locator("[data-test=board-settings-groups] [data-test=board-groups-none]").waitFor();
  await page.locator("[data-test=board-group-add-fold] summary").click();
  await page.fill("[data-test=board-group-label]", "À cadrer");
  await page.fill("[data-test=board-group-id]", "backlog");
  await page.fill("[data-test=board-group-milestone]", "v5");
  await page.click("[data-test=board-group-set]");
  await page.locator("[data-test=board-group-backlog]", { hasText: "@me" }).waitFor();
  assert.match(await page.locator("[data-test=board-group-backlog]").innerText(), /À cadrer\s+backlog\s+issues\s+aucun\s+ouvertes\s+@me\s+v5 · tout/);
  assert.ok(!readFileSync(join(instance, "boards", "produit.toml"), "utf8").includes("backlog"));   // this machine's, never committed
});

test("a card is armed from one issue of the group, seen before it is armed; it keeps the issue, which then shows its card", EACH, async () => {
  await page.goto(`${BASE}/boards/produit`);
  await hydrated();
  await page.locator("[data-test=board-column-framing] [data-test=board-arm]").waitFor();
  assert.equal(await page.locator("[data-test=board-arm]").count(), 1);
  assert.equal(await page.locator("[data-test=board-new-card] + [data-test=board-arm]").count(), 1);
  await page.click("[data-test=board-arm]");
  const issue = (title) => page.locator("[data-test=board-arm-issue]", { hasText: title });
  await issue("Le tableau des issues").waitFor();
  assert.equal(await page.locator("[data-test=board-arm-criteria]").innerText(), "À cadrer : ouvertes · assignées à vous (@me) · milestone « v5 » — acme/demo");
  assert.equal(await page.locator("[data-test=board-arm-submit]").count(), 0);
  assert.deepEqual(await page.locator("[data-test=board-arm-issue-status]").allInnerTexts(), ["In progress", "Todo"]);
  await page.fill("[data-test=board-arm-search]", "autre");
  assert.equal(await page.locator("[data-test=board-arm-issue]").count(), 1);
  await page.fill("[data-test=board-arm-search]", "");
  await page.selectOption("[data-test=board-arm-status]", "In progress");
  assert.equal(await page.locator("[data-test=board-arm-issue]").count(), 1);
  await page.selectOption("[data-test=board-arm-status]", "");
  await issue("Le tableau des issues").click();
  assert.match(await page.locator("[data-test=board-arm-preview]").innerText(), /#12\s+Le tableau des issues\s+ui · @octocat · milestone v5/);
  assert.equal(await page.locator("[data-test=board-arm-body]").innerText(), "Une page qui liste les issues.");
  await page.click("[data-test=board-arm-submit]");
  await boardCard("Le tableau des issues").waitFor();
  assert.equal(await page.locator("[data-test=board-state-framing] [data-test=board-card]").count(), 1);
  await boardCard("Le tableau des issues").locator("a.cardtile__title").click();
  await page.waitForURL(/\/cards\/\d+$/);
  const card = page.url().split("/").at(-1);
  assert.equal(await page.locator("[data-test=card-issue]").innerText(), "issue acme/demo#12");
  assert.equal(await page.locator("[data-test=card-issue]").getAttribute("href"), "https://github.com/acme/demo/issues/12");
  assert.match(await page.locator("[data-test=card-brief]").innerText(), /Une page qui liste les issues\./);
  await page.goto(`${BASE}/boards/produit`);
  await page.click("[data-test=board-arm]");
  await page.locator("[data-test=board-arm-card]", { hasText: `carte ${card}` }).waitFor();
  assert.ok(await issue("Le tableau des issues").isDisabled());
  assert.ok(!(await issue("Une autre issue").isDisabled()));
  await page.keyboard.press("Escape");
});

test("the instance's subjects, a sub-agent each, start from its page and are held on their own session page", EACH, async () => {
  await page.goto(`${BASE}/instance`);
  await page.click("[data-test=attention-act-start]");
  await page.waitForURL((url) => /^\/observability\/sessions\/[0-9a-f-]{36}$/.test(url.pathname));
  const first = new URL(page.url()).pathname.split("/").at(-1);
  await said("Réponse à : L'instance « Démo », c'est son dépôt").waitFor();
  await page.goto(`${BASE}/instance`);
  await hydrated();
  assert.equal(await page.locator("[data-test=attention-no_session]").count(), 0);
  await page.locator("[data-test=instance-session-new]").fill("Écris le README.");
  await page.getByRole("button", { name: "Nouvelle session" }).click();
  await page.waitForURL((url) => /^\/observability\/sessions\/[0-9a-f-]{36}$/.test(url.pathname) && !url.pathname.endsWith(first));
  await said("Écris le README.").first().waitFor();
  await page.goto(`${BASE}/instance`);
  const rows = page.locator("[data-test=instance-session-row]");
  await page.waitForFunction(() => document.querySelectorAll("[data-test=instance-session-row]").length === 2);
  assert.match(await rows.first().innerText(), /Écris le README\./);
  assert.match(await rows.nth(1).innerText(), /L'instance Démo[\s\S]*steward/);
  // The header's pill, on a page loaded cold with subjects.
  await page.reload();
  const steward = page.locator("[data-test=steward-name]");
  await steward.waitFor({ state: "attached" });   // its name is hidden below 1320 px: read it, do not wait for it to be seen
  await page.waitForFunction(() => document.querySelector("[data-test=steward-name]").textContent.trim() !== "Claude");
});

test("the Raccourcis page lists every command with its keys, writes the instance's choice, which acts at once, and asks the instance", EACH, async () => {
  const row = (id) => page.locator(`[data-test="shortcut-${id}"]`);
  const field = (id) => page.locator(`[data-test="shortcut-field-${id}"]`);
  await page.goto(`${BASE}/instance`);
  // reached by a click, the page draws the keys the shell has and reads them again: what is typed before that answer stays, the other fields take what it says
  let answer; const held = new Promise((r) => { answer = r; });
  await page.route("**/api/instance/shortcuts", async (r) => {
    await held;
    const real = await r.fetch(), said = await real.json();
    await r.fulfill({ response: real, json: { ...said, chosen: { ...said.chosen, "go.instance": ["g e"] } } });
  });
  try {
    await page.click("[data-test=instance-shortcuts-link]");
    await page.waitForURL(/\/instance\/shortcuts$/);
    await field("go.account").fill("g m");
    answer();
    await answered(page);
    assert.deepEqual([await field("go.account").inputValue(), await field("go.instance").inputValue()], ["g m", "g e"]);
  } finally { answer(); await page.unrouteAll({ behavior: "wait" }); }
  await page.goto(`${BASE}/instance/shortcuts`);
  assert.match(await row("go.instance").innerText(), /G\s*D\s*instance/);
  assert.match(await row("session.tree").innerText(), /Arbre\s*A/);
  assert.equal(await field("go.sessions").getAttribute("placeholder"), "g s");
  assert.equal(await field("go.home").getAttribute("placeholder"), "g h");
  assert.match(await row("board.steward").innerText(), /Parler au Steward du board\s*S/);
  assert.match(await row("board.team").innerText(), /Équipe du board\s*E/);
  // UX 95: a command two pages declare has one row, its pages said, and no id is read in the table, taken whole: its rows below the first thirty come once the browser rests, or for the key End.
  await keys("End");
  assert.equal(await row("card.focus").count(), 1);
  assert.match(await row("card.focus").innerText(), /Page Artefact, Page Carte[\s\S]*F sur la page Carte, prise par .+ sur la page Artefact/);
  assert.doesNotMatch(await page.locator("[data-test=shortcuts]").innerText(), /\b(go|card|board|session)\.\w/);
  assert.equal(await page.locator("[data-test=shortcuts-unchanged]").innerText(), "rien n'a changé");
  // « g m » for the account, saved with ⌘S from the field: written in debussy.toml, and it acts at once, without a restart
  await field("go.account").fill("g m");
  await keys(`${metaKey()}+s`);
  await row("go.account").locator(".shortcuts__key", { hasText: "GM" }).waitFor();
  assert.match(readFileSync(join(instance, "debussy.toml"), "utf8"), /\[shortcuts\]\n"go\.instance" = "g d"\n"go\.account" = "g m"\n$/);
  await page.locator("h1.page-title").click();
  await keys("g", "m");
  await page.waitForURL(/\/account$/);
  await page.goto(`${BASE}/instance/shortcuts`);
  await hydrated();   // typed before, the field would be emptied by the page taking over what the server drew
  await field("go.account").fill("cmd+m");
  await page.click("[data-test=shortcuts-save]");
  await page.locator("[data-test=shortcuts-error]", { hasText: "ne se lit pas" }).waitFor();
  await expected(422, "/api/instance/shortcuts");
  await page.locator("[data-test=shortcuts-ask]").fill("g p pour le board produit");
  await page.locator("[data-test=shortcuts-ask]").press("Enter");
  await page.waitForURL(/\/observability\/sessions\/[0-9a-f-]{36}$/);
  await unfold();
  await said("Les commandes de la console, et leurs touches").first().waitFor();
  await said("g p pour le board produit").first().waitFor();
});

test("the Extensions page lists what the instance declares and how each loaded, talks to the agent about one or all, and announces the restart a change needs", EACH, async () => {
  await page.goto(`${BASE}/instance`);
  await page.locator("#rail [data-test=nav-extensions]").click();
  await page.waitForURL(/\/extensions$/);
  await hydrated();
  assert.match(await page.locator("[data-test=extension-probe-state]").innerText(), /chargée/);
  assert.match(await page.locator("[data-test=extension-ghost-state]").innerText(), /absente/);
  assert.match(await page.locator("[data-test=extension-ghost-why]").innerText(), /aucun paquet installé n'expose le point d'entrée 'ghost'/);
  assert.equal(await page.locator("[data-test=extension-probe-why]").count(), 0);
  assert.equal(await page.locator("[data-test=extensions-restart-needed]").count(), 0);
  assert.equal(await (await gateway("/instance/extensions")).json().then((es) => es.map((e) => `${e.name}:${e.state}`).join()), "probe:loaded,ghost:absent");
  // the agent that manages them is on the page: the instance steward, by its post until a subject has made its persona known
  assert.match(await page.locator("[data-test=extensions-meta] [data-test=agent-pill]").innerText(), /instance-steward|Debussy/);
  // the entry the probe's layer declares is in the sidebar, under the Home; a click opens its page; and « Réglages » here leads to the settings it declares
  const entry = page.locator("#rail [data-test=nav-extension-probe]");
  assert.match(await entry.innerText(), /Sonde/);
  assert.equal(await page.locator("#rail [data-test=nav-extension-ghost]").count(), 0, "an extension that is not loaded draws nothing");
  await page.locator("[data-test=extension-probe-settings]").click();
  await page.waitForURL(/\/probe$/);
  await hydrated();
  await page.locator("p[data-test=probe-settings]").waitFor();
  assert.equal(await page.locator("[data-test=extension-ghost-settings]").count(), 0);
  await page.goto(`${BASE}/extensions`);
  await hydrated();
  await page.locator("#rail [data-test=nav-extension-probe]").click();
  await page.waitForURL(/\/probe$/);
  await page.goto(`${BASE}/extensions`);
  await hydrated();
  await page.locator("[data-test=extension-ghost-talk]").click();
  await page.locator("[data-test=extension-ghost] [data-test=extension-suggestion]", { hasText: "Pourquoi" }).click();
  assert.equal(await page.locator("[data-test=extension-ask]").inputValue(), "Pourquoi est-elle dans cet état ?");
  await page.locator("[data-test=extension-ask]").press("Enter");
  await page.waitForURL(/\/observability\/sessions\/[0-9a-f-]{36}$/);
  await unfold();
  await said("La conversation porte sur l'extension `ghost` : absente").first().waitFor();
  await said("- `probe` : chargée").first().waitFor();
  await said("La console n'écrit jamais `debussy.toml`").first().waitFor();
  await said("Pourquoi est-elle dans cet état ?").first().waitFor();
  assert.match(await page.locator("[data-test=steward-name]").textContent(), /\S/);
  await page.goto(`${BASE}/extensions`);
  await hydrated();
  await page.locator("[data-test=extensions-general-talk]").click();
  await page.locator("[data-test=extensions-general] [data-test=extension-ask]").fill("Installer une extension");
  await page.locator("[data-test=extensions-general] [data-test=extension-ask]").press("Enter");
  await page.waitForURL(/\/observability\/sessions\/[0-9a-f-]{36}$/);
  await unfold();
  await said("L'état des extensions de l'instance maintenant").first().waitFor();
  assert.equal(await page.locator("[data-test=chat]").getByText("La conversation porte sur l'extension").count(), 0);
  // The agent edits debussy.toml (the console never does; the fake `claude` writes nothing: here, the file, as it would): the page says a restart is required
  const toml = join(aside, "demo", "debussy.toml");
  const before = readFileSync(toml, "utf8");
  writeFileSync(toml, before.replace("[extensions.probe]\n", '[extensions.probe]\nlanguage = "fr"\n'));
  await page.goto(`${BASE}/extensions`);
  const need = page.locator("[data-test=extensions-restart-needed]");
  await need.waitFor();
  assert.match(await need.innerText(), /Redémarrage requis[\s\S]*extensions : probe, ghost → probe, ghost \(configuration modifiée\)/);
  const seen = errors.length;
  await page.click("[data-test=instance-restart]");
  assert.equal(await page.locator("[data-test=transition]").count(), 0);
  await page.click("[data-test=instance-restart-confirm]");
  await page.locator("[data-test=transition]").waitFor();
  await page.locator("[data-test=transition-outcome]", { hasText: "Redémarré" }).waitFor({ timeout: 90_000 });
  await need.waitFor({ state: "detached" });
  assert.match(await page.locator("[data-test=extension-probe-state]").innerText(), /chargée/);
  // While they restarted, the page's reads were refused and the browser said so (when a poll fell in the gap: it is the test's, not the next one's).
  errors.splice(seen).forEach((e) => assert.match(e, /Failed to load resource|fetch|50\d/));
});

test("the header's card opens the machine's measures, and leads to its page", EACH, async () => {
  await page.click("[data-test=host-card]");
  await page.locator("[data-test=host-pop-cpu] .host-pop__bar").waitFor();
  await page.click("[data-test=host-pop-link]");
  await page.waitForURL(/\/observability\/host$/);
  await page.locator("[data-test=host-pop]").waitFor({ state: "detached" });
});

test("Observabilité opens on its first tab, the Sessions; its tab Machine shows the measures now and their history, which the pass began", EACH, async () => {
  await page.goto(`${BASE}/instance`);
  await page.click("#rail nav a:has-text('Observabilité')");
  await page.waitForURL(/\/observability\/sessions$/);
  assert.equal(await page.locator("[data-test=tab-Sessions]").getAttribute("aria-current"), "page");
  await page.click("[data-test=tab-Machine]");
  await page.waitForURL(/\/observability\/host$/);
  assert.equal(await page.locator("[data-test=tab-Machine]").getAttribute("aria-current"), "page");
  await page.locator("[data-test=host-measure-cpu] .gauge").waitFor();
  assert.match(await page.locator("[data-test=host-level]").innerText(), /^machine /);
  await page.locator("[data-test=host-history] svg").first().waitFor();   // the gateway's pass sampled the machine when it started; a machine that reports its thermal pressure draws a second chart
  assert.match(await page.locator("[data-test=host-history-status]").innerText(), /toutes les 5 min/);
  await page.locator("[data-test=host-history]").getByRole("button", { name: "7 j", exact: true }).click();
  await page.locator("[data-test=host-history-status]", { hasText: "toutes les 30 min" }).waitFor();
});

test("an icon sent from the page and a definition changed are announced, and the restart from the page applies them and is followed", EACH, async () => {
  await page.goto(`${BASE}/instance`);
  await hydrated();   // a file chosen before the page is hydrated is sent by no one
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="teal"/></svg>';
  await page.setInputFiles("[data-test=instance-icon-file]", { name: "logo.svg", mimeType: "image/svg+xml", buffer: Buffer.from(svg) });
  const changed = page.locator("[data-test=attention-changed]");
  await changed.waitFor();
  assert.equal(readFileSync(join(aside, "demo", "icon.svg"), "utf8"), svg);
  const toml = join(aside, "demo", "debussy.toml");
  writeFileSync(toml, readFileSync(toml, "utf8").replace('name = "Démo"', 'name = "Démo II"'));
  await page.locator("[data-test=attention-changed]", { hasText: "name : Démo → Démo II" }).waitFor();
  assert.match(await changed.innerText(), /name : Démo → Démo II · icon : — → icon\.svg/);
  assert.match(await page.locator("[data-test=definition]").innerText(), /modifiée/);
  const before = errors.length;
  await page.click("[data-test=attention-act-restart]");
  assert.match(await page.locator("[data-test=attention-act-restart]").innerText(), /Confirmer le redémarrage/);
  await page.click("[data-test=attention-act-restart]");
  await blackout(5_000);
  await page.locator("[data-test=transition]").waitFor();
  await page.locator("[data-test=curtain]").waitFor();
  await page.locator("h1.page-title", { hasText: "Démo II" }).waitFor({ timeout: 90_000 });
  await page.locator("#rail [data-test=nav-instance]", { hasText: "Démo II" }).waitFor();
  await page.locator("[data-test=transition-outcome]", { hasText: "Redémarré" }).waitFor();
  await page.locator("[data-test=curtain]").waitFor({ state: "detached" });
  assert.equal(await page.locator("[data-test=attention-changed]").count(), 0);
  assert.ok(await page.locator("h1.page-title [data-test=instance-icon]").isVisible());
  assert.ok(await page.locator("#rail [data-test=nav-instance] .rail__img").isVisible());
  assert.equal(await page.locator("[data-test=brand-name]").textContent(), "Démo II");
  assert.match(await page.locator("[data-test=brand-logo]").getAttribute("src"), /^\/api\/instance\/icon\?/);
  const disc = await page.locator("[data-test=brand-logo]").evaluate((img) => {   // the logo fills a 42px disc, cut on the image itself (the dev badge overflows it)
    const c = getComputedStyle(img);
    return { w: c.width, h: c.height, fit: c.objectFit, radius: c.borderRadius, overflow: getComputedStyle(img.parentElement).overflow };
  });
  assert.deepEqual(disc, { w: "42px", h: "42px", fit: "cover", radius: "50%", overflow: "visible" });
  assert.match(await page.title(), /^(\(\d+\) )?Instance · Démo II$/);   // « (n) » before it when something waits for the Director
  const favicon = await page.locator("link[rel=icon]").getAttribute("href");
  assert.match(favicon, /^\/api\/instance\/favicon\?/);
  const drawn = await page.request.get(`${BASE}${favicon}`);
  assert.ok(drawn.ok() && drawn.headers()["content-type"].startsWith("image/svg+xml") && (await drawn.text()).includes("data:image/svg+xml;base64,"));
  assert.match(await page.locator("[data-test=last-restart]").innerText(), /Redémarré/);
  assert.ok(!existsSync(join(tmp, "runtime", "RESTART")));
  // While they restarted, the gateway and the console did not answer: the page's reads failed, and the browser said so.
  errors.splice(before).forEach((e) => assert.match(e, /Failed to load resource|fetch|50\d/));
});

test("a restart asked from the terminal draws the curtain on a page left open, which comes back by itself: the page is not reloaded, a draft is kept", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.evaluate(() => { window.__curtainMark = "still here"; });   // a reload would lose it
  await page.click("[data-test=steward-pill]");
  const draft = page.locator("textarea[data-test=steward-new], [data-test=steward-new] textarea").first();
  await draft.fill("un brouillon du Directeur");
  const before = errors.length;
  const starts = () => serviceOutput.split("console up on").length, last = starts();
  const asked = debussy("instance", "restart");
  assert.equal(asked.status, 0, asked.stderr);
  await blackout(5_000);
  await page.locator("[data-test=curtain]").waitFor();
  assert.equal(await page.locator("[data-test=curtain] [role=status]").innerText(), "Démo II redémarre…");   // the instance's name, kept by the browser
  for (let i = 0; i < 450 && starts() === last; i++) await new Promise((r) => setTimeout(r, 200));   // the restart itself, which a slow machine may only begin once the blackout is over: the next test needs its servers
  await page.locator("[data-test=curtain]").waitFor({ state: "detached", timeout: 90_000 });
  assert.equal(await page.evaluate(() => window.__curtainMark), "still here");
  assert.equal(await draft.inputValue(), "un brouillon du Directeur");
  await page.locator("[data-test=tab-Sessions]").waitFor();
  // While they restarted, the gateway and the console did not answer: the page's reads failed, and the browser said so.
  errors.splice(before).forEach((e) => assert.match(e, /Failed to load resource|fetch|50\d/));
});

// The cold start: `/` is drawn in the browser, behind the curtain (the template of nuxt.config.ts).
async function visitor({ login = true, cookies = [], ...options } = {}) {
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 }, ...options });
  const own = login ? [{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }] : [];
  await context.addCookies([...own, ...cookies.map((c) => ({ ...c, url: BASE }))]);
  return { context, page: await context.newPage() };
}

test("cold start: the curtain stands from the first byte until the Accueil is drawn, with no bare page in between", EACH, async () => {
  const { context, page: cold } = await visitor();
  try {
    const url = await justStarted();
    // The reads held until the curtain has been looked at: the layout waits for them (`steward.ready`, `settledReads`), so that the curtain has a wait to cover.
    let answer;
    const looked = new Promise((r) => { answer = r; });
    await cold.route("**/api/**", async (route) => { await looked; await route.continue().catch(() => {}); });   // the page may have left in the meantime
    // Watch each frame: is the curtain there, is the title there? Neither at once would be a bare page. Is a list still being read? Without the curtain, half a page.
    await cold.addInitScript(() => {
      window.__frames = [];
      const look = () => {
        const curtain = !!document.querySelector("[data-test=curtain]"), title = /^Accueil$/.test(document.querySelector("h1.page-title")?.textContent?.trim() ?? "");
        const reading = document.querySelector("#main")?.textContent.includes("Lecture en cours…") ?? false;
        const last = window.__frames.at(-1);
        if (!last || last.curtain !== curtain || last.title !== title || last.reading !== reading) window.__frames.push({ curtain, title, reading, at: Math.round(performance.now()) });
        requestAnimationFrame(look);
      };
      requestAnimationFrame(look);
    });
    await cold.goto(url, { waitUntil: "commit" });
    await cold.locator("[data-test=curtain]").waitFor({ state: "attached" });   // it is there before any read answered
    await cold.waitForTimeout(900);
    assert.equal(await cold.locator("[data-test=curtain]").count(), 1, "still there while the layout waits");
    assert.equal(await cold.locator("h1.page-title").count(), 0, "and the Accueil is not drawn yet");
    answer();
    await cold.locator("h1.page-title", { hasText: "Accueil" }).waitFor();
    await cold.locator("[data-test=curtain]").waitFor({ state: "detached" });
    const frames = await cold.evaluate(() => window.__frames);
    assert.ok(frames.every((f) => f.curtain || f.title), `a frame had neither the curtain nor the title: ${JSON.stringify(frames)}`);
    assert.ok(frames.some((f) => f.curtain && !f.title), "the curtain was seen alone");
    assert.ok(frames.every((f) => f.curtain || !f.reading), `the curtain left a page whose lists were still being read: ${JSON.stringify(frames)}`);
    assert.equal(await cold.locator("body > [data-test=curtain]").count() + await cold.locator("#__nuxt [data-test=curtain]").count(), 0, "and it is gone, template included");
  } finally {
    await context.close();
  }
});

test("cold start without the scripts: the curtain is drawn by the template alone, after 400 ms, and it moves; still under reduced motion", EACH, async () => {
  const { context, page: bare } = await visitor();
  try {
    await bare.route("**/_nuxt/**/*.js", (route) => route.abort());   // the console never starts: only the template is there
    await bare.goto(await unanswered(), { waitUntil: "load" });
    await bare.waitForFunction(() => { const el = document.querySelector("[data-test=curtain]"), fade = el?.getAnimations()[0]; return el && (!fade || fade.currentTime >= 400); });   // on the fade's own clock: it starts with the first frame, which a slow machine draws late
    const curtain = bare.locator("[data-test=curtain]");
    assert.equal(await curtain.isVisible(), true);
    assert.equal(Number(await curtain.evaluate((el) => getComputedStyle(el).opacity)) > 0, true, "faded in");
    const motion = (selector) => bare.locator(selector).first().evaluate((el) => getComputedStyle(el).animationName);
    assert.notEqual(await motion(".curtain__layer--rise"), "none");
    assert.notEqual(await motion(".curtain__layer--frame"), "none");
    assert.equal(await bare.locator("[data-test=curtain] .curtain__word use[href='#curtain-word']").count(), 1, "the word, drawn from the scene's defs");
    assert.equal(await bare.locator("[data-test=curtain] [role=status]").innerText(), "Debussy démarre…", "a start, not a restart");
  } finally {
    await context.close();
  }
  const still = await visitor({ reducedMotion: "reduce" });
  try {
    await still.page.route("**/_nuxt/**/*.js", (route) => route.abort());
    await still.page.goto(await unanswered(), { waitUntil: "load" });
    await still.page.locator("[data-test=curtain]").waitFor();
    await still.page.waitForTimeout(400);
    const names = await still.page.locator(".curtain__layer").evaluateAll((els) => els.map((el) => getComputedStyle(el).animationName));
    assert.ok(names.length > 0 && names.every((n) => n === "none"), `nothing moves: ${JSON.stringify(names)}`);
    assert.equal(await still.page.locator(".curtain__layer--rest").first().evaluate((el) => getComputedStyle(el).visibility), "visible", "the reflection's first image shows");
  } finally {
    await still.context.close();
  }
});

test("cold start without the scripts: the curtain takes the palette and the style of the cookies, and the mode", EACH, async () => {
  // The ground is the page's (`--sk-backdrop` on html, the same in the template and in the console); the word's stroke is the curtain's own, the same over every palette.
  const ground = async (target, setup = {}) => {
    const { context, page: p } = await visitor(setup);
    try {
      await p.route("**/_nuxt/**/*.js", (route) => route.abort());
      await p.goto(`${await unanswered()}${target}`, { waitUntil: "load" });
      await p.locator("[data-test=curtain]").waitFor();
      const read = (selector, property) => p.locator(selector).first().evaluate((el, prop) => getComputedStyle(el)[prop], property);
      return {
        palette: await p.evaluate(() => document.documentElement.dataset.palette), style: await p.evaluate(() => document.documentElement.dataset.style),
        dark: await p.evaluate(() => document.documentElement.classList.contains("dark")),
        ground: await read("html", "backgroundColor"), ink: await read(".curtain__word", "stroke"),
      };
    } finally {
      await context.close();
    }
  };
  const none = await ground("/");
  assert.deepEqual([none.palette, none.style, none.dark], ["orbite", "orbite", true]);
  const chosen = await ground("/", { cookies: [{ name: "debussy-palette", value: "contraste" }, { name: "debussy-style", value: "orbite" }] });
  assert.deepEqual([chosen.palette, chosen.style], ["contraste", "orbite"]);
  assert.notEqual(chosen.ground, none.ground, "the palette's ground");
  assert.equal(chosen.ink, none.ink, "the curtain's palette is its own: the word is the same over every palette");
  const unknown = await ground("/", { cookies: [{ name: "debussy-palette", value: "nope" }, { name: "debussy-style", value: "nope" }] });
  assert.deepEqual([unknown.palette, unknown.style, unknown.ground], ["orbite", "orbite", none.ground], "an unknown value is the default");
  // The mode: the system's light, chosen as « Auto », is the page's too (color-mode's own script, in the template's head).
  const { context, page: light } = await visitor({ colorScheme: "light" });
  try {
    await light.addInitScript(() => localStorage.setItem("nuxt-color-mode", "system"));
    await light.route("**/_nuxt/**/*.js", (route) => route.abort());
    await light.goto(await unanswered(), { waitUntil: "load" });
    await light.locator("[data-test=curtain]").waitFor();
    assert.equal(await light.evaluate(() => document.documentElement.classList.contains("dark")), false);
    assert.notEqual(await light.evaluate(() => getComputedStyle(document.documentElement).backgroundColor), none.ground, "the light mode's ground");
  } finally {
    await context.close();
  }
  // And the console itself, with the same cookies, has the template's ground: no jump when it takes over.
  const { context: real, page: full } = await visitor({ cookies: [{ name: "debussy-palette", value: "contraste" }, { name: "debussy-style", value: "orbite" }] });
  try {
    await full.goto(await justStarted());
    await full.locator("h1.page-title", { hasText: "Accueil" }).waitFor();
    assert.equal(await full.evaluate(() => getComputedStyle(document.documentElement).backgroundColor), chosen.ground);
  } finally {
    await real.close();
  }
});

test("the curtain fills any window at a whole scale, the moon and its reflection in sight", EACH, async () => {
  const formats = [[1440, 900, 3], [390, 844, 2], [844, 390, 2], [1920, 1080, 4], [3840, 2160, 8]];
  for (const [vw, vh, k] of formats) {
    const { context, page: p } = await visitor({ viewport: { width: vw, height: vh }, reducedMotion: "reduce" });
    try {
      await p.route("**/_nuxt/**/*.js", (route) => route.abort());
      await p.goto(await unanswered(), { waitUntil: "load" });
      await p.locator("[data-test=curtain]").waitFor();
      const box = (selector) => p.locator(selector).first().evaluate((el) => { const r = el.getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width }; });
      const world = await box(".curtain__world"), at = `${vw}x${vh}`;
      assert.ok(world.left <= 0 && world.top <= 0 && world.right >= vw && world.bottom >= vh, `${at}: the world covers the window ${JSON.stringify(world)}`);
      assert.equal(world.width, 480 * k, `${at}: a whole scale`);
      assert.ok(Number.isInteger(world.left) && Number.isInteger(world.top), `${at}: on whole pixels ${JSON.stringify(world)}`);
      const moon = await box(".curtain__layer--rise");
      assert.ok(moon.left >= 0 && moon.top >= 0 && moon.right <= vw && moon.bottom <= vh, `${at}: the moon is in sight ${JSON.stringify(moon)}`);
      const rest = await box(".curtain__layer--rest");
      assert.ok(rest.top < vh, `${at}: the reflection begins in sight ${JSON.stringify(rest)}`);
      const cartouche = await box(".curtain__cartouche");
      assert.ok(cartouche.left >= 0 && cartouche.top >= 0 && cartouche.right <= vw && cartouche.bottom <= vh, `${at}: the cartouche is in the window ${JSON.stringify(cartouche)}`);
      assert.ok(cartouche.top >= moon.bottom, `${at}: the cartouche is under the moon`);
    } finally {
      await context.close();
    }
  }
});

test("651:C1 cold start: `/` without a session leads to the door, and the login brings back to the Accueil", EACH, async () => {
  const { context, page: door } = await visitor({ login: false });
  try {
    await door.goto(await justStarted());
    await door.waitForURL((u) => u.pathname === "/login");
    await door.locator("[data-test=director-door]").waitFor();
    await door.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await door.fill("[data-test=director-login]", "jc");
    await door.fill("[data-test=director-password]", "un mot de passe");
    await door.click("[data-test=director-give]");
    await door.waitForURL((u) => u.pathname === "/");
    await door.locator("h1.page-title", { hasText: "Accueil" }).waitFor();
    await door.waitForFunction(() => document.activeElement?.getAttribute("data-test") === "hub-link-home");
    await door.keyboard.press("Enter");   // a link to the page already there
    await door.locator("[data-test=curtain]").waitFor({ state: "detached" });
    await pressed(door, "g", "l");
    await door.locator("[data-test=hub-resume]").waitFor();
    await door.keyboard.press("Escape");
    await door.locator("[data-test=curtain]").waitFor({ state: "detached" });
    await door.locator("h1.page-title", { hasText: "Accueil" }).waitFor();
  } finally {
    await context.close();
  }
});

test("651:C2, 651:C4, 651:C5, 651:C7, 651:C8, 651:C10, 651:C11 the door opens the lake over the page asked for, and nothing else does: a reload, a new tab", EACH, async () => {
  const { id } = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Sous le lac", board: SELF }) })).json();
  for (const phone of [false, true]) {
    const { context, page: door } = await visitor({ login: false, ...(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true } : {}) });
    const lake = door.locator("[data-test=curtain-hub]");
    const focused = (name) => door.waitForFunction((n) => document.activeElement?.getAttribute("data-test") === n, name);
    const onCard = async (tab = door) => {
      await tab.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      await tab.locator("[data-test=card-meta]", { hasText: `n° ${id}` }).waitFor();
      assert.equal(new URL(tab.url()).pathname, `/cards/${id}`);
    };
    const throughTheDoor = async () => {
      await context.clearCookies();
      await door.goto(`${BASE}/cards/${id}`);
      await door.waitForURL((u) => u.pathname === "/login");
      await door.locator("[data-test=director-door]").waitFor();
      await door.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
      await door.fill("[data-test=director-login]", "jc");
      await door.fill("[data-test=director-password]", "un mot de passe");
      await door.click("[data-test=director-give]");
      await door.locator("[data-test=hub-resume]").waitFor();
      await onCard();
      await focused("hub-resume");
    };
    const reloadedWithout = async (tab = door) => {
      await tab.reload();
      await onCard(tab);
      assert.equal(await tab.locator("[data-test=curtain-hub]").count(), 0);
    };
    try {
      await throughTheDoor();
      await reloadedWithout();   // left open
      await throughTheDoor();
      if (phone) {
        assert.equal(await lake.getAttribute("data-hung"), null, "the links stand in a column");
        await door.tap("[data-test=hub-resume]");
      } else await door.keyboard.press("Enter");
      await lake.waitFor({ state: "detached" });
      await onCard();
      await reloadedWithout();   // put away
      const other = await context.newPage();
      await other.goto(`${BASE}/cards/${id}`);
      await onCard(other);
      assert.equal(await other.locator("[data-test=curtain-hub]").count(), 0);
      await other.close();
      if (phone) continue;
      await pressed(door, "g", "l");
      await focused("hub-link-home");
      await pressed(door, "g", "l");
      await lake.waitFor({ state: "detached" });
      await throughTheDoor();
      await door.click("[data-test=hub-link-home]");
      await door.waitForURL((u) => u.pathname === "/");
      await lake.waitFor({ state: "detached" });
    } finally {
      await context.close();
    }
  }
});

test("651:C2, 651:C4 the door on /observability opens the lake too, and its sign, which leads back where one is, puts it away", EACH, async () => {
  const { context, page: door } = await visitor({ login: false });
  try {
    await door.goto(`${BASE}/observability`);
    await door.waitForURL((u) => u.pathname === "/login");
    await door.locator("[data-test=director-door]").waitFor();
    await door.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await door.fill("[data-test=director-login]", "jc");
    await door.fill("[data-test=director-password]", "un mot de passe");
    await door.click("[data-test=director-give]");
    await door.waitForURL((u) => u.pathname === "/observability/sessions");
    await door.locator("[data-test=hub-resume]").waitFor();
    await door.waitForFunction(() => document.activeElement?.getAttribute("data-test") === "hub-resume");
    await door.click("[data-test=hub-link-observability]");
    await door.locator("[data-test=curtain-hub]").waitFor({ state: "detached" });
    assert.equal(new URL(door.url()).pathname, "/observability/sessions");
  } finally {
    await context.close();
  }
});

test("cold start without a session: the scene stands from the template to the door, and the moon never starts again", EACH, async () => {
  const { context, page: door } = await visitor({ login: false });
  try {
    const url = await justStarted();
    await door.route("**/api/**", async (route) => { await new Promise((r) => setTimeout(r, 1_500)); await route.continue().catch(() => {}); });   // the page may have left in the meantime
    // Each frame: is a scene there (the template's or Vue's), how far has the moon got (the oldest of them), is the door there?
    await door.addInitScript(() => {
      window.__frames = [];
      const look = () => {
        const scene = !!document.querySelector("[data-test=curtain]"), form = !!document.querySelector("[data-test=director-door]");
        const moons = [...document.querySelectorAll(".curtain__layer--rise")].flatMap((m) => m.getAnimations()).map((a) => Number(a.currentTime));
        window.__frames.push({ scene, form, moon: moons.length ? Math.max(...moons) : null });
        requestAnimationFrame(look);
      };
      requestAnimationFrame(look);
    });
    await door.goto(url, { waitUntil: "commit" });
    await door.waitForURL((u) => u.pathname === "/login");
    await door.locator("[data-test=director-door]").waitFor();
    await door.waitForFunction(() => window.__frames.filter((f) => f.form).length >= 30);   // half a second of frames with the door there: a page that stalls as it comes has drawn none yet
    const frames = await door.evaluate(() => window.__frames);
    const first = frames.findIndex((f) => f.scene);
    const seen = frames.slice(first);
    assert.ok(seen.every((f) => f.scene), `a frame had no scene: ${JSON.stringify(seen.filter((f) => !f.scene).slice(0, 3))}`);
    assert.ok(seen.some((f) => f.scene && !f.form) && seen.some((f) => f.form), "the scene was seen alone, then with the door");
    const moon = seen.map((f) => f.moon).filter((m) => m !== null);
    assert.ok(moon.length > 5, "the moon was seen moving");
    moon.forEach((m, i) => { if (i) assert.ok(m >= moon[i - 1], `the moon went back from ${moon[i - 1]} to ${m}`); });
  } finally {
    await context.close();
  }
});

test("cold start without a session, under reduced motion: the door is readable on a scene that does not move", EACH, async () => {
  const { context, page: door } = await visitor({ login: false, reducedMotion: "reduce" });
  try {
    await door.goto(await justStarted());
    await door.waitForURL((u) => u.pathname === "/login");
    await door.locator("[data-test=director-door]").waitFor();
    assert.equal(await door.locator("[data-test=director-login]").isVisible(), true);
    assert.equal(await door.evaluate(() => document.querySelector("[data-test=curtain]").getAnimations({ subtree: true }).length), 0, "no animation in the scene");
  } finally {
    await context.close();
  }
});

test("the pages are drawn by the server: `/instance` carries its title in the HTML, with no curtain, and `/` its band, its threads and its boards once the console is warm", EACH, async () => {
  const html = await (await fetch(`${BASE}/instance`, { headers: { cookie } })).text();
  assert.match(html, /<h1[^>]*page-title[^>]*>[\s\S]*Démo/, "its title is in the first bytes");
  assert.doesNotMatch(html, /data-test="curtain"/);
  const home = await drawsHome(BASE, cookie);
  for (const part of ["home-band", "home-threads", "home-boards"]) assert.ok(home.includes(`data-test="${part}"`), part);
  assert.doesNotMatch(home, /data-test="curtain"/);
  let door;
  for (let i = 0; i < 5 && !door; i++) door = (await fetch(BASE, { redirect: "manual" })).headers.get("location");   // none from one left to the browser, which any is while the gateway takes a second to say it is there
  assert.match(door ?? "", /^\/login/, "and it sends a visitor with no session to the door");
  for (const url of [await justStarted(), await unanswered()]) {
    const cold = await (await fetch(url, { headers: { cookie } })).text();
    assert.match(cold, /data-test="curtain"/, "a console that has just started, or whose gateway does not answer, leaves it to the browser, behind the curtain");
    assert.doesNotMatch(cold, /home-band/);
  }
});

test("the Agents page, reached from the sidebar, draws the team as one table, the place chosen kept in the address, the former views leading to it", EACH, async () => {
  assert.equal((await gateway(`/boards/${SELF}/steward`, { method: "POST", headers: json, body: JSON.stringify({ text: "Bonjour." }) })).status, 200);   // what it learns from, at the end
  await page.goto(`${BASE}/observability/sessions`);
  await page.click("[data-test=nav-organisation]");
  await page.waitForURL(/\/agents$/);
  await page.locator("[data-test=agent-row]").first().waitFor();
  const heads = await page.locator("[data-test=agents] thead th").allInnerTexts();
  assert.match(heads[0], /^agent$/i);   // the head is drawn in capitals by the stylesheet, innerText reads them so
  assert.match(heads.at(-1), /Coût propre \(tout l'historique\)/i);
  assert.match(await page.locator("[data-test=agent-row]", { hasText: "instance-steward" }).first().innerText(), /Instance Steward/);
  assert.match(await page.locator("[data-test=agent-row]", { hasText: "board-steward" }).first().innerText(), /Board Steward/);
  assert.equal(await page.locator("[data-test=organisation-view]").count(), 0, "no choice of views");
  const all = await page.locator("[data-test=agent-row]").count();
  await hydrated();
  await page.locator("[data-test=agents-place] button").nth(1).click();
  await page.waitForURL(/\?place=/);
  const kept = await page.locator("[data-test=agent-row]").count();
  assert.ok(kept > 0 && kept < all, `the place restricts the rows (${kept} of ${all})`);
  await page.reload();
  assert.equal(await page.locator("[data-test=agent-row]").count(), kept);
  assert.equal(await page.locator("[data-test=agents-place] button").nth(1).getAttribute("aria-pressed"), "true");
  for (const view of ["posts", "departments", "list", "tree", "constellation"]) {
    await page.goto(`${BASE}/agents?view=${view}`);
    await page.locator("[data-test=agent-row]").first().waitFor();
    assert.equal(await page.locator("[data-test=agent-row]").count(), all);
  }
  await page.goto(`${BASE}/agents`);
  const ids = await page.locator("[data-test=agent-row] .agent-name").allInnerTexts();
  assert.deepEqual(ids, ["board-steward", "card-handler", "instance-steward"]);
  assert.match(await page.title(), /^(\(\d+\) )?Agents · Démo/);   // the instance may have been renamed by a test above
  await page.click("[data-test=agent-row] a:has-text('board-steward')");
  await page.waitForURL(/\/agents\/board-steward$/);
  await page.locator("[data-test=agent-tab]").waitFor();
  assert.match(await page.locator("[data-test=agent-permissions]").innerText(), /personne/);
  await page.keyboard.press("i");
  await page.waitForURL(/view=instructions/);
  await page.getByText("Aucune instruction : Claude Code tel qu'il est.").waitFor();
  await page.keyboard.press("v");
  await page.waitForURL(/view=versions/);
  assert.match(await crumbs().innerText(), /Agents\s+Board-steward/);
  // « Apprendre » (a command too): the Director chooses which assignments are read again; a card of the instance's own board is born, which
  // the Director is led to, its rail saying which agent it makes learn, whose page that leads to
  await page.keyboard.press("l");
  await page.click("[data-test=agent-learn-among] button:has-text('Toutes')");
  await page.click("button[type=submit]:has-text('Ouvrir')");
  await page.waitForURL(/\/cards\/\d+\?vue=echange$/);
  const learns = page.locator("[data-test=card-learns]");
  await learns.waitFor();
  assert.match(await learns.innerText(), /Fait apprendre\s+\S/);
  await learns.locator("a").click();
  await page.waitForURL(/\/agents\/board-steward/);
});

test("the account, reached from the sidebar's foot, is shown, expected, logged out, logged in to another, and that one warned of", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await page.click("[data-test=account-link]");
  await page.waitForURL(/\/account$/);
  await hydrated();
  await addProvider("claude");
  const claude = page.locator("[data-test=provider-region][data-provider=claude]");
  const state = claude.locator("[data-test=provider-state]");
  assert.equal((await state.innerText()).trim(), "Connecté");
  assert.match(await claude.locator("[data-test=provider-who]").innerText(), /jean@example\.org[\s\S]*Claude Max/);
  assert.equal(await claude.locator("[data-test=provider-steps]").count(), 0);
  await page.click("[data-test=account-expect]");
  await page.locator("[data-test=account-expected]", { hasText: "attend ce compte" }).waitFor();
  // No logout while a session runs (its next turn would fail): wait for the sessions the tests above started to end.
  for (let i = 0; i < 150 && (await (await gateway(`/sessions`)).json()).capacity.running; i++) await new Promise((r) => setTimeout(r, 200));
  await claude.locator("[data-test=provider-foot] [data-test=account-logout]").click();
  await claude.locator("[data-test=account-logout-confirm]").click();
  await state.filter({ hasText: "Non connecté" }).waitFor();
  await page.click("[data-test=account-login-start]");
  assert.equal(await page.locator("[data-test=account-login-url]").getAttribute("href"), "https://claude.example/oauth/authorize?e2e=1");
  await page.locator("[data-test=account-login-code]").fill("le-code");
  await page.click("[data-test=account-login-send]");
  await claude.locator("[data-test=provider-who]", { hasText: "marie@example.org" }).waitFor();
  assert.match(await claude.locator("[data-test=provider-who]").innerText(), /Claude Pro/);
  // Logged in to another account than the expected one: the section and the header's card warn of it, until this one is expected.
  assert.equal((await state.innerText()).trim(), "Autre compte");
  await page.locator("[data-test=quota-card-other]").waitFor();
  await page.click("[data-test=account-expect]");
  await state.filter({ hasText: /^Connecté$/ }).waitFor();
  await page.locator("[data-test=quota-card-other]").waitFor({ state: "detached" });
});

test("the account page shows Claude Code's section and Mistral Vibe's on the same region: a refused key is not kept, a good one is shown by its end only, checked, then taken out", EACH, async () => {
  await page.goto(`${BASE}/account`);
  await hydrated();
  await addProvider("claude");
  await addProvider("vibe");
  const section = page.locator("[data-test=provider-region][data-provider=vibe]");
  await section.waitFor();
  assert.match(await section.innerText(), /Mistral Vibe[\s\S]*Non connecté/);
  await section.locator("[data-test=account-login-start]").click();
  assert.equal(await section.locator("[data-test=account-login-url]").getAttribute("href"), "https://console.mistral.ai/api-keys");
  assert.equal(await section.locator("[data-test=account-login-code]").getAttribute("type"), "password");
  await section.locator("[data-test=account-login-code]").fill("sk-refused-9999wxyz");
  await section.locator("[data-test=account-login-send]").click();
  await section.locator("[role=alert]").waitFor();
  assert.doesNotMatch(await page.locator("body").innerText(), /9999wxyz/);
  assert.equal((await (await gateway("/account?harness=vibe")).json()).logged_in, false);
  await expected(422, "/api/account/login/code?harness=vibe");
  await Promise.all([page.waitForResponse((r) => new URL(r.url()).pathname === "/api/account/login"), section.locator("[data-test=account-login-again]").click()]);   // the refused key ended the login: a key sent before the next one is open finds none
  await section.locator("[data-test=account-login-code]").fill("sk-e2e-0000abcd");
  await section.locator("[data-test=account-login-send]").click();
  await section.locator("[data-test=provider-who]", { hasText: "…abcd" }).waitFor();
  assert.doesNotMatch(await page.locator("body").innerText(), /sk-e2e-0000/);
  await section.locator("[data-test=provider-check]").click();
  await section.locator("[data-test=provider-checked]", { hasText: "vérifiée" }).waitFor();
  await page.click("[data-test=provider-region][data-provider=vibe] [data-test=account-logout]");
  await page.click("[data-test=provider-region][data-provider=vibe] [data-test=account-logout-confirm]");
  await section.locator("[data-test=provider-state]", { hasText: "Non connecté" }).waitFor();
});

// The month's allowance of the Mistral key, read at Mistral (e2e/fake-mistral.py plays it, in the mode written in `mistralMode`): « Relire » costs nothing,
// asks no run and starts no session; a key that may not read its usage says so; the key is nowhere the services say.
test("the account page shows Mistral's month: « Relire » reads it, spends no session, a 403 is said, and the key is in no log", EACH, async () => {
  const sessions = async () => (await (await gateway("/sessions")).json()).sessions.length;
  const KEY = "sk-e2e-7q3zlimn";
  writeFileSync(mistralMode, "normal");
  await page.goto(`${BASE}/account`);
  await hydrated();
  await addProvider("vibe");
  const section = page.locator("[data-test=provider-region][data-provider=vibe]");
  await section.waitFor();
  await section.locator("[data-test=account-login-start]").click();
  await section.locator("[data-test=account-login-code]").fill(KEY);
  await section.locator("[data-test=account-login-send]").click();
  await section.locator("[data-test=provider-who]").waitFor();
  const before = await sessions();
  await section.locator("[data-test=quota-month]", { hasText: "42 %" }).waitFor();
  assert.match(await section.locator("[data-test=quota-seen]").innerText(), /chez Mistral/);
  assert.equal(await section.locator("[data-test=quota-pacing]").count(), 0);   // no pace for Mistral (Claude Code's section, above, has its own)
  writeFileSync(mistralMode, "near");
  await section.locator("[data-test=quota-measure]").click();
  await section.locator("[data-test=quota-month]", { hasText: "88 %" }).waitFor();
  writeFileSync(mistralMode, "payg");
  await section.locator("[data-test=quota-measure]").click();
  await section.locator("[data-test=quota-beyond]").waitFor();
  assert.match(await section.locator("[data-test=quota-month]").innerText(), /112 %/);
  writeFileSync(mistralMode, "full");
  await section.locator("[data-test=quota-measure]").click();
  await section.locator("[role=alert]", { hasText: "Forfait Mistral du mois atteint" }).waitFor();
  writeFileSync(mistralMode, "denied");
  await section.locator("[data-test=quota-measure]").click();
  await section.locator("[data-test=quota-denied]").waitFor();
  assert.match(await section.locator("[data-test=quota-denied-hint]").innerText(), /see_org_inference_usage/);
  writeFileSync(mistralMode, "billed");   // an API key: « Clé API : pas de quota », and nothing to read again (so the last reading of the test)
  await section.locator("[data-test=quota-measure]").click();
  await section.locator("[data-test=quota-api]").waitFor();
  assert.equal(await section.locator("[data-test=quota-measure]").count(), 0);
  assert.equal(await sessions(), before, "reading the allowance started no session");
  assert.doesNotMatch(await page.locator("body").innerText(), /sk-e2e-7q3z/);   // the page may say the end of the key (« …limn »), never the key
  const said = [serviceOutput];
  for (const file of readdirSync(join(tmp, "runtime"), { recursive: true }).filter((f) => /\.(log|jsonl?)$/.test(f))) said.push(readFileSync(join(tmp, "runtime", file), "utf8"));
  for (const text of said) for (const secret of [KEY, KEY.slice(-4)]) if (text.includes(secret)) assert.fail(`the key (or its end) is in what was said: ${secret}`);
  await section.locator("[data-test=account-logout]").click();
  await section.locator("[data-test=account-logout-confirm]").click();
  await section.locator("[data-test=provider-state]", { hasText: "Non connecté" }).waitFor();
});

test("the header shows Mistral's month next to Claude Code's: the pill, the popover's two groups, each state", EACH, async () => {
  const KEY = "sk-e2e-4h8xwpqa";
  const read = async (mode) => {   // Mistral is asked now (the forced probe spends nothing), then the console loads and reads it
    writeFileSync(mistralMode, mode);
    assert.equal((await gateway("/account/quota/probe?harness=vibe", { method: "POST", headers: json, body: JSON.stringify({ force: true }) })).status, 200);
    await page.goto(`${BASE}/observability/sessions`);
    await hydrated();
  };
  await page.goto(`${BASE}/account`);
  await hydrated();
  const section = page.locator("[data-test=provider-region][data-provider=vibe]");
  await section.waitFor();
  await section.locator("[data-test=account-login-start]").click();
  await section.locator("[data-test=account-login-code]").fill(KEY);
  await section.locator("[data-test=account-login-send]").click();
  await section.locator("[data-test=provider-who]").waitFor();
  const card = page.locator("[data-test=quota-card]");
  const mois = page.locator("[data-test=quota-card-vibe]");
  await read("normal");
  await mois.waitFor();
  assert.match(await mois.innerText(), /mois\s*42 %/);
  await card.filter({ hasText: /5 h\s*12 %.*7 j\s*42 %.*mois\s*42 %/s }).waitFor();   // two reads: the pill is drawn from the first that answers
  await card.click();
  const pop = page.locator("[data-test=quota-pop]");
  await page.locator("[data-test=allowance-pop-month]").waitFor();
  assert.deepEqual(await pop.locator(".quota-pop__name").allTextContents(), ["Claude Code", "Mistral Vibe"]);
  assert.match(await page.locator("[data-test=allowance-pop-seen]").innerText(), /chez Mistral/);
  assert.match(await page.locator("[data-test=account-logout]").innerText(), /Déconnecter Claude Code/);
  await page.keyboard.press("Escape");
  await read("near");
  await page.locator("[data-test=quota-card-vibe][data-tone=warn]").waitFor();
  await read("payg");
  await mois.filter({ hasText: "112 %" }).waitFor();
  await card.click();
  assert.match(await page.locator("[data-test=allowance-pop-month]").innerText(), /au-delà : facturé à l'usage/);
  await page.keyboard.press("Escape");
  await read("full");
  await mois.filter({ hasText: "100 %" }).waitFor();
  assert.equal(await card.getAttribute("data-tone"), "bad");
  await card.click();
  assert.match(await page.locator("[data-test=allowance-pop-closed]").innerText(), /Forfait Mistral du mois atteint/);
  await page.keyboard.press("Escape");
  await read("billed");
  await card.waitFor();
  assert.equal(await mois.count(), 0);
  await card.click();
  assert.match(await page.locator("[data-test=allowance-pop-billed]").innerText(), /Facturée à l'usage : pas de forfait\./);
  await page.keyboard.press("Escape");
  await read("denied");
  assert.equal(await mois.count(), 0);
  await card.click();
  assert.match(await page.locator("[data-test=allowance-pop-denied]").innerText(), /Usage non lisible/);
  await page.locator("[data-test=allowance-pop-account]").click();
  await page.waitForURL(/\/account$/);
  await section.locator("[data-test=account-logout]").click();
  await section.locator("[data-test=account-logout-confirm]").click();
  await section.locator("[data-test=provider-state]", { hasText: "Non connecté" }).waitFor();
});

test("the quota the runs reported is in the header, and in its tab of Observabilité: its gauges, its consumption, the probe", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  const card = page.locator("[data-test=quota-card]");
  await card.waitFor();
  assert.match(await card.innerText(), /5 h\s*12 %.*7 j\s*42 %/s);
  await card.click();
  await page.locator("[data-test=quota-pop-seven_day]").waitFor();
  assert.match(await page.locator("[data-test=quota-pop-who]").innerText(), /@/);
  await page.click("[data-test=quota-pop-link]");
  await page.waitForURL(/\/observability\/quota$/);
  assert.equal(await page.locator("[data-test=tab-Quota]").getAttribute("aria-current"), "page");
  assert.match(await page.locator("[data-test=quota-seven_day]").innerText(), /42 %/);
  // The gateway's pass kept what the runs read. Drawn, not « visible »: the fake runs all read 42 %, a flat line has no height.
  await page.locator("[data-test=quota-history] [data-series=seven_day] :is(polyline, circle)").first().waitFor({ state: "attached" });
  assert.match(await page.locator("[data-test=quota-history-status]").innerText(), /toutes les 5 min/);
  await page.locator("[data-test=quota-history]").getByRole("button", { name: "7 j", exact: true }).click();
  await page.locator("[data-test=quota-history-status]", { hasText: "toutes les 30 min" }).waitFor();
  await page.click("[data-test=quota-measure]");
  await page.locator("[data-test=quota-seen]", { hasText: "par la sonde" }).waitFor();
  await page.goto(`${BASE}/account`);
  assert.match(await page.locator("[data-test=quota-seven_day]").innerText(), /42 %/);
});

test("the cap on the runs at once is set from the Sessions' rail: with one place, a second message is held by CAPACITY, and raising the cap delivers it", EACH, async () => {
  for (let i = 0; i < 150 && (await (await gateway(`/sessions`)).json()).capacity.running; i++) await new Promise((r) => setTimeout(r, 200));
  await page.goto(`${BASE}/observability/sessions`);
  const cap = page.locator("[data-test=ceilings-cap]");
  await cap.waitFor();
  assert.equal((await cap.innerText()).trim(), "4");
  await page.locator("[data-test=ceilings-source]", { hasText: "valeur par défaut" }).waitFor();
  for (const n of [3, 2, 1]) { await page.click("[data-test=ceilings-less]"); await cap.getByText(String(n), { exact: true }).waitFor(); }
  await page.locator("[data-test=ceilings-source]", { hasText: "réglé ici" }).waitFor();
  await page.locator("[data-test=ceilings-less]").waitFor({ state: "attached" });
  assert.equal(await page.locator("[data-test=ceilings-less]").isDisabled(), true, "the minus stops at the bound the gateway gives");
  assert.equal((await (await gateway("/sessions/ceilings")).json()).cap, 1, "the ledger has it");
  const run = heldRun("cap");   // it holds the one place, so the second session's message waits
  const create = (name, text) => gateway("/sessions", { method: "POST", headers: json, body: JSON.stringify({ name, text, start: { cwd: tmp, owner: "director" } }) }).then((r) => r.json());
  assert.equal((await create("plafond-un", `tiens la place ${run.words}`)).outcome, "started");
  const second = await create("plafond-deux", "attends ton tour");
  assert.equal(second.outcome, "held");
  assert.match(second.why, /en attente d.une place/);
  await page.locator("[data-test=capacity]", { hasText: "1 message en attente" }).waitFor();
  await page.click("[data-test=ceilings-more]");
  await cap.getByText("2", { exact: true }).waitFor();
  await page.locator("[data-test=capacity]", { hasText: "0 message en attente" }).waitFor();
  run.release();
  await page.getByRole("button", { name: "Remettre la valeur de l'environnement" }).click();   // the instance's own value again, for the tests that follow
  await page.locator("[data-test=ceilings-source]", { hasText: "valeur par défaut" }).waitFor();
  assert.equal((await cap.innerText()).trim(), "4");
});

test("a budget is set from the Sessions' rail: spent over the ceiling is drawn, a reached budget holds the message and waits for the Director on the instance's page, and « Sans budget » lifts it", EACH, async () => {
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.locator("[data-test=ceilings-budget]").fill("0.01");   // a cent: the fake claude's runs cost 0.03 each, the ones before count too
  await page.selectOption("[data-test=ceilings-period]", "week");
  await page.click("[data-test=ceilings-budget-set]");
  await page.locator("[data-test=ceilings-no-budget]").waitFor();
  await page.locator("[data-test=capacity-budget]", { hasText: "(7 j)" }).waitFor();
  const create = (name, text) => gateway("/sessions", { method: "POST", headers: json, body: JSON.stringify({ name, text, start: { cwd: tmp, owner: "director" } }) }).then((r) => r.json());
  const held = await create("budget-un", "attends le budget");
  assert.equal(held.outcome, "held");
  assert.match(held.why, /budget atteint/);
  await page.locator("[data-test=capacity-budget-held]").waitFor();
  assert.match(await page.locator("[data-test=capacity-budget]").innerText(), /budget \d+,\d\d\s\$US \/ 0,01\s\$US \(7 j\)/);
  await page.goto(`${BASE}/instance`);
  await page.locator("[data-test=attention-budget]", { hasText: "Budget atteint : rien de nouveau ne démarre" }).waitFor();
  await page.goto(`${BASE}/observability/sessions`);
  await page.click("[data-test=ceilings-no-budget]");
  await page.locator("[data-test=capacity-budget]").waitFor({ state: "detached" });
  assert.equal((await (await gateway("/sessions/ceilings")).json()).budget_usd, null);
});

test("a board's capacity is set by the plus and the minus beside its pill: a card put on a full board waits its turn in the rail's line, and starts when a place frees up", EACH, async () => {
  writeFileSync(join(instance, "boards", "capacite.toml"),
    '[board]\nname = "Capacité"\n[[types]]\nid = "work"\nlabel = "Travail"\nhandler = "card-handler"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n');
  for (let i = 0; i < 100 && (await gateway("/boards/capacite")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  await page.goto(`${BASE}/boards/capacite`);
  const text = (t) => page.locator("[data-test=board-capacity-text]", { hasText: t });
  await text("Sans limite").waitFor();
  await page.locator("[data-test=board-awaiting-none]").waitFor();
  assert.equal(await page.locator("[data-test=board-line]").count(), 0);
  await page.click("[data-test=board-capacity-more]");
  await text("0 / 1 actives").waitFor();
  // A card holds a place only while its handler works (ADR 0034): each run is held, to see the place taken, then given.
  const run = heldRun("capacity");
  const put = (title) => gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, brief: run.words, board: "capacite" }) }).then((r) => r.json());
  const first = await put("Première");
  await put("Seconde");
  await text("1 / 1 actives · 1 en file").waitFor();
  await page.locator("[data-test=board-line] li", { hasText: "Seconde" }).waitFor();
  assert.equal(await page.locator("[data-test=board-line] li .num").innerText(), "n° 1");
  assert.equal(await page.locator("[data-test=board-line] h4").innerText(), "Board plein");
  assert.match(await page.locator("[data-test=board-card]", { hasText: "Seconde" }).locator("[data-test=board-card-band]").innerText(), /en file · n° 1/i);
  await gateway(`/cards/${first.id}/archive`, { method: "POST", headers: json, body: "{}" });
  await text("1 / 1 actives").waitFor();
  await page.locator("[data-test=board-awaiting-none]").waitFor();
  await page.locator("[data-test=board-line]").waitFor({ state: "detached" });
  await page.locator("[data-test=board-card]", { hasText: "Seconde" }).locator("[data-test=board-card-band]", { hasText: "En file" }).waitFor({ state: "detached" });   // its cards are another read than its line
  run.release();
});

test("a board is paused from the button beside its pill: a card put on it waits in the rail's line with no session, and starts when it is resumed, its capacity as it was", EACH, async () => {
  writeFileSync(join(instance, "boards", "pause.toml"),
    '[board]\nname = "Pause"\n[[types]]\nid = "work"\nlabel = "Travail"\nhandler = "card-handler"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n');
  for (let i = 0; i < 100 && (await gateway("/boards/pause")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  await page.goto(`${BASE}/boards/pause`);
  const text = (t) => page.locator("[data-test=board-capacity-text]", { hasText: t });
  await text("Sans limite").waitFor();
  await page.click("[data-test=board-capacity-more]");
  await page.click("[data-test=board-capacity-more]");
  await text("0 / 2 actives").waitFor();
  await page.click("[data-test=board-capacity-pause]");
  await text("En pause · 0 / 2 actives").waitFor();
  assert.equal(await page.locator("[data-test=board-capacity-pause]").getAttribute("aria-label"), "Reprendre le board");
  const run = heldRun("pause");
  const card = await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Retenue", brief: run.words, board: "pause" }) }).then((r) => r.json());
  await text("En pause · 0 / 2 actives · 1 en file").waitFor();
  await page.locator("[data-test=board-awaiting-paused]").waitFor();   // what waits for him is not counted on a paused board: it never says « Rien ne vous attend. » then
  assert.equal(await page.locator("[data-test=board-awaiting-none]").count(), 0);
  await page.locator("[data-test=board-line] li", { hasText: "Retenue" }).waitFor();
  assert.equal(await page.locator("[data-test=board-line] li .num").innerText(), "n° 1");
  assert.equal((await gateway(`/cards/${card.id}`).then((r) => r.json())).handler, null);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "board-pause-1-paused-card-in-line.png") });   // for a demo, not a check
  await page.click("[data-test=board-capacity-pause]");
  await text("1 / 2 actives").waitFor();
  await page.locator("[data-test=board-awaiting-none]").waitFor();
  await page.locator("[data-test=board-line]").waitFor({ state: "detached" });
  assert.equal(await page.locator("[data-test=board-capacity-pause]").getAttribute("aria-label"), "Mettre le board en pause");
  run.release();
});

test("a paused board is folded in the sidebar, dimmed and with no pipeline, and its « Reprendre » button resumes it", EACH, async () => {
  await page.goto(`${BASE}/boards/pause`);
  const shot = (name) => process.env.E2E_SHOTS && page.screenshot({ path: join(process.env.E2E_SHOTS, name), clip: { x: 0, y: 0, width: 330, height: 330 } });   // for a demo, not a check
  const entry = page.locator("[data-test=nav-board-pause]");
  await entry.waitFor();
  assert.equal(await page.locator("[data-test=nav-board-pause-resume]").count(), 0);
  await shot("sidebar-pause-1-before-live.png");
  await page.locator("[data-test=board-capacity-text]", { hasText: "actives" }).waitFor();   // the page is read and hydrated (the test above left 2 places)
  await page.click("[data-test=board-capacity-pause]");
  await page.locator("[data-test=board-capacity-text]", { hasText: "En pause" }).waitFor();
  await page.locator(".rail__row[data-paused]").waitFor();
  assert.equal(await page.locator("[data-test=nav-board-pause-hint]").count(), 0);
  assert.equal(await page.locator("[data-test=nav-board-pause-pipeline]").count(), 0);
  assert.equal(await page.locator(".rail__row[data-paused]").count(), 1);
  await shot("sidebar-pause-2-paused-dimmed-folded.png");
  await page.click("[data-test=nav-board-pause-resume]");
  await page.locator("[data-test=nav-board-pause-resume]").waitFor({ state: "detached" });
  assert.equal(await page.locator(".rail__row[data-paused]").count(), 0);
  await page.locator("[data-test=board-capacity-pause][aria-label='Mettre le board en pause']").waitFor();
  await shot("sidebar-pause-3-resumed.png");
});

test("a state's capacity is set from the chip in its column's head: the second card moved to a full state waits there in line, and is told its turn when the first leaves", EACH, async () => {
  writeFileSync(join(instance, "boards", "atterrissage.toml"),
    '[board]\nname = "Atterrissage"\n[[types]]\nid = "work"\nlabel = "Travail"\nhandler = "card-handler"\n[[states]]\nid = "build"\nlabel = "Construction"\n[[states]]\nid = "landing"\nlabel = "Atterrissage"\n[[states]]\nid = "done"\nend = "success"\n');
  for (let i = 0; i < 100 && (await gateway("/boards/atterrissage")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const put = (title) => gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board: "atterrissage" }) }).then((r) => r.json());
  const move = (id, to) => assert.equal(debussy("card", "state", "--id", String(id), "--to", to).status, 0);   // as its handler would
  const first = await put("Première carte");
  const second = await put("Seconde carte");
  await move(first.id, "landing");
  await move(second.id, "landing");
  await page.goto(`${BASE}/boards/atterrissage`);
  await page.locator("[data-test=column-limit-landing]").click();
  const text = (t) => page.locator("[data-test=column-limit-pop] [data-test=column-limit-text]", { hasText: t });
  await text("aucune limite").waitFor();
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "state-capacity-1-before-no-limit.png") });   // for a demo, not a check
  await page.locator("[data-test=column-limit-more]").click();
  await text("1 / 1 places · 1 en file").waitFor();
  await page.locator("[data-test=column-limit-landing] [data-test=column-limit-chip]", { hasText: "1/1 +1" }).waitFor();
  assert.match(await page.locator("[data-test=board-card]", { hasText: "Seconde carte" }).locator("[data-test=board-card-band]").innerText(), /en file · n° 1/i);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "state-capacity-2-second-card-in-line.png") });
  const told = async (id) => (await (await gateway(`/sessions/card-${id}`)).json()).messages.map((m) => m.body).join("\n");
  const toldOf = async (id, re) => { for (let i = 0; i < 100 && !re.test(await told(id)); i++) await new Promise((r) => setTimeout(r, 200)); return told(id); };
  assert.match(await toldOf(second.id, /en file à l'état landing/), /en file à l'état landing/);
  await move(first.id, "done");
  await text(/1 \/ 1 places$/).waitFor();
  assert.match(await toldOf(second.id, /À toi/), /À toi/);
  await page.locator("[data-test=board-card]", { hasText: "Seconde carte" }).locator("[data-test=board-card-band]", { hasText: "En file" }).waitFor({ state: "hidden" });
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "state-capacity-3-its-turn.png") });
});

test("a state is paused from its popover: a card that arrives waits in line, and is told its turn when the pause is lifted", EACH, async () => {
  writeFileSync(join(instance, "boards", "pause.toml"),
    '[board]\nname = "Pause"\n[[types]]\nid = "work"\nlabel = "Travail"\nhandler = "card-handler"\n[[states]]\nid = "build"\nlabel = "Construction"\n[[states]]\nid = "done"\nend = "success"\n');
  for (let i = 0; i < 100 && !(await (await gateway("/boards/pause")).text()).includes("Construction"); i++) await new Promise((r) => setTimeout(r, 200));   // not the board of the test before, under the same name
  const put = (title) => gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board: "pause" }) }).then((r) => r.json());
  assert.equal((await put("Déjà là")).state, "build");
  // The ledger's time is to the second, and a card that entered in the second the state was paused waits as one that came after: the
  // pause comes in the next second, so that this one was there before it.
  await new Promise((r) => setTimeout(r, 1050 - (Date.now() % 1000)));
  await page.goto(`${BASE}/boards/pause`);
  await page.locator("[data-test=column-limit-build]").click();
  await page.locator("[data-test=column-limit-pause]").click();
  await page.locator("[data-test=column-limit-build][data-paused]").waitFor();
  const late = await put("Arrivée en pause");
  const tile = page.locator("[data-test=board-card]", { hasText: "Arrivée en pause" });
  await tile.locator("[data-test=board-card-band]", { hasText: /en file · n° 1/i }).waitFor();
  assert.match(await tile.innerText(), /en pause/i);
  assert.equal(await page.locator("[data-test=board-card]", { hasText: "Déjà là" }).locator("[data-test=board-card-band]", { hasText: /en file/i }).count(), 0);
  const told = async (id) => (await (await gateway(`/sessions/card-${id}`)).json()).messages.map((m) => m.body).join("\n");
  for (let i = 0; i < 100 && !/en file à l'état build/.test(await told(late.id)); i++) await new Promise((r) => setTimeout(r, 200));
  assert.match(await told(late.id), /l'état est en pause/);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "state-pause-1-paused-card-in-line.png") });   // for a demo, not a check
  await page.locator("[data-test=column-limit-pause]").click();
  await tile.locator("[data-test=board-card-band]", { hasText: /en file/i }).waitFor({ state: "hidden" });
  for (let i = 0; i < 100 && !/À toi/.test(await told(late.id)); i++) await new Promise((r) => setTimeout(r, 200));
  assert.match(await told(late.id), /À toi/);
});

test("the floating button puts a card on a board from a page that is none, and says where it went", EACH, async () => {
  await page.goto(`${BASE}/observability/host`);
  if (process.env.E2E_SHOTS) {   // for a demo, not a check: the page as it was, without the button, then as it is
    await page.addStyleTag({ content: ".card-fab { display: none }" });
    await page.screenshot({ path: join(process.env.E2E_SHOTS, "fab-0-before.png") });
    await page.reload();
    await page.locator("[data-test=card-fab]").waitFor();
    await page.screenshot({ path: join(process.env.E2E_SHOTS, "fab-0-after-button.png") });
  }
  await page.click("[data-test=card-fab]");
  const tab = page.locator("[data-test=card-fab-boards]").getByRole("button", { name: /^Auto-amélioration/ });
  assert.equal(await page.locator("[data-test=card-fab-boards] button", { hasText: "sans états" }).count(), 0);
  await tab.click();
  assert.equal(await tab.getAttribute("aria-pressed"), "true");
  await page.fill("[data-test=board-new-card-title]", "Une carte du bouton flottant");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "fab-1-dialog.png") });   // for a demo, not a check
  await page.click("button:has-text('Créer la carte')");
  await page.locator("[data-slot=title]", { hasText: /Carte n° \d+ posée sur Auto-amélioration/ }).waitFor();
  if (process.env.E2E_SHOTS) { await page.waitForTimeout(600); await page.screenshot({ path: join(process.env.E2E_SHOTS, "fab-2-toast.png") }); }
  await page.getByText("Voir", { exact: true }).click();
  await page.waitForURL(/\/cards\/\d+$/);
  await page.locator("[data-test=card-meta]", { hasText: /^n° \d+/ }).waitFor();
  await crumbs().getByText("Auto-amélioration").waitFor();
  await page.keyboard.press("c");
  await page.locator("[data-test=board-new-card-title]").waitFor();
  await page.keyboard.press("Escape");
});

part(4);

test("the tabs of Observabilité stay where they are from one tab to the next, the counts being badges", EACH, async () => {
  const tops = [];
  for (const [path, tab] of [["host", "Machine"], ["cards", "Cartes"], ["quota", "Quota"], ["assignments", "Missions"]]) {
    const res = await page.goto(`${BASE}/observability/${path}`);
    // Where the page is when the tab is not current says why (a door, an error page, another address), which « waiting for » does not.
    await page.locator(`[data-test=tab-${tab}][aria-current=page]`).waitFor().catch(async (cause) => {
      throw new Error(`« ${tab} » is not the current tab: ${page.url()} (HTTP ${res?.status()}) shows « ${(await page.locator("body").innerText()).slice(0, 200).replace(/\s+/g, " ")} »`, { cause });
    });
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `observability-${path}.png`) });   // for a demo, not a check
    tops.push((await page.locator("nav.tabs").boundingBox()).y);
  }
  assert.equal(new Set(tops).size, 1, `the tabs moved: ${tops}`);
});

test("the row of tabs of Observabilité fades where tabs are left to see: at 1120 px the last ones, then the first ones once scrolled; none when all fit", EACH, async () => {
  await page.setViewportSize({ width: 1120, height: 800 });   // the rail open, the badges out: only what asks for attention has one
  await page.goto(`${BASE}/observability/sessions`);
  const row = page.locator("nav.tabs");
  await hydrated();   // the fade is measured by the browser, once the page is its own
  const { scrollWidth, clientWidth } = await row.evaluate((el) => ({ scrollWidth: el.scrollWidth, clientWidth: el.clientWidth }));
  assert.ok(scrollWidth > clientWidth, `the six tabs overflow at 1120 px (${scrollWidth} > ${clientWidth})`);
  assert.equal(await row.getAttribute("data-fade"), "end");
  assert.notEqual(await row.evaluate((el) => getComputedStyle(el).maskImage), "none");
  await row.evaluate((el) => { el.scrollLeft = el.scrollWidth; });
  await page.waitForSelector("nav.tabs[data-fade=start]");
  await page.setViewportSize({ width: 2400, height: 900 });
  await page.waitForSelector("nav.tabs:not([data-fade])");
  assert.equal(await row.evaluate((el) => getComputedStyle(el).maskImage), "none");
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("the images of a demo open in a viewer: a step to the next, zoomed, closed back to the files", EACH, async () => {
  writeFileSync(join(instance, "boards", "demos.toml"), ECRANS.replace('name = "Écrans"', 'name = "Démos"').replace('id = "screens"\nlabel = "Les écrans"\nform = "captures"\naxes = { device = ["mobile", "desktop"] }', 'id = "demo"\nlabel = "La démo"\nform = "file"'));
  for (let i = 0; i < 100 && (await gateway(`/boards/demos`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const r = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une démo à voir", board: "demos" }) });
  const { id } = await r.json();
  const files = [["avant.png", [200, 80, 60]], ["apres.png", [60, 160, 90]]].map(([n, rgb]) => { const f = join(tmp, n); writeFileSync(f, solid(900, 450, rgb)); return f; });
  const deposit = debussy("card", "artifact", "--id", String(id), "--type", "demo", ...files.flatMap((f) => ["--file", f]));
  assert.equal(deposit.status, 0, deposit.stderr);
  await page.goto(`${BASE}/boards/demos/cards/${id}?vue=demo`);
  await page.locator("[data-test=card-image-open]").first().waitFor();
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "viewer-1-the-files.png") });   // for a demo, not a check
  await page.locator("[data-test=card-image-open]").first().click();
  assert.equal(await page.locator("[data-test=viewer-count]").innerText(), "1 / 2");
  assert.match((await page.locator("[data-test=card-viewer] img").getAttribute("src")) ?? "", /\/artifacts\//);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "viewer-2-opened.png") });
  await page.click("[data-test=viewer-next]");
  assert.equal(await page.locator("[data-test=viewer-count]").innerText(), "2 / 2");
  await page.click("[data-test=viewer-zoom-in]");
  assert.equal(await page.locator("[data-test=viewer-zoom-level]").innerText(), "150 %");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "viewer-3-next-zoomed.png") });
  const viewer = page.locator("[data-test=card-viewer]");
  await page.click("[data-test=viewer-full]");
  assert.equal(await viewer.getAttribute("data-full"), "true");
  assert.deepEqual(await viewer.evaluate((el) => { const r = el.getBoundingClientRect(); return [r.width, r.height].map(Math.round); }), await page.evaluate(() => [innerWidth, innerHeight]));
  assert.equal(await page.locator("[data-test=viewer-full]").getAttribute("aria-label"), "Quitter le plein écran (Échap)");
  await page.click("[data-test=viewer-full]");
  assert.equal(await viewer.getAttribute("data-full"), null);
  await page.keyboard.press("ArrowLeft");
  assert.equal(await page.locator("[data-test=viewer-count]").innerText(), "1 / 2");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "viewer-4-back.png") });
  await page.click("[data-test=card-viewer-close]");
  await page.locator("[data-test=card-image-open]").first().waitFor();
});

test("a card seen again after its handler deposited meanwhile is read afresh: the Director's verdict on what the page shows goes through", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte vue de nouveau", board: "livraison" }) })).json();
  const demo = join(tmp, "demo-revue.png");
  writeFileSync(demo, PIXEL);
  await page.goto(`${BASE}/boards/livraison/cards/${id}`);
  await hydrated();
  await page.locator("[data-test=card-state]").waitFor({ state: "attached" });
  assert.equal(await page.locator("[data-test=card-option-validation-ok]").count(), 0, "nothing awaited yet");
  const before = errors.length;
  await page.evaluate(() => window.useNuxtApp().$router.push("/observability/sessions"));
  await page.waitForURL((u) => u.pathname === "/observability/sessions");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo).status, 0);   // its handler deposits while the Director is away
  await page.goBack();   // the page seen again: the card's own read is never drawn from the answer kept of the page left (ADR 0102's `seen` is fixed on it)
  await page.waitForURL((u) => u.pathname.endsWith(`/cards/${id}`));
  await page.locator("[data-test=card-option-validation-ok]").waitFor();
  await page.click("[data-test=card-option-validation-ok]");
  let decisions = [];
  for (let i = 0; i < 600 && !decisions.length; i++) {
    decisions = (await (await gateway(`/cards/${id}`)).json()).decisions ?? [];
    if (!decisions.length) await new Promise((r) => setTimeout(r, 100));
  }
  assert.equal(decisions.at(-1)?.option, "ok", "decided at once");
  assert.equal(await page.locator("[data-test=card-stale]").count(), 0, "no refusal STALE: what the page showed is what the Director read");
  assert.deepEqual(errors.slice(before), []);
});

test("the version shown takes the window's height: its body alone scrolls from 700 px tall and 901 wide; under it the page does, and the Échange stays as it was", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une note longue à valider", board: "livraison" }) })).json();
  const note = join(tmp, "longue.md");
  writeFileSync(note, "# Une note longue\n\n" + Array.from({ length: 120 }, (_, i) => `Le paragraphe ${i + 1} de la note, assez long pour que le texte dépasse la hauteur de la fenêtre.`).join("\n\n"));
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", note).status, 0);
  const before = errors.length;
  const open = async (width, height, vue) => {
    await page.setViewportSize({ width, height });
    await page.goto(`${BASE}/boards/livraison/cards/${id}?vue=${vue}`);
    await hydrated();
    await page.locator("[data-test=card-decisions]").waitFor();
    if (vue === "demo") await page.locator(".source__table").waitFor();   // the text is read after the card
  };
  // The scrolling elements of the card's panel: those taller than their box and set to scroll, vertically (the rail beside it is another column).
  const scrollers = () => page.evaluate(() => [...document.querySelectorAll(".card-panel *")].filter((el) => {
    const o = getComputedStyle(el).overflowY;
    return (o === "auto" || o === "scroll") && el.scrollHeight > el.clientHeight + 1;
  }).map((el) => el.dataset.test ?? el.className));
  await open(1280, 900, "demo");
  const tall = await page.evaluate(() => ({ page: document.scrollingElement.scrollHeight - innerHeight, gap: document.querySelector(".card-foot").getBoundingClientRect().top - document.querySelector(".card-version-stage").getBoundingClientRect().bottom }));
  assert.ok(tall.page <= 0, `1280x900: the page does not scroll (${tall.page}px over)`);
  assert.ok(tall.gap >= 0 && tall.gap <= 16, `1280x900: the stage ends ${tall.gap}px above the foot`);
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".source__table")).maxHeight), "none", "no frame of 480 px in the stage");
  const body = await page.evaluate(() => { const f = document.querySelector(".card-version__files"); return f.scrollHeight > f.clientHeight + 1; });
  assert.ok(body, "the long note scrolls in the body");
  assert.deepEqual(await scrollers(), ["card-version__files"], "the body of the stage is the only scroller");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "version-1280x900.png") });   // for a demo, not a check
  await open(1280, 650, "demo");
  const short = await page.evaluate(() => ({
    scrolls: document.scrollingElement.scrollHeight > innerHeight + 1,
    own: getComputedStyle(document.querySelector(".card-version__files")).overflowY, doc: (() => { const t = document.querySelector(".source__table"); return t.scrollHeight > t.clientHeight + 1 ? "scrolls" : "visible"; })(),   // no scroll of its own: it grows with its text (its overflow-x makes its overflow-y compute to auto)
    foot: document.querySelector(".card-foot").getBoundingClientRect().bottom - innerHeight,
  }));
  assert.ok(short.scrolls, "1280x650: the page scrolls");
  assert.equal(short.doc, "visible", "1280x650: the text has no scroll of its own");
  assert.ok(Math.abs(short.foot) <= 14, `1280x650: the foot sticks to the bottom (${short.foot}px)`);
  await open(390, 844, "demo");
  assert.ok(await page.evaluate(() => document.scrollingElement.scrollHeight > innerHeight + 1), "390x844: the page scrolls");
  assert.equal(await page.evaluate(() => { const t = document.querySelector(".source__table"); return t.scrollHeight > t.clientHeight + 1 ? "scrolls" : "visible"; }), "visible");
  // The Échange: its thread alone scrolls from 700 px tall, on 1440x900 and on the limit, 1280x700; nothing moves the page.
  for (const [width, height] of [[1440, 900], [1280, 700]]) {
    await open(width, height, "echange");
    assert.ok(await page.evaluate(() => document.scrollingElement.scrollHeight <= innerHeight), `${width}x${height}: the Échange does not scroll the page`);
    assert.equal(await page.evaluate(() => document.querySelector(".card-split").dataset.talk), "true");
  }
  await page.setViewportSize({ width: 1200, height: 800 });
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("the page is filled on every tab: the piece is never squeezed nor covered by the verdict band, folded, unfolded or with the consequences open", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une pièce à ne pas couvrir", board: "livraison" }) })).json();
  const note = join(tmp, "couverte.md");
  writeFileSync(note, "# Une note\n\n" + Array.from({ length: 120 }, (_, i) => `Le paragraphe ${i + 1} de la note, assez long pour que le texte dépasse la hauteur de la fenêtre.`).join("\n\n"));
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", note).status, 0);
  const before = errors.length;
  const geometry = () => page.evaluate(() => {
    const box = (q) => { const r = document.querySelector(q).getBoundingClientRect(); return { top: r.top, bottom: r.bottom, height: r.height }; };
    return { page: document.querySelector(".page").getBoundingClientRect().height, win: innerHeight, scroll: document.scrollingElement.scrollHeight - innerHeight, panel: box("[data-test=card-panel]"), band: box("[data-test=card-decisions]"), panelScroll: document.querySelector("[data-test=card-panel]").scrollTop };
  });
  const bar = async (open) => {
    await page.evaluate((want) => { const el = document.querySelector("[data-test=card-decisions]"); if ((el.dataset.open === "true") !== want) el.querySelector(".card-decision__title").click(); }, open);
    await atRest();   // the fold's transition
  };
  for (const [width, height] of [[1440, 900], [1100, 800]]) {
    for (const vue of ["demo", "journal", "timeline"]) {
      const at = `${width}x${height} ${vue}`;
      await page.setViewportSize({ width, height });
      await page.goto(`${BASE}/boards/livraison/cards/${id}?vue=${vue}`);
      await hydrated();
      await page.locator("[data-test=card-decisions]").waitFor();
      await bar(false);
      const rest = await geometry();
      assert.ok(Math.abs(rest.page + 52 - rest.win) <= 1 || Math.abs(rest.page - (rest.win - 52)) <= 1, `${at}: the page is the window's height less the bar (${rest.page})`);
      assert.equal(rest.scroll, 0, `${at}: the window does not scroll`);
      assert.ok(rest.band.height <= 56, `${at}: the folded band is at most 56 px (${rest.band.height})`);
      assert.ok(rest.panel.bottom <= rest.band.top + 0.5, `${at}: the piece ends above the band`);
      await page.evaluate(() => { const p = document.querySelector("[data-test=card-panel]"); p.scrollTop = 40; });
      await bar(true);
      const open = await geometry();
      assert.ok(open.band.height <= 150, `${at}: the unfolded band is at most 150 px (${open.band.height})`);
      assert.ok(open.panel.bottom <= open.band.top + 0.5, `${at}: unfolded, the piece ends above the band`);
      assert.equal(open.panel.top, rest.panel.top, `${at}: the top of the piece stays`);
      assert.equal(open.scroll, 0, `${at}: unfolded, the window does not scroll`);
      if (width === 1100) assert.ok(open.panel.height >= 450, `${at}: unfolded, the piece keeps 450 px (${open.panel.height})`);
      await bar(false);
      const back = await geometry();
      assert.ok(Math.abs(back.panel.height - rest.panel.height) <= 1, `${at}: folded again, the piece gets its resting height (${back.panel.height} against ${rest.panel.height})`);
    }
  }
  await page.setViewportSize({ width: 1200, height: 650 });
  await page.goto(`${BASE}/boards/livraison/cards/${id}?vue=demo`);
  await hydrated();
  await page.locator("[data-test=card-decisions]").waitFor();
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".card-foot")).position), "sticky", "1200x650: the foot sticks");
  await page.setViewportSize({ width: 1200, height: 800 });
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

// A page a session wrote: it tries what a hostile one would, and writes what happened in its body.
const SNOOP = `<!doctype html><meta charset="utf-8"><body><p id="out">…</p><script>
  const out = [];
  const tried = (what, run) => { try { const v = run(); out.push(what + " : " + v); } catch (e) { out.push(what + " : refusé (" + e.name + ")"); } };
  tried("cookie", () => document.cookie || "vide");
  tried("storage", () => localStorage.length);
  fetch("/api/cards").then(() => out.push("gateway : lue"), () => out.push("gateway : bloquée")).then(() => { document.getElementById("out").textContent = out.join(" | "); });
</script>`;

// What the browser says of what is blocked, the only errors these pages may cause: a request (the frame's fetch), a script (a file that may run none).
const BLOCKED = /Content Security Policy|Blocked script execution/;
const blocked = (before) => errors.splice(before).forEach((e) => assert.match(e, BLOCKED));
async function prototypeCard(title) {
  writeFileSync(join(instance, "boards", "proto.toml"),
    '[board]\nname = "Proto"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[types]]\nid = "idee"\nlabel = "Idée"\n'
    + '[[types.artifacts]]\nid = "maquette"\nlabel = "La maquette"\nform = "prototype"\n[[types.artifacts]]\nid = "notes"\nlabel = "Les notes"\n'
    + '[[types.artifacts]]\nid = "questions"\nlabel = "Questions"\nform = "questionnaire"\n[[types.journal]]\nid = "prototype-answer"\nlabel = "Retour"\nby = "director"\n');
  for (let i = 0; i < 100 && (await gateway(`/boards/proto`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title, board: "proto" }) })).json();
  const snoop = join(tmp, `snoop-${id}.html`);
  writeFileSync(snoop, SNOOP);
  const deposit = debussy("card", "artifact", "--id", String(id), "--type", "maquette", "--file", snoop);
  assert.equal(deposit.status, 0, deposit.stderr);
  return id;
}

test("a prototype is played in a frame with no origin: it reads neither the cookie, nor the storage, nor the gateway", EACH, async () => {
  const id = await prototypeCard("Un prototype à jouer");
  const before = errors.length;
  await page.goto(`${BASE}/boards/proto/cards/${id}?vue=maquette`);
  const frame = page.frameLocator("[data-test=card-prototype]");
  await frame.locator("#out").filter({ hasText: "gateway" }).waitFor();
  const said = await frame.locator("#out").innerText();
  assert.match(said, /cookie : refusé \(SecurityError\)/);
  assert.match(said, /storage : refusé \(SecurityError\)/);
  assert.match(said, /gateway : bloquée/);
  assert.equal(await page.locator("[data-test=card-prototype]").getAttribute("sandbox"), "allow-scripts");
  blocked(before);
});

test("opened alone, the address of an artifact runs no script in the console's origin: a prototype in an opaque origin, any other file not at all", EACH, async () => {
  const id = await prototypeCard("Un prototype ouvert seul");
  const note = join(tmp, "note.html");
  writeFileSync(note, '<!doctype html><meta charset="utf-8"><title>vide</title><script>document.title = "a couru"</script>');
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", note).status, 0);
  const { artifacts } = await (await gateway(`/cards/${id}`)).json();
  const at = (type) => `${BASE}/api/cards/${id}/artifacts/${artifacts.find((a) => a.type === type).id}`;
  const before = errors.length;
  await page.goto(at("maquette"));
  await page.locator("#out").filter({ hasText: "gateway" }).waitFor();
  assert.match(await page.locator("#out").innerText(), /cookie : refusé \(SecurityError\)/);
  await page.goto(at("notes"));
  assert.equal(await page.title(), "vide");
  blocked(before);
});

test("the source of a .py artifact is drawn in colour, and the browser hydrates onto what the server drew", EACH, async () => {
  const id = await prototypeCard("Une source Python à lire");
  const source = join(tmp, "x.py");
  writeFileSync(source, "def f(x):\n    return x  # tel quel\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", source).status, 0);
  const before = errors.length;
  await page.goto(`${BASE}/boards/proto/cards/${id}/artifacts/notes/1`);
  await hydrated();
  const keyword = page.locator("[data-view=source] [data-tok=keyword]");
  await keyword.first().waitFor();
  assert.match(await keyword.first().innerText(), /^def$/);
  await page.reload();   // the server draws the same tokens as the browser: no hydration mismatch
  await hydrated();
  await keyword.first().waitFor();
  assert.deepEqual(errors.splice(before).filter((m) => /hydrat|mismatch/i.test(m)), []);
});

// An SVG that tries what a hostile one would: its handler, its script, and a request out. Drawn as an image, none of it runs or leaves.
const PIEGE = `<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20" onload="fetch('/api/svg-a-couru')">
  <script>fetch('/api/svg-a-couru')</script>
  <image href="https://diagramme.invalid/x.png" width="10" height="10"/>
  <rect width="40" height="20" fill="teal"/>
</svg>`;

test("a trapped SVG is drawn in the tab, the viewer and the page of its artifact, and opened alone: no script runs, no request leaves", EACH, async () => {
  const id = await prototypeCard("Un SVG piégé");
  const piege = join(tmp, "piege.svg");
  writeFileSync(piege, PIEGE);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", piege).status, 0);
  const { artifacts } = await (await gateway(`/cards/${id}`)).json();
  const raw = `${BASE}/api/cards/${id}/artifacts/${artifacts.find((a) => a.type === "notes").id}`;
  const before = errors.length;
  // A request the CSP refuses is still announced by the browser, then fails: what must not happen is one that is answered.
  const asked = [], left = [];
  const trap = (req) => /svg-a-couru|diagramme\.invalid/.test(req.url());
  const spy = (req) => { if (trap(req)) asked.push(req); };
  const answered = (res) => { if (trap(res.request())) left.push(res.url()); };
  page.on("request", spy);
  page.on("response", answered);
  const drawn = (selector) => page.locator(selector).evaluate((img) => img.complete && img.naturalWidth > 0);
  try {
    await page.goto(`${BASE}/boards/proto/cards/${id}?vue=notes`);
    await page.locator("[data-test=card-versions] img[alt='piege.svg']").waitFor();
    assert.ok(await page.waitForFunction(() => { const i = document.querySelector("[data-test=card-versions] img[alt='piege.svg']"); return i?.complete && i.naturalWidth > 0; }), "the thumbnail is drawn");
    await page.click("[data-test=card-image-open]");
    await page.locator("[data-test=card-viewer] img[alt='piege.svg']").waitFor();
    await page.waitForFunction(() => { const i = document.querySelector("[data-test=card-viewer] img"); return i?.complete && i.naturalWidth > 0; });
    assert.ok(await drawn("[data-test=card-viewer] img"), "the viewer draws it");
    await page.goto(`${BASE}/boards/proto/cards/${id}/artifacts/notes/1`);
    await page.locator("[data-test=artifact-page] img[alt='piege.svg']").waitFor();
    await page.waitForFunction(() => { const i = document.querySelector("[data-test=artifact-page] img"); return i?.complete && i.naturalWidth > 0; });
    assert.ok(await drawn("[data-test=artifact-page] img"), "its page draws it");
    await page.goto(raw);
    await page.waitForLoadState("load");
    assert.equal(await page.evaluate(() => document.documentElement.localName), "svg");
    await page.waitForTimeout(500);   // a script that ran would have asked by now
  } finally { page.off("request", spy); page.off("response", answered); }
  assert.deepEqual(left, [], "no request to svg-a-couru nor diagramme.invalid was answered");
  for (const req of asked) assert.match(req.failure()?.errorText ?? "", /csp/i, `${req.url()} was stopped by the CSP`);
  assert.ok(!asked.some((r) => /svg-a-couru/.test(r.url())), "the script and the handler never ran");
  blocked(before);
});

test("a text artifact opens on a page of its own, from its version's button or by its address, and u leads back to its tab", EACH, async () => {
  const id = await prototypeCard("Une note à lire en pleine page");
  const note = join(tmp, "lecture.md");
  writeFileSync(note, "# Une note\n\nLe corps de la note.");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", note).status, 0);
  const before = errors.length;
  await page.goto(`${BASE}/boards/proto/cards/${id}?vue=notes`);
  await page.locator("[data-test=card-version-1]").waitFor();
  await page.click("[data-test=card-version-open-1]");
  await page.waitForURL(`**/cards/${id}/artifacts/notes/1`);
  await page.locator("[data-test=artifact-page]", { hasText: "Le corps de la note." }).waitFor();
  await page.keyboard.press("u");
  await page.waitForURL(`**/cards/${id}?vue=notes`);
  await page.locator("[data-test=card-version-1]").waitFor();
  await page.goto(`${BASE}/cards/${id}/artifacts/notes/1`);
  await page.waitForURL(`**/cards/${id}/artifacts/notes/1`);
  await page.locator("[data-test=artifact-page]", { hasText: "Le corps de la note." }).waitFor();
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("a type with two versions shows one at a time: a chip chooses it, the address keeps it, and another tab comes back to the newest", EACH, async () => {
  const id = await prototypeCard("Deux versions d'une note");
  for (const [i, text] of ["Premier jet.", "Second jet."].entries()) {
    const note = join(tmp, `deux-${i}.md`);
    writeFileSync(note, `# Note\n\n${text}`);
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", note).status, 0);
  }
  const before = errors.length;
  await page.goto(`${BASE}/boards/proto/cards/${id}?vue=notes`);
  await page.locator("[data-test=card-versions] .md", { hasText: "Second jet." }).waitFor();
  assert.equal(await page.locator("[data-test=card-version-tab-2]").getAttribute("aria-selected"), "true");
  assert.equal(await page.locator("details.card-version").count(), 0);
  await page.click("[data-test=card-version-tab-1]");
  await page.locator("[data-test=card-versions] .md", { hasText: "Premier jet." }).waitFor();
  await page.waitForURL(/[?&]v=1/);
  await page.reload();
  await page.locator("[data-test=card-versions] .md", { hasText: "Premier jet." }).waitFor();
  await goTab("journal");
  await openPiece("notes");
  await page.locator("[data-test=card-versions] .md", { hasText: "Second jet." }).waitFor();
  assert.ok(!page.url().includes("v="));
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("the page of an artifact is one line of header (the version's tools, the title kept for the page's name) and under it the row of the versions alone, then the document", EACH, async () => {
  const id = await prototypeCard("Une note en deux versions, en pleine page");
  for (const [i, text] of ["Premier jet.", "Second jet."].entries()) {
    const note = join(tmp, `ligne-${i}.md`);
    writeFileSync(note, `# Note\n\n${text}`);
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", note).status, 0);
  }
  const before = errors.length;
  await page.setViewportSize({ width: 1440, height: 900 });
  try {
    await page.goto(`${BASE}/boards/proto/cards/${id}/artifacts/notes/1`);
    await page.locator("[data-test=artifact-page] .md", { hasText: "Premier jet." }).waitFor();
    const head = await page.locator(".page-head").boundingBox();
    assert.deepEqual([head.y, head.height], [52, 56], "the header is the compact line, against the bar");
    const info = page.locator(".page-head [data-test=artifact-info]");
    assert.ok((await info.boundingBox()).height < 56, "ⓘ is on the line");
    await info.click();
    assert.match(await page.locator("[data-test=artifact-info-panel]").innerText(), /\d\d:\d\d[\s\S]*ligne-0\.md/, "ⓘ says who, when and the file");
    await page.keyboard.press("Escape");
    const title = page.locator("h1.page-title");
    assert.match(await title.textContent(), /version 1/);
    assert.ok((await title.boundingBox()).width <= 1, "and is out of sight");
    // The versions have their row on the page too (UX 41); the tools beside them on the card's tab are in the header's line here.
    assert.equal(await page.locator("[data-test=artifact-tools] [data-test=card-version-row]:visible").count(), 1, "the versions are on the page");
    assert.equal(await page.locator("[data-test=artifact-tools] [data-test=artifact-views]:visible").count(), 0, "and nothing the header says is said again");
    assert.equal(await page.locator("[data-test=artifact-older]:visible").count(), 1);
    const doc = await page.locator("[data-test=artifact-page] .md").first().boundingBox();
    assert.ok(doc.y <= 230, `the document begins ${doc.y}px from the top`);   // 180 before the text's own head, then the sheet's 28 px of padding
    await page.click(".page-head [data-test=artifact-latest]");
    await page.waitForURL(`**/cards/${id}/artifacts/notes/2`);
    await page.locator("[data-test=artifact-page] .md", { hasText: "Second jet." }).waitFor();
    assert.equal(await page.locator("[data-test=artifact-older]").count(), 0);
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

// What the same test read on the base (`next` at ef7963548, in a throwaway worktree), on a 1440×900 window, the page not scrolled: the first file of the shown version on the tab, the document on the page of the artifact.
const BEFORE = { tab: 431.75, page: 210.59375 };
const AFTER_TAB = 220, AFTER_PAGE = 204, AT_LEAST_LESS = 180;   // the head of a text's table sits above its first block; on the page, the row of its versions too (UX 41): 146 with one version

async function measuredCard(issue, title) {
  writeFileSync(join(instance, "boards", "mesure.toml"),
    '[board]\nname = "Mesure"\n[[states]]\nid = "review"\nlabel = "En revue"\n[[states]]\nid = "delivered"\nlabel = "Livrée"\nwhen = { decision = "validation" }\n'
    + '[[types]]\nid = "autre"\nlabel = "Autre"\nhandler = "card-handler"\n[[types.artifacts]]\nid = "pieces"\nlabel = "Pièces"\n'
    + '[[types.decisions]]\nid = "validation"\nlabel = "Validation"\non = ["pieces"]\noptions = [{ id = "ok", label = "Validé", green = true }]\n'
    + '[[types]]\nid = "idee"\nlabel = "Idée"\n[[types.artifacts]]\nid = "notes"\nlabel = "Les notes"\n');
  for (let i = 0; i < 100 && (await gateway(`/boards/mesure`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const set = await gateway("/boards/mesure/groups", { method: "PUT", headers: json, body: JSON.stringify({ id: "back", assignee: "" }) });
  assert.equal(set.status, 200);
  const arm = () => gateway("/cards/arm", { method: "POST", headers: json, body: JSON.stringify({ board: "mesure", group: "back", issue, type: "idee" }) });
  let armed = await arm();
  const held = armed.status === 409 ? (await armed.clone().text()).match(/déjà sa carte : (\d+)/)?.[1] : undefined;   // an earlier test's card holds the issue: it is archived, the issue is free
  if (held) {
    assert.equal((await gateway(`/cards/${held}/archive`, { method: "POST", headers: json, body: "{}" })).status, 200);
    armed = await arm();
  }
  assert.equal(armed.status, 201, await armed.clone().text());
  const { id } = await armed.json();
  for (let v = 1; v <= 3; v++) {
    const note = join(tmp, `mesure-${id}-${v}.md`);
    writeFileSync(note, `# ${title}\n\nVersion ${v} de la note.\n\n${"Un paragraphe de la note. ".repeat(20)}`);
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", note).status, 0);
  }
  return id;
}

test("measure: at 1440×900 the document of a file tab begins at 220 px at most, and that of the page of the artifact at 204 px, under the row of its versions, with no scroll", EACH, async () => {
  const id = await measuredCard(7, "Une carte à mesurer");
  const before = errors.length;
  await page.setViewportSize({ width: 1440, height: 900 });
  try {
    // The top of a box, once the page is hydrated: it has no box (null) for a moment while hydration draws it again.
    const topOf = async (selector) => {
      await hydrated();
      for (let i = 0; i < 600; i++) {
        await page.evaluate(() => scrollTo(0, 0));
        const box = await page.locator(selector).first().boundingBox();
        if (box) return box.y;
        await page.waitForTimeout(100);
      }
      throw new Error(`${selector} has no box`);
    };
    await page.goto(`${BASE}/boards/mesure/cards/${id}?vue=notes`);
    await page.locator("[data-test=card-version-3] .card-file").waitFor();
    const tab = await topOf("[data-test=card-version-3] .card-file");
    await page.goto(`${BASE}/boards/mesure/cards/${id}/artifacts/notes/3`);
    await page.locator("[data-test=artifact-page] .md").first().waitFor();
    const full = await topOf("[data-test=artifact-page] .md");
    if (process.env.E2E_MEASURE) console.log(`MEASURE ${JSON.stringify({ tab, page: full })}`);
    assert.ok(tab <= AFTER_TAB, `the document of the tab begins ${tab}px from the top, not ${AFTER_TAB} at most`);
    assert.ok(BEFORE.tab - tab >= AT_LEAST_LESS, `the tab gained ${BEFORE.tab - tab}px on ${BEFORE.tab}, not ${AT_LEAST_LESS} at least`);
    assert.ok(full <= AFTER_PAGE, `the document of the page begins ${full}px from the top, not ${AFTER_PAGE} at most`);
  } finally {
    await gateway(`/cards/${id}/archive`, { method: "POST", headers: json, body: "{}" });
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("measure: the header is a line of 56 px at the bar on every tab, at rest and scrolled, and nothing it said is lost, nor said twice", EACH, async () => {
  const id = await measuredCard(12, "Une carte au complet");
  const other = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une autre à décider", board: "mesure" }) });
  const piece = join(tmp, "mesure-piece.md");
  writeFileSync(piece, "# Une pièce\n");
  assert.equal(debussy("card", "artifact", "--id", String((await other.json()).id), "--type", "pieces", "--file", piece).status, 0);
  for (let i = 0; i < 300 && !JSON.parse(debussy("card", "awaiting", "--json").stdout).cards.length; i++) await new Promise((r) => setTimeout(r, 200));
  const before = errors.length;
  await page.setViewportSize({ width: 1440, height: 900 });
  try {
    await page.goto(`${BASE}/boards/mesure/cards/${id}?vue=notes`);
    await page.locator("[data-test=card-version-3] .card-file").waitFor();
    const head = page.locator(".page-head");
    const meta = await head.locator("[data-test=card-meta]").innerText();
    assert.match(meta, new RegExp(`n° ${id}`));
    assert.match(meta, /Idée/);
    assert.doesNotMatch(meta, /board|créée par/i);
    assert.equal(await head.locator("[data-test=card-issue]").getAttribute("href"), "https://github.com/acme/demo/issues/12");
    await head.locator("[data-test=card-awaiting]").waitFor();
    for (const q of ["card-state", "card-pause", "card-awaiting"]) assert.ok(await head.locator(`[data-test=${q}]`).isVisible(), `${q} is not in the header`);
    assert.equal(await page.locator("h2", { hasText: "Les notes" }).count(), 0);
    const above = await page.evaluate(() => {
      const panel = document.querySelector("[data-test=card-panel]"), file = panel.querySelector(".card-file");
      return panel.innerText.replace(file.innerText, "");
    });
    assert.equal((above.match(/\bv3\b/g) ?? []).length, 1, `v3 is said ${(above.match(/\bv3\b/g) ?? []).length} times: ${above}`);
    assert.doesNotMatch(above, /Version 3\b/);
    assert.equal(await page.locator("[data-test=card-meta]", { hasText: /board/ }).count(), 0);
    await openFold("Description");
    assert.match(await page.locator("[data-test=card-brief]").innerText(), /Une page qui liste les issues\./);
    assert.equal(await head.locator("[data-test=card-brief-toggle]").count(), 0);
    await openFold("Réglages");
    assert.match(await page.locator("[data-test=card-facts]").innerText(), /Créée par/);
    await openFold("Métriques");
    assert.equal(await page.locator("[data-test=card-rail-metrics] [data-test=rail-metrics]").count(), 0, "the rail keeps what is out or sums up, not the counts");
    await page.click("[data-test=card-rail-metrics] [data-test=figures-open]");
    const metrics = await page.locator("[data-test=rail-metrics]").innerText();
    for (const label of ["Runs", "Sessions", "Interventions du Directeur"]) assert.ok(metrics.includes(label), `${label} is not in the metrics`);
    assert.equal(await page.locator("[data-test=card-totals]").count(), 0);
    for (const tab of ["talk", "notes", "diff", "journal", "timeline"]) {
      if (tab === "talk") await page.goto(`${BASE}/cards/${id}?vue=echange`);
      else if (tab === "diff") await page.goto(`${BASE}/cards/${id}?vue=diff`);
      else if (tab === "notes") await openPiece(tab);
      else await goTab(tab);
      await page.locator("[data-test=card-panel]").waitFor();
      for (const scroll of [0, 400]) {
        await page.evaluate((y) => scrollTo(0, y), scroll);
        const at = await page.evaluate(() => { const r = document.querySelector(".page-head").getBoundingClientRect(); return [r.top, r.height]; });
        assert.deepEqual(at, [52, 56], `${tab}, scrolled ${scroll}: the header is at ${at[0]}, ${at[1]} px tall`);
      }
    }
    await page.goto(`${BASE}/cards/${id}?vue=echange`);
    await page.locator(".card-split[data-talk]").waitFor();
    await page.evaluate(() => scrollTo(0, 0));
    const at = await page.evaluate(() => {
      const box = (q) => document.querySelector(q)?.getBoundingClientRect();
      return { headBottom: box(".page-head").bottom, courseTop: box(".card-course").top, metaBottom: box("[data-test=card-meta]").bottom };
    });
    assert.ok(at.courseTop >= at.headBottom && at.courseTop - at.headBottom <= 24, `the frieze is ${at.courseTop - at.headBottom} px under the header`);
    assert.ok(at.metaBottom <= at.headBottom, "the meta is in the header, not under the title");
    for (const q of ["card-totals"]) assert.equal(await page.locator(`[data-test=${q}]`).count(), 0, `${q} is on the talk`);
    assert.equal(await page.locator(".card-panel__head :is(h2, small):visible").count(), 0, "the panel names itself over the talk: its bar is the one");
    assert.equal((await gateway(`/cards/${id}/archive`, { method: "POST", headers: json, body: "{}" })).status, 200);
    await page.goto(`${BASE}/cards/${id}?vue=notes`);
    assert.ok(await page.locator(".page-head [data-test=card-archived]").isVisible());
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("the page of a Markdown artifact has a Sommaire: an address with a section opens on it once the text is there, a click in the Sommaire leads to another, and Back leaves the page", EACH, async () => {
  const id = await prototypeCard("Un cadrage à parcourir");
  const filler = (n) => Array.from({ length: 40 }, (_, i) => `Paragraphe ${n}-${i} de remplissage pour que la page défile.`).join("\n\n");
  const doc = join(tmp, "cadrage.md");
  writeFileSync(doc, ["# Cadrage", "## Problème", filler(1), "## Solution proposée", filler(2), "### Détail", filler(3), "## Périmètre", filler(4)].join("\n\n"));
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "notes", "--file", doc).status, 0);
  const before = errors.length;
  await page.emulateMedia({ reducedMotion: "reduce" });   // an instant scroll: the heading is in place at once
  await page.goto(`${BASE}/boards/proto/cards/${id}?vue=notes`);
  await page.locator("[data-test=card-version-1]").waitFor();
  await page.goto(`${BASE}/boards/proto/cards/${id}/artifacts/notes/1#md-perimetre`);
  await unfoldRail();   // the rail's state is remembered from a test to the next
  const outline = page.locator("[data-test=outline]");
  await outline.waitFor();
  const placed = async (section) => {
    await page.waitForFunction((sel) => {
      const h = document.querySelector(sel);
      if (!h) return false;
      // From 700 px tall the page is the window's height and its text scrolls inside it, under the header: the line is the scroller's top; else the document's, under its scroll padding.
      let sc = document.documentElement;
      for (let n = h.parentElement; n; n = n.parentElement) { const o = getComputedStyle(n).overflowY; if ((o === "auto" || o === "scroll") && n.scrollHeight > n.clientHeight) { sc = n; break; } }
      const pad = parseFloat(getComputedStyle(sc).scrollPaddingTop) || 0;
      const line = sc === document.documentElement ? pad : sc.getBoundingClientRect().top + pad;
      if (!h || Math.abs(h.getBoundingClientRect().top - line) > 2) return false;
      const r = h.getBoundingClientRect();
      return h.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2));
    }, `#${section}`);
  };
  const current = async (label) => assert.equal(await outline.locator("[aria-current=location]").innerText(), label);
  await placed("md-perimetre");
  await page.waitForFunction(() => document.querySelector("[data-test=outline] [aria-current=location]")?.textContent === "Périmètre");
  let directors = 0;
  const counted = (r) => { if (r.url().includes("/api/director")) directors++; };
  page.on("request", counted);
  await outline.getByRole("link", { name: "Solution proposée" }).click();
  await page.waitForURL("**/artifacts/notes/1#md-solution-proposee");
  await placed("md-solution-proposee");
  assert.equal(await page.evaluate(() => document.activeElement?.id), "md-solution-proposee");
  await page.waitForFunction(() => document.querySelector("[data-test=outline] [aria-current=location]")?.textContent === "Solution proposée");
  await current("Solution proposée");
  page.off("request", counted);
  assert.equal(directors, 0, "a click in the Sommaire asked the gateway for the session again");
  await page.goBack();
  await page.waitForURL(`**/cards/${id}?vue=notes`);
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("what a prototype proposes is written only when the Director sends it: a choice answers its questionnaire, a note is a line of the journal; what the page did not ask for is ignored", EACH, async () => {
  const id = await prototypeCard("Un prototype à trois variantes");
  const questions = join(tmp, "variantes.toml");
  writeFileSync(questions, '[[questions]]\nid = "variante"\ntext = "Quelle variante ?"\ncontext = "Ce qui est demandé, et ce qui change selon l option."\noptions = [{ id = "a", label = "A" }, { id = "b", label = "B" }, { id = "c", label = "C" }]\n');
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "questions", "--file", questions).status, 0);
  const detail = async () => (await gateway(`/cards/${id}`)).json();
  const line = (await detail()).artifacts.find((a) => a.type === "questions").id;
  const say = (m) => `parent.postMessage(${JSON.stringify(m)}, "*")`;
  const choice = (option, more = {}) => ({ type: "choice", artifact: line, question: "variante", option, ...more });
  const variants = join(tmp, `variantes-${id}.html`);
  writeFileSync(variants, `<!doctype html><meta charset="utf-8"><body>
    ${["a", "b", "c"].map((o) => `<button id="${o}" onclick='${say(choice(o, o === "b" ? { note: "Plus claire" } : {}))}'>${o}</button>`).join("")}
    <button id="note" onclick='${say({ type: "note", text: "Trop dense en haut" })}'>note</button>
    <button id="bad" onclick='${say({ ...choice("a"), extra: "?" })}'>bad</button>
    <button id="unknown" onclick='${say(choice("zzz"))}'>unknown</button>`);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "maquette", "--file", variants).status, 0);
  const answered = async () => (await detail()).artifacts.find((a) => a.type === "questions").questions[0].answer;
  const until = async (ok) => { for (let i = 0; i < 600 && !(await ok()); i++) await new Promise((r) => setTimeout(r, 100)); assert.ok(await ok()); };
  const before = errors.length;
  await page.goto(`${BASE}/boards/proto/cards/${id}?vue=maquette`);
  const frame = page.frameLocator("[data-test=card-prototype]").first();
  const proposal = page.locator("[data-test=card-prototype-proposal]");
  // Every text the proposal ever shows, kept from here on: what is ignored never was one, though a next proposal would hide it.
  await page.evaluate(() => {
    window.__proposed = [];
    const note = () => { const p = document.querySelector("[data-test=card-prototype-proposal]"); if (p) window.__proposed.push(p.textContent.trim()); };
    new MutationObserver(note).observe(document.body, { subtree: true, childList: true, characterData: true });
  });
  // Nothing a script says is written: the choice waits for the Director's click on Envoyer, and may be replaced by a later one.
  await frame.locator("#b").click();
  await proposal.filter({ hasText: "« B » à « Quelle variante ? », avec la note « Plus claire »" }).waitFor();
  assert.equal(await answered(), null);
  await frame.locator("#c").click();
  await proposal.filter({ hasText: "« C » à « Quelle variante ? »" }).waitFor();
  await page.click("[data-test=card-prototype-send]");
  await until(async () => (await answered())?.option === "c");
  assert.equal((await answered()).note, "");
  await proposal.waitFor({ state: "detached" });
  await frame.locator("#a").click();
  await proposal.filter({ hasText: "« A »" }).waitFor();
  await page.click("[data-test=card-prototype-ignore]");
  await proposal.waitFor({ state: "detached" });
  assert.equal((await answered()).option, "c");
  await frame.locator("#note").click();
  await proposal.filter({ hasText: "écrire cette note au journal : « Trop dense en haut »" }).waitFor();
  await page.click("[data-test=card-prototype-send]");
  await until(async () => (await detail()).journal.some((l) => l.kind === "prototype-answer" && l.text === "Trop dense en haut"));
  // What is not asked for is dropped: a field too many, the page's own message (it is no frame), a frame of the page that is not a prototype's;
  // a note then goes first through the same door, which is only the proof that the others were heard and ignored.
  const mark = (await page.evaluate(() => window.__proposed.length));
  await frame.locator("#bad").click();
  await page.evaluate((m) => window.postMessage(m, "*"), choice("a"));
  await page.evaluate((m) => {
    const f = document.createElement("iframe");   // a real sandboxed frame, whose messages come from the origin "null" too
    f.setAttribute("sandbox", "allow-scripts");
    f.srcdoc = `<script>parent.postMessage(${JSON.stringify(m)}, "*")</script>`;
    document.body.append(f);
  }, choice("a"));
  await frame.locator("#note").click();
  await proposal.filter({ hasText: "écrire cette note" }).waitFor();
  assert.ok(!(await page.evaluate((n) => window.__proposed.slice(n), mark)).some((t) => /« A »/.test(t)), "no proposal was made of what was not asked for");
  await page.click("[data-test=card-prototype-ignore]");
  // An option the questionnaire does not have is proposed (the page cannot know) and refused by the core when sent, which says so in the prototype's tab alone.
  await frame.locator("#unknown").click();
  await proposal.filter({ hasText: "zzz" }).waitFor();
  await page.click("[data-test=card-prototype-send]");
  await page.locator("[data-test=card-prototype-failure]").waitFor();
  const why = await page.locator("[data-test=card-prototype-failure]").innerText();
  assert.equal((await answered()).option, "c");
  await page.goto(`${BASE}/boards/proto/cards/${id}?vue=questions`);
  await page.locator("[data-test=card-questionnaire]").waitFor();
  assert.ok(!(await page.locator("[data-test=card-questionnaire]").innerText()).includes(why), "its error is not the questionnaire's");
  errors.splice(before).forEach((e) => assert.match(e, /status of 4\d\d/));
});

test("675:C1 C2 C4 C5 a card opens on its prototype until the framing verdict, then on what was revised, and again on a prototype deposited since", EACH, async () => {
  writeFileSync(join(instance, "boards", "proto675.toml"),
    '[board]\nname = "Proto 675"\n[[types]]\nid = "idee"\nlabel = "Idée"\n'
    + '[[types.artifacts]]\nid = "framing"\nlabel = "Le cadrage"\n[[types.artifacts]]\nid = "maquette"\nlabel = "La maquette"\nform = "prototype"\n'
    + '[[types.artifacts]]\nid = "questions"\nlabel = "Questions"\nform = "questionnaire"\n[[types.journal]]\nid = "prototype-answer"\nlabel = "Retour"\nby = "director"\n'
    + '[[types.decisions]]\nid = "framing"\nlabel = "Verdict de cadrage"\non = ["framing"]\noptions = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser" }]\n'
    + '[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "framed"\nlabel = "Cadrée"\nwhen = { decision = "framing" }\n');
  for (let i = 0; i < 100 && (await gateway(`/boards/proto675`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un prototype vu en premier", board: "proto675" }) })).json();
  const deposit = (type, name, text) => {
    const path = join(tmp, `675-${name}`);
    writeFileSync(path, text);
    const done = debussy("card", "artifact", "--id", String(id), "--type", type, "--file", path);
    assert.equal(done.status, 0, done.stderr);
  };
  const framing = (word) => deposit("framing", "cadrage.md", `# Cadrage\n\n${word}\n`);
  const prototype = (word) => deposit("maquette", "maquette.html", `<!doctype html><meta charset="utf-8"><body><button id="note" onclick='parent.postMessage({ type: "note", text: "${word}" }, "*")'>${word}</button>`);
  const detail = async () => (await gateway(`/cards/${id}`)).json();
  const openOn = async (type) => {
    await page.goto(`${BASE}/boards/proto675/cards/${id}`);
    await hydrated();
    await page.locator(`[data-test=card-line-${type}][aria-current=true]`).waitFor();
  };
  const next = async (type) => {
    await page.click("[data-test=card-rail-next]");
    await page.locator(`[data-test=card-line-${type}][aria-current=true]`).waitFor();
  };
  framing("Premier.");
  prototype("Premier essai");
  deposit("questions", "questions.toml", '[[questions]]\nid = "tri"\ntext = "Quel tri ?"\ncontext = "Ce qui est demandé."\noptions = [{ id = "a", label = "A" }, { id = "b", label = "B" }]\n');
  await openOn("maquette");
  await next("questions");
  // a return sent from the prototype is not a verdict
  await openOn("maquette");
  await page.frameLocator("[data-test=card-prototype]").first().locator("#note").click();
  await page.click("[data-test=card-prototype-send]");
  await page.locator("[data-test=card-prototype-proposal]").waitFor({ state: "detached" });
  const artifact = (await detail()).artifacts.find((a) => a.type === "questions").id;
  assert.ok((await gateway(`/cards/${id}/answers`, { method: "POST", headers: json, body: JSON.stringify({ artifact, question: "tri", option: "a" }) })).ok);
  framing("Après les réponses.");
  await openOn("maquette");
  await next("framing");
  const seen = String(JSON.parse(debussy("card", "show", "--id", String(id), "--json").stdout).seen);
  const decided = debussy("card", "decide", "--id", String(id), "--seen", seen, "--decision", "framing", "--option", "revise");
  assert.equal(decided.status, 0, decided.stderr);
  framing("Révisé.");
  await openOn("framing");
  prototype("Second essai");
  framing("Révisé, avec son prototype.");
  await openOn("maquette");
  await next("framing");
});

test("460:C1 C2 C3 C4 C6 a zone on a prototype: Zone mode freezes the frame without loading it again, the zone is listed, sent with the frame's size, and belongs to its version", EACH, async () => {
  const id = await prototypeCard("Un prototype à zoner");
  const say = (m) => `parent.postMessage(${JSON.stringify(m)}, "*")`;
  const deposit = (name, label) => {
    const file = join(tmp, name);
    writeFileSync(file, `<!doctype html><meta charset="utf-8"><body><button id="go" style="margin:40px;padding:20px" onclick='n.textContent = ++clicks; ${say({ type: "note", text: label })}'>go</button><p>clics : <b id="n">0</b></p><script>var clicks = 0, n = document.getElementById("n");</script>`);
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "maquette", "--file", file).status, 0);
  };
  deposit("zone-a.html", "Un clic");   // the helper deposited a first page (the snoop): this one is the version 2
  const url = (n) => `${BASE}/boards/proto/cards/${id}/artifacts/maquette/${n}`;
  await page.goto(url(2));
  await page.locator("[data-test=prototype-stage]").waitFor();
  await hydrated();
  const frame = page.frameLocator("[data-test=card-prototype]");
  const proposal = page.locator("[data-test=card-prototype-proposal]");
  const clicks = async () => Number(await frame.locator("#n").innerText());
  await frame.locator("#go").click();
  await proposal.waitFor();
  await page.click("[data-test=card-prototype-ignore]");
  await proposal.waitFor({ state: "detached" });
  assert.equal(await clicks(), 1);
  // in Zone mode (`z`, the focus on the page) a click where the button is proposes nothing.
  await page.click(".card-prototype-stage__bar");
  await page.keyboard.press("z");
  await page.locator("[data-test=zone-layer]").waitFor();
  const button = await frame.locator("#go").boundingBox();
  await page.mouse.click(button.x + button.width / 2, button.y + button.height / 2);
  await page.waitForTimeout(300);
  assert.equal(await proposal.count(), 0, "the frame is frozen: the click did not reach its button");
  assert.equal(await clicks(), 1);
  const size = await page.locator("[data-test=card-prototype]").boundingBox();   // the frame as shown when the zone is traced: the page's layout may move after it (the review bar)
  const layer = await page.locator("[data-test=zone-layer]").boundingBox();
  await page.mouse.move(layer.x + layer.width * 0.1, layer.y + layer.height * 0.2);
  await page.mouse.down();
  await page.mouse.move(layer.x + layer.width * 0.4, layer.y + layer.height * 0.5, { steps: 5 });
  await page.mouse.up();
  await page.fill("[data-test=zone-note]", "Ce bouton est trop petit.");
  await page.keyboard.press("Enter");
  await page.locator("[data-test=zone][data-state=pending]").waitFor();
  assert.match(await page.locator("[data-test=zone-list-title]").innerText(), /Zones de ce prototype · 1/);
  assert.match(await page.locator("[data-test=zone-row]").innerText(), /dans le tampon/);
  assert.equal(await page.locator("[data-test=zone-row] [data-test=zone-edit]").count(), 1);
  assert.equal(await page.locator("[data-test=zone-row] [data-test=zone-discard]").count(), 1);
  // `z` again gives the frame back, as it was (the counter would be 1 if it were loaded again); the zones leave the frame, the list stays.
  await page.keyboard.press("z");
  await page.locator("[data-test=zone-layer]").waitFor({ state: "detached" });
  assert.equal(await page.locator("[data-test=zone]").count(), 0);
  assert.equal(await page.locator("[data-test=zone-row]").count(), 1);
  await frame.locator("#go").click();
  await proposal.waitFor();
  await page.click("[data-test=card-prototype-ignore]");
  assert.equal(await clicks(), 2, "the frame was not loaded again by the mode");
  await page.click(".page-head [data-test=review-finish]");
  await page.click("[data-test=review-finish-pop] [data-test=card-buffer-send]");
  await page.locator("[data-test=zone-row][data-state=sent]").waitFor();
  const shown = debussy("card", "show", "--id", String(id));
  assert.equal(shown.status, 0, shown.stderr);
  assert.match(shown.stdout, new RegExp(`\\(v2\\), cadre ${Math.round(size.width)} × ${Math.round(size.height)} px, zone \\d+–\\d+ % × \\d+–\\d+ % : Ce bouton est trop petit\\.`));
  deposit("zone-b.html", "Deux clics");
  await page.goto(url(3));
  await page.locator("[data-test=prototype-stage]").waitFor();
  assert.match(await page.locator("[data-test=zone-list-none]").innerText(), /Aucune zone/);
  await page.goto(url(2));
  await page.locator("[data-test=zone-row][data-state=sent]").waitFor();
  assert.equal(await page.locator("[data-test=zone-row]").count(), 1);
});

// With E2E_SHOTS=<folder>, the page of the board is kept as a picture (the demo of the card): before its routine, then after.
const shot = (name) => process.env.E2E_SHOTS && page.screenshot({ path: join(process.env.E2E_SHOTS, `${name}.png`) });

test("470:C1 470:C2 470:C3 470:C4 a board's routine opens its card by itself; its section of the rail says where it is, alerts when it is switched off, runs it now, opens its panel, its brief folded and its cards", EACH, async () => {
  await page.goto(`${BASE}/boards/${SELF}`);
  await hydrated();
  await page.locator("[data-test=board-new-card]").waitFor();
  assert.equal(await page.locator("[data-test=board-page-routines]").count(), 0);
  await shot("avant-sans-routine");
  writeFileSync(join(instance, "boards", "hygiene.toml"),
    '[board]\nname = "Hygiène"\nicon = "wrench"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[types]]\nid = "tache"\nlabel = "Tâche"\n'
    + '[[routines]]\nid = "architecture"\nlabel = "Hygiène d\'architecture"\nevery = "30m"\ntitle = "Hygiène d\'architecture"\nbrief = "Passer en revue l\'architecture."\n');
  let held;
  for (let i = 0; i < 100 && !held; i++) {
    const got = await gateway("/boards/hygiene/routines");
    if (got.ok) held = (await got.json()).routines?.find((r) => r.card);
    if (!held) await new Promise((r) => setTimeout(r, 200));
  }
  assert.ok(held, "the pass did not open the card of the routine");
  await page.goto(`${BASE}/boards/hygiene`);
  const routine = page.locator("[data-test=board-routine-architecture]");
  const rail = page.locator("#page-rail");
  const section = rail.locator("[data-test=board-page-routines]");
  const tally = section.locator(".fold__head b.num");
  await section.waitFor();
  assert.equal(await rail.locator("[data-test=board-page-waiting] ~ [data-test=board-page-routines]").count(), 1);
  assert.equal(await rail.locator("[data-test=board-stewards] [data-test=board-routines]").count(), 0);
  assert.match(await routine.innerText(), /toutes les 30 min/);
  assert.equal(await routine.locator("[data-test=board-routine-last]").count(), 0);
  assert.match(await routine.locator("[data-test=board-routine-next]").innerText(), /Sa carte n° \d+ travaille encore/);
  assert.equal(await tally.count(), 0);
  await shot("apres-routine-en-cours");
  await routine.locator("[data-test=board-routine-switch]").click();
  await routine.locator("[data-test=board-routine-held]", { hasText: "Coupée" }).waitFor();
  await tally.waitFor();
  assert.equal(await tally.innerText(), "1");
  await shot("apres-routine-coupee");
  // Folded into the gutter, the rail keeps the count on the section's icon.
  const fold = page.locator("[data-test=aside-fold]");
  await fold.click();
  try {
    await page.locator("[data-test=rail-gutter] button", { hasText: "1" }).waitFor();
    assert.equal(await page.locator("[data-test=rail-gutter] .page__tally").innerText(), "1");
  } finally {
    await fold.click();
  }
  await routine.waitFor();
  await routine.locator("[data-test=board-routine-switch]", { hasText: "Réactiver" }).click();
  await routine.locator("[data-test=board-routine-held]", { hasText: "Coupée" }).waitFor({ state: "detached" });
  await tally.waitFor({ state: "detached" });
  await routine.locator("[data-test=board-routine-open]").click();
  const panel = page.locator("[role=dialog]", { hasText: "Passer en revue l'architecture." });
  await panel.waitFor();
  assert.match(await panel.innerText(), /Hygiène d'architecture/);
  assert.equal(await panel.locator(".routine-brief.clamp[data-open]").count(), 0);
  const cards = panel.locator("[data-test=routine-cards]");
  await cards.locator("[data-test=routine-card]").first().waitFor();
  assert.match(await cards.innerText(), /ses cartes/i);
  assert.equal(await cards.locator("[data-test=routine-card]").count(), 1);
  assert.equal(await cards.locator("[data-test=routine-card]").first().getAttribute("href"), `/cards/${held.card}`);
  assert.equal(await cards.evaluate((el, h) => el.getBoundingClientRect().top < h, await page.evaluate(() => innerHeight)), true);
  await cards.locator("[data-test=routine-card]").first().click();
  await page.waitForURL(new RegExp(`/cards/${held.card}$`));
  await page.goBack();
  await hydrated();
  await routine.locator("[data-test=board-routine-open]").click();
  await panel.waitFor();
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "hidden" });
  await page.goto(`${BASE}/instance/boards/hygiene`);
  await hydrated();
  await page.click("[data-test=board-tile-routines]");
  const setting = page.locator("[data-test=board-settings-routines] [data-test=board-settings-routine-architecture]");
  await setting.waitFor();
  assert.match(await setting.locator("[data-key='routines.every']").innerText(), /30 min/);
  assert.match(await setting.locator("[data-test=board-routine-switch]").innerText(), /active/);
  assert.equal(await setting.locator("[data-test=board-routine-switch] button:not([data-test=board-setting-reveal])").count(), 0);
  await setting.locator("[data-test=board-routine-switch] [data-test=board-setting-machine]").click();
  await page.waitForURL(/\/boards\/hygiene$/);
});

test("470:C5 470:C6 a card born of a routine carries ↻ on its tile and its page; both lead to the Routines section, which opens, rings the routine and clears the address, the rail folded too", EACH, async () => {
  writeFileSync(join(instance, "boards", "origine.toml"),
    '[board]\nname = "Origine"\nicon = "wrench"\n[[states]]\nid = "todo"\nlabel = "À faire"\n[[types]]\nid = "tache"\nlabel = "Tâche"\n'
    + '[[routines]]\nid = "veille"\nlabel = "Veille du dépôt"\nevery = "30m"\ntitle = "Veille du dépôt"\nbrief = "Regarder le dépôt."\n');
  let held;
  for (let i = 0; i < 100 && !held; i++) {
    const got = await gateway("/boards/origine/routines");
    if (got.ok) held = (await got.json()).routines?.find((r) => r.card);
    if (!held) await new Promise((r) => setTimeout(r, 200));
  }
  assert.ok(held, "the pass did not open the card of the routine");
  const section = page.locator("#page-rail [data-test=board-page-routines]");
  const ringed = page.locator("[data-test=board-routine-veille][data-chosen]");
  await page.goto(`${BASE}/boards/origine`);
  const tile = page.locator("[data-test=board-card]", { hasText: `${held.card}` }).first();
  const mark = tile.locator("[data-test=card-routine-mark]");
  await mark.waitFor();
  assert.equal(await mark.getAttribute("title"), "Née de la routine « Veille du dépôt »");
  assert.equal(await mark.getAttribute("href"), "/boards/origine?rail=routines&routine=veille");
  assert.equal(await ringed.count(), 0);
  await mark.click();
  await ringed.waitFor();
  await page.waitForURL(`${BASE}/boards/origine`);
  const fold = page.locator("[data-test=aside-fold]");
  await fold.click();
  try {
    assert.equal(await ringed.isVisible(), false);
    await mark.click();
    await ringed.waitFor({ state: "visible" });
    await page.waitForURL(`${BASE}/boards/origine`);
  } finally {
    await fold.click();
  }
  // The card's own page says the routine's id, and leads to the same place, from another page: once the board is read.
  await page.goto(`${BASE}/cards/${held.card}`);
  const line = page.locator("[data-test=card-routine]");
  await line.waitFor();
  assert.match(await line.innerText(), /Née de la routine\s+veille/);
  await line.locator("a").click();
  await page.waitForURL(`${BASE}/boards/origine`);
  await ringed.waitFor();
  assert.equal(await section.count(), 1);
});

// The chips waiting in a composer (card 628), as they are drawn: each height, its cross, and whether the strip or the chip cuts anything.
const chips = (composer) => composer.evaluate((el) => {
  const strip = el.querySelector(".composer__files").getBoundingClientRect();
  return [...el.querySelectorAll("[data-test=chip]")].map((chip) => {
    const box = chip.getBoundingClientRect(), cross = chip.querySelector("[data-test=chip-remove]").getBoundingClientRect(), icon = chip.querySelector("[data-test=chip-remove] > *").getBoundingClientRect(), name = chip.querySelector(".composer__file-name")?.getBoundingClientRect();
    const start = chip.querySelector(".composer__file-start");
    return {
      height: Math.round(box.height), cross: [Math.round(cross.width), Math.round(cross.height)], cut: !!start && start.scrollWidth > start.clientWidth,
      held: !!name && name.right <= icon.left + 1 && icon.right <= box.right && icon.left >= box.left,   // the name, then the drawn cross, inside the chip (its touch zone may overhang)
      whole: cross.top >= strip.top - 0.5 && cross.bottom <= strip.bottom + 0.5,
    };
  });
});

// A board whose steps ask what the Director demanded (`demandable`, ADR 0044): its verdict opens « Construction », which
// also waits for what the card was created with; « À valider » waits for what the verdict asked.
const DEMANDES = `
[board]
name = "Demandes"
[[types]]
id = "idea"
label = "Idée"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.artifacts]]
id = "proto"
label = "Le prototype"
[[types.artifacts]]
id = "shots"
label = "Les captures"
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }, { id = "drop", label = "Abandonner", note = true }]
[[states]]
id = "framing"
label = "Cadrage"
[[states]]
id = "build"
label = "Construction"
from = ["framing"]
when = { decision = "framing" }
demandable = ["framing", "proto"]
[[states]]
id = "validation"
label = "À valider"
from = ["build"]
demandable = ["shots"]
`;

test("the Director asks for artifacts step by step, and the board keeps the card out of a step until the required ones are deposited", EACH, async () => {
  writeFileSync(join(instance, "boards", "demandes.toml"), DEMANDES);
  for (let i = 0; i < 100 && (await gateway(`/boards/demandes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const shot = async (name) => { if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `demande-${name}.png`) }); };   // for a demo, not a check
  await page.goto(`${BASE}/boards/demandes`);
  await hydrated();
  await page.click("[data-test=board-new-card]");
  await page.fill("[data-test=board-new-card-title]", "Une idée à demander");
  const dialog = page.locator("[role=dialog]:not([data-test=rail-peek])");
  await dialog.locator("[data-test=ask-framing] .ask__require input").click();
  await dialog.locator("[data-test=ask-proto] .ask__pick").click();
  await shot("1-creation");
  await page.click("button:has-text('Créer la carte')");
  await page.locator("[data-test=board-card] a", { hasText: "Une idée à demander" }).click();
  await page.waitForURL(/\/cards\/\d+$/);
  const id = page.url().match(/cards\/(\d+)$/)[1];
  const rail = page.locator("[data-test=page-rail]");
  await openFold("Demandes");
  await rail.locator("[data-test=card-demands] li").first().waitFor();
  assert.deepEqual(await rail.locator("[data-test=card-demands] li").allInnerTexts(), ["Le cadrage · obligatoire · manquant · pour Construction", "Le prototype · facultatif · manquant · pour Construction"]);
  assert.equal(await page.locator("[data-test=card-line-framing]").getAttribute("title"), "Le cadrage, manquante : bloque la suite");   // required, and the next step is held on it
  assert.equal(await page.locator("[data-test=card-line-proto]").getAttribute("title"), "Le prototype, demandée");
  await shot("2-card");
  const framing = join(tmp, "framing.md");
  writeFileSync(framing, "# Le cadrage\n");
  assert.equal(debussy("card", "artifact", "--id", id, "--type", "framing", "--file", framing).status, 0);
  await page.reload();   // the Director reads the card the deposit changed: a decision on what was not read is refused, STALE (ADR 0102)
  const verdict = page.locator("[data-test=card-decisions]");
  await verdict.waitFor();
  await shot("3-verdict-replie");
  await verdict.locator("[data-test=ask-toggle]").click();
  await verdict.locator("[data-test=ask-step]").selectOption("validation");
  await verdict.locator("[data-test=ask-shots] .ask__require input").click();
  await shot("3-verdict");
  await page.click("[data-test=card-option-framing-go]");
  await openFold("Demandes");
  await rail.locator("[data-test=card-demands] li", { hasText: "Les captures" }).waitFor();
  assert.equal(await page.locator("[data-test=card-line-shots]").getAttribute("title"), "Les captures, exigée");
  assert.equal(debussy("card", "state", "--id", id, "--to", "build").status, 0);   // as its handler would
  await page.reload();
  await page.waitForFunction(() => ((e) => e?.title || e?.textContent.trim())(document.querySelector("[data-test=card-state]")) === "build");
  const held = debussy("card", "state", "--id", id, "--to", "validation");
  assert.equal(held.status, 3);
  assert.match(held.stdout + held.stderr, /les artefacts demandés : « Les captures »/);
  assert.equal(await page.locator("[data-test=card-line-proto]").getAttribute("title"), "Le prototype, demandée");
  await shot("4-refused");
  const captures = join(tmp, "captures.md");
  writeFileSync(captures, "avant / après\n");
  assert.equal(debussy("card", "artifact", "--id", id, "--type", "shots", "--file", captures).status, 0);
  assert.equal(debussy("card", "state", "--id", id, "--to", "validation").status, 0);
  await page.reload();
  await page.waitForFunction(() => ((e) => e?.title || e?.textContent.trim())(document.querySelector("[data-test=card-state]")) === "validation");
  assert.doesNotMatch(await page.locator("[data-test=card-line-shots]").getAttribute("title"), /exigée|demandée/, "deposited: the mark goes");
  await shot("5-opened");
});

test("the verdict band, layout B: one row when wide, two at about 740 px, three under 520 px; the field grows upwards and the options stay on its bottom", EACH, async () => {
  writeFileSync(join(instance, "boards", "demandes.toml"), DEMANDES);
  for (let i = 0; i < 100 && (await gateway(`/boards/demandes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Le bandeau, disposition B", board: "demandes" }) })).json();
  const framing = join(tmp, "bandeau-cadrage.md");
  writeFileSync(framing, "# Le cadrage\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", framing).status, 0);
  const shot = async (name) => { if (process.env.E2E_SHOTS) await page.locator("[data-test=card-decisions]").screenshot({ path: join(process.env.E2E_SHOTS, `bandeau-b-${name}.png`) }); };   // for a demo, not a check
  const before = errors.length;
  const trace = [];
  const at = async (width, height, aimed) => {
    await page.setViewportSize({ width, height });
    await page.goto(`${BASE}/boards/demandes/cards/${id}`);
    await hydrated();
    await page.locator("[data-test=card-decisions]").waitFor();
    const band = page.locator("[data-test=card-decisions]");
    if ((await band.getAttribute("data-open")) === "true") await page.click("[data-test=card-decision-toggle]");
    await page.waitForFunction(() => document.querySelector("[data-test=card-decisions]").dataset.open === "false");
    await atRest();   // the fold's transition
    const settled = async () => {
      let last = -1;
      for (let i = 0; i < 300; i++) {
        const w = await band.evaluate((el) => el.getBoundingClientRect().width);
        if (w === last) return w;
        last = w;
        await page.waitForTimeout(200);
      }
      return last;
    };
    for (let i = 0; aimed && i < 4; i++) {
      const got = await settled();
      trace.push(`${width}→${got}`);
      if (Math.abs(got - aimed) < 40) break;
      width = Math.round(width + aimed - got);
      await page.setViewportSize({ width, height });
    }
    await settled();
  };
  const measure = () => page.evaluate(() => {
    const box = (q) => { const r = document.querySelector(q).getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, width: r.width, height: r.height }; };
    return {
      band: box("[data-test=card-decisions]"), bar: box("[data-test=card-decision-bar]"), head: box(".card-decision__head"), title: box("[data-test=card-decision-toggle]"),
      field: document.querySelector("[data-test=card-note-framing]").closest(".composer__card").getBoundingClientRect().toJSON(),
      go: box("[data-test=card-option-framing-go]"), revise: box("[data-test=card-option-framing-revise]"), drop: box("[data-test=card-option-framing-drop]"),
    };
  });
  const near = (a, b, d, what) => assert.ok(Math.abs(a - b) <= d, `${what}: ${a} vs ${b}`);
  // Wide: one row, [title][field][Go Réviser] | [Abandonner].
  await at(1920, 1000);
  let m = await measure();
  assert.ok(m.band.width > 1000, `1920: the band is wide (${m.band.width}px)`);
  assert.ok(m.bar.height <= 56, `1920: the folded line is one row (${m.bar.height}px)`);
  for (const k of ["go", "revise", "drop"]) near(m[k].top, m.field.top, 4, `1920: ${k} on the field's row`);
  assert.ok(m.go.left >= m.field.right - 1 && m.drop.left > m.revise.left, "1920: the quiet option is the last, at the right");
  await shot("1920");
  // About 740 px: two rows, [title … Abandonner] / [field … Go Réviser].
  await at(1440, 900, 740);
  m = await measure();
  assert.ok(m.band.width > 650 && m.band.width < 820, `the band is about 740 px (${m.band.width}px; window ${await page.evaluate(() => innerWidth)}px, rail ${await page.evaluate(() => document.querySelector("[data-test=page-rail]")?.getBoundingClientRect().width)}px; calibration ${trace.join(", ")})`);
  assert.ok(m.bar.height >= 90 && m.bar.height <= 106, `1440: two rows (${m.bar.height}px)`);
  near(m.drop.top, m.title.top, 22, "1440: « Abandonner » on the title's row");
  assert.ok(m.drop.bottom <= m.field.top + 2, "1440: « Abandonner » above the field");
  for (const k of ["go", "revise"]) assert.ok(m[k].bottom >= m.field.top && m[k].top >= m.head.bottom - 2, `1440: ${k} on the second row`);
  near(m.go.top, m.field.top, 4, "1440: « Go » on the field's row");
  await shot("1440");
  // At the focus the field grows upwards and « Go » stays on its bottom, not on the hint under it.
  await page.click("[data-test=card-note-framing]");
  await page.fill("[data-test=card-note-framing]", "Une longue note\nsur trois\nlignes.");
  let g = await measure();
  assert.ok(g.field.height > 36, `1440: the field grows at the focus (${g.field.height}px)`);
  near(g.go.bottom, g.field.bottom, 2, "1440: « Go » on the bottom of the field");
  near(g.revise.bottom, g.field.bottom, 2, "1440: « Réviser » on the bottom of the field");
  await shot("1440-focus");
  await at(1920, 1000);
  await page.click("[data-test=card-note-framing]");
  g = await measure();
  assert.ok(g.field.height >= 36);
  near(g.go.bottom, g.field.bottom, 2, "1920 focus: « Go » on the bottom of the field");
  await at(600, 900, 580);
  m = await measure();
  assert.ok(m.band.width > 520 && m.band.width <= 640, `the band is under 640 px (${m.band.width}px)`);
  assert.ok(m.field.top >= m.head.bottom - 1, "600: the field below the title");
  assert.ok(m.go.top >= m.head.bottom - 1, "600: the options on the field's row");
  await shot("600");
  await at(420, 900);
  m = await measure();
  assert.ok(m.band.width < 520, `420: the band is narrow (${m.band.width}px)`);
  assert.ok(m.field.top >= m.head.bottom - 1, "420: the field below the title");
  near(m.field.width, m.bar.width, 40, "420: the field takes the line's width");
  for (const k of ["go", "revise"]) assert.ok(m[k].top >= m.field.bottom - 1, `420: ${k} under the field`);
  await shot("420");
  await at(1440, 900);
  await page.click("[data-test=card-note-framing]");
  await page.fill("[data-test=card-note-framing]", "Pas tout à fait.");
  await page.keyboard.press("Control+Enter");
  await page.goto(`${BASE}/boards/demandes/cards/${id}?vue=journal`);
  await hydrated();
  await page.locator("[data-test=journal] li", { hasText: "a décidé : Verdict de cadrage : Réviser" }).waitFor();
  assert.equal(await page.locator("[data-test=journal] li", { hasText: "Abandonner" }).count(), 0);
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("628:C1 628:C2 628:C3 628:C6 628:C7 files with long names wait on one line each, their cross at the right, in a resting decision note and in a new card", EACH, async () => {
  writeFileSync(join(instance, "boards", "demandes.toml"), DEMANDES);
  for (let i = 0; i < 100 && (await gateway(`/boards/demandes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Des pièces au nom long", board: "demandes" }) })).json();
  const framing = join(tmp, "pastilles-cadrage.md");
  writeFileSync(framing, "# Le cadrage\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", framing).status, 0);
  const names = ["maquette-pastille.png", "Capture d’écran 2026-12-22 à 11.42.07.png", "compte_rendu_atelier_pastilles_version_finale.pdf"];
  const files = names.map((name) => ({ name, mimeType: "application/octet-stream", buffer: Buffer.from("x") }));
  const shots = async (where) => {
    if (!process.env.E2E_SHOTS) return;
    for (const mode of ["light", "dark"]) {
      await page.evaluate((m) => { document.documentElement.classList.toggle("dark", m === "dark"); document.documentElement.classList.toggle("light", m === "light"); }, mode);
      await atRest();
      await page.screenshot({ path: join(process.env.E2E_SHOTS, `card-628-${where}-${page.viewportSize().width}-${mode}.png`) });
    }
  };
  const drawn = async (composer, where, height, cross) => {
    await atRest();
    const got = await chips(composer);
    assert.deepEqual(got.map((c) => [c.height, c.cross[0], c.cross[1]]), names.map(() => [height, cross, cross]), `${where}: ${JSON.stringify(got)}`);
    assert.deepEqual(got.map((c) => c.cut), [false, true, true], `${where}: only the long names are cut`);
    assert.ok(got.every((c) => c.held && c.whole), `${where}: each cross is whole, at the right of its name: ${JSON.stringify(got)}`);
    await shots(where);
  };
  try {
    const [badge, ...value] = cookie.split("=");
    await page.context().addCookies([{ name: badge, value: value.join("="), url: BASE, httpOnly: true }]);   // the badge, for a browser that has none (run alone)
    const before = errors.length;
    await page.goto(`${BASE}/boards/demandes/cards/${id}`);
    await hydrated();
    const band = page.locator("[data-test=card-decisions]");
    const note = page.locator("[data-test=composer]", { has: page.locator("[data-test=card-note-framing]") });
    await page.locator("[data-test=card-note-framing]").fill("La note reste visible.");
    await page.locator("[data-test=card-note-framing]").blur();
    await note.locator("[data-test=picker]").setInputFiles(files);
    const seen = () => note.evaluate((el) => {
      const card = el.querySelector(".composer__card").getBoundingClientRect(), text = el.querySelector("textarea").getBoundingClientRect();
      return text.height >= 30 && text.bottom <= card.bottom + 0.5;
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await drawn(note, "note", 32, 44);
    assert.ok(await seen(), "390 px: the written note is seen under the files");
    await page.setViewportSize({ width: 1200, height: 800 });
    await drawn(note, "note", 28, 24);
    assert.ok(await seen(), "1200 px: the written note is seen under the files");
    const open = await band.getAttribute("data-open");
    for (let left = names.length - 1; left >= 0; left--) {
      const cross = note.locator("[data-test=chip-remove]").first();
      await cross.scrollIntoViewIfNeeded();
      const box = await cross.boundingBox();
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      await atRest();
      await page.mouse.up();
      await atRest();
      assert.equal(await note.locator("[data-test=chip]").count(), left, "one click removes one file");
      assert.equal(await band.getAttribute("data-open"), open, "the click on a cross neither folds nor unfolds the band");
    }
    await page.goto(`${BASE}/boards/demandes`);
    await hydrated();
    await page.click("[data-test=board-new-card]");
    const form = page.locator("[role=dialog] [data-test=composer]");
    await form.locator("[data-test=picker]").setInputFiles(files);
    await drawn(form, "new-card", 28, 24);
    await page.setViewportSize({ width: 390, height: 844 });
    await drawn(form, "new-card", 32, 44);
    assert.equal(errors.length, before, errors.slice(before).join("\n"));
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

// (A page that keeps the scroll-driven header: a board's. A card's header is a line from its first render, `head="line"`: it never flips.)
test("a board's header turns compact once its page is scrolled, and does not flip for ever on a page that overflows the window by less than its header is tall", EACH, async () => {
  writeFileSync(join(instance, "boards", "demandes.toml"), DEMANDES);
  for (let i = 0; i < 100 && (await gateway(`/boards/demandes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  await page.goto(`${BASE}/boards/demandes`);
  await page.locator(".page-head").waitFor();
  await hydrated();   // the wedge below is added to the DOM: before the hydration ends it is a mismatch, and the header's observer is not there yet
  const tall = await page.evaluate(() => document.querySelector(".page-head").offsetHeight);
  // The card's page is shorter than the window, and the document never is: a wedge makes the content the taller, whatever the window,
  // and a window is then cut that the page overflows by `by` px.
  await page.evaluate(() => { const wedge = document.createElement("div"); wedge.style.height = "2000px"; document.querySelector(".page__main").append(wedge); });
  const content = await page.evaluate(() => document.documentElement.scrollHeight);
  const overflowing = (by) => page.setViewportSize({ width: 1200, height: content - by });
  // Back to the top, and the header expanded again, before each measure.
  // (The observer reports a crossing only at a frame: two are waited for, or a scroll back down would find nothing to report.)
  const atTop = async () => {
    await page.evaluate(() => scrollTo(0, 0));
    await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
    await page.waitForFunction(() => !document.querySelector(".page").hasAttribute("data-compact"));
  };
  const flips = () => page.evaluate(() => new Promise((done) => {
    let n = 0;
    const watch = new MutationObserver(() => n++);
    watch.observe(document.querySelector(".page"), { attributes: true, attributeFilter: ["data-compact"] });
    scrollTo(0, document.documentElement.scrollHeight);
    requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(() => { watch.disconnect(); done({ n, compact: document.querySelector(".page").hasAttribute("data-compact"), top: document.querySelector(".page-head").getBoundingClientRect().top, head: document.querySelector(".page-head").offsetHeight }); }, 1500)));   // the header hears of the scroll at a frame: the watch begins there
  }));
  await overflowing(Math.round(tall / 4));
  await atTop();
  const near = await flips();
  assert.ok(near.n <= 1, `the header flipped ${near.n} times on a page a quarter of its header too tall`);
  assert.equal(near.compact, false, "a page a quarter of its header too tall stays as it is: a shorter header would bring its sentinel back into view");
  // Just past the room the guard asks for (a header is 40 px past, and the sentinel leaves at a scroll of ~20): it turns compact, once.
  await overflowing(tall + 40);
  await atTop();
  const edge = await flips();
  assert.equal(edge.n, 1, `the header flipped ${edge.n} times on a page 40 px past its header`);
  assert.ok(edge.compact);
  await overflowing(tall + 290);
  await atTop();
  const far = await flips();
  assert.equal(far.n, 1);
  assert.ok(far.compact);
  assert.equal(far.top, 52);
  assert.equal(far.head, 56, `the compact header is ${far.head} px tall: --sk-head-h (topbar.css) says 56`);
  // Stopped just past the threshold (3 px past the scroll at which the sentinel leaves), on that long page, for as long as a reader may stop: the
  // browser's scroll anchoring must not bring the sentinel back as the header shortens (a drift of a few px is allowed, a flip is not).
  await atTop();
  const stopped = await page.evaluate(() => new Promise((done) => {
    let n = 0;
    const watch = new MutationObserver(() => n++);
    watch.observe(document.querySelector(".page"), { attributes: true, attributeFilter: ["data-compact"] });
    const edge = document.querySelector(".page__sentinel").getBoundingClientRect().bottom + scrollY - 52;
    scrollTo(0, Math.ceil(edge) + 3);
    const at = scrollY;
    requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(() => { watch.disconnect(); done({ n, at, edge, after: scrollY, compact: document.querySelector(".page").hasAttribute("data-compact") }); }, 1500)));   // as above
  }));
  assert.ok(stopped.n <= 1, `the header flipped ${stopped.n} times for a reader stopped 3 px past the threshold (it drifted from ${stopped.at} to ${stopped.after})`);
  assert.equal(stopped.compact, stopped.after > stopped.edge, `compact is ${stopped.compact} at a scroll of ${stopped.after}: the header and the scroll disagree`);
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("on a card's page, from the first render and with no scroll, the header is a line of 56 px at the bar and the course is glued under it and the tabs below, on a file tab and on Échange, where it is folded under 900 px", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const made = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Des barres qui restent", board: "livraison" }) });
  await page.goto(`${BASE}/boards/livraison/cards/${(await made.json()).id}`);
  await page.locator(".page-head").waitFor();
  const barsId = page.url().match(/cards\/(\d+)/)[1];
  for (const tab of ["demo", "echange"]) {
    await page.goto(`${BASE}/cards/${barsId}?vue=${tab}`);
    await page.locator("[data-test=card-panel]").waitFor();
    for (const [width, height] of [[1280, 800], [800, 800]]) {
      await page.setViewportSize({ width, height });
      if (tab === "echange" && width <= 900) {   // the thread holds the screen: the course is behind its button, opened here (UX 32)
        assert.equal(await page.locator("[data-test=card-course]").isVisible(), false, "the course is folded");
        await page.locator("[data-test=card-course-fold]").click();
      }
      await page.evaluate(() => scrollTo(0, 0));
      const at = await page.evaluate(() => {
        const top = (q) => document.querySelector(q).getBoundingClientRect().top;
        return { scroll: scrollY, compact: document.querySelector(".page").hasAttribute("data-compact"), head: top(".page-head"), headH: document.querySelector(".page-head").offsetHeight, course: top(".card-course"), courseW: document.querySelector(".card-course").offsetWidth, panel: top("[data-test=card-panel]"), panelX: document.querySelector("[data-test=card-panel]").getBoundingClientRect().left, courseRight: document.querySelector(".card-course").getBoundingClientRect().right };
      });
      const where = `${tab} at ${width}`;
      assert.ok(at.compact, `${where}: the header is not a line`);
      assert.equal(at.head, 52, `${where}: the header is not at the bar`);
      assert.equal(at.headH, 56, `${where}: the header is ${at.headH} px tall`);
      assert.ok(at.course >= 52 + 56, `${where}: the frieze is at ${at.course}, over the header`);
      if (width > 900) {
        assert.ok(Math.abs(at.courseW - 220) <= 4, `${where}: the frieze is ${at.courseW} px wide, not about 220`);   // the course column of .card-split, 220 px
        assert.ok(at.panelX >= at.courseRight, `${where}: the panel is not at the right of the frieze`);
      } else assert.ok(at.panel > at.course, `${where}: the frieze is not above the panel`);
      if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `card-${tab}-${width}.png`) });   // for a demo, not a check
    }
  }
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a compact header docks to the bar across the whole column, square, and the course, a frieze, stays near it; a page with a rail keeps its gutter", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const made = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un en-tête sans interstice", board: "livraison" }) });
  const wedge = (where = ".page__main") => page.addStyleTag({ content: `${where}::after { content: ''; display: block; height: 2000px; }` });
  const geometry = () => page.evaluate(() => {
    const box = (q) => document.querySelector(q)?.getBoundingClientRect();
    const head = box(".page-head"), main = box(".page__main"), course = box(".card-course"), rail = box(".page__rail");
    return { head, main, course, rail, radius: getComputedStyle(document.querySelector(".page-head")).borderTopLeftRadius, shadow: getComputedStyle(document.querySelector(".page-head")).boxShadow };
  });
  const compact = async () => {
    await page.waitForFunction(() => { scrollTo(0, document.documentElement.scrollHeight); return document.querySelector(".page").hasAttribute("data-compact"); });
    await atRest();   // the header's margin and padding are transitioned
  };
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(`${BASE}/boards/livraison/cards/${(await made.json()).id}`);
  await page.locator(".page-head").waitFor();
  await openPiece("demo");
  await page.locator("[data-test=card-panel]").waitFor();
  await wedge(".card-panel");
  await compact();
  const card = await geometry();
  assert.equal(card.head.top, 52);
  assert.ok(card.course.top >= card.head.bottom && card.course.top - card.head.bottom <= 24, `the frieze is ${card.course.top - card.head.bottom} px under the compact header`);
  assert.equal(card.radius, "0px");
  assert.equal(card.shadow, "none");
  assert.equal(card.head.left, card.main.left - 28, "the header does not bleed over the page's left padding");
  assert.ok(card.head.right <= card.rail.left, "the compact header runs into the rail");
  await page.goto(`${BASE}/boards/livraison`);
  await page.locator(".page-head").waitFor();
  await wedge();
  await compact();
  const board = await geometry();
  assert.equal(board.head.top, 52);
  assert.equal(board.head.left, board.main.left - 28);
  assert.ok(!board.rail || board.head.right <= board.rail.left, "the compact header runs into the rail");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "board.png") });   // for a demo, not a check
  await page.goto(`${BASE}/`);
  await page.locator(".page-head").waitFor();
  await wedge();
  await compact();
  const home = await page.evaluate(() => ({ head: document.querySelector(".page-head").getBoundingClientRect(), page: document.querySelector(".page").getBoundingClientRect() }));
  assert.equal(home.head.top, 52);
  assert.equal(home.head.left, home.page.left);
  assert.equal(home.head.right, home.page.right, "the header does not reach the column's right edge");
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "home.png") });   // for a demo, not a check
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("on a card's Échange tab the page does not scroll: the thread alone does, and its composer stays in the window; under 900 px wide or 520 px tall the page scrolls too", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const brief = Array.from({ length: 30 }, (_, i) => `Une ligne du brief, la ${i + 1}.`).join("\n\n");
  const made = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un échange qui tient", brief, board: "livraison" }) });
  await page.goto(`${BASE}/cards/${(await made.json()).id}?vue=echange`);
  await hydrated();
  await page.locator(".page-head").waitFor();
  await page.locator("[data-test=card-tell]").waitFor();
  for (let i = 1; i <= 6; i++) {
    await page.fill("[data-test=card-tell]", `Message ${i} : un texte assez long pour que la discussion s'étire et finisse par déborder de sa hauteur.`);
    await page.getByRole("button", { name: "Dire au handler" }).click();
    await page.locator("[data-test=chat]", { hasText: `Message ${i} :` }).waitFor();
  }
  const measure = () => page.evaluate(() => ({
    scroll: document.documentElement.scrollHeight, window: innerHeight,
    tell: document.querySelector("[data-test=card-tell]").getBoundingClientRect().bottom,
    thread: (({ scrollHeight, clientHeight }) => ({ scrollHeight, clientHeight }))(document.querySelector(".chat__scroll")),
  }));
  for (const [width, height] of [[1280, 800], [800, 800]]) {
    await page.setViewportSize({ width, height });
    const m = await measure();
    if (width > 900) assert.ok(m.scroll <= m.window, `${width}×${height}: the page is ${m.scroll} px tall in a window of ${m.window}`);
    else assert.ok(m.thread.clientHeight >= 320, `${width}×${height}: the thread is ${m.thread.clientHeight} px tall, not 20rem at least`);   // the page scrolls there, the thread has a height of its own (UX 32)
    assert.ok(m.thread.scrollHeight > m.thread.clientHeight, `${width}×${height}: the thread does not scroll by itself`);
    assert.ok(m.tell <= m.window, `${width}×${height}: the composer ends at ${m.tell}, out of the window`);
  }
  await page.setViewportSize({ width: 800, height: 480 });
  const short = await measure();
  assert.ok(short.scroll > short.window, "on a window 480 px tall the page should scroll");
  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
  const reached = await page.evaluate(() => document.querySelector("[data-test=card-tell]").getBoundingClientRect().bottom <= innerHeight);
  assert.ok(reached, "the composer cannot be reached on a window 480 px tall");
  {   // the Conversation/Arbre switch stays in reach there, on one thin line, and answers: no climbing back up to the top
    const view = page.locator("[data-test=card-talk-view]");
    const box = await view.boundingBox();
    assert.ok(box.y >= 0 && box.y + box.height <= 480, `the switch is in the window at the page's foot (${box.y})`);
    const head = await page.locator(".card-panel__head").boundingBox();
    assert.ok(head.height <= 48, `the talk's header takes ${head.height} px, not more`);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-talk-switch-short.png") });   // for a demo, not a check
    await view.getByRole("button", { name: /Arbre/ }).click();
    await page.locator("[data-test=card-talk-view]").getByRole("button", { name: "Conversation" }).waitFor();
    await view.getByRole("button", { name: "Conversation" }).click();
    await page.locator("[data-test=thread]").waitFor();
  }
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("on a card's Échange the run bar joins the Conversation/Arbre bar: one bar above the thread, the run selector at its right, still jumping from run to run", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const made = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une seule barre", board: "livraison" }) });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${BASE}/cards/${(await made.json()).id}?vue=echange`);
  await hydrated();
  const tell = page.locator("[data-test=card-tell]");
  await tell.waitFor();
  for (let i = 1; i <= 2; i++) {
    await page.locator("[data-test=runnav] .runnav__now b", { hasText: `run ${i}` }).waitFor();
    await sendIn(tell, `Un message, le ${i}.`);   // the next run may be drawn while the send of this one still goes
    await page.locator("[data-test=runnav] .runnav__now b", { hasText: `run ${i + 1}` }).waitFor();
  }
  for (const [width, height] of [[1440, 900], [1280, 800]]) {
    await page.setViewportSize({ width, height });
    const m = await page.evaluate(() => {
      const box = (q) => document.querySelector(q).getBoundingClientRect();
      const view = box("[data-test=card-talk-view]"), nav = box("[data-test=runnav]"), chat = box("[data-test=chat]");
      const between = [...document.querySelectorAll("[data-test=card-panel] *")].filter((e) => {
        const b = e.getBoundingClientRect();
        return b.height > 0 && b.top >= Math.min(view.bottom, nav.bottom) - 1 && b.bottom <= chat.top + 1 && !e.closest("[data-test=card-talk-view], [data-test=runnav], .card-panel__head") && !e.contains(document.querySelector("[data-test=chat]")) && !e.closest("[data-test=chat]");
      }).map((e) => e.className || e.tagName);
      return { view: view.top + view.height / 2, nav: nav.top + nav.height / 2, navLeft: nav.left, viewRight: view.right, navBottom: nav.bottom, viewBottom: view.bottom, chatTop: chat.top, between };
    });
    assert.ok(Math.abs(m.view - m.nav) <= 1, `${width}×${height}: the switch and the run bar share a line (${m.view} vs ${m.nav})`);
    assert.ok(m.navLeft >= m.viewRight, `${width}×${height}: the run bar is at the right of the switch`);
    assert.ok(m.chatTop - Math.max(m.navBottom, m.viewBottom) <= 24, `${width}×${height}: something sits between the bar and the thread (${m.chatTop - Math.max(m.navBottom, m.viewBottom)} px)`);
    assert.deepEqual(m.between, [], `${width}×${height}: nothing between the bar and the thread`);
  }
  await page.locator("[data-test=runnav] .runnav__now").click();
  await page.locator("[data-test=runnav] [role=option]").last().click();
  await page.waitForFunction(() => document.querySelector("[data-test=runnav] .runnav__now b")?.textContent === "run 1");
  await page.getByRole("button", { name: /Arbre/ }).click();
  await page.locator("[data-test=runnav]").waitFor({ state: "detached" });
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a link in the meta of a compact header is seen when Tab reaches it: the clip lifts while it holds the focus", EACH, async () => {
  await page.setViewportSize({ width: 1200, height: 800 });
  await page.goto(`${BASE}/instance`);
  await page.locator("[data-test=product]").waitFor();
  await hydrated();   // a node added before the page is hydrated is a mismatch, which Vue drops: the page would not scroll
  // A wedge makes the page scroll; a read the page polls may draw its column again and drop it, so it is put back each time.
  await page.evaluate(() => {
    const wedge = document.createElement("div");
    wedge.style.height = "2000px";
    const keep = () => { if (!wedge.isConnected) document.querySelector(".page__main")?.append(wedge); };
    window.__wedge = new MutationObserver(keep);
    window.__wedge.observe(document.body, { childList: true, subtree: true });
    keep();
  });
  try {
    await page.evaluate(() => scrollTo(0, 400));
    await page.waitForFunction(() => document.querySelector(".page").hasAttribute("data-compact"));
    // From the header's title (a click sets where the keyboard goes on from), one Tab leads to the link that follows it. A click of the mouse at its place: a
    // locator's click first scrolls what it judges clipped into view, which took the page back to the top and the header out of compact.
    const title = await page.locator(".page-title").boundingBox();
    await page.mouse.click(title.x + Math.min(8, title.width / 2), title.y + title.height / 2);
    const before = await page.evaluate(() => scrollY);
    await page.keyboard.press("Tab");
    const reached = await page.evaluate(() => document.activeElement?.matches("[data-test=product]") ?? false);
    assert.ok(reached, "Tab did not reach the product's link");
    const seen = await page.evaluate(() => {
      const link = document.querySelector("[data-test=product]");
      const r = link.getBoundingClientRect();
      const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return { top: r.top, bottom: r.bottom, width: r.width, hit: link.contains(hit), scroll: scrollY, compact: document.querySelector(".page").hasAttribute("data-compact"), head: document.querySelector(".page-head").getBoundingClientRect().bottom };
    });
    assert.ok(seen.compact, `the header is no more compact: the scroll went from ${before} to ${seen.scroll}`);
    assert.ok(seen.hit, "what is at the link's place is not the link: it is clipped");
    assert.ok(seen.width > 20 && seen.top >= 52 && seen.bottom <= seen.head + 1, `the link is at ${seen.top}–${seen.bottom}, under the bar or out of the header (${seen.head})`);
  } finally {
    await page.evaluate(() => window.__wedge?.disconnect());
  }
});

test("a handler refused a delegation outside its board's team asks the Director on its card instead of looping or going around", EACH, async () => {
  mkdirSync(join(instance, "agents"), { recursive: true });
  const writer = agentNamed("Écrivain"), stranger = agentNamed("Étranger");
  const borne = await boardNamed("Borne", () => LIVRAISON.replace('name = "Livraison"\n', `name = "Borne"\nrecruits = ["${writer}"]\n`).replace('id = "answer"', 'id = "answer"\nanswers = "question"').replace(
    "[[types.journal]]", '[[types.journal]]\nid = "question"\nlabel = "Question"\nby = "session"\n\n[[types.journal]]'));
  const brief = `Livre.\nASSIGN_OR_ASK to=${stranger} name=refusee ask=Puis-je confier ceci à l'Étranger, qui n'est pas de l'équipe ?`;
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une délégation hors équipe", board: borne, brief }) })).json();
  let journal = [];
  for (let i = 0; i < 300 && !journal.some((l) => l.kind === "question"); i++) {
    journal = (await (await gateway(`/cards/${id}`)).json().catch(() => ({}))).journal ?? [];
    if (!journal.some((l) => l.kind === "question")) await new Promise((r) => setTimeout(r, 200));
  }
  assert.match(journal.find((l) => l.kind === "question")?.text ?? "", /Puis-je confier ceci à l'Étranger/);
  const born = JSON.parse(debussy("session", "list", "--json").stdout).sessions.map((x) => x.name);
  assert.ok(!born.some((n) => n.includes("refusee")), `nothing was born of the refused delegation: ${born}`);
});

test("a session's progress on a card is signed by that session, through the launcher and its token, never by the Director", EACH, async () => {
  // the gateway runs on a port of its own (never 3151) and the run is told nothing of it but its token: the launcher finds the gateway all the same
  assert.notEqual(GATEWAY, 3151);
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((ok) => setTimeout(ok, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte au journal signé", board: "livraison" }) })).json();
  const note = "Signé par le jeton de la session.";
  const r = await gateway(`/sessions`, { method: "POST", headers: json, body: JSON.stringify({ name: "signataire", text: `Note.\nPROGRESS card=${id} text=${note}`, start: { cwd: tmp } }) });
  assert.ok(r.ok, `start: ${r.status}`);
  const lineOf = async () => ((await (await gateway(`/cards/${id}`)).json()).journal ?? []).find((l) => l.text === note);
  let line;
  for (let i = 0; i < 300 && !(line = await lineOf()); i++) await new Promise((ok) => setTimeout(ok, 200));
  assert.ok(line, "the session's progress reached the card's journal, so the launcher found the gateway on its port");
  const signed = JSON.stringify(line);
  assert.match(signed, /signataire/, `the line carries the session as its actor: ${signed}`);
  assert.doesNotMatch(signed, /director/i, `the Director does not sign what a session wrote: ${signed}`);
});

test("what an agent's sessions cost is read in its Coûts tab, and what a card that delegated cost, split on its timeline", EACH, async () => {
  // a card whose handler delegates once (the fake claude runs the line); each run costs 0.03 $, so there is a figure to read
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  mkdirSync(join(instance, "agents"), { recursive: true });   // a writer: the handler may delegate to any agent declared
  writeFileSync(join(instance, "agents", "writer.toml"), 'instructions = "Tu écris."\n');
  const brief = "Livre.\nASSIGN to=writer name=cout-sous brief=Fais la partie.";
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte qui délègue", board: "livraison", brief }) })).json();
  let cost;
  for (let i = 0; i < 300 && !(cost?.parts.length > 1 && cost.total_usd > 0.05); i++) {
    cost = await (await gateway(`/cards/${id}/cost`)).json().catch(() => undefined);
    if (!(cost?.parts.length > 1 && cost.total_usd > 0.05)) await new Promise((r) => setTimeout(r, 200));
  }
  for (let i = 0; i < 150 && (await (await gateway(`/sessions`)).json()).capacity.running; i++) await new Promise((r) => setTimeout(r, 200));   // the handler woken by its delegate has ended: a session that runs is a hollow point, its cost said provisional
  await page.goto(`${BASE}/agents/card-handler?view=costs`);
  if (page.url().includes("/login")) {   // run alone, the browser is not yet at the door's other side
    await page.goto(`${BASE}/login#${key}`);
    await page.waitForURL((u) => !u.pathname.startsWith("/login"));
    await page.goto(`${BASE}/agents/card-handler?view=costs`);
  }
  await hydrated();
  const costs = page.locator("[data-test=agent-costs]");
  await costs.locator("[data-test=agent-cost-figures]").waitFor();
  assert.equal(await costs.locator("[data-test=agent-cost-figures] > *").count(), 3);
  const points = costs.locator("[data-test=agent-cost-chart] .line-chart__point");
  await points.first().waitFor();
  assert.match((await points.first().getAttribute("aria-label")) ?? "", /\d\d:\d\d · \d+,\d\d\s\$US$/);
  const usual = costs.locator("[data-test=agent-cost-usual]");   // the note says the usual range once the agent has run enough sessions (8), else why there is no band: how many it has run by now depends on the tests before this one
  const said = await usual.innerText();
  assert.match(said, /^(histoire insuffisante \(\d+\/8\) sur |plage habituelle .+ · \d+ sessions?, )/);
  if (said.startsWith("histoire")) assert.equal(await costs.locator(".line-chart__band").count(), 0);
  assert.equal(await costs.locator("[data-tone], [data-test=agent-cost-chart] .warn").count(), 0);
  assert.equal(await costs.locator("[data-test=agent-costs-detail]").getAttribute("data-open"), null);
  await costs.locator("[data-test=agent-costs-detail] .fold__head").click();
  await page.locator("[data-test=agent-delegations] [data-test=agent-delegated]", { hasText: "writer" }).waitFor();
  await page.locator("[data-test=agent-runs]").waitFor();
  for (const dark of [false, true]) {
    await page.evaluate((on) => document.documentElement.classList.toggle("dark", on), dark);
    assert.ok(await points.first().isVisible(), `the points are drawn (dark: ${dark})`);
    const [fill, accent] = await points.first().evaluate((el) => {   // the points wear the theme's accent, not the default black
      const probe = Object.assign(document.createElement("i"), { style: "color: var(--sk-accent)" });
      document.body.append(probe);
      const accent = getComputedStyle(probe).color;
      probe.remove();
      return [getComputedStyle(el).fill, accent];
    });
    assert.equal(fill, accent, `the points take the accent (dark: ${dark})`);
  }
  await page.locator("[data-test=agent-cost-window] button", { hasText: "7 jours" }).click();
  await page.waitForURL(/window=7/);
  await costs.locator("[data-test=agent-cost-figures]").waitFor();
  await usual.filter({ hasText: /(sur 7 jours|7 derniers jours)$/ }).waitFor();
  await points.first().focus();   // a point is a button and Enter opens its session; a click may land on the point that covers it, the agent having run many sessions by now
  await page.keyboard.press("Enter");
  await page.waitForURL(/\/observability\/sessions\/[^/]+$/);
  await page.goBack();
  await hydrated();
  await page.goto(`${BASE}/boards/livraison/cards/${id}`);
  await goTab("timeline");
  const split = page.locator("[data-test=card-cost]");
  await split.locator("[data-test=card-cost-total]").waitFor();
  assert.ok((await page.locator("[data-test=card-cost-parts] [data-test=card-cost-row]").count()) >= 2);
  assert.match(await page.locator("[data-test=card-cost-parts]").innerText(), /writer/);
  assert.ok((await page.locator("[data-test=card-cost-models] [data-test=card-cost-row]").count()) >= 1);
  assert.ok((await page.locator("[data-test=card-cost-phases] [data-test=card-cost-row]").count()) >= 1);
});

test("453:C9 the handler of a card delegates: its conversation shows the delegation at work, then having given back, then gives the hand back to the result", EACH, async () => {
  // the faked delegate is held (`[tenu:<path>]`, fake-claude.py) after its first tool, then the handler after it: the clock decides nothing
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  mkdirSync(join(instance, "agents"), { recursive: true });
  writeFileSync(join(instance, "agents", "writer.toml"), 'instructions = "Tu écris."\ntitle = "Rédactrice"\n');
  const gate = join(tmp, "tenu-453");
  const brief = `Livre.\nASSIGN to=writer name=tenu-sous brief=[tenu:${gate}] Fais la partie.`;
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte qui délègue, tenue", board: "livraison", brief }) })).json();
  const { context, page: view } = await visitor();
  const seen = [];
  const headClear = async () => {
    const [name, state, open] = await view.locator("[data-test=card-delegation]").first().evaluate((el) => [".deleg__name", ".deleg__state", "[data-test=card-delegation-open]"]
      .map((part) => { const { x, y, width, height } = el.querySelector(part).getBoundingClientRect(); return { x, y, width, height }; }));   // in one go: the conversation follows its end between two measures
    assert.ok([name, state, open].every((box) => box.width && box.height), `the header draws all three: ${JSON.stringify({ name, state, open })}`);
    const apart = (a, b) => a.x + a.width <= b.x + 0.5 || b.x + b.width <= a.x + 0.5 || a.y + a.height <= b.y + 0.5 || b.y + b.height <= a.y + 0.5;
    assert.ok(apart(name, state) && apart(state, open) && apart(name, open), `the header is clear: ${JSON.stringify({ name, state, open })}`);
  };
  const shot = async (name) => { if (!process.env.E2E_SHOTS) return; await view.evaluate((m) => { document.documentElement.classList.toggle("dark", m === "dark"); document.documentElement.classList.toggle("light", m === "light"); }, process.env.E2E_SHOT_SCHEME ?? "light"); await view.screenshot({ path: join(process.env.E2E_SHOTS, `453-delegation-${name}.png`) }); };   // for a demo, not a check
  view.on("pageerror", (e) => seen.push(e.message));
  view.on("console", (m) => m.type() === "error" && seen.push(m.text()));
  try {
    const block = view.locator("[data-test=card-delegation]");
    const url = `${BASE}/boards/livraison/cards/${id}`;
    let ssr = "";
    for (let i = 0; i < 100 && !ssr.includes('data-test="card-delegation"'); i++) {
      ssr = await (await view.context().request.get(url)).text();
      if (!ssr.includes('data-test="card-delegation"')) await new Promise((r) => setTimeout(r, 200));
    }
    assert.ok(ssr.includes('data-test="card-delegation"'), "the delegation at work is in the first HTML");
    await view.goto(url);
    await view.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await block.first().waitFor();
    assert.equal(await block.first().getAttribute("data-state"), "running");
    const text = await block.first().innerText();
    assert.match(text, /travaille/);
    assert.match(text, /\d+ s|\d+ min/, "its time");
    await block.first().locator("[data-test=card-delegation-doing]").getByText(/Travaille… · Skill tdd/).waitFor();
    assert.equal(await block.first().locator("[data-test=card-delegation-open]").getAttribute("href").then((h) => /\/observability\/sessions\//.test(h ?? "")), true, "the link leads to its conversation");
    await headClear();
    await shot("1-travaille-replie");
    const first = await block.first().locator("time").innerText();
    await view.waitForFunction((was) => document.querySelector("[data-test=card-delegation] time")?.textContent !== was, first);
    const toggle = block.first().locator("[data-test=card-delegation-toggle]");
    await toggle.click();
    assert.equal(await toggle.getAttribute("aria-expanded"), "true");
    await block.first().locator("[data-test=card-delegation-steps] [data-test=work] [data-test=tool]").getByText(/Skill/).first().waitFor();
    assert.ok(await block.first().locator("[data-test=card-delegation-ask-full]").innerText().then((t) => /Fais la partie/.test(t)), "its whole request");
    await shot("2-travaille-deplie");
    await toggle.click();
    assert.equal(await block.first().locator("[data-test=card-delegation-steps]").count(), 0);
    await view.setViewportSize({ width: 390, height: 800 });
    // What is painted: the pane is a strip at this width, so the block is put into it and each box cut to it, in one go (no
    // follow of the end between the two). A box scrolled out of the strip covers nothing, whatever its rectangle says.
    const boxes = () => view.evaluate(() => {
      document.querySelector("[data-test=card-delegation]").scrollIntoView({ block: "start", behavior: "instant" });
      return ["card-delegation", "card-tell", "card-talk-badge"].map((name) => {
        const el = document.querySelector(`[data-test=${name}]`);
        if (!el?.checkVisibility()) return null;
        let { left, top, right, bottom } = el.getBoundingClientRect();
        const clip = el.closest(".chat__scroll")?.getBoundingClientRect();
        if (clip) ({ left, top, right, bottom } = { left: Math.max(left, clip.left), top: Math.max(top, clip.top), right: Math.min(right, clip.right), bottom: Math.min(bottom, clip.bottom) });
        return right > left && bottom > top ? { x: left, y: top, width: right - left, height: bottom - top } : null;
      }).filter(Boolean);
    });
    const apart = (a, b) => a.x + a.width <= b.x + 0.5 || b.x + b.width <= a.x + 0.5 || a.y + a.height <= b.y + 0.5 || b.y + b.height <= a.y + 0.5;
    await view.waitForTimeout(800);   // the pane has taken its new height and followed its end
    const found = await boxes();
    assert.ok(found.length >= 2, "the block and the field are on screen");
    for (let i = 0; i < found.length; i++) for (let j = i + 1; j < found.length; j++) assert.ok(apart(found[i], found[j]), `the boxes ${i} and ${j} are disjoint`);
    await block.first().evaluate((el) => el.scrollIntoView({ block: "start" }));
    await headClear();
    await shot("4-etroit-390");   // the pane around the block shows only a strip at this width: the block is put at its top
    await view.setViewportSize({ width: 1200, height: 800 });
    writeFileSync(gate, "");   // the delegate gives back; the handler, held, has not taken the hand back
    await view.locator("[data-test=card-delegation][data-state=done]").waitFor();
    const done = await block.first().innerText();
    assert.match(done, /a rendu/);
    assert.match(done, /0,03\s\$US/, "its cost");
    assert.equal(await block.first().locator("[data-test=card-delegation-doing]").count(), 0, "no step line once it gave back");
    await headClear();
    await shot("3-a-rendu");
    writeFileSync(`${gate}.handler`, "");
    await block.first().waitFor({ state: "detached" });
    await shot("5-apres-sans-bloc");
    assert.deepEqual(seen.filter((e) => !/40[14]/.test(e)), [], "no error, no hydration warning");
  } finally {
    await context.close();
  }
});

test("the Director converses with an agent from its page: a message and its answer, a new conversation, one archived", EACH, async () => {
  // last of the file: the agent it plays stays listed on the Agents page; every agent is conversed with (ADR 0050)
  mkdirSync(join(instance, "agents"), { recursive: true });
  writeFileSync(join(instance, "agents", "air.toml"), 'instructions = "Tu crées des agents."\n');
  mkdirSync(join(instance, "personas"), { recursive: true });
  writeFileSync(join(instance, "personas", "air.toml"), 'name = "AIR"\n');
  writeFileSync(join(instance, "cast.toml"), 'air = "air"\n');   // who plays it: the cast's line, never the agent's file (ADR 0096)
  const shot = (name) => process.env.E2E_SHOTS && page.screenshot({ path: join(process.env.E2E_SHOTS, name) });
  await page.goto(`${BASE}/agents/air`);
  const open = page.locator("[data-test=talk-open]");
  await open.waitFor();
  await hydrated();
  await shot("1-page.png");
  if (process.env.E2E_SHOTS) await page.locator("[data-test=app-header], header").first().screenshot({ path: join(process.env.E2E_SHOTS, "card-23-agent-page-entete.png") });   // for a demo, not a check
  await open.click();
  const panel = page.locator("[role=dialog]:not([data-test=rail-peek])");
  await panel.locator("[data-test=talk-start]").waitFor();
  await shot("2-panneau-vide.png");
  await panel.locator("[data-test=talk]").fill("Que sais-tu de nos agents ?");
  await panel.getByRole("button", { name: "Dire à l'agent" }).click();
  await panel.locator("[data-test=chat] [data-test=bubble]").getByText("Que sais-tu de nos agents ?", { exact: true }).waitFor();
  // the fake claude's answer: its last word stays, what it said on the way folds into « Travail » once the run ends
  await panel.locator("[data-test=chat]").getByText("Réponse à : Que sais-tu de nos agents ?").first().waitFor();
  await shot("3-message-et-reponse.png");
  const pick = panel.locator("[data-test=talk-pick]");
  await pick.getByRole("button", { name: "+ Nouvelle conversation" }).click();
  await panel.locator("[data-test=talk]").fill("Un autre sujet.");
  await panel.getByRole("button", { name: "Dire à l'agent" }).click();
  await panel.locator("[data-test=chat] [data-test=bubble]").getByText("Un autre sujet.", { exact: true }).waitFor();
  assert.equal(await pick.getByRole("button").count(), 3);
  await shot("4-deux-conversations.png");
  // archiving has no button in the panel: it is the session's (its page); the panel then says the conversation is archived
  const names = await pick.getByRole("button").allInnerTexts();
  const archived = await gateway(`/sessions/${names[1]}/archive`, { method: "POST", headers: json, body: "{}" });
  assert.equal(archived.status, 200);
  await page.goto(`${BASE}/agents/air`);
  await page.locator("[data-test=talk-open]").click();
  await pick.getByRole("button", { name: `${names[1]} (archivée)` }).waitFor();
  await page.keyboard.press("Escape");
});

test("an agent's page names whom each action talks to: « Converser » and « Faire évoluer ▾ », their helps shown, each opening on its interlocutor", EACH, async () => {
  await page.goto(`${BASE}/agents/air`);
  await hydrated();
  const actions = page.locator(".page-head");
  await actions.locator("[data-test=talk-open]").waitFor();
  await actions.locator("[data-test=agent-evolve]").waitFor();
  assert.equal(await actions.getByText("Discuter").count(), 0);
  const panel = page.locator("[role=dialog][data-side=right]");   // the side panel: the menu's own content is a dialog too
  await page.locator("[data-test=agent-evolve]").click();
  const items = page.locator("[data-test=agent-evolve-items]");
  await items.getByText("Ouvre une demande suivie, avec son handler, où vous êtes mené.").waitFor();
  await items.getByText("Ouvre un suivi dans l'instance : un agent y relit ses missions et propose un changement.").waitFor();
  await items.getByRole("menuitem", { name: /Demander une évolution/ }).click();
  const asked = page.locator("[data-test=ask-evolution][data-from='agent:air']");
  await asked.waitFor();
  assert.match(await asked.locator("[data-test=ask-evolution-to]").innerText(), /Auto-amélioration[\s\S]*AIR/);
  await page.keyboard.press("Escape");
  await asked.waitFor({ state: "detached" });
  await page.locator("[data-test=talk-open]").click();
  await panel.getByText("Conversation avec AIR").waitFor();
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "detached" });
  await page.locator("[data-test=agent-evolve]").click();
  await page.locator("[data-test=agent-evolve-items]").getByRole("menuitem", { name: /Apprendre de ses missions/ }).click();
  await page.locator("[data-test=agent-learn-among]").waitFor();
  await page.keyboard.press("Escape");
});

// An agent wears one face everywhere. Its persona's image is a one-pixel PNG of the instance's avatars/.
const faced = (id, name) => {
  mkdirSync(join(instance, "agents"), { recursive: true });
  mkdirSync(join(instance, "personas"), { recursive: true });
  mkdirSync(join(instance, "avatars"), { recursive: true });
  writeFileSync(join(instance, "agents", `${id}.toml`), 'instructions = "Tu portes un visage."\n');
  writeFileSync(join(instance, "personas", `${id}.toml`), `name = "${name}"\nface = "avatars/${id}.png"\n`);
  writeFileSync(join(instance, "avatars", `${id}.png`), Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64"));
  const cast = join(instance, "cast.toml");
  // one line per agent: a second test that faces the same id replaces its line (a key twice makes cast.toml invalid, and `agent create` then fails for every test after)
  const kept = (existsSync(cast) ? readFileSync(cast, "utf8") : "").split("\n").filter((l) => l && !l.startsWith(`${id} `) && !l.startsWith(`${id}=`));
  writeFileSync(cast, `${[...kept, `${id} = "${id}"`].join("\n")}\n`);
};

test("510:C1 the header of an agent's page opens on its face, before its name; compact, the face stays; with no image, its initial", EACH, async () => {
  faced("ondine", "Ondine");
  await page.goto(`${BASE}/agents/ondine`);
  await hydrated();
  const head = page.locator(".agent-head");
  await head.waitFor();
  assert.equal(await head.locator("> img.persona__face").count(), 1);
  assert.match(await head.innerText(), /^Ondine$/);
  assert.equal(await head.evaluate((el) => el.firstElementChild?.tagName), "IMG", "the face comes before the name");
  await page.evaluate(() => { document.querySelector(".page")?.setAttribute("data-compact", ""); });
  assert.equal(Math.round((await head.locator("> .persona__face").boundingBox()).width), 28, "compact, the face is the medium one");
  await page.goto(`${BASE}/agents/air`);
  await hydrated();
  assert.equal(await page.locator(".agent-head > img").count(), 0);
  assert.equal((await page.locator(".agent-head > .persona__initial").innerText()).trim(), "A");
});

test("510:C5 a face that does not load is never a broken image: cold, the agent's page and the board draw initials", EACH, async () => {
  const ondine = agentNamed("Ondine");
  faced(ondine, "Ondine");
  const before = errors.length;
  await page.route("**/api/agents/*/face", (r) => r.fulfill({ status: 404 }));
  try {
    await page.goto(`${BASE}/agents/${ondine}`);
    await hydrated();
    await page.locator(".agent-persona .persona__initial[data-test=agent-face]").waitFor();
    assert.equal(await page.locator("img[src*='/face']").count(), 0, "no image tag left on the agent's page: header, rail");
    assert.equal((await page.locator(".agent-head > .persona__initial").innerText()).trim(), "O");
    const equipe = await boardNamed("Visages", () => `[board]\nname = "Visages"\nsteward = "${ondine}"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n`);
    await page.goto(`${BASE}/boards/${equipe}`);
    await hydrated();
    await page.locator(".persona__initial").first().waitFor();
    assert.equal(await page.locator("img[src*='/face']").count(), 0, "no image tag left on the board");
  } finally { await page.unroute("**/api/agents/*/face"); }
  errors.splice(before).forEach((e) => assert.match(e, /status of 404 .*\/face\)/));
});

test("510:C5 the two maps drawn in SVG, the workflow and the card's relations, fall back to the initial and the glyph when a face does not load, cold", EACH, async () => {
  const ondine = agentNamed("Ondine");
  const cast = join(instance, "cast.toml");   // `agent create` may cast a persona itself: `faced` casts its own, one line per agent
  if (existsSync(cast)) writeFileSync(cast, readFileSync(cast, "utf8").split("\n").filter((l) => !l.startsWith(`${ondine} `) && !l.startsWith(`${ondine}=`)).join("\n"));
  faced(ondine, "Ondine");
  const carte = await boardNamed("Cartes", () => [
    `[board]\nname = "Cartes"\nsteward = "${ondine}"`,
    `[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "build"\nlabel = "Fabrication"\nfrom = ["todo"]\nsteward = "${ondine}"\n[[states]]\nid = "done"\nlabel = "Fait"\nfrom = ["build"]`,
    `[[types]]\nid = "carte"\nlabel = "Carte"\nhandler = "${ondine}"`,
  ].join("\n") + "\n");
  const card = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte à visage", board: carte, brief: "Livre." }) })).json();
  await gateway(`/cards/${card.id}/relaunch`, { method: "POST", headers: json, body: "{}" });
  const workflow = () => page.locator("[data-test=board-settings-states]");
  const open = async () => {
    await page.goto(`${BASE}/instance/boards/${carte}`);
    await hydrated();
    await page.click("[data-test=board-tile-states]");
    await workflow().locator("[data-test=board-flow-state-build]").waitFor();
  };
  const relations = async () => {
    await page.goto(`${BASE}/cards/${card.id}?vue=echange&lecture=relations`);
    await hydrated();
    await page.locator("[data-test=relations-node]").first().waitFor();
  };
  // The face is drawn when it loads: without it, the checks below would hold of a drawing that never had one.
  await open();
  await workflow().locator("image[href*='/face']").first().waitFor({ state: "attached" });
  await relations();
  await page.locator("[data-test=relations] image[href*='/face']").first().waitFor({ state: "attached" });
  const before = errors.length;
  await page.route("**/api/agents/*/face", (r) => r.fulfill({ status: 404 }));
  try {
    await open();
    await workflow().locator(".board-flow__initial").first().waitFor();
    assert.equal(await workflow().locator("image[href*='/face']").count(), 0, "the workflow draws no image that failed");
    assert.equal((await workflow().locator("[data-test^=board-flow-face-build-] .board-flow__initial").first().textContent()).trim(), "O");
    await relations();
    await page.locator("[data-test=relations-node][data-center] [data-test=relations-glyph]").waitFor();   // the handler's, once its face failed: the Director wears a glyph from the start
    assert.equal(await page.locator("[data-test=relations] image[href*='/face']").count(), 0, "the relations draw no image that failed");
  } finally { await page.unroute("**/api/agents/*/face"); }
  errors.splice(before).forEach((e) => assert.match(e, /status of 404 .*\/face\)/));
});

test("the discussions with the steward are listed on the agent's page, and one is reopened from its row", EACH, async () => {
  // Begun with the steward about the agent: the page lists what was begun.
  assert.equal((await gateway("/agents/air/discuss", { method: "POST", headers: json, body: JSON.stringify({ text: "Que penses-tu d'AIR ?" }) })).status, 201);
  const panel = page.locator("[role=dialog][data-side=right]");
  await page.goto(`${BASE}/agents/air`);
  await hydrated();
  const rows = page.locator("[data-test=agent-discussions] [data-test=discussion-row]");
  await rows.first().waitFor();
  assert.equal(await rows.count(), 1);
  assert.match(await rows.first().innerText(), /agent-air/);
  await rows.first().locator("[data-test=discussion-open]").click();
  await panel.getByText("Avec le steward · à propos de AIR").waitFor();
  await panel.locator("[data-test=chat] [data-test=bubble]").getByText("Que penses-tu d'AIR ?", { exact: true }).waitFor();
  await page.keyboard.press("Escape");
});

test("« Converser » on an agent's badge of the Agents page opens its conversation in a panel on the spot: a first message and its answer; every agent has it", EACH, async () => {
  // air.toml was written by the test above; instance-steward's file says nothing about conversing: it does all the same
  await page.goto(`${BASE}/agents`);
  await hydrated();
  const row = (id) => page.locator("[data-test=agent-row]", { has: page.locator(`a[href='/agents/${id}']`) });
  await row("air").waitFor();
  const demo = async (name) => process.env.E2E_SHOTS && page.screenshot({ path: join(process.env.E2E_SHOTS, `card-23-${name}.png`) });   // for a demo, not a check
  await demo("agents");
  assert.equal(await row("air").locator("a.agent-name").getAttribute("href"), "/agents/air");
  await row("air").locator("[data-test=talk-button]").click();
  const panel = page.locator("[role=dialog]:not([data-test=rail-peek])");
  await panel.locator("[data-test=talk]").first().waitFor();
  await page.getByRole("dialog", { name: "Conversation avec AIR" }).waitFor();
  assert.match(page.url(), /\/agents$/);
  await panel.locator("a[data-test=talk-head-agent][href='/agents/air']").waitFor();
  await panel.locator("[data-test=talk]").fill("Bonjour depuis le tableau");
  await panel.getByRole("button", { name: "Dire à l'agent" }).click();
  await panel.locator("[data-test=chat]").getByText("Réponse à : Bonjour depuis le tableau").first().waitFor();
  await panel.locator("[data-test=talk-page]").waitFor();
  await panel.locator("[data-test=title-text]").click();
  await panel.locator("[data-test=title-input]").fill("Mon titre à moi");
  await panel.locator("[data-test=title-input]").press("Enter");
  await panel.locator("[data-test=talk-head]").getByText("Mon titre à moi").waitFor();
  await demo("agents-conversation-ouverte");
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "detached" });
  await row("instance-steward").locator("[data-test=talk-button]").click();
  await panel.locator("a[data-test=talk-head-agent][href='/agents/instance-steward']").waitFor();   // the agent is read: what is typed before is the draft of another title
  await panel.locator("[data-test=talk-head-fresh]").waitFor();
  assert.equal(await panel.locator("[data-test=talk-page]").count(), 0);
  await panel.locator("[data-test=talk]").fill("Y es-tu ?");
  await panel.getByRole("button", { name: "Dire à l'agent" }).click();
  await panel.locator("[data-test=chat]").getByText("Réponse à : Y es-tu ?").first().waitFor();
  await page.keyboard.press("Escape");
});

test("a board's team is in its header: the steward's pill, five faces with their state, +N for the others, all in the team behind it; a face converses with its agent", EACH, async () => {
  // the agents that hold its posts: a click on a face opens the conversation with it (ADR 0050), its page is one click away in the team
  mkdirSync(join(instance, "agents"), { recursive: true });
  const [ravelId, satieId, lucieId, faureId, bizetId] = ["RAVEL", "SATIE", "lucie", "faure", "bizet"].map((name) => agentNamed(name));
  const equipe = await boardNamed("Équipe", () => [
    `[board]\nname = "Équipe"\nsteward = "${ravelId}"`,
    `[[states]]\nid = "todo"\nsteward = "${satieId}"\n[[states]]\nid = "done"\nfrom = ["todo"]\nsteward = "${bizetId}"`,
    `[[types]]\nid = "carte"\nhandler = "${lucieId}"`,
    `[watch]\nsteward = "${faureId}"\nstalled = "30m"`,
  ].join("\n") + "\n");
  await page.goto(`${BASE}/boards/${equipe}`);
  await hydrated();
  const pills = page.locator(".page-head [data-test=board-recruit-pills]");
  await pills.waitFor();
  const faces = pills.locator("> [data-test=board-recruit-pill]");
  await faces.first().waitFor();
  const labels = await faces.evaluateAll((els) => els.map((e) => e.getAttribute("aria-label")));
  assert.equal(labels.length, 4);
  assert.match(labels[0], /^Parler à SATIE \((au travail|au repos)\)$/);
  assert.equal(await page.locator(".page-head [data-test=board-steward-pill]").count(), 1);
  assert.equal((await pills.locator("[data-test=board-recruit-more]").innerText()).trim(), "", "nobody is left out: an icon, and the header's one « … » is « More actions »");
  assert.equal(await page.locator("[data-test=talk-button]").count(), 0);
  assert.equal(await page.locator("[data-test=page-rail] [data-test=board-recruit]").count(), 0);
  await pills.locator("[data-test=board-recruit-more]").click();
  const team = page.locator("[data-test=board-team]");
  await team.waitFor();
  assert.equal(await team.locator("[data-test=board-recruit]").count(), 5);
  assert.match(await team.locator("[data-test=board-recruit]").first().innerText(), /RAVEL/);
  assert.equal(await team.locator("[data-test=board-recruit]").first().locator("[data-head]").count(), 1);
  await team.locator("[data-test=board-recruit-page][aria-label='Voir lucie : sa page']").waitFor();
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-85-equipe.png"), clip: { x: 330, y: 40, width: 700, height: 420 } });
  await page.keyboard.press("Escape");
  await team.waitFor({ state: "detached" });
  // hovering a face opens its peek: who, its page one click away
  await faces.first().hover();
  const peek = page.locator("[data-test=peek]");
  await peek.waitFor();
  assert.match(await peek.innerText(), /SATIE/);
  assert.equal(await peek.locator("[data-test=peek-page]").getAttribute("href"), `/agents/${satieId}`);
  // a face opens the agent's panel on « En cours » (it waits for nobody yet); « Conversation » is one tab away
  await faces.first().click();
  const panel = page.locator("[role=dialog][data-state=open]");   // the team's popover, closed, may linger as it goes
  await panel.locator("[data-test=agent-work]").waitFor();
  assert.equal(await panel.locator("[data-test=talk-start]").count(), 0);
  await panel.locator("[data-test=agent-tabs] button", { hasText: "Conversation" }).click();
  await panel.locator("[data-test=talk-start]").waitFor();
  await panel.getByText("SATIE · Équipe", { exact: true }).first().waitFor();
  assert.equal((await panel.locator("[data-test=talk-context]").innerText()).trim(), "Voit les cartes et l'équipe du board · lecture seule déclarée");
  await panel.locator("[data-test=talk]").fill("Où en sont tes états ?");
  await panel.getByRole("button", { name: "Dire à l'agent" }).click();
  await panel.locator("[data-test=chat] [data-test=bubble]").getByText("Où en sont tes états ?", { exact: true }).waitFor();
  await panel.locator("[data-test=chat]").getByText("Réponse à : Où en sont tes états ?").first().waitFor();
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "detached" });
  // `e` opens the team: a line reopens the conversation the face began (only this agent's on this board), and the head's opens the steward's own panel
  await page.locator("h1.page-title").click();
  await page.keyboard.press("e");
  await team.waitFor();
  await team.locator("[data-test=board-recruit][data-awaits]", { hasText: "SATIE" }).waitFor();   // the team, read again as the panel closed: it says which tab opens
  await team.locator("[data-test=board-recruit]", { hasText: "SATIE" }).locator("[data-test=board-recruit-talk]").click();
  await panel.locator("[data-test=chat]").getByText("Où en sont tes états ?").first().waitFor();
  assert.equal(await panel.locator("[data-test=talk-pick] button").count(), 2);
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "detached" });
  await page.locator("h1.page-title").click();
  await page.keyboard.press("e");
  await team.waitFor();
  await team.locator("[data-test=board-recruit]", { hasText: "RAVEL" }).locator("[data-test=board-recruit-talk]").click();
  await page.locator("[role=dialog] [data-test=board-talk-start], [role=dialog] [data-test=board-talk]").first().waitFor();
  await page.keyboard.press("Escape");
});

part(5);

test("a board of seven agents: five faces and « +1 », a peek with the card, « En cours » with the session's line, its page, and « Conversation » for the agent that waits", EACH, async () => {
  mkdirSync(join(instance, "agents"), { recursive: true });
  const lucie = agentNamed("Lucie"), others = ["Ravel", "Satie", "Bizet", "Faure", "Debussy"].map((n) => agentNamed(`${n}-7`));
  const sept = await boardNamed("Sept", () => LIVRAISON.replace('name = "Livraison"\n', `name = "Sept"\nrecruits = ${JSON.stringify(others)}\n`).replace('handler = "card-handler"', `handler = "${lucie}"`));
  const run = heldRun("seven");
  const { id: n } = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte qui travaille", board: sept, brief: `tiens le run ${run.words}` }) })).json();
  await page.goto(`${BASE}/boards/${sept}`);
  await hydrated();
  const pills = page.locator(".page-head [data-test=board-recruit-pills]");
  const faces = pills.locator("> [data-test=board-recruit-pill]");
  await faces.first().waitFor();
  assert.equal(await faces.count(), 5);
  assert.equal((await pills.locator("[data-test=board-recruit-more] .recruit-more__rest").innerText()).trim(), "+1");
  const face = pills.locator("[data-test=board-recruit-pill][aria-label^='Parler à Lucie']");
  await face.hover();
  const peek = page.locator("[data-test=peek]");
  await peek.locator("[data-test=peek-card]").waitFor();
  assert.match(await peek.locator("[data-test=peek-card]").first().innerText(), new RegExp(`#${n}\\s+Une carte qui travaille`));
  assert.match(await peek.locator("[data-test=board-recruit-presence]").innerText(), /au travail|au repos/);
  await face.click();
  const panel = page.locator("[role=dialog][data-state=open]");
  await panel.locator("[data-test=agent-work]").waitFor();
  assert.equal(await panel.locator("[data-test=talk-start]").count(), 0);
  const line = panel.locator("[data-test=work-line]").first();
  await line.waitFor();
  assert.match(await line.innerText(), /Une carte qui travaille/);
  await line.locator("[data-test=work-session]").click();
  await page.waitForURL(/\/observability\/sessions\/[0-9a-f-]{36}$/);
  run.release();
  await page.goBack();
  await hydrated();
  const satie = pills.locator("[data-test=board-recruit-pill][aria-label^='Parler à Satie-7']");
  await satie.click();
  await panel.locator("[data-test=agent-tabs] button", { hasText: "Conversation" }).click();
  await panel.locator("[data-test=talk]").fill("Où en es-tu ?");
  await panel.getByRole("button", { name: "Dire à l'agent" }).click();
  await panel.locator("[data-test=chat]").getByText("Réponse à : Où en es-tu ?").first().waitFor();
  await page.keyboard.press("Escape");
  await panel.waitFor({ state: "detached" });
  await pills.locator("[data-test=board-recruit-pill][data-awaits][aria-label^='Parler à Satie-7']").waitFor();   // the team, read again as the panel closes: the tab it opens on is chosen from it
  await satie.click();
  await panel.locator("[data-test=talk-start], [data-test=chat]").first().waitFor();
  assert.equal(await panel.locator("[data-test=agent-work]").count(), 0);
});

// For a demo, not a check (E2E_SHOTS, E2E_SHOT_PREFIX = avant | apres): the board's header, a face's peek and its panel, light then dark. It uses only what `next` already
// draws too, so that the same file is played on both sides of the change.
test("demo: the header of a board of seven agents, a face's peek and its panel", { ...EACH, skip: !process.env.E2E_SHOTS }, async () => {
  mkdirSync(join(instance, "agents"), { recursive: true });
  const lucie = agentNamed("Lucie"), others = ["Ravel", "Satie", "Bizet", "Faure", "Debussy"].map((n) => agentNamed(`${n}-7`));
  const sept = await boardNamed("Sept", () => LIVRAISON.replace('name = "Livraison"\n', `name = "Sept"\nrecruits = ${JSON.stringify(others)}\n`).replace('handler = "card-handler"', `handler = "${lucie}"`));
  for (const mode of ["light", "dark"]) {
    const shot = (view) => page.screenshot({ path: join(process.env.E2E_SHOTS, `${process.env.E2E_SHOT_PREFIX}-${view}-${mode}.png`) });
    const run = heldRun(`seven-${mode}`);
    await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte qui travaille", board: sept, brief: `tiens le run ${run.words}` }) });
    await page.goto(`${BASE}/boards/${sept}`);
    await hydrated();
    await page.evaluate((m) => { document.documentElement.classList.toggle("dark", m === "dark"); document.documentElement.classList.toggle("light", m === "light"); }, mode);
    const face = page.locator(".page-head [data-test=board-recruit-pills] [data-test=board-recruit-pill][aria-label^='Parler à Lucie']");
    await face.waitFor();
    await page.mouse.move(600, 500);
    await page.waitForTimeout(1500);
    await shot("header");
    await face.hover();
    await page.waitForTimeout(1200);   // the peek's work is read on hover
    await shot("fiche");
    await face.click();
    await page.locator("[role=dialog][data-state=open]").waitFor();
    await page.waitForTimeout(1500);
    await shot("panneau");
    run.release();
    await page.keyboard.press("Escape");
    await page.locator("[role=dialog][data-state=open]").waitFor({ state: "detached" });
  }
});

test("the number of a recruit filters the board to its cards: the chip says how many, a reload keeps it, a search narrows it, three ways take it off", EACH, async () => {
  mkdirSync(join(instance, "agents"), { recursive: true });
  const [claraId, weberId] = ["CLARA", "WEBER"].map((name) => agentNamed(name));
  const filtre = await boardNamed("Filtre", () => [
    `[board]\nname = "Filtre"\nsteward = false\nrecruits = ["${claraId}", "${weberId}"]`,
    '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]',
    `[[types]]\nid = "carte"\nhandler = "${claraId}"`,
  ].join("\n") + "\n");
  for (const title of ["Alpha", "Beta", "Gamma"]) await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board: filtre }) });
  await page.goto(`${BASE}/boards/${filtre}`);
  await hydrated();
  const cards = page.locator("[data-test=board-card]");
  const team = page.locator("[data-test=board-team]");
  const missionsOf = async (name) => {   // the numbers are in the team behind « +N », which a click on one closes
    if (!(await team.isVisible())) await page.locator("[data-test=board-recruit-more]").click();
    return team.locator("[data-test=board-recruit]", { hasText: name }).locator("[data-test=board-recruit-missions]");
  };
  const clara = await missionsOf("CLARA");
  await clara.waitFor();
  const n = (await clara.innerText()).trim();
  assert.equal(n, "3");
  assert.equal(await team.locator("[data-test=board-recruit]", { hasText: "WEBER" }).locator("[data-test=board-recruit-missions]").count(), 0);
  await clara.click();
  const chip = page.locator("[data-test=board-agent-chip]");
  await chip.waitFor();
  await team.waitFor({ state: "detached" });
  assert.match(await chip.innerText(), new RegExp(`Cartes de CLARA · ${n}`));
  assert.equal(await (await missionsOf("CLARA")).getAttribute("aria-pressed"), "true");
  await page.keyboard.press("Escape");
  await page.waitForURL(new RegExp(`agent=${claraId}`));
  await page.reload();
  await hydrated();
  await chip.waitFor();
  assert.equal(await cards.count(), 3);
  await page.locator("[data-test=board-search]").fill("Beta");
  await page.waitForFunction(() => document.querySelectorAll("[data-test=board-card]").length === 1);
  await chip.locator("[data-test=board-agent-clear]").click();
  await chip.waitFor({ state: "detached" });
  await (await missionsOf("CLARA")).click();
  await chip.waitFor();
  await team.waitFor({ state: "detached" });   // the click closed the team: it is opened again, not caught as it goes
  await (await missionsOf("CLARA")).click();
  await chip.waitFor({ state: "detached" });
});

test("the File tab shows the line of jobs: one runs, one waits and says why, and cancelling each is confirmed", EACH, async () => {
  const run = (...args) => debussy("run", "--detach", "--", ...args);
  try {
    assert.equal(run("sleep", "120").status, 0);
    assert.equal(run("sleep", "121").status, 0);
    await page.goto(`${BASE}/observability`);
    await page.locator("[data-test=tab-File]").click();
    const running = page.locator("[data-test=queue-working] [data-test=queue-job-1]");
    const waiting = page.locator("[data-test=queue-waiting] [data-test=queue-job-2]");
    await running.waitFor();
    assert.match(await running.innerText(), /sleep 120/);
    await waiting.waitFor();
    assert.match(await waiting.innerText(), /1 job en cours sur 1 : en attente d'une place/);
    await waiting.locator("[data-test=queue-waited]").waitFor();
    assert.equal(await waiting.locator("[data-test=queue-ran]").innerText(), "");
    await page.getByRole("columnheader", { name: "Attente" }).first().waitFor();
    await waiting.click();
    await page.locator("[data-test=queue-output-empty]").getByText("Il n'a pas commencé.").waitFor();
    await page.locator("[data-test=queue-result-close]").click();   // on a narrow screen the panel is a sheet over the list: closed to reach its buttons
    await page.locator("[data-test=queue-result]").waitFor({ state: "detached" });
    await waiting.locator("[data-test=queue-cancel]").click();
    await waiting.locator("[data-test=queue-cancel-confirm]").click();
    const gone = page.locator("[data-test=queue-history] [data-test=queue-job-2]");
    await gone.waitFor();
    assert.match(await gone.innerText(), /annulé/);
    await running.locator("[data-test=queue-cancel]").click();
    await running.locator("[data-test=queue-cancel-confirm]").click();
    await page.locator("[data-test=queue-history] [data-test=queue-job-1]").waitFor();
    assert.deepEqual((await (await gateway("/queue/jobs")).json()).map((j) => j.state), ["cancelled", "cancelled"]);
  } finally {   // whatever the test left, a job that still runs is stopped
    for (const id of [1, 2]) await gateway(`/queue/jobs/${id}/cancel`, { method: "POST", headers: json, body: "{}" }).catch(() => {});
  }
});

test("the File tab's panel follows a job: « un » is there, « deux » arrives with no reload, a failure says its code, and ?job= reopens the panel", EACH, async () => {
  const run = (...args) => debussy("run", "--detach", "--", ...args);
  try {
    const first = run("sh", "-c", "echo un; sleep 3; echo deux; sleep 60");   // its id is printed: the jobs of the tests before took the first ones
    assert.equal(first.status, 0);
    const one = Number(first.stdout.trim());
    await page.goto(`${BASE}/observability/queue`);
    await page.locator(`[data-test=queue-working] [data-test=queue-job-${one}]`).click();
    const text = page.locator("[data-test=queue-output-text]");
    await text.getByText("un").waitFor();
    assert.equal(await page.locator("[data-test=queue-follow]").isChecked(), true);
    await text.getByText("deux").waitFor();
    assert.match(page.url(), new RegExp(`[?&]job=${one}\\b`));
    await page.reload();
    await page.locator("[data-test=queue-result]").waitFor();
    await page.locator("[data-test=queue-output-text]").getByText("un").waitFor();
    await page.locator("[data-test=queue-result-close]").click();
    await page.locator("[data-test=queue-result]").waitFor({ state: "detached" });
    assert.doesNotMatch(page.url(), /job=/);
    await gateway(`/queue/jobs/${one}/cancel`, { method: "POST", headers: json, body: "{}" });
    const second = run("sh", "-c", "echo Error; exit 3");
    assert.equal(second.status, 0);
    await page.goto(`${BASE}/observability/queue?job=${Number(second.stdout.trim())}`);
    await hydrated();
    await page.locator("[data-test=queue-result] [data-test=queue-ended]").getByText("code 3").waitFor();
    await page.locator("[data-test=queue-output-text]").getByText("Error").waitFor();
    await page.fill("[data-test=queue-search]", "error");   // literal, any case: the output's « Error » is marked
    await page.locator("[data-test=queue-output-text] mark").first().waitFor();
    assert.match(await page.locator("[data-test=queue-matches]").innerText(), /1 occurrence/);
    await page.keyboard.press("Escape");
    await page.locator("[data-test=queue-result]").waitFor({ state: "detached" });
  } finally {
    for (const j of await (await gateway("/queue/jobs")).json().catch(() => [])) {
      if (j.state === "queued" || j.state === "running") await gateway(`/queue/jobs/${j.id}/cancel`, { method: "POST", headers: json, body: "{}" }).catch(() => {});
    }
  }
});

test("the File tab pauses the line: a job asked then waits with « file en pause », the Home says it, and « Relancer la file » starts it", EACH, async () => {
  const run = (...args) => debussy("run", "--detach", "--", ...args);
  try {
    await page.goto(`${BASE}/observability`);
    await hydrated();   // a click on what the server drew, before the page is hydrated, does nothing
    await page.locator("[data-test=tab-File]").click();
    await page.locator("[data-test=queue-pause]").click();   // no confirmation: the gesture is reversible
    await page.locator("[data-test=queue-paused]").waitFor();
    assert.match(await page.locator("[data-test=queue-pause]").innerText(), /Relancer la file/);
    await page.locator("[data-test=tab-mark-File]").waitFor();
    assert.equal(await page.locator("[data-test=tab-mark-File]").getAttribute("aria-label"), "file en pause");
    assert.equal(run("sleep", "120").status, 0);
    const waiting = page.locator("[data-test=queue-waiting] [data-test^=queue-job-]");
    await waiting.waitFor();
    assert.match(await waiting.innerText(), /file en pause/);
    // The light says the worst part, here the line: a machine that is loaded (it is, when the suite runs beside others) would say itself, so it reads fine here.
    await page.route("**/api/host", async (route) => { const real = await route.fetch(); await route.fulfill({ response: real, json: { ...(await real.json()), level: "ok" } }); });
    await page.goto(BASE);
    await page.locator("[data-test=home-health-said]").getByText("file en pause").waitFor();
    await page.goto(`${BASE}/observability/queue`);
    await hydrated();
    await page.locator("[data-test=queue-pause]").click();
    await page.locator("[data-test=queue-working] [data-test^=queue-job-]").waitFor();
    await page.locator("[data-test=queue-paused]").waitFor({ state: "detached" });
    await page.locator("[data-test=tab-mark-File]").waitFor({ state: "detached" });
    await page.goto(`${BASE}/observability/host`);
    await page.locator("[data-test=tab-count-File]").waitFor({ state: "detached" });   // it runs: the badge counts what waits
  } finally {   // whatever the test left: the line runs again and the job is stopped
    await page.unrouteAll({ behavior: "wait" }).catch(() => {});
    await gateway("/queue/resume", { method: "POST", headers: json, body: "{}" }).catch(() => {});
    for (const j of await (await gateway("/queue/jobs")).json().catch(() => [])) {
      if (j.state === "queued" || j.state === "running") await gateway(`/queue/jobs/${j.id}/cancel`, { method: "POST", headers: json, body: "{}" }).catch(() => {});
    }
  }
});

test("a board of two repositories: each clone is there once an agent makes it, a group reads the second, and a card's diff shows the files of both", EACH, async () => {
  const gitIn = (cwd, ...args) => execFileSync("git", ["-c", "user.name=e2e", "-c", "user.email=e2e@example.org", ...NO_SIGN, ...args], { cwd });
  const api = join(aside, "github", "acme", "api.git");   // the second repository, where `github.com/acme/api` is found
  execFileSync("git", ["init", "-q", api]);
  gitIn(api, "commit", "-q", "--allow-empty", "-m", "a");
  writeFileSync(join(instance, "boards", "duo.toml"),
    '[board]\nname = "Duo"\n[[repositories]]\nid = "demo"\nrepository = "acme/demo"\nrole = "le produit"\ndefault = true\n'
    + '[[repositories]]\nid = "api"\nrepository = "acme/api"\nrole = "l\'API"\n[[states]]\nid = "todo"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  let board;
  for (let i = 0; i < 150 && !board; i++) {
    const r = await gateway("/boards/duo");
    if (r.ok) board = await r.json(); else await new Promise((r2) => setTimeout(r2, 200));
  }
  assert.deepEqual(board.board.repositories.map((r) => [r.id, r.repository, r.default]), [["demo", "acme/demo", true], ["api", "acme/api", false]]);
  assert.deepEqual(board.clones.map((c) => [c.repository, c.present]), [["demo", false], ["api", false]]);
  const clones = join(tmp, "runtime", "clones");
  for (const [repository, dir] of [["demo", "duo"], ["api", "duo+api"]]) {   // what an agent does, Debussy no longer: each repository cloned apart
    execFileSync("git", ["clone", "-q", join(aside, "github", "acme", `${repository}.git`), join(clones, dir)]);
  }
  assert.deepEqual((await (await gateway("/boards/duo")).json()).clones.map((c) => [c.repository, c.present]), [["demo", true], ["api", true]]);
  const set = await gateway("/boards/duo/groups", { method: "PUT", headers: json, body: JSON.stringify({ id: "back", assignee: "", repository: "api" }) });
  assert.equal(set.status, 200);
  const read = await (await gateway("/cards/board/duo/issues?group=back")).json();
  assert.equal(read.repository, "acme/api");
  assert.deepEqual(read.issues.map((i) => i.issue.ref), ["acme/api#12", "acme/api#7"]);
  const made = await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Deux dépôts", board: "duo" }) });
  assert.equal(made.status, 201);
  const { id } = await made.json();
  for (const [dir, file] of [["duo", "a.py"], ["duo+api", "src/x.py"]]) {
    gitIn(join(clones, dir), "checkout", "-q", "-b", `card-${id}-work`);
    mkdirSync(dirname(join(clones, dir, file)), { recursive: true });
    writeFileSync(join(clones, dir, file), "print(1)\n");
    gitIn(join(clones, dir), "add", "-A");
    gitIn(join(clones, dir), "commit", "-q", "-m", "work");
  }
  const [name, value] = cookie.split("=");   // the Director's session, so that the test does not depend on the door's tests before it
  await page.context().addCookies([{ name, value, url: BASE }]);
  await page.goto(`${BASE}/cards/${id}`);
  await openDiff();
  await page.locator("[data-test=card-change]").first().waitFor();
  const shown = await page.locator("[data-test=card-change]").allInnerTexts();
  assert.equal(shown.length, 2);
  assert.match(shown[0], /^a\.py/);
  assert.match(shown[1], /^api\/src\s+x\.py/);   // a file's folder, then its name: the second repository's id leads the folder
});

test("a card that deposited a stack of three pull requests opens on the last, and the selector reads another: the files change, the address keeps the choice", EACH, async () => {
  const gitIn = (cwd, ...args) => execFileSync("git", ["-c", "user.name=e2e", "-c", "user.email=e2e@example.org", ...NO_SIGN, ...args], { cwd });
  const remote = join(aside, "github", "acme", "pile.git");
  execFileSync("git", ["init", "-q", remote]);
  gitIn(remote, "commit", "-q", "--allow-empty", "-m", "a");
  writeFileSync(join(instance, "boards", "pile.toml"),
    '[board]\nname = "Pile"\n[[repositories]]\nid = "pile"\nrepository = "acme/pile"\ndefault = true\n[[states]]\nid = "todo"\n'
    + '[[types]]\nid = "carte"\nlabel = "Carte"\n[[types.artifacts]]\nid = "pr"\nlabel = "La PR"\nform = "link"\n');
  for (let i = 0; i < 150; i++) {
    if ((await gateway("/boards/pile")).ok) break;
    await new Promise((r) => setTimeout(r, 200));
  }
  const clone = join(tmp, "runtime", "clones", "pile");
  execFileSync("git", ["clone", "-q", remote, clone]);
  const stack = [["t1", "main", "one.py"], ["t2", "t1", "two.py"], ["t3", "t2", "three.py"]];
  const main = gitIn(clone, "rev-parse", "--abbrev-ref", "HEAD").toString().trim();
  const pulls = {};
  for (const [n, [head, base, file]] of stack.entries()) {   // what an agent does: three branches, each on the one before it, a pull request each
    gitIn(clone, "checkout", "-q", "-b", head, n ? stack[n - 1][0] : main);
    writeFileSync(join(clone, file), "print(1)\n");
    gitIn(clone, "add", "-A");
    gitIn(clone, "commit", "-q", "-m", head);
    pulls[`https://github.com/acme/pile/pull/${n + 1}`] = { state: n ? "OPEN" : "MERGED", title: `Pull ${n + 1}`, head, base: n ? base : main };
  }
  gitIn(clone, "checkout", "-q", main);
  writeFileSync(join(tmp, "runtime", "pulls.json"), JSON.stringify(pulls));
  const made = await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une pile", board: "pile" }) });
  assert.equal(made.status, 201);
  const { id } = await made.json();
  for (const url of Object.keys(pulls)) assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "pr", "--url", url).status, 0);
  const [name, value] = cookie.split("=");
  await page.context().addCookies([{ name, value, url: BASE }]);
  const files = async (...names) => {
    await page.waitForFunction((n) => JSON.stringify([...document.querySelectorAll("[data-test=card-change]")].map((e) => e.textContent.replace(/\s+/g, "").replace(/^.*\//, "").replace(/(\.py).*/, "$1"))) === JSON.stringify(n), names);
  };
  await page.goto(`${BASE}/cards/${id}?vue=diff`);
  await hydrated();
  const options = page.locator("[data-test=card-repo-pulls] a[data-pull]");
  await options.first().waitFor();
  assert.equal(await options.count(), 3);
  assert.equal(await options.nth(2).getAttribute("aria-current"), "true");
  await files("three.py");
  await options.nth(0).click();
  await page.waitForURL(/pull=\d+/);
  await files("one.py");
  await page.goBack();
  await files("three.py");
  await page.goForward();
  await files("one.py");
  await options.nth(1).click();
  await files("two.py");
  await page.reload();
  await hydrated();
  await files("two.py");
  assert.equal(await page.locator("[data-test=card-repo-pulls] a[data-pull][aria-current=true]").count(), 1);
  await options.nth(0).click();
  await files("one.py");
  const seen = page.locator("[data-test=card-diff-seen]");
  await seen.first().click();
  await page.locator("[data-test=card-diff-seen][aria-checked=true]").first().waitFor();
  await page.locator("[data-test=card-comment-add]").first().click({ force: true });
  await page.fill("[data-test=card-composer] textarea", "Sur la un");
  await page.click("[data-test=card-composer] [data-test=review-form-add]");
  await page.click("[data-test=card-queue-send]");
  await page.locator("[data-test=card-note-sent]", { hasText: "Sur la un" }).waitFor();
  await options.nth(2).click();
  await files("three.py");
  assert.equal(await page.locator("[data-test=card-note-sent]").count(), 0);
  assert.equal(await page.locator("[data-test=card-diff-seen][aria-checked=true]").count(), 0);   // seen on t1 is not seen here
  await options.nth(0).click();
  await page.locator("[data-test=card-note-sent]", { hasText: "Sur la un" }).waitFor();
  await page.locator("[data-test=card-diff-seen][aria-checked=true]").first().waitFor();
});

test("442:C2 a card armed from a pull request says it in its header, and its title is the pull request's", EACH, async () => {
  writeFileSync(join(instance, "boards", "reprise.toml"),
    '[board]\nname = "Reprise"\n[[repositories]]\nid = "reprise"\nrepository = "acme/reprise"\ndefault = true\n[[states]]\nid = "todo"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  for (let i = 0; i < 150 && !(await gateway("/boards/reprise")).ok; i++) await new Promise((r) => setTimeout(r, 200));
  const url = "https://github.com/acme/reprise/pull/7";
  const file = join(tmp, "runtime", "pulls.json");
  const named = existsSync(file) ? JSON.parse(readFileSync(file, "utf8")) : {};
  writeFileSync(file, JSON.stringify({ ...named, [url]: { state: "OPEN", title: "Reprendre la pile", head: "equipe/pile", base: "main" } }));
  const armed = await gateway("/cards/arm", { method: "POST", headers: json, body: JSON.stringify({ board: "reprise", pull: "#7" }) });
  assert.equal(armed.status, 201);
  const { id, title } = await armed.json();
  assert.equal(title, "Reprendre la pile");
  const [name, value] = cookie.split("=");
  await page.context().addCookies([{ name, value, url: BASE }]);
  await page.goto(`${BASE}/cards/${id}`);
  await hydrated();
  assert.equal(await page.locator("[data-test=card-pull]").innerText(), "PR acme/reprise#7");
  assert.equal(await page.locator("[data-test=card-pull]").getAttribute("href"), url);
});

test("from the rail of a board of two repositories, the clone's page dates the last fetch, counts the branches and passes from one repository to the other", EACH, async () => {
  const gitIn = (cwd, ...args) => execFileSync("git", ["-c", "user.name=e2e", "-c", "user.email=e2e@example.org", ...NO_SIGN, ...args], { cwd });
  const api = join(aside, "github", "acme", "api.git");
  if (!existsSync(api)) {
    execFileSync("git", ["init", "-q", api]);
    gitIn(api, "commit", "-q", "--allow-empty", "-m", "a");
  }
  writeFileSync(join(instance, "boards", "twin.toml"),
    '[board]\nname = "Twin"\n[[repositories]]\nid = "demo"\nrepository = "acme/demo"\ndefault = true\n'
    + '[[repositories]]\nid = "api"\nrepository = "acme/api"\n[[states]]\nid = "todo"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  let board;
  for (let i = 0; i < 150 && !board; i++) {
    const r = await gateway("/boards/twin");
    if (r.ok) board = await r.json(); else await new Promise((r2) => setTimeout(r2, 200));
  }
  const clones = join(tmp, "runtime", "clones");
  for (const [repository, dir] of [["demo", "twin"], ["api", "twin+api"]]) {   // what an agent does: each repository cloned apart
    execFileSync("git", ["clone", "-q", join(aside, "github", "acme", `${repository}.git`), join(clones, dir)]);
  }
  gitIn(join(clones, "twin"), "branch", "work-a");
  gitIn(join(clones, "twin"), "worktree", "add", "-q", join(tmp, "wt-twin"), "work-a");
  const paths = Object.fromEntries((await (await gateway("/boards/twin")).json()).clones.map((c) => [c.repository, c.path]));
  const [name, value] = cookie.split("=");
  await page.context().addCookies([{ name, value, url: BASE }]);
  await page.goto(`${BASE}/boards/twin`);
  await page.locator("[data-test=board-clone-link]").click();
  await page.locator("[data-test=clone]").waitFor();
  assert.match(page.url(), /\/boards\/twin\?view=clone$/);
  assert.equal(await page.locator("[data-test=clone-path]").innerText(), paths.demo);
  assert.match(await page.locator("[data-test=clone-fetch]").innerText(), /Dernier fetch · jamais/);   // a clone made by `git clone` has no FETCH_HEAD: the page says so
  await page.locator("[data-test=clone-graph]").waitFor();
  assert.equal(await page.locator("[data-test=clone-leaf]").count(), 1);   // a leaf per branch but the trunk, work-a: the trunk's is its own
  assert.ok(await page.locator("[data-test=clone-trunk-leaf]").isVisible(), "the trunk's head is drawn");
  assert.equal(await page.locator("[data-test=clone-leaf]", { hasText: "work-a" }).count(), 1);
  assert.match(await page.locator("[data-test=clone-count-rest]").innerText(), /\d/);
  assert.match(await page.locator("[data-test=clone-counts]").innerText(), /Tronc\s*main[\s\S]*Branches\s*1\b/);
  // The keyboard: j walks the branches, Enter opens the panel of the one chosen, with its worktree's path, and Échap closes it.
  await page.setViewportSize({ width: 1200, height: 720 });   // the tree is under the window's foot
  const chosen = () => page.evaluate(() => document.querySelector("[role=treeitem][aria-selected=true]")?.getAttribute("aria-label"));
  for (let i = 0; i < 3 && (await chosen()) !== "work-a"; i++) await page.keyboard.press("j");
  assert.equal(await chosen(), "work-a");
  // The page follows the branch chosen, its header turns compact, and it stays there: the browser, anchoring its scroll on a text for screen readers, took it back to its top.
  await page.waitForFunction(() => document.querySelector(".page").hasAttribute("data-compact"));
  const followed = await page.evaluate(() => new Promise((done) => setTimeout(() => {
    const { top, bottom } = document.querySelector("[role=treeitem][aria-selected=true]").getBoundingClientRect();
    done({ compact: document.querySelector(".page").hasAttribute("data-compact"), inView: top >= 0 && bottom <= innerHeight });
  }, 300)));
  assert.deepEqual(followed, { compact: true, inView: true });
  await page.keyboard.press("Enter");
  await page.locator("[data-test=clone-panel]").waitFor();
  assert.match(await page.locator("[data-test=panel-path]").innerText(), /wt-twin$/);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("[data-test=clone-panel]"));
  // The filter is the board's own search: f goes to it, a word dims the branches that do not answer, and emptying the search brings them back.
  await hydrated();
  await page.keyboard.press("f");
  await page.waitForFunction(() => document.activeElement?.matches("[data-test=board-search]"));
  await page.keyboard.type("zzz-nothing");
  await page.locator("[data-test=clone-nomatch]").waitFor();
  await page.evaluate(() => scrollTo(0, 0));   // the page scrolled while the branches were dimmed, the header turned compact and drew no field: back at its top it draws it
  await page.locator("[data-test=board-search]").fill("");
  await page.waitForFunction(() => !document.querySelector("[data-test=clone-nomatch]"));
  await page.setViewportSize({ width: 375, height: 800 });
  await page.waitForFunction(() => document.querySelector("[data-test=clone-graph]")?.getAttribute("data-narrow") !== null);
  const box = await page.locator("[data-test=clone-graph]").locator("xpath=ancestor::*[contains(@class, 'clone-tree-box')]").boundingBox();   // the window the tree is seen through: it scrolls inside it when its geometry needs more
  // that it stays vertical is proven on a tree of several branches (cardCloneLayout.test.ts): this one has a single branch
  assert.ok(box.width <= 375, `fits the window: ${box.width}`);
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.locator("[data-test=clone-repository]").selectOption("api");
  await page.waitForFunction((path) => document.querySelector("[data-test=clone-path]")?.textContent === path, paths.api);
  assert.match(page.url(), /repository=api/);
  await page.locator("[data-test=clone-trunk-leaf]").waitFor();
  assert.equal(await page.locator("[data-test=clone-leaf]").count(), 0);
});

test("476:C1 C2 C6 C8 a board's clone is the fourth tab of its page: a click opens it under the header, the old address leads there, the compact header has it, the crumb names the board alone", EACH, async () => {
  const warned = [];
  const listen = (m) => m.type() === "warning" && /hydrat/i.test(m.text()) && warned.push(m.text());
  page.on("console", listen);
  writeFileSync(join(instance, "boards", "tab476.toml"),
    '[board]\nname = "Tab476"\n[[repositories]]\nid = "demo"\nrepository = "acme/demo"\ndefault = true\n[[states]]\nid = "todo"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  for (let i = 0; i < 150; i++) {
    if ((await gateway("/boards/tab476")).ok) break;
    await new Promise((r) => setTimeout(r, 200));
  }
  execFileSync("git", ["clone", "-q", join(aside, "github", "acme", "demo.git"), join(tmp, "runtime", "clones", "tab476")]);
  const [name, value] = cookie.split("=");
  await page.context().addCookies([{ name, value, url: BASE }]);
  // from the cards, one click on Clone puts ?view=clone in the address and draws the clone under the header, the capacity still there.
  await page.goto(`${BASE}/boards/tab476`);
  await hydrated();
  await page.locator("[data-test=board-tab]").getByText("Clone", { exact: true }).click();
  await page.locator("[data-test=clone]").waitFor();
  assert.match(page.url(), /\/boards\/tab476\?view=clone$/);
  assert.ok(await page.locator("[data-test=board-capacity]").isVisible(), "the header stays");
  assert.doesNotMatch(await crumbs().innerText(), /Clone/);
  assert.match(await crumbs().innerText(), /Tab476/);
  // A direct load of the tab: the server draws the clone, or its place when git is late, which the browser hydrates without a warning.
  await page.goto(`${BASE}/boards/tab476?view=clone`);
  await hydrated();
  await page.locator("[data-test=clone]").waitFor();
  await page.goto(`${BASE}/boards/tab476/clone?repository=demo`);
  await page.waitForURL(/\/boards\/tab476\?view=clone&repository=demo$/);
  await page.locator("[data-test=clone]").waitFor();
  for (const width of [1024, 390]) {
    await page.setViewportSize({ width, height: 800 });
    const compact = page.locator("[data-test=board-tab-compact]");
    // The header turns compact once the page has scrolled past its start (AppPage; the clone's page is too short to scroll): the state is set, what it carries is read.
    // The page may draw again after the resize (the clone read lands, the route settles) and take the state with it: it is set again until the tab shows, not once.
    let shown = false;
    for (let i = 0; i < 600 && !shown; i++) {
      await page.evaluate(() => document.querySelector(".page")?.setAttribute("data-compact", ""));
      shown = await compact.getByText("Clone", { exact: true }).isVisible();
      if (!shown) await new Promise((r) => setTimeout(r, 100));
    }
    assert.ok(shown, `${width} px: the compact header reads « ${await compact.innerText().catch(() => "(absent)")} »`);
  }
  await page.setViewportSize({ width: 1200, height: 800 });
  page.off("console", listen);
  assert.deepEqual(warned, []);
});

test("476:C4 C6 a worktree whose folder is gone puts the alert dot on the Clone tab, from the cards, in the tools and in the compact header", EACH, async () => {
  const gitIn = (cwd, ...args) => execFileSync("git", ["-c", "user.name=e2e", "-c", "user.email=e2e@example.org", ...NO_SIGN, ...args], { cwd });
  writeFileSync(join(instance, "boards", "dot476.toml"),
    '[board]\nname = "Dot476"\n[[repositories]]\nid = "demo"\nrepository = "acme/demo"\ndefault = true\n[[states]]\nid = "todo"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  for (let i = 0; i < 150; i++) {
    if ((await gateway("/boards/dot476")).ok) break;
    await new Promise((r) => setTimeout(r, 200));
  }
  const clone = join(tmp, "runtime", "clones", "dot476");
  execFileSync("git", ["clone", "-q", join(aside, "github", "acme", "demo.git"), clone]);
  const [name, value] = cookie.split("=");
  await page.context().addCookies([{ name, value, url: BASE }]);
  const dot = (where) => page.locator(`[data-test=${where}] .segmented__dot`);
  const read = page.waitForResponse((r) => r.url().includes("/board/dot476/clone"));   // the one read the page makes, after its mount: listened before the visit, it may be answered before the tab shows
  await page.goto(`${BASE}/boards/dot476`);
  await hydrated();
  await page.locator("[data-test=board-tab]").getByText("Clone", { exact: true }).waitFor();
  await read;
  assert.equal(await dot("board-tab").count(), 0, "a quiet clone has no dot");
  gitIn(clone, "branch", "gone-wt");
  gitIn(clone, "worktree", "add", "-q", join(tmp, "wt-dot476"), "gone-wt");
  rmSync(join(tmp, "wt-dot476"), { recursive: true, force: true });
  await page.goto(`${BASE}/boards/dot476`);
  await hydrated();
  await dot("board-tab").waitFor();
  assert.match(await page.locator("[data-test=board-tab]").innerText(), /Clone\s*,?\s*le clone demande un regard/);
  assert.equal(await dot("board-tab").count(), 1, "the dot is on one tab alone");
  await page.goto(`${BASE}/boards/dot476?view=clone`);   // the server reads the clone, after it has drawn the tabs: they hydrate without a warning, then say it
  await dot("board-tab").waitFor();
  await page.setViewportSize({ width: 390, height: 800 });
  await page.evaluate(() => document.querySelector(".page").setAttribute("data-compact", ""));
  await dot("board-tab-compact").waitFor();
  assert.equal(await dot("board-tab-compact").count(), 1);
  await page.setViewportSize({ width: 1200, height: 800 });
});

/** `text` sent from `field` with Enter, which sends nothing while the message before still goes. */
async function sendIn(field, text) {
  await field.fill(text);
  await field.locator("xpath=ancestor::form").locator("button[type=submit]:enabled").waitFor();
  await field.press("Enter");
}

/** Six messages sent from `field` with Enter, each drawn in `thread` and gone from the field. The first answer is held until its message is drawn: the thread is read again by the change stream, whatever the send does (ADR 0087). */
async function sendSix(field, thread, what) {
  let answer;
  const drawn = new Promise((r) => { answer = r; });
  const late = async (route) => { if (route.request().method() !== "POST") return route.fallback(); const response = await route.fetch(); await drawn; await route.fulfill({ response }); };
  await page.route("**/api/**", late);
  try {
    for (let i = 1; i <= 6; i++) {
      await sendIn(field, `${what} ${i} : un texte assez long pour que la discussion s'étire et finisse par déborder de sa hauteur.`);
      await thread.getByText(`${what} ${i} :`).first().waitFor();
      assert.equal(await field.inputValue(), "", `${what}: Enter leaves the text in the area`);
      answer();
    }
  } finally { answer(); await page.unrouteAll({ behavior: "wait" }); }   // the last answer may still be on its way
}

test("on a 560 px window the send button of the session page and of the board steward stays in view: Enter sends, Shift+Enter breaks the line, the area stops at eight lines, a failure does not push the button out", EACH, async () => {
  const before = errors.length;   // the refused sends below are logged by the browser: 409, expected
  await page.setViewportSize({ width: 1280, height: 560 });
  const inView = async (field, what) => {
    const at = await field.evaluate((el) => ({ button: el.closest("form").querySelector("button[type=submit]").getBoundingClientRect(), window: innerHeight }));
    assert.ok(at.button.top >= 0 && at.button.bottom <= at.window, `${what}: the button is at ${at.button.top}-${at.button.bottom} in a window of ${at.window}`);
  };
  let posts = 0;
  const sent = [];
  const count = (r) => { if (r.method() === "POST" && r.url().includes("/api/")) { posts++; sent.push(r.url().replace(BASE, "")); } };
  page.on("request", count);
  const converse = async (field, thread, what) => {
    posts = 0;
    sent.length = 0;
    await sendSix(field, thread, what);
    await inView(field, `${what}, long thread`);
    const down = page.locator(".chat__down");
    await page.waitForFunction(() => document.querySelector(".chat__down") || (document.querySelector(".chat__scroll").scrollTop = 0));   // asked again: an answer drawn before the scroll is heard brings the thread back to its end
    const seen = await down.evaluate((el) => {
      const b = el.getBoundingClientRect(), foot = document.querySelector(".chat__footer").getBoundingClientRect();
      return { top: b.top, bottom: b.bottom, foot: foot.top, window: innerHeight, hit: el.contains(document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2)) };
    });
    assert.ok(seen.top >= 0 && seen.bottom <= seen.foot && seen.hit, `${what}: « Plus récent » at ${seen.top}-${seen.bottom}, the foot at ${seen.foot}, reachable ${seen.hit}`);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `${what}-down.png`) });   // for a demo, not a check
    await field.fill("une ligne");
    await field.press("Shift+Enter");
    assert.equal(await field.inputValue(), "une ligne\n", `${what}: Shift+Enter does not break the line`);
    await field.fill(Array.from({ length: 14 }, (_, i) => `ligne ${i + 1}`).join("\n"));
    const area = await field.evaluate((el) => ({ shown: el.clientHeight, whole: el.scrollHeight, line: parseFloat(getComputedStyle(el).lineHeight) }));
    assert.ok(area.whole > area.shown && area.shown <= 8 * area.line + 40, `${what}: the area is ${area.shown} px for ${area.whole} px of text`);
    await inView(field, `${what}, 14 lines`);
    await field.fill("");
    assert.equal(posts, 6, `${what}: ${posts} requests went out for six sends, Shift+Enter sent: ${sent.join(", ")}`);
  };
  const failing = async (field, what) => {
    const refuse = (route) => route.request().method() === "POST" ? route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ code: "REFUSED", why: "Refusé pour le test." }) }) : route.fallback();
    await page.route("**/api/**", refuse);
    try {
      await sendIn(field, "Un message refusé.");
      await field.locator("xpath=ancestor::form").locator("[role=alert]").waitFor();
      assert.equal(await field.inputValue(), "Un message refusé.", `${what}: a refused message comes back in the area`);
      await inView(field, `${what}, failure`);
    } finally { await page.unroute("**/api/**", refuse); }
  };
  await demoSession();
  await page.goto(`${BASE}/sessions/demo`);
  const message = page.locator("[data-test=message]");
  await message.waitFor();
  await hydrated();   // the layout's quota probe is a POST of its mount: it must not fall in the count below
  await converse(message, page.locator("[data-test=chat]"), "Page");
  await failing(message, "Page");
  const board = await boardNamed("À l'étroit", () => '[board]\nname = "À l\'étroit"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n');
  await page.goto(`${BASE}/boards/${board}`);
  await page.locator("[data-test=board-steward-pill] [data-test=board-steward-presence]").waitFor();
  await hydrated();
  await page.locator("[data-test=board-steward-pill]").click();
  const panel = page.locator("[role=dialog]:not([data-test=rail-peek])");
  const talk = panel.locator("[data-test=board-talk]");
  await talk.waitFor();
  await converse(talk, panel.locator("[data-test=chat]"), "Steward");
  await failing(talk, "Steward");
  await page.keyboard.press("Escape");
  // A form's brief starts at its three lines (Enter sending it is tested with the shortcuts' session, above).
  await page.setViewportSize({ width: 1200, height: 800 });
  await page.goto(`${BASE}/instance/shortcuts`);
  await hydrated();   // drawn by the server at one row: the area grows to its text once mounted
  const brief = await page.locator("[data-test=shortcuts-ask]").evaluate((el) => ({ shown: el.clientHeight, line: parseFloat(getComputedStyle(el).lineHeight) }));
  assert.ok(brief.shown >= 3 * brief.line && brief.shown < 4.5 * brief.line + 24, `the brief is ${brief.shown} px for lines of ${brief.line}`);
  page.off("request", count);
  errors.splice(before).forEach((e) => assert.match(e, /409/));
});

test("on a card's Échange at 560 px tall the send button stays in view, with a long thread and after a failure", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const made = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un échange à l'étroit", board: "livraison" }) });
  const before = errors.length;   // the refused send below is logged by the browser: 409, expected
  await page.setViewportSize({ width: 1280, height: 560 });
  await page.goto(`${BASE}/cards/${(await made.json()).id}?vue=echange`);
  await hydrated();
  const tell = page.locator("[data-test=card-tell]");
  await tell.waitFor();
  await sendSix(tell, page.locator("[data-test=chat]"), "Échange");
  const inView = () => tell.evaluate((el) => { const b = el.closest("form").querySelector("button[type=submit]").getBoundingClientRect(); return [b.top, b.bottom, innerHeight]; });
  const [top, bottom, height] = await inView();
  assert.ok(top >= 0 && bottom <= height, `long thread: the button is at ${top}-${bottom} in a window of ${height}`);
  const refuse = (route) => route.request().method() === "POST" ? route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ code: "REFUSED", why: "Refusé pour le test." }) }) : route.fallback();
  await page.route("**/api/**", refuse);
  try {
    await sendIn(tell, "Un message refusé.");
    await tell.locator("xpath=ancestor::form").locator("[role=alert]").waitFor();
    assert.equal(await tell.inputValue(), "Un message refusé.", "a refused message comes back in the area");
    const [t, b, h] = await inView();
    assert.ok(t >= 0 && b <= h, `failure: the button is at ${t}-${b} in a window of ${h}`);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-talk-560.png") });   // for a demo, not a check
  } finally { await page.unroute("**/api/**", refuse); }
  errors.splice(before).forEach((e) => assert.match(e, /409/));
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("on an 800 px window the composer's area grows with the lines typed", EACH, async () => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await demoSession();
  await page.goto(`${BASE}/sessions/demo`);
  const message = page.locator("[data-test=message]");
  await message.waitFor();
  await hydrated();
  const height = () => message.evaluate((el) => el.clientHeight);
  const start = await height();
  await message.fill(Array.from({ length: 6 }, (_, i) => `ligne ${i + 1}`).join("\n"));
  await page.waitForFunction(([el, from]) => el.clientHeight > from, [await message.elementHandle(), start]);
  assert.ok((await height()) > start);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "composer-grows.png") });   // for a demo, not a check
  await message.fill("");
});

test("a # in a composer opens the cards as a dropdown above the composer, and choosing one writes « carte Titre (id: n) » without the sign", EACH, async () => {
  assert.equal((await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "À citer", board: SELF }) })).status, 201);
  await page.goto(`${BASE}/instance`);
  await hydrated();
  const area = page.locator("textarea").first();
  await area.click();
  await page.keyboard.type("une première ligne", { delay: 10 });
  await page.keyboard.press("Shift+Enter");
  await area.evaluate((el) => el.scrollIntoView({ block: "center" }));   // room above it: the page grew after the click, which left it anywhere, and near the top the list opens downward
  await page.keyboard.type("voir #", { delay: 20 });
  const list = page.locator("[data-test=mentions]");
  await list.waitFor();
  // the composer's card, not its textarea: the paperclip stands before the text
  const [box, drop] = [await page.locator(".composer__card", { has: list }).boundingBox(), await list.boundingBox()];
  assert.ok(drop.y + drop.height <= box.y, "it opens upward, above the composer's card");
  assert.ok(drop.x >= box.x - 8 && drop.x < box.x + box.width / 2, "at the start of the card");
  await page.keyboard.press("Enter");
  assert.match(await area.inputValue(), /^une première ligne\nvoir carte .+ \(id: \d+\) $/);
  await list.waitFor({ state: "detached" });
});

test("an extension's console layer is in the build, attaches to the text fields by delegation, writes in them, and adds its command to the keyboard", EACH, async () => {
  const probe = page.locator("[data-test=probe-button]");
  const typed = async (selector, shown) => {
    await page.goto(`${BASE}/instance/shortcuts`);
    await hydrated();
    await page.locator(selector).first().focus();
    await probe.waitFor();
    await probe.click();   // its pointer down does not take the focus: the field is still the one that is active
    assert.equal(await page.locator(selector).first().inputValue(), shown);
    await page.keyboard.type("+");   // the binding followed (v-model): were it stale, the next render would put back the old text
    assert.equal(await page.locator(selector).first().inputValue(), `${shown}+`);
  };
  await typed("[data-test=shortcuts-ask]", "sonde");
  assert.equal(await page.getByRole("button", { name: "Ouvrir la session" }).isDisabled(), false);
  await typed("[data-test=\"shortcut-field-go.sessions\"]", "sonde");
  await page.locator("h1.page-title").click();
  await probe.waitFor({ state: "detached" });
  assert.match(await page.locator("[data-test=\"shortcut-probe.fill\"]").innerText(), /sonde/);
  const empty = page.locator("[data-test=\"shortcut-field-go.instance\"]");
  await empty.fill("");
  await page.keyboard.press(`${metaKey()}+Shift+U`);
  assert.equal(await empty.inputValue(), "sonde");
  await page.keyboard.press(`${metaKey()}+k`);
  await page.getByRole("option", { name: /Écrire dans le champ actif \(sonde\)/ }).waitFor();
  await page.keyboard.press("Escape");
  // In English the layer speaks English with no word of it in the core: its button, and its command in the palette and the Raccourcis page.
  const lang = { name: "debussy-lang-demo", url: BASE };
  await page.context().addCookies([{ ...lang, value: "en" }]);
  try {
    await page.goto(`${BASE}/instance/shortcuts`);
    await hydrated();
    await page.locator("[data-test=shortcuts-ask]").focus();
    await probe.waitFor();
    assert.doesNotMatch(await page.locator("[data-test=shortcuts]").innerText(), /Aller à/);
    assert.equal(await probe.getAttribute("aria-label"), "Write in the field (probe)");
    assert.match(await page.locator("[data-test=\"shortcut-probe.fill\"]").innerText(), /Write in the active field \(probe\)/);
    await page.keyboard.press(`${metaKey()}+k`);
    await page.getByRole("option", { name: /Write in the active field \(probe\)/ }).waitFor();
    await page.keyboard.press("Escape");
  } finally {
    await page.context().addCookies([{ ...lang, value: "fr" }]);
  }
});

test("an extension's console layer hears the commands, by key and by the palette, and a draft sent from a composer: words of the code, no text", EACH, async () => {
  await page.goto(`${BASE}/instance/shortcuts`);
  await hydrated();
  const heard = () => page.evaluate(() => window.__consoleEvents.splice(0));
  await heard();
  await page.locator("h1.page-title").click();
  await keys("g", "d");
  await page.waitForURL(`${BASE}/instance`);
  assert.deepEqual(await heard(), [{ type: "command", id: "go.instance", via: "key" }]);
  await page.keyboard.press(`${metaKey()}+k`);
  // The list at its longest, the probe's command in it, and scrolled to its end: a row pressed there must still be the one under the pointer at the release.
  await page.getByRole("option", { name: /Écrire dans le champ actif \(sonde\)/ }).waitFor();
  await page.getByRole("dialog", { name: "Commandes" }).evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
  await page.locator("[data-test=palette] [data-slot=viewport]").evaluate((el) => { el.scrollTop = el.scrollHeight; });
  await page.getByRole("option", { name: /Accueil/ }).first().click();
  const palette = await heard();
  assert.equal(palette.length, 2);
  assert.deepEqual(palette[0], { type: "command", id: "palette", via: "key" });
  assert.deepEqual([palette[1].type, palette[1].via, typeof palette[1].id], ["command", "palette", "string"]);
  // A send, which the gateway refuses so that it leaves nothing behind: the composer said it sent, with its surface, and no text.
  await page.goto(`${BASE}/instance/shortcuts`);
  await hydrated();
  await heard();
  const refuse = (route) => route.request().method() === "POST" ? route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ code: "REFUSED", why: "Refusé pour le test." }) }) : route.fallback();
  await page.route("**/api/**", refuse);
  try {
    const field = page.locator("[data-test=shortcuts-ask]");
    assert.equal(await page.locator("[data-surface=instance-steward]").count() > 0, true, "the composer names its surface");
    await field.fill("un mot témoin");
    await field.press("Enter");
    await page.locator("[role=alert]").first().waitFor();
    await expected(409, "/api/instance/shortcuts/sessions");
    assert.deepEqual(await heard(), [{ type: "compose", surface: "instance-steward", outcome: "sent", files: 0 }]);
  } finally { await page.unroute("**/api/**", refuse); }
});

test("a video deposited on a card is played in the console, in its versions and on its own page", EACH, async () => {
  writeFileSync(join(instance, "boards", "video.toml"),
    '[board]\nname = "Vidéo"\n[[states]]\nid = "draft"\nlabel = "Brouillon"\n[[types]]\nid = "carte"\nlabel = "Carte"\n[[types.artifacts]]\nid = "demo"\nlabel = "La démo"\n');
  for (let i = 0; i < 100 && (await gateway(`/boards/video`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const made = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une démo en vidéo", board: "video" }) });
  assert.equal(made.status, 201);
  const card = (await made.json()).id;
  // A real video, recorded by the browser from a canvas: no encoder is needed on the machine.
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.goto(BASE);
  const b64 = await page.evaluate(async () => {
    const canvas = document.createElement("canvas");
    canvas.width = 320; canvas.height = 180;
    const g = canvas.getContext("2d");
    const rec = new MediaRecorder(canvas.captureStream(25), { mimeType: "video/webm" });
    const chunks = [];
    rec.ondataavailable = (e) => chunks.push(e.data);
    const stopped = new Promise((r) => (rec.onstop = r));
    rec.start();
    for (let i = 0; i < 40; i++) { g.fillStyle = `hsl(${i * 9} 70% 45%)`; g.fillRect(0, 0, 320, 180); g.fillStyle = "#fff"; g.font = "32px sans-serif"; g.fillText(`image ${i}`, 90, 100); await new Promise((r) => setTimeout(r, 40)); }
    rec.stop();
    await stopped;
    const buf = new Uint8Array(await new Blob(chunks).arrayBuffer());
    return btoa(Array.from(buf, (c) => String.fromCharCode(c)).join(""));
  });
  const file = join(tmp, "parcours.webm");
  writeFileSync(file, Buffer.from(b64, "base64"));
  assert.equal(debussy("card", "artifact", "--id", String(card), "--type", "demo", "--file", file).status, 0);
  await page.goto(`${BASE}/boards/video/cards/${card}?tab=demo`);
  const video = page.locator("video[data-test=card-video]");
  await video.waitFor();
  assert.match(await video.getAttribute("src"), new RegExp(`/api/cards/${card}/artifacts/\\d+$`));
  await page.waitForFunction((el) => el.readyState >= 1 && el.videoWidth > 0, await video.elementHandle());
  await video.scrollIntoViewIfNeeded();
  await page.getByRole("link", { name: "Ouvrir en pleine page" }).first().click();
  const full = page.locator("video[data-test=artifact-video]");
  await full.waitFor();
  await page.waitForFunction((el) => el.readyState >= 1 && el.videoWidth > 0, await full.elementHandle());
  await page.locator("[data-test=whole-open]").click();
  await page.locator("[data-test=whole-composer] textarea").fill("Le passage du milieu est confus.");
  await page.locator("[data-test=whole-composer] [data-test=review-form-add]").click();
  await unfoldRail();
  const buffered = page.locator("[data-test=card-buffered]");
  await buffered.first().waitFor();
  assert.equal(await buffered.count(), 1);
  assert.match(await buffered.first().textContent(), /Sur l'ensemble/);
  assert.match(await buffered.first().textContent(), /Le passage du milieu est confus\./);
});

test("a split is read on its board: its band above the columns, a halo in each column that holds its sub-cards, the parent card as a meta tile at home and as a chip on each sub-card, none once a sub-card ended", EACH, async () => {
  writeFileSync(join(instance, "boards", "decoupe.toml"),
    '[board]\nname = "Découpe"\n[[types]]\nid = "work"\nlabel = "Travail"\n[[states]]\nid = "scope"\nlabel = "Cadrage"\n[[states]]\nid = "build"\nlabel = "Construction"\n[[states]]\nid = "done"\nlabel = "Livrée"\nend = "success"\nwhen = { children = "ended" }\n');
  for (let i = 0; i < 100 && (await gateway("/boards/decoupe")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const put = (title) => gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board: "decoupe", type: "work" }) }).then((r) => r.json());
  const mother = await put("Le graphe de cartes");
  await put("Une carte ordinaire");
  const [model, render] = subCards("decoupe", mother.id, ["Le modèle", "Le rendu", "Les tests"]);
  const move = (id, to) => assert.equal(debussy("card", "state", "--id", String(id), "--to", to).status, 0, to);
  move(model, "build");
  move(render, "build");
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.setViewportSize({ width: 1400, height: 900 });
  await page.goto(`${BASE}/boards/decoupe`);
  const halo = (state) => page.locator(`[data-test=board-column-${state}] [data-test=split-group]`);
  await halo("scope").waitFor();
  assert.equal(await page.locator("[data-test=split-band] [data-test=split-count]").innerText(), "0/3");
  assert.match(await halo("scope").getAttribute("aria-label"), /: 1 sur 3 dans cette colonne$/);
  assert.equal(await halo("scope").locator("[data-test=board-card][data-meta]").count(), 1);
  assert.match(await halo("build").getAttribute("aria-label"), /: 2 sur 3 dans cette colonne$/);
  assert.deepEqual(await halo("build").locator("[data-test=board-card-up]").allInnerTexts(), [`↑ n° ${mother.id}`, `↑ n° ${mother.id}`]);
  assert.equal(await halo("build").locator("[data-test=board-card]").count(), 2);
  assert.equal(await page.locator("[data-test=board-column-scope] [data-test=board-state-scope] > [data-test=board-card]", { hasText: "Une carte ordinaire" }).count(), 1);
  assert.equal(await page.locator("[data-test=board-card]", { hasText: "Le modèle" }).count(), 1);
  assert.equal(await page.locator("[data-test=split-flatten]").count(), 0);
  assert.equal(await page.locator("[data-test=split-band] [data-test=split-fold]").count(), 1);
  // the halo leaves a tile its width: no card's fold button is cut by the column's edge
  const edge = (await page.locator("[data-test=board-column-build]").boundingBox());
  for (const b of await halo("build").locator("[data-test=board-card] .cardtile__fold").all()) {
    const x = await b.boundingBox();
    assert.ok(x.x + x.width <= edge.x + edge.width - 10, `the fold button stays inside the column: ${x.x + x.width} > ${edge.x + edge.width}`);
  }
  // wider fonts than the machine's (the runner's fallback) must not push it out either: the band's label yields, the button stays
  const wide = await page.addStyleTag({ content: ".cardtile__band b, .cardtile__since { letter-spacing: .3em }" });
  for (const b of await halo("build").locator("[data-test=board-card] .cardtile__fold").all()) {
    const x = await b.boundingBox();
    assert.ok(x.x + x.width <= edge.x + edge.width - 10, `with wider fonts, the fold button stays inside the column: ${x.x + x.width} > ${edge.x + edge.width}`);
  }
  for (const l of await halo("build").locator("[data-test=board-card] .cardtile__band b").all()) assert.ok((await l.boundingBox()).width > 0, "the band's label is still there");
  await wide.evaluate((e) => e.remove());
  await shot("decoupe-1-bureau");
  move(render, "done");
  await page.reload();
  await page.locator("[data-test=board-column-build] [data-test=split-group][aria-label$=': 1 sur 3 dans cette colonne']").waitFor();   // the page is drawn on the board of a moment ago, then corrected (ADR 0126): moved from a terminal, the card is no act of the Director's at the console
  assert.equal(await page.locator("[data-test=board-column-done] [data-test=split-group]").count(), 0);
  assert.equal(await page.locator("[data-test=board-column-done] [data-test=board-card]", { hasText: "Le rendu" }).count(), 1);
  assert.equal(await page.locator("[data-test=split-band] [data-test=split-count]").innerText(), "1/3");
  // on a phone a column takes the screen and snaps, a halo reads whole
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await halo("scope").waitFor();
  const columns = page.locator("[data-test=board-columns]");
  assert.equal(await columns.evaluate((e) => getComputedStyle(e).scrollSnapType), "x mandatory");
  const box = await halo("scope").boundingBox();
  assert.ok(box.width > 390 * 0.7 && box.width <= 390, `a halo fits the phone's width: ${box.width}`);
  await shot("decoupe-2-mobile");
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a mother card's band folds its sub-cards on one line from the keyboard, one can be opened alone, and the order survives a reload, already in the server's HTML", EACH, async () => {
  writeFileSync(join(instance, "boards", "repli.toml"),
    '[board]\nname = "Repli"\n[[types]]\nid = "work"\nlabel = "Travail"\n[[states]]\nid = "scope"\nlabel = "Cadrage"\n[[states]]\nid = "build"\nlabel = "Construction"\n[[states]]\nid = "review"\nlabel = "Revue"\n[[states]]\nid = "done"\nlabel = "Livrée"\nend = "success"\nwhen = { children = "ended" }\n');
  for (let i = 0; i < 100 && (await gateway("/boards/repli")).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const put = (title) => gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board: "repli", type: "work" }) }).then((r) => r.json());
  const mother = await put("Le plan de refonte");
  await put("Une carte ordinaire");
  const titles = ["Le modèle", "Le rendu", "Les tests", "La passerelle", "La CLI", "Les captures", "La doc", "Le bilan"];
  const ids = subCards("repli", mother.id, titles);
  ids.slice(3, 6).forEach((id) => assert.equal(debussy("card", "state", "--id", String(id), "--to", "build").status, 0));
  ids.slice(6).forEach((id) => assert.equal(debussy("card", "state", "--id", String(id), "--to", "build").status, 0));
  ids.slice(6).forEach((id) => assert.equal(debussy("card", "state", "--id", String(id), "--to", "review").status, 0));
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.setViewportSize({ width: 1400, height: 1100 });
  await page.goto(`${BASE}/boards/repli`);
  await hydrated();
  const halos = page.locator("[data-test=split-group]");
  await halos.first().waitFor();
  const subs = halos.locator("[data-test=board-card]:not([data-meta])");
  const ordinary = page.locator("[data-test=board-card]", { hasText: "Une carte ordinaire" });
  const fold = page.locator("[data-test=split-fold]");
  const height = () => page.locator("[data-test=board-columns]").evaluate((e) => e.scrollHeight);
  const count = page.locator("[data-test=split-count]").first();
  assert.equal(await halos.count(), 3);
  assert.equal(await subs.count(), 8);
  assert.equal(await subs.locator("xpath=self::*[@data-folded]").count(), 0);
  assert.equal(await fold.getAttribute("aria-expanded"), "true");
  const [tall, text] = [await height(), await count.innerText()];
  await shot("mere-depliee");
  await fold.focus();
  assert.equal(await fold.evaluate((e) => document.activeElement === e), true);
  await page.keyboard.press("Enter");
  await page.locator("[data-test=split-fold][aria-expanded=false]").waitFor();
  assert.equal(await page.locator("[data-test=split-group] [data-test=board-card][data-folded]").count(), 8);
  assert.equal(await ordinary.getAttribute("data-folded"), null);
  assert.equal(await count.innerText(), text);
  assert.equal(await halos.count(), 3);
  assert.ok(await height() < tall, `the board is shorter once the mother is folded: ${await height()} >= ${tall}`);
  await shot("mere-repliee");
  // one sub-card is opened alone, and the mother's button keeps her order
  await halos.first().locator("[data-test=board-card][data-folded] .cardtile__fold").first().click();
  await page.waitForFunction(() => document.querySelectorAll("[data-test=split-group] [data-test=board-card][data-folded]").length === 7);
  assert.equal(await fold.getAttribute("aria-expanded"), "false");
  await shot("une-sous-carte");
  // reload: the order is the browser's, and the server draws it already: no blink
  const html = await (await page.request.get(`${BASE}/boards/repli`)).text();
  assert.equal([...html.matchAll(/<article[^>]*data-folded[^>]*data-test="board-card"/g)].length, 8);
  await page.reload();
  await hydrated();
  await page.locator("[data-test=split-fold][aria-expanded=false]").waitFor();
  assert.match(await fold.innerText(), /Déplier/);
  assert.equal(await page.locator("[data-test=split-group] [data-test=board-card][data-folded]").count(), 8);
  await fold.click();   // unfolding leaves the memory clean for the tests after
  await page.locator("[data-test=split-fold][aria-expanded=true]").waitFor();
  assert.equal(await page.locator("[data-test=board-card][data-folded]").count(), 0);
});

const DAG_BOARD = `[board]
name = "Plan"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"
interactive = "always"
[[states]]
id = "framing"
`;
const dagQuestion = (id, text) => `[[nodes.questions]]\nid = '${id}'\ntext = '${text}'\ncontext = 'Ce qui est demandé.'\noptions = [{id = 'x', label = 'X'}, {id = 'y', label = 'Y'}]\n`;
const dagFile = (title, boxQuestions = "") =>
  `[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n${dagQuestion("q1", "Quelle cible ?")}${dagQuestion("q2", "Quel délai ?")}${dagQuestion("q3", "Quel stockage ?")}`
  + `[[nodes]]\nid = 'b'\nlabel = '${title}'\nneeds = ['a']\n${boxQuestions}`;

test("a dag: the Director enters a box, answers, finds the draft after a new deposit, sends the box whole, and the console tells the follow-up", EACH, async () => {
  writeFileSync(join(instance, "boards", "plan.toml"), DAG_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/plan`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un DAG à parcourir", board: "plan" }) })).json();
  const deposit = (name, text) => {
    const path = join(tmp, name);
    writeFileSync(path, text);
    const done = debussy("card", "artifact", "--id", String(id), "--type", "plan", "--file", path);
    assert.equal(done.status, 0, done.stderr);
  };
  await page.setViewportSize({ width: 1600, height: 900 });   // the card's rail leaves the zone 480px or more, so that the graph is drawn (below, the list)
  deposit("plan1.toml", dagFile("Données"));   // A is ready with 3 questions; B, with none, is dashed and needs A
  await page.goto(`${BASE}/boards/plan/cards/${id}?vue=plan`);
  await hydrated();
  await page.locator("[data-test=card-dag-box-a][data-state=ready]").waitFor();
  assert.equal(await page.locator("[data-test=card-dag-box-b]").getAttribute("data-state"), "dashed");
  assert.match(await page.locator("[data-test=card-dag-head]").innerText(), /1 prête.*1 à préciser/s);
  // B is dashed: it is read and commented, and the comment sends nothing: it goes to the card's feedback buffer, in the rail.
  await page.click("[data-test=card-dag-box-b]");
  await page.locator("[data-test=card-dag-waits]", { hasText: "L'agent y mettra ses questions" }).waitFor();
  await page.fill("[data-test=card-dag-comment] textarea", "Pensez au rythme.");
  await page.click("[data-test=card-dag-comment-send]");
  await unfoldRail();
  await page.locator("[data-test=card-buffered]", { hasText: "Pensez au rythme." }).waitFor();
  assert.equal(await page.locator("[data-test=card-dag-comment] textarea").inputValue(), "");
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("[data-test=card-dag-box-b]").getAttribute("data-state"), "dashed");
  await page.click("[data-test=card-dag-box-a]");
  await page.locator("[data-test=card-dag-trail]").waitFor();
  assert.equal(await page.locator("[data-test=card-dag-graph]").count(), 0);
  await page.keyboard.press("Escape");
  await page.locator("[data-test=card-dag-graph]").waitFor();
  await page.click("[data-test=card-dag-box-a]");
  await page.click("[data-test=card-answer-q1-x]");
  await page.click("[data-test=card-next]");
  await page.click("[data-test=card-answer-q2-y]");
  await page.click("[data-test=card-next]");
  await page.locator("[data-test=card-dag-box-head]", { hasText: "Brouillon 2/3" }).waitFor();
  deposit("plan2.toml", dagFile("Livraison"));
  await page.locator("[data-test=card-dag-unblocks]", { hasText: "Livraison" }).waitFor();
  assert.match(await page.locator("[data-test=card-dag-box-head]").innerText(), /Brouillon 2\/3/);
  assert.equal(await page.locator("[data-test=card-progress]").innerText(), "Question 3 / 3");
  await page.click("[data-test=card-answer-q3-x]");
  await page.click("[data-test=card-next]");
  await page.locator("[data-test=card-recap]").waitFor();
  assert.equal(await page.locator("[data-test=card-send]").innerText(), "Envoyer la boîte");
  await page.click("[data-test=card-send]");
  await page.locator("[data-test=card-dag-graph]").waitFor();
  await page.locator("[data-test=card-dag-status]", { hasText: "« Périmètre » envoyée à" }).waitFor();
  assert.match(await page.locator("[data-test=card-dag-box-a]").innerText(), /Envoyée|L'agent y travaille/);
  deposit("plan3.toml", dagFile("Livraison", dagQuestion("q4", "Quel rythme ?")));
  await page.locator("[data-test=card-dag-box-b][data-state=ready]").waitFor();
  await page.locator("[data-test=card-dag-box-a]", { hasText: "Prise en compte (v3)" }).waitFor();
  await page.locator("[data-test=card-dag-tracks]", { hasText: "Prise en compte (v3)" }).waitFor();
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("the card's feedback buffer: comments on two boxes wait, show in the folded rail and survive a page change, and one send is one request and one line each", EACH, async () => {
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un tampon à vider", board: "plan" }) })).json();
  const path = join(tmp, "tampon.toml");
  writeFileSync(path, dagFile("Données"));
  const done = debussy("card", "artifact", "--id", String(id), "--type", "plan", "--file", path);
  assert.equal(done.status, 0, done.stderr);
  const posts = [];
  page.on("request", (r) => { if (r.method() === "POST" && /\/cards\/\d+\/comments$/.test(r.url())) posts.push(r.url()); });
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/plan/cards/${id}?vue=plan`);
  await unfoldRail();
  await page.locator("[data-test=card-buffer-none]").waitFor();
  for (const [box, text] of [["b", "Pensez au rythme."], ["a", "Précisez le périmètre."]]) {
    await page.click(`[data-test=card-dag-box-${box}]`);
    await page.fill("[data-test=card-dag-comment] textarea", text);
    await page.click("[data-test=card-dag-comment-send]");
    await page.locator("[data-test=card-buffered]", { hasText: text }).waitFor();
    await page.keyboard.press("Escape");
  }
  assert.equal(await page.locator("[data-test=card-buffered]").count(), 2);
  assert.equal(posts.length, 0, "nothing is sent by itself");
  await page.click("[data-test=aside-fold]");
  assert.equal((await page.locator("[data-test=rail-gutter] .page__tally").allInnerTexts()).includes("2"), true);
  await page.click("[data-test=aside-fold]");
  await page.goto(`${BASE}/boards/plan/cards/${id}/artifacts/plan/1`);
  await unfoldRail();
  await page.locator("[data-test=card-buffered]", { hasText: "Pensez au rythme." }).waitFor();
  assert.equal(await page.locator("[data-test=card-buffered]").count(), 2);
  await page.click(".page-head [data-test=review-finish]");   // the head's « Terminer la revue (n) » (the rail's section is folded), then « Envoyer la revue » in its popover
  await page.click("[data-test=review-finish-pop] [data-test=card-buffer-send]");
  await unfoldRail();
  await page.locator("[data-test=card-buffer-none]").waitFor();
  assert.equal(posts.length, 1, "one send, one request");
  const journal = debussy("journal", "--scope", `card:${id}`);
  assert.equal(journal.status, 0, journal.stderr);
  assert.equal((journal.stdout.match(/comment/g) ?? []).length >= 2, true, journal.stdout);
  await page.setViewportSize({ width: 1200, height: 800 });
});

const READING_BOARD = `[board]
name = "Lecture"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
form = "file"
[[states]]
id = "framing"
`;
const READING_DOC = [
  "# Un grand titre de cadrage, assez long pour courir sur plusieurs lignes : carte 462, l'UI des artefacts markdown", "",
  "Un long paragraphe pour mesurer la colonne de lecture : " + "il court sur plusieurs lignes, et aucune ne doit dépasser la mesure du texte, quelle que soit la largeur de la fenêtre. ".repeat(4), "",
  "## Un titre de deuxième niveau", "",
  "### Un titre de troisième niveau", "",
  "Un paragraphe sous le troisième niveau, avec [un lien](https://example.org).", "",
  "- un point", "  - un sous-point", "- un autre point", "",
  "> Une citation, en retrait.", "",
  "```py", "print('un long bloc de code qui dépasse la colonne de lecture, ' + 'et qui défile dans son bloc sans élargir la page' * 3)", "```", "",
  "| Nom | Valeur | " + Array.from({ length: 14 }, (_, i) => `Colonne ${i}`).join(" | ") + " |",
  "|---|---|" + "---|".repeat(14),
  "| un | 1 | " + Array.from({ length: 14 }, (_, i) => `un contenu large ${i}`).join(" | ") + " |", "",
  "| Qui | Quoi | Pourquoi |", "|---|---|---|",
  "| " + "une cellule longue qui passe à la ligne ".repeat(4) + " | " + "une autre cellule longue qui passe à la ligne ".repeat(4) + " | " + "et une troisième, tout aussi longue, qui passe à la ligne ".repeat(4) + " |", "",
  "---", "", "Fin.", "",
].join("\n");

test("462:C1 462:C2 462:C3 462:C4 462:C5 462:C6 a markdown reads as a page: a column of 72ch, a hierarchy of headings, a table that scrolls, the same on both paths, no review frame, a hover that moves nothing", EACH, async () => {
  writeFileSync(join(instance, "boards", "lecture.toml"), READING_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/lecture`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un document à lire", board: "lecture" }) })).json();
  const path = join(tmp, "lecture.md");
  writeFileSync(path, READING_DOC);
  const put = debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path);
  assert.equal(put.status, 0, put.stderr);
  await page.setViewportSize({ width: 1600, height: 900 });
  const measure = () => page.evaluate(() => {
    const doc = document.querySelector("[data-view=formatted], .card-doc--md");
    const blocks = [...doc.querySelectorAll("h3, h4, h5, p, li, blockquote, pre, .md__table, hr")].filter((b) => !b.closest(".md__table") || b.matches(".md__table"));
    const [first] = blocks.map((b) => b.getBoundingClientRect());
    return {
      offsets: blocks.map((b) => { const r = b.getBoundingClientRect(); return [b.tagName, Math.round((r.x - first.x) * 2) / 2, Math.round((r.y - first.y) * 2) / 2]; }),
    };
  });
  const lines = (selector) => page.evaluate((sel) => {
    const p = [...document.querySelectorAll(sel)].sort((a, b) => b.textContent.length - a.textContent.length)[0];
    const range = document.createRange(), rows = new Map(), walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
    for (let node; (node = walker.nextNode());) for (let i = 0; i < node.length; i++) {
      range.setStart(node, i); range.setEnd(node, i + 1);
      const r = range.getClientRects()[0];
      if (r) rows.set(Math.round(r.top), (rows.get(Math.round(r.top)) ?? 0) + 1);
    }
    return [...rows.values()];
  }, selector);
  const seen = {};
  const aborted = errors.length;
  // a note is not read by lines: its page never gets the source of its lines, and draws the markdown as it is (the other path). The server reads
  // them as the browser does: the page is reached from the console, whose browser is refused them.
  const at = `/boards/lecture/cards/${id}/artifacts/framing/1`;
  for (const type of ["framing", "notes"]) {
    await page.goto(`${BASE}${type === "notes" ? "/boards/lecture" : at}`);
    await hydrated();
    if (type === "notes") {
      await page.route("**/artifacts/*/source", (route) => route.abort());
      await page.evaluate((to) => window.useNuxtApp().$router.push(to), at);
    }
    await page.locator(type === "notes" ? ".card-doc--md h3" : "[data-view=formatted] h3").first().waitFor();   // the path it takes: the text is drawn as it is until the source of its lines answers
    await page.evaluate(() => document.fonts.ready);   // the face it is read in decides its column and its lines: a page reached from the console asks for it by then only
    const rows = await lines(".md--page p");
    assert.ok(rows.length >= 3, `${type}: the paragraph runs over several lines`);
    assert.ok(Math.max(...rows) <= 90, `${type}: a line holds ${Math.max(...rows)} signs`);
    const size = (selector) => page.locator(selector).first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
    const [h3, h4, h5, body] = [await size(".md--page h3"), await size(".md--page h4"), await size(".md--page h5"), await size(".md--page p")];
    assert.ok(h3 > h4 && h4 > h5 && h5 > body, `${type}: ${h3} > ${h4} > ${h5} > ${body}`);
    // a heading and a code block keep the column too, on both paths (a `ch` is the font of its element: they would have a measure of their own)
    const col = await page.evaluate(() => { const w = (s) => document.querySelector(s).getBoundingClientRect().width; return { p: w(".md--page p"), h3: w(".md--page h3"), pre: w(".md--page pre") }; });
    assert.ok(col.h3 <= col.p + 1 && col.pre <= col.p + 1, `${type}: column ${JSON.stringify(col)}`);
    // the head of a table is not a row, and a wide table scrolls in its block without widening the page
    const table = await page.evaluate(() => {
      const [th, td] = [document.querySelector(".md--page th"), document.querySelector(".md--page td")].map((e) => getComputedStyle(e));
      const box = document.querySelector(".md__table");
      return { distinct: [th.fontSize, th.color, th.borderBottomColor].join() !== [td.fontSize, td.color, td.borderBottomColor].join(), scrolls: box.scrollWidth > box.clientWidth, page: document.documentElement.scrollWidth <= document.documentElement.clientWidth };
    });
    assert.deepEqual(table, { distinct: true, scrolls: true, page: true }, type);
    seen[type] = await measure();
  }
  await page.unroute("**/artifacts/*/source");
  errors.splice(aborted).forEach((e) => assert.match(e, /ERR_FAILED .*\/artifacts\/\d+\/source\)/));
  assert.deepEqual(seen.framing.offsets, seen.notes.offsets, `commentable ${JSON.stringify(seen.framing.offsets)} / note ${JSON.stringify(seen.notes.offsets)}`);
  // in the Formatted view, no frame of a code review: no border to the sheet, no header
  await page.goto(`${BASE}/boards/lecture/cards/${id}/artifacts/framing/1`);
  await hydrated();
  const frame = await page.locator("[data-view=formatted]").evaluate((e) => ({ border: getComputedStyle(e).borderTopWidth, head: e.querySelectorAll(".source__head").length }));
  assert.equal(frame.border, "0px");
  assert.equal(frame.head, 0, "no header over the text");
  // hovering a point shows 👍 👎 💬 and moves no text
  const item = page.locator("[data-view=formatted] [data-test=source-row][data-item]").first();
  const judge = item.locator(".source__judge");
  const text = () => item.locator("li").first().evaluate((e) => { const r = e.getBoundingClientRect(), o = e.closest("[data-view=formatted]").getBoundingClientRect(); return { x: r.x - o.x, y: r.y - o.y, width: r.width, height: r.height }; });   // in the document's own coordinates: hovering may scroll
  const [before, hidden] = [await text(), await judge.evaluate((e) => getComputedStyle(e).opacity)];
  assert.equal(hidden, "0");
  await item.hover();
  await page.waitForFunction((e) => getComputedStyle(e).opacity === "1", await judge.elementHandle());
  assert.deepEqual(await text(), before);
});

test("572:C1 572:C2 572:C3 543:C1 543:C7 the reading column is 72ch (647px) and a table of long cells wraps instead of scrolling, at 1440px and at 1920px (the rail a gutter, the sheet 72rem)", EACH, async () => {
  writeFileSync(join(instance, "boards", "lecture.toml"), READING_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/lecture`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une colonne plus large", board: "lecture" }) })).json();
  const path = join(tmp, "colonne.md");
  writeFileSync(path, READING_DOC);
  const put = debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path);
  assert.equal(put.status, 0, put.stderr);
  for (const [width, sheet] of [[1440, 1152], [1920, 1152], [2560, 1152]]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(`${BASE}/boards/lecture/cards/${id}/artifacts/framing/1`);
    await hydrated();
    await page.locator("[data-view=formatted] h3").first().waitFor();   // never the text as it is, drawn until the source of its lines answers
    await page.evaluate(() => document.fonts.ready);
    const m = await page.evaluate(() => {
      const tables = [...document.querySelectorAll(".md__table")];
      const wrapping = tables.find((t) => t.querySelectorAll("th").length === 3);
      const wide = tables.find((t) => t.querySelectorAll("th").length > 3);
      return {
        p: document.querySelector(".md--page > p").getBoundingClientRect().width,
        sheet: document.querySelector("[data-view=formatted]").getBoundingClientRect().width,
        gap: document.querySelector(".md--page > p").getBoundingClientRect().left - document.querySelector(".page").getBoundingClientRect().left,
        flush: document.querySelector("[data-view=formatted]").getBoundingClientRect().left - document.querySelector(".page__main").getBoundingClientRect().left,
        wraps: wrapping.scrollWidth === wrapping.clientWidth,
        wideScrolls: wide.scrollWidth > wide.clientWidth,
      };
    });
    assert.ok(Math.abs(m.p - 647) <= 2, `${width}: column ${m.p}`);
    assert.ok(Math.abs(m.sheet - sheet) <= 2, `${width}: sheet ${m.sheet}`);
    assert.ok(Math.abs(m.gap - 56) <= 1, `${width}: left margin ${m.gap}`);
    assert.ok(Math.abs(m.flush) <= 1, `${width}: sheet flush with main ${m.flush}`);
    assert.equal(m.wraps, true, `${width}: the table of long cells wraps`);
    assert.equal(m.wideScrolls, true, `${width}: a wide table still scrolls in its block`);
  }
});

// A long text for the margin: 14 passages of 5 paragraphs, each a screen high, so that the document runs over 10 screens.
/** The page's scroller, as the margin reads it: the artifact page scrolls in its own element on a tall screen and in the window on a short one. Installed before each load. */
const SCROLLING = () => {
  const scroller = () => { for (let p = document.querySelector(".source__table")?.parentElement; p && p !== document.documentElement; p = p.parentElement) if (/^(auto|scroll)$/.test(getComputedStyle(p).overflowY)) return p; return null; };
  const band = () => { const by = scroller(); if (by) { const r = by.getBoundingClientRect(); return { top: r.top + (parseFloat(getComputedStyle(by).scrollPaddingTop) || 0), bottom: r.bottom }; } return { top: parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0, bottom: innerHeight }; };
  window.__scroll = {
    band,
    trait: () => { const b = band(); return b.top + (b.bottom - b.top) / 3; },
    fraction: (p) => { const by = scroller(); if (by) by.scrollTo(0, p * (by.scrollHeight - by.clientHeight)); else scrollTo(0, p * (document.documentElement.scrollHeight - innerHeight)); },
    atEnd: () => { const by = scroller(); return by ? by.scrollTop + by.clientHeight >= by.scrollHeight - 2 : innerHeight + scrollY >= document.documentElement.scrollHeight - 2; },
  };
};

const LONG_DOC = Array.from({ length: 14 }, (_, i) => [`## Partie ${i + 1}`, ...Array.from({ length: 5 }, (_, j) => `Paragraphe ${i + 1}.${j + 1} : ${"un texte assez long pour tenir sur plusieurs lignes de la colonne. ".repeat(6)}`)].join("\n\n")).join("\n\n") + "\n";

test("543:C2 543:C3 543:C5 the margin follows the reading: no thread covers another at any scroll, the nearest four of each edge are docked, a passage of four blocks is level with its first one, and a click on a docked line leads to its passage", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un long cadrage annoté", board: "notes" }) })).json();
  const path = join(tmp, "long.md");
  writeFileSync(path, LONG_DOC);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  const lines = LONG_DOC.split("\n");
  const lineOf = (needle) => lines.findIndex((l) => l.startsWith(needle)) + 1;
  const find = (o) => (o && typeof o === "object" ? (Array.isArray(o.comments) && typeof o.id === "number" ? o : Object.values(o).map(find).find(Boolean)) : undefined);
  const deposit = find(await (await gateway(`/cards/${id}`)).json());
  assert.ok(deposit, "the deposit is found on the card");
  const at = (k) => lineOf(`Paragraphe ${1 + Math.floor(k * 1.4)}.${(k % 3) + 1} `);
  const threads = Array.from({ length: 10 }, (_, k) => ({ artifact: deposit.id, text: `Fil numéro ${k + 1}`, line: at(k), ...(k === 3 ? { end_line: at(k) + 6 } : {}) }));
  const posted = await gateway(`/cards/${id}/comments`, { method: "POST", headers: json, body: JSON.stringify(threads) });
  assert.equal(posted.status, 200, await posted.text());
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.addInitScript(SCROLLING);
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  await page.waitForFunction(() => document.querySelectorAll("[data-view=formatted] .source__inset").length === 10 && [...document.querySelectorAll("[data-view=formatted] .source__inset")].every((e) => e.style.top));
  const settle = () => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  const state = () => page.evaluate(() => [...document.querySelectorAll("[data-view=formatted] .source__inset")].map((e) => {
    const r = e.getBoundingClientRect();
    return { rank: Number(e.dataset.rank), dock: e.dataset.docked ?? null, hidden: e.hasAttribute("data-hidden"), top: r.top, bottom: r.bottom, vh: window.__scroll.band().bottom };
  }));
  const fourth = at(3);
  await page.evaluate((n) => document.getElementById(`L${n}`).scrollIntoView({ block: "center" }), fourth);
  await settle();
  const level = await page.evaluate((n) => {
    const t = document.querySelector('[data-view=formatted] .source__inset[data-rank="4"]');
    return { thread: t.getBoundingClientRect().top, block: document.getElementById(`L${n}`).getBoundingClientRect().top, docked: t.dataset.docked ?? null };
  }, fourth);
  assert.equal(level.docked, null, "the thread of a passage on the screen is whole");
  assert.ok(Math.abs(level.thread - level.block) <= 2, `level with its first block: ${JSON.stringify(level)}`);
  // at 0, 25, 50, 75 and 100 % of the scroll, no thread shown covers another, and what is hidden is what the four nearest of an edge leave
  for (const part of [0, 0.25, 0.5, 0.75, 1]) {
    await page.evaluate((p) => window.__scroll.fraction(p), part);
    await settle();
    const all = await state();
    const shown = all.filter((x) => !x.hidden);
    shown.forEach((a, i) => shown.slice(i + 1).forEach((b) => assert.ok(a.bottom <= b.top + 1 || b.bottom <= a.top + 1, `${part}: thread ${a.rank} covers ${b.rank}: ${JSON.stringify(all)}`)));
    for (const edge of ["up", "down"]) {
      const docked = all.filter((x) => x.dock === edge);
      const kept = edge === "up" ? docked.slice(-4) : docked.slice(0, 4);
      assert.deepEqual(docked.filter((x) => !x.hidden).map((x) => x.rank), kept.map((x) => x.rank), `${part}: the four nearest of ${edge} are shown: ${JSON.stringify(all)}`);
    }
  }
  await page.evaluate(() => window.__scroll.fraction(0));
  await settle();
  const down = (await state()).find((x) => x.dock === "down" && !x.hidden);
  assert.ok(down, "a docked line ↓ is shown at the top of the text");
  await heldRing();
  await page.locator(`[data-view=formatted] .source__inset[data-rank="${down.rank}"]`).click();
  await page.waitForFunction((rank) => document.querySelector(`[data-view=formatted] [data-test=source-row][data-pulse]`) && !document.querySelector(`.source__inset[data-rank="${rank}"]`).hasAttribute("data-docked"), down.rank);
  const arrived = await page.evaluate(() => {
    const row = document.querySelector("[data-view=formatted] [data-test=source-row][data-pulse]");
    return { top: row.getBoundingClientRect().top, vh: window.__scroll.band().bottom };
  });
  assert.ok(arrived.top > 0 && arrived.top < arrived.vh * 0.5, `the passage is in the upper part of the screen: ${JSON.stringify(arrived)}`);
});

/** The ring of the passage reached ends by itself after 1.2 s: it is held on the page until the style returned is removed, whatever the machine's pace. */
const heldRing = () => page.addStyleTag({ content: "[data-pulse] { animation-play-state: paused !important; }" });

/** A card with LONG_DOC deposited as its framing and ten threads sent on it (the fourth over four blocks); the page is open on it at `width`, its ring held. */
async function threadsCard(title, width, needles) {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title, board: "notes" }) })).json();
  const path = join(tmp, "long.md");
  writeFileSync(path, LONG_DOC);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  const lines = LONG_DOC.split("\n");
  const lineOf = (needle) => lines.findIndex((l) => l.startsWith(needle)) + 1;
  const find = (o) => (o && typeof o === "object" ? (Array.isArray(o.comments) && typeof o.id === "number" ? o : Object.values(o).map(find).find(Boolean)) : undefined);
  const deposit = find(await (await gateway(`/cards/${id}`)).json());
  const at = (k) => lineOf(`Paragraphe ${1 + Math.floor(k * 1.4)}.${(k % 3) + 1} `);
  const threads = needles ? needles.map((n, k) => ({ artifact: deposit.id, text: `Fil numéro ${k + 1}`, line: lineOf(n) })) : Array.from({ length: 10 }, (_, k) => ({ artifact: deposit.id, text: `Fil numéro ${k + 1}`, line: at(k), ...(k === 3 ? { end_line: at(k) + 6 } : {}) }));
  const posted = await gateway(`/cards/${id}/comments`, { method: "POST", headers: json, body: JSON.stringify(threads) });
  assert.equal(posted.status, 200, await posted.text());
  await page.setViewportSize({ width, height: 1000 });
  await page.addInitScript(SCROLLING);
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  await page.waitForFunction((n) => document.querySelectorAll("[data-view=formatted] .source__inset").length === n && document.querySelector("[data-test=margin-bar]"), threads.length);
  const settle = () => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  const said = () => page.locator("[data-test=margin-bar-pos]").evaluate((e) => e.textContent.replace(/\s+/g, " ").trim());
  return { id, at, settle, said, ring: await heldRing() };
}

test("543:C2 the bar « Fil k sur N » heads the visible part of the margin at any scroll, at 1440px and at 1920px, and no thread shown covers it", EACH, async () => {
  for (const width of [1440, 1920]) {
    const { settle, said } = await threadsCard(`Fil à fil ${width}`, width);
    await page.waitForFunction(() => [...document.querySelectorAll("[data-view=formatted] .source__inset")].every((e) => e.style.top));
    assert.match(await said(), /^(10 fils|Fil \d+ sur 10)$/);
    for (const part of [0, 0.25, 0.5, 0.75, 1]) {
      await page.evaluate((p) => window.__scroll.fraction(p), part);
      await settle();
      const m = await page.evaluate(() => {
        const box = (e) => { const r = e.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right }; };
        const bar = document.querySelector("[data-test=margin-bar]");
        const vt = window.__scroll.band().top;
        return { bar: box(bar), position: getComputedStyle(bar).position, vt, vh: window.__scroll.band().bottom, column: box(document.querySelector("[data-view=formatted] p")), insets: [...document.querySelectorAll("[data-view=formatted] .source__inset:not([data-hidden])")].map(box) };
      });
      assert.equal(m.position, "absolute", `${width}: ${part}: on a wide sheet`);
      assert.ok(m.bar.top >= m.vt - 1 && m.bar.bottom <= m.vh, `${width}: ${part}: the bar is in the visible part: ${JSON.stringify(m)}`);
      assert.ok(m.bar.left >= m.column.right, `${width}: ${part}: the bar is in the margin: ${JSON.stringify(m)}`);
      m.insets.forEach((i) => assert.ok(i.bottom <= m.bar.top + 1 || i.top >= m.bar.bottom - 1, `${width}: ${part}: a thread covers the bar: ${JSON.stringify(m)}`));
      m.insets.forEach((i) => assert.ok(Math.abs(i.left - m.bar.left) <= 1 && Math.abs(i.right - m.bar.right) <= 1, `${width}: ${part}: the bar and the threads have the same edges (627): ${JSON.stringify(m)}`));
    }
  }
});

test("543:C4 ‹ and › lead from thread to thread: the passage at the first third and ringing, the thread whole and current, the bar saying « Fil k sur 10 », the buttons off at the ends", EACH, async () => {
  const { settle, said } = await threadsCard("Fil à fil, aux boutons", 1440);
  await page.waitForFunction(() => [...document.querySelectorAll("[data-view=formatted] .source__inset")].every((e) => e.style.top));
  await page.evaluate(() => window.__scroll.fraction(0));
  await settle();
  const state = () => page.evaluate(() => {
    const pulsed = document.querySelector("[data-view=formatted] [data-pulse]");
    const current = document.querySelector("[data-view=formatted] .source__inset[data-current]");
    return { trait: window.__scroll.trait(), pulse: pulsed?.getBoundingClientRect().top ?? null, rank: current ? Number(current.dataset.rank) : null, docked: current?.dataset.docked ?? null, atEnd: window.__scroll.atEnd(), prev: document.querySelector("[data-test=margin-bar-prev]").disabled, next: document.querySelector("[data-test=margin-bar-next]").disabled };
  });
  const started = /Fil (\d+) sur 10/.exec(await said());
  assert.equal((await state()).prev, true, "‹ is off before the first thread");
  let k = started ? Number(started[1]) : 0;
  const stepTo = async (to, button) => {
    await page.locator(`[data-test=margin-bar-${button}]`).click();
    await page.waitForFunction((n) => document.querySelector("[data-test=margin-bar-pos]").textContent.includes(`Fil ${n} sur 10`), to);
    await settle();
    const s = await state();
    assert.equal(s.rank, to, `the thread ${to} is current (${button}): ${JSON.stringify(s)}`);
    assert.equal(s.docked, null, `the thread ${to} is whole`);
    assert.ok(s.pulse !== null, `the passage ${to} rings`);
    assert.ok(Math.abs(s.pulse - s.trait) <= 6 || s.atEnd, `the passage ${to} is at the first third: ${JSON.stringify(s)}`);
    return s;
  };
  while (k < 10) { await stepTo(k + 1, "next"); k++; }
  assert.equal((await state()).next, true, "› is off at the last thread");
  await stepTo(9, "prev");
  await stepTo(8, "prev");
  await stepTo(9, "next");
});

test("543:C4 j and k lead from thread to thread as the buttons do: Fil 2 → 3 → 4 → 3 → 4, without motion too", EACH, async () => {
  const { settle, said, ring } = await threadsCard("Fil à fil, au clavier", 1440);
  await page.waitForFunction(() => [...document.querySelectorAll("[data-view=formatted] .source__inset")].every((e) => e.style.top));
  await page.evaluate(() => window.__scroll.fraction(0));
  await settle();
  await page.waitForFunction(() => document.querySelector("[data-test=margin-bar-pos]").textContent.includes("Fil 1 sur 10"));
  const at = async (n, key) => {
    await page.keyboard.press(key);
    await page.waitForFunction((k) => document.querySelector("[data-test=margin-bar-pos]").textContent.includes(`Fil ${k} sur 10`), n);
    await settle();
    const s = await page.evaluate(() => {
      const current = document.querySelector("[data-view=formatted] .source__inset[data-current]");
      return { trait: window.__scroll.trait(), pulse: document.querySelector("[data-view=formatted] [data-pulse]")?.getBoundingClientRect().top ?? null, rank: current ? Number(current.dataset.rank) : null, docked: current?.dataset.docked ?? null };
    });
    assert.equal(s.rank, n, `the thread ${n} is current: ${JSON.stringify(s)}`);
    assert.equal(s.docked, null, `the thread ${n} is whole`);
    assert.ok(s.pulse !== null && Math.abs(s.pulse - s.trait) <= 6, `the passage ${n} is at the first third: ${JSON.stringify(s)}`);
  };
  await at(2, "j");
  await at(3, "j");
  await at(4, "j");
  await at(3, "k");
  await page.locator("[data-test=margin-bar-next]").click();
  await page.waitForFunction(() => document.querySelector("[data-test=margin-bar-pos]").textContent.includes("Fil 4 sur 10"));
  assert.match(await said(), /Fil 4 sur 10/);
  // Without motion the passage reached is signalled all the same, still, then no more.
  await page.emulateMedia({ reducedMotion: "reduce" });
  await at(5, "j");
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector("[data-view=formatted] [data-pulse]")).animationDuration), "1.2s");   // held, the ring does not say it: the theme cuts every animation but this one
  await ring.evaluate((style) => style.remove());
  await page.waitForFunction(() => !document.querySelector("[data-view=formatted] [data-pulse]"));
});

test("543:C4 at the ends of the text: a thread in the last screen is reached by › and j and ends the walk, two in the first third make ‹ lead to the first, k before it does nothing", EACH, async () => {
  const { settle, said } = await threadsCard("Fil à fil, aux bouts", 1440, ["## Partie 1", "Paragraphe 1.1 ", "Paragraphe 7.1 ", "Paragraphe 14.4 ", "Paragraphe 14.5 "]);
  await page.waitForFunction(() => [...document.querySelectorAll("[data-view=formatted] .source__inset")].every((e) => e.style.top));
  await page.evaluate(() => window.__scroll.fraction(0));
  await settle();
  const off = (button) => page.locator(`[data-test=margin-bar-${button}]`).isDisabled();
  const pos = async (n) => { await page.waitForFunction((k) => document.querySelector("[data-test=margin-bar-pos]").textContent.includes(`Fil ${k} sur 5`), n).catch(async (e) => { throw new Error(`waiting Fil ${n}: bar says « ${await said()} »`, { cause: e }); }); await settle(); };
  await pos(2);
  assert.equal(await off("prev"), false, "‹ leads to the first thread");
  await page.locator("[data-test=margin-bar-prev]").click();
  await pos(1);
  assert.equal(await off("prev"), true, "‹ is off at the first thread");
  await page.keyboard.press("k");
  await settle();
  assert.match(await said(), /Fil 1 sur 5/, "k at the first thread does nothing");
  await page.keyboard.press("j");
  await pos(2);
  await page.keyboard.press("j");
  await pos(3);
  await page.keyboard.press("j");
  await pos(4);
  assert.equal(await off("next"), false, "› leads to the thread of the last screen");
  await page.locator("[data-test=margin-bar-next]").click();
  await pos(5);   // its passage is in the last screen: the scroll is at its end and cannot bring it to the first third
  assert.equal(await off("next"), true, "› is off at the last thread");
  await page.keyboard.press("j");
  await settle();
  assert.match(await said(), /Fil 5 sur 5/);
  await page.keyboard.press("k");
  await pos(4);
});

test("543:C6 with the conversations' panel closed, the palette lists « Fil suivant » and « Fil précédent » on the artifact page", EACH, async () => {
  await threadsCard("Fil à fil, palette", 1440);
  await page.keyboard.press("?");
  const palette = page.locator("[role=dialog]:not([data-test=rail-peek])");
  await palette.waitFor();
  const text = await palette.innerText();
  assert.match(text, /Fil suivant/);
  assert.match(text, /Fil précédent/);
  assert.doesNotMatch(text, /de la liste/);
  await page.keyboard.press("Escape");
});

test("543:C9 on a narrow sheet (900px) the bar is stuck at the top right of the sheet, the threads sit under their passage, and › leads to the next thread", EACH, async () => {
  const { settle, said } = await threadsCard("Fil à fil, étroit", 900);
  await page.evaluate(() => window.__scroll.fraction(0));
  await settle();
  const start = await said();
  const next = /Fil (\d+) sur 10/.exec(start) ? Number(/Fil (\d+)/.exec(start)[1]) + 1 : 1;
  await page.locator("[data-test=margin-bar-next]").click();
  await page.waitForFunction((n) => document.querySelector("[data-test=margin-bar-pos]").textContent.includes(`Fil ${n} sur 10`), next);
  await settle();
  const m = await page.evaluate(() => {
    const box = (e) => { const r = e.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right }; };
    const bar = document.querySelector("[data-test=margin-bar]");
    return { bar: box(bar), position: getComputedStyle(bar).position, sheet: box(document.querySelector("[data-view=formatted]")), insets: [...document.querySelectorAll("[data-view=formatted] .source__inset")].map((e) => getComputedStyle(e).position), vt: window.__scroll.band().top };
  });
  const before = await said();
  await page.keyboard.press("j");
  await page.waitForFunction((was) => document.querySelector("[data-test=margin-bar-pos]").textContent.trim().replace(/\s+/g, " ") !== was, before);
  assert.equal(m.position, "sticky");
  assert.ok(m.insets.every((p) => p === "static"), `the threads are under their passage: ${JSON.stringify(m.insets)}`);
  assert.ok(m.bar.right <= m.sheet.right && m.bar.right >= m.sheet.right - 40, `at the right of the sheet: ${JSON.stringify(m)}`);
  assert.ok(m.bar.top >= m.vt - 1 && m.bar.top <= m.vt + 40, `stuck under the header: ${JSON.stringify(m)}`);
});

const NOTES_BOARD = `[board]
name = "Notes"
[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[states]]
id = "framing"
`;

test("462:C7 462:C8 an annotated passage carries a rule in the margin, one colour a state and no tint; the threads sit in the right margin without covering each other, and under their passage on a narrow sheet", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un cadrage annoté en marge", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  writeFileSync(path, "# Cadrage\n\nUn para\n\n- un\n- deux\n- trois\n- quatre\n- cinq\n- six\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  const row = (from) => page.locator(`[data-view=formatted] [data-test=source-row][data-from="${from}"]`);
  for (const [from, text] of [[7, "premier fil"], [8, "second fil"]]) {
    await row(from).hover();
    await row(from).locator("[data-test=source-talk]").click();
    await page.fill("[data-test=source-composer] textarea", text);
    await page.click("[data-test=review-form-add]");
  }
  await page.click(".page-head [data-test=review-finish]");
  await page.click("[data-test=review-finish-pop] [data-test=card-buffer-send]");
  await page.waitForFunction(() => document.querySelectorAll("[data-view=formatted] .source__inset").length === 2 && !document.querySelector("[data-view=formatted] [data-pending]"));
  await page.reload();
  await hydrated();
  // on a wide sheet each thread is right of the column, level with its passage, and the second under the first. Measured before the items waiting come, which take their place in the margin too
  const place = () => page.evaluate(() => {
    const box = (e) => { const r = e.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, width: r.width }; };
    const insets = [...document.querySelectorAll("[data-view=formatted] .source__inset")].filter((e) => e.querySelector("[data-test=source-note-sent]"));
    const rows = ["7", "8"].map((n) => document.querySelector(`[data-view=formatted] [data-from="${n}"]`));
    return { insets: insets.map(box), rows: rows.map(box), column: box(document.querySelector("[data-view=formatted] p")), position: insets.map((e) => getComputedStyle(e).position) };
  });
  await page.waitForFunction(() => { const sent = [...document.querySelectorAll("[data-view=formatted] .source__inset")].filter((e) => e.querySelector("[data-test=source-note-sent]")); return sent.length === 2 && sent.every((e) => e.style.top); });   // both: `every` holds on none, before the document is drawn
  const wide = await place();
  // one of each other state, waiting: 👍, 👎, a deletion and a comment. Marking never moves the text: the boxes of the texts, before and after
  const texts = () => Promise.all([5, 6, 9, 10].map((n) => row(n).locator("li").first().evaluate((e) => { const r = e.getBoundingClientRect(), o = e.closest("[data-view=formatted]").getBoundingClientRect(); return { x: r.x - o.x, y: r.y - o.y, width: r.width, height: r.height }; })));
  const before = await texts();
  await row(10).hover();
  await row(10).locator("[data-test=source-talk]").click();
  await page.fill("[data-test=source-composer] textarea", "un commentaire en attente");
  await page.click("[data-test=review-form-add]");
  await row(5).locator("[data-test=proposal-conform]").click();
  await row(6).locator("[data-test=proposal-adjust]").click();
  await page.locator("[data-test=review-form-armed]").waitFor();
  await page.press("[data-test=source-composer] textarea", "Escape");
  await row(9).locator("[data-test=source-strike]").click();
  await page.waitForFunction(() => document.querySelector('[data-view=formatted] [data-from="9"][data-strike]') && document.querySelector('[data-view=formatted] [data-from="6"][data-pending]') && document.querySelector('[data-view=formatted] [data-from="10"][data-pending]'));
  assert.deepEqual(await texts(), before, "marking a passage moves none of the texts");
  // no row has a background; the rule of each state has its colour
  const looks = await page.evaluate(() => [...document.querySelectorAll("[data-view=formatted] [data-test=source-row]")].map((r) => ({ from: r.dataset.from, bg: getComputedStyle(r).backgroundColor, image: getComputedStyle(r).backgroundImage, rule: getComputedStyle(r).boxShadow })));
  for (const l of looks) { assert.equal(l.bg, "rgba(0, 0, 0, 0)", `row ${l.from} has a fill`); assert.equal(l.image, "none", `row ${l.from} has a fill`); }
  const rule = (from) => looks.find((l) => l.from === String(from));
  assert.equal(new Set([7, 5, 6, 9].map((n) => rule(n).rule)).size, 4, JSON.stringify([7, 5, 6, 9].map(rule)));
  assert.equal(rule(3).rule, "none", "a passage with nothing has no rule");
  assert.notEqual(rule(7).rule, "none", "a comment sent on one line has its rule");
  assert.equal(rule(10).rule, rule(7).rule, "a comment waiting has the rule of a comment sent");
  assert.notEqual(rule(10).rule, "none");
  // the ✓ ✗ 💬 group, which has its own font, is past the column too (`ch` is the element's own font: the column is measured at the table's)
  const judge = await row(5).locator(".source__judge").boundingBox();
  assert.ok(judge.x >= wide.column.right - 1, `the judge group starts at ${judge.x}, the column ends at ${wide.column.right}`);
  assert.equal(wide.insets.length, 2);
  assert.deepEqual(wide.position, ["absolute", "absolute"]);
  assert.ok(wide.insets.every((n) => n.left >= wide.column.right - 1), `the threads are right of the column: ${JSON.stringify(wide)}`);
  assert.ok(Math.abs(wide.insets[0].top - wide.rows[0].top) <= 8, `the first is level with its line: ${JSON.stringify(wide)}`);
  assert.ok(wide.insets[0].bottom <= wide.insets[1].top, `the second does not cover the first: ${JSON.stringify(wide)}`);
  await page.setViewportSize({ width: 900, height: 900 });
  await page.waitForFunction(() => getComputedStyle(document.querySelector("[data-view=formatted] .source__inset")).position === "static");
  const narrow = await place();
  narrow.insets.forEach((n, i) => {
    assert.ok(n.top >= narrow.rows[i].bottom - 1, `thread ${i} is under its line: ${JSON.stringify(narrow)}`);
    assert.ok(Math.abs(n.left - narrow.column.left) <= 2, `thread ${i} is aligned on the column: ${JSON.stringify(narrow)}`);
    assert.ok(n.width <= narrow.column.width + 2, `thread ${i} is no wider than the column: ${JSON.stringify(narrow)}`);
  });
  await page.setViewportSize({ width: 1200, height: 800 });
});

const LONG_PLAN = `# Cadrage\n\nUn paragraphe de plan, assez long pour qu'on en choisisse le milieu.\n\n${Array.from({ length: 14 }, (_, i) => `- puce numéro ${i + 1} du plan à annoter`).join("\n")}\n`;

test("627 the row of versions never runs out, at any width, with an older version, its verdict and the counts of Changements", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD.replace('[[states]]', '[[types.decisions]]\nid = "verdict"\nlabel = "Verdict de cadrage"\non = ["framing"]\noptions = [{ id = "revise", label = "Réviser", green = true }]\n[[states]]') + '[[states]]\nid = "framed"\nlabel = "Cadrée"\nwhen = { decision = "verdict" }\n[[states]]\nid = "after"\nlabel = "Ensuite"\n');
  for (let i = 0; i < 100 && !(await (await gateway(`/boards/notes`)).text()).includes("Verdict de cadrage"); i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une rangée pleine", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  const deposit = (lines) => {
    writeFileSync(path, `# Cadrage\n\n${lines.join("\n\n")}\n`);
    assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  };
  const said = (word, n) => Array.from({ length: n }, (_, i) => `${word} ${i + 1}.`);
  deposit(said("Ancien", 45));
  deposit(said("Nouveau", 120));
  const seen = String(JSON.parse(debussy("card", "show", "--id", String(id), "--json").stdout).seen);
  const decided = debussy("card", "decide", "--id", String(id), "--seen", seen, "--decision", "verdict", "--option", "revise");
  assert.equal(decided.status, 0, decided.stderr);
  deposit(said("Dernier", 3));
  await page.setViewportSize({ width: 1600, height: 900 });
  try {
    await page.goto(`${BASE}/boards/notes/cards/${id}?vue=framing&v=2`);
    await hydrated();
    for (const sel of ["artifact-older", "artifact-decision", "artifact-views"]) await page.locator(`.card-version-line [data-test=${sel}]`).waitFor();
    await page.locator(".card-version-line [data-test=artifact-views] .seg-add").waitFor(); // Changements and its counts come with the source
    assert.match(await page.locator(".card-version-line [data-test=artifact-views]").textContent(), /\+\d{2,}.*−\d{2}/);
    const out = await page.evaluate(async () => {
      const line = document.querySelector(".card-version-line");
      const over = [];
      for (let width = 340; width <= 960; width += 1) {
        line.style.width = `${width}px`;
        if (width % 20 === 0) await new Promise((r) => requestAnimationFrame(r));   // the row follows its width in CSS, which the measure forces; the arrows of its strip come a frame later, and take no room
        const right = line.getBoundingClientRect().right;
        const by = Math.max(...[...line.querySelectorAll("button, a, .pill, .card-version-old")].filter((e) => !e.closest(".card-version-row") && e.getBoundingClientRect().width > 1).map((e) => e.getBoundingClientRect().right - right));
        if (by > 1) over.push([width, Math.round(by)]);
      }
      line.style.width = "";
      return over;
    });
    assert.deepEqual(out, [], `[row width, px out]: ${JSON.stringify(out)}`);
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("627 one surface under the text of a markdown, its threads with one border, and nothing running out, from 390 to 1676 px, in the card's tab and on the artifact's page", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une seule surface sous le texte", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  const items = Array.from({ length: 12 }, (_, i) => `- le point numéro ${i + 1} du cadrage, assez long pour remplir la colonne de texte et passer à la ligne`);
  const proposals = Array.from({ length: 10 }, (_, i) => `- [P${i + 1}] une proposition à trancher`);
  writeFileSync(path, `# Cadrage\n\n${items.join("\n")}\n\n## Propositions\n\n${proposals.join("\n")}\n` + "\nEncore un paragraphe.\n".repeat(30));
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  const before = errors.length;
  await page.setViewportSize({ width: 1600, height: 900 });
  try {
    const full = `${BASE}/boards/notes/cards/${id}/artifacts/framing/1`;
    await page.goto(full);
    await hydrated();
    const rows = page.locator("[data-view=formatted] [data-test=source-row][data-item]");
    for (let i = 0; i < 12; i++) {
      await rows.nth(i).hover();
      await rows.nth(i).locator("[data-test=source-talk]").click();
      await page.fill("[data-test=source-composer] textarea", `à reprendre ${i + 1}`);
      await page.click("[data-test=review-form-add]");
    }
    await page.waitForFunction(() => document.querySelectorAll("[data-view=formatted] [data-test=source-note-queued]").length === 12);
    const measure = () => page.evaluate(() => {
      const sheet = document.querySelector("[data-view=formatted]");
      const box = sheet.closest(".card-version-stage, .card-artifact");
      const bar = sheet.querySelector("[data-test=margin-bar]");
      const b = bar.getBoundingClientRect(), s = sheet.getBoundingClientRect();
      const sideways = [...document.querySelectorAll("*")].filter((e) => /^(auto|scroll)$/.test(getComputedStyle(e).overflowX) && e.scrollWidth > e.clientWidth + 1 && e.contains(sheet)).map((e) => e.className);
      return {
        sheet: getComputedStyle(sheet).backgroundColor, box: getComputedStyle(box).backgroundColor, float: getComputedStyle(box).getPropertyValue("--sk-float").trim(),
        page: document.documentElement.scrollWidth - document.documentElement.clientWidth, sideways,
        inner: Math.round(sheet.clientWidth - parseFloat(getComputedStyle(sheet).paddingLeft) - parseFloat(getComputedStyle(sheet).paddingRight)),
        barOut: Math.round(Math.max(...[...bar.querySelectorAll("*")].map((e) => e.getBoundingClientRect().right - (e.getBoundingClientRect().width > 1 ? b.right : 1e6)), b.right - s.right)),
        tagOut: Math.round(Math.max(...[...sheet.querySelectorAll(".source__tag")].map((e) => s.left - e.getBoundingClientRect().left), 0)),
        judgeOut: Math.round(Math.max(...[...sheet.querySelectorAll(".source__judge button")].filter((e) => e.getClientRects().length).map((e) => e.getBoundingClientRect().right - s.right), 0)),
      };
    });
    for (const url of [full, `${BASE}/boards/notes/cards/${id}?vue=framing`]) {
      await page.goto(url);
      await hydrated();
      await page.waitForFunction(() => document.querySelectorAll("[data-view=formatted] [data-test=source-note-queued]").length === 12);
      const said = () => page.locator("[data-view=formatted] [data-test=margin-bar-pos]").innerText();
      for (let k = 0; k < 30 && !/10 sur 12/.test(await said()); k++) {
        const was = await said();
        await page.click(Number(was.match(/\d+/)[0]) > 10 && /sur/.test(was) ? "[data-test=margin-bar-prev]" : "[data-test=margin-bar-next]");
        await page.waitForFunction((words) => document.querySelector("[data-view=formatted] [data-test=margin-bar-pos]").innerText !== words, was);   // the bar follows at the next frame
      }
      assert.match(await said(), /10 sur 12/);
      for (const width of [1676, 1500, 1440, 1360, 1324, 1300, 1280, 1244, 1240, 1200, 1100, 1000, 900, 390]) {
        await page.setViewportSize({ width, height: 900 });
        await atRest();   // the header's margin and padding are transitioned
        const m = await measure();
        const at = `${url.includes("?") ? "tab" : "page"} at ${width}: ${JSON.stringify(m)}`;
        if (process.env.E2E_MEASURE) console.log(`MEASURE ${at}`);
        assert.equal(m.sheet, "rgba(0, 0, 0, 0)", `the sheet is transparent, ${at}`);
        assert.notEqual(m.box, "rgba(0, 0, 0, 0)", `its frame has the reading ground, ${at}`);
        assert.ok(m.page <= 0 && m.sideways.length === 0, `nothing scrolls sideways, ${at}`);
        assert.ok(m.barOut <= 0, `the bar holds what it says, ${at}`);
        assert.ok(m.tagOut <= 0, `the numbers stay in the sheet, ${at}`);
        assert.ok(m.judgeOut <= 0, `the gestures stay in the sheet, ${at}`);
        if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `627-${url.includes("?") ? "tab" : "page"}-${width}.png`) });
      }
      await page.setViewportSize({ width: 1600, height: 900 });
    }
  } finally {
    await gateway(`/cards/${id}/archive`, { method: "POST", headers: json, body: "{}" });
    await page.setViewportSize({ width: 1200, height: 800 });
  }
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("627 at 390 px with a finger, a bullet's gestures wait under it until it is touched, those of a proposal are there", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Des gestes au doigt", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  writeFileSync(path, "# Cadrage\n\n- une puce simple\n- [P1] une proposition\n\nUn mot.\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  const context = await browser.newContext({ storageState: await page.context().storageState(), viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  try {
    const phone = await context.newPage();
    await phone.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
    await phone.waitForLoadState("networkidle");
    const rows = phone.locator("[data-view=formatted] [data-test=source-row][data-item]");
    const height = (i) => rows.nth(i).locator(".source__judge").evaluate((e) => e.getBoundingClientRect().height);
    await rows.nth(1).waitFor();
    assert.equal(await height(0), 0, "a bullet's gestures take no room");
    assert.ok(await height(1) > 0, "a proposal's are there");
    await rows.nth(0).locator("li").tap();
    await rows.nth(0).locator("[data-test=source-talk]").waitFor();
    assert.ok(await height(0) > 0, "touched, the bullet has its gestures");
  } finally {
    await context.close();
    await gateway(`/cards/${id}/archive`, { method: "POST", headers: json, body: "{}" });
  }
});

part(6);

test("537:C1 C2 C8 the selection bar sits under the end of the selection, in a paragraph and in a bullet in the middle of the document, on the artifact's page and in the card's tab", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une barre sous la sélection", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  writeFileSync(path, LONG_PLAN);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  await page.setViewportSize({ width: 1600, height: 900 });
  // selects `words` inside the text node that holds them, then measures the end of the selection against the bar
  const under = async (words) => {
    await page.evaluate((w) => {
      const sheet = document.querySelector("[data-view=formatted]");
      const walk = document.createTreeWalker(sheet, NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        const at = n.textContent.indexOf(w);
        if (at < 0) continue;
        n.parentElement.scrollIntoView({ block: "center" });
        const range = document.createRange();
        range.setStart(n, at);
        range.setEnd(n, at + w.length);
        const sel = document.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        return;
      }
      throw new Error(`no text holds « ${w} »`);
    }, words);
    await page.locator("[data-test=source-ask]").waitFor();
    const m = await page.evaluate(() => {
      const rects = [...document.getSelection().getRangeAt(0).getClientRects()].filter((r) => r.width > 0);
      const end = rects[rects.length - 1];
      const bar = document.querySelector("[data-view=formatted] .source__bar").getBoundingClientRect();
      return { end: { bottom: end.bottom, right: end.right }, bar: { top: bar.top, centre: bar.left + bar.width / 2 } };
    });
    assert.ok(m.bar.top - m.end.bottom >= 0 && m.bar.top - m.end.bottom <= 12, `the bar is under the end of « ${words} »: ${JSON.stringify(m)}`);
    assert.ok(Math.abs(m.bar.centre - m.end.right) <= 2, `the bar is centred on the end of « ${words} »: ${JSON.stringify(m)}`);
    await page.evaluate(() => document.getSelection().removeAllRanges());
    await page.locator("[data-test=source-ask]").waitFor({ state: "detached" });
  };
  for (const url of [`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`, `${BASE}/boards/notes/cards/${id}?vue=framing`]) {
    await page.goto(url);
    await hydrated();
    await page.locator("[data-view=formatted]").waitFor();
    if ((await page.locator("[data-view=formatted]").boundingBox()).width < 940) await page.setViewportSize({ width: 1900, height: 900 });
    assert.ok((await page.locator("[data-view=formatted]").boundingBox()).width >= 940, "the sheet is wide enough for the margin");
    await under("choisisse le milieu");
    const bullet = await page.locator("[data-view=formatted] [data-from=\"12\"]").boundingBox();
    const sheet = await page.locator("[data-view=formatted]").boundingBox();
    assert.ok(bullet.y - sheet.y > 300, "the bullet is far from the top of the sheet");
    await under("numéro 8 du plan");
    await page.setViewportSize({ width: 1600, height: 900 });
  }
});

test("537:C3 C4 C5 C6 the items waiting are in the margin, level with their passage, stacked without covering each other, lit with it, gone with the buffer, and under the passage on a narrow sheet", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Des commentaires en attente en marge", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  writeFileSync(path, LONG_PLAN);
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  const row = (from) => page.locator(`[data-view=formatted] [data-test=source-row][data-from="${from}"]`);
  const lines = [12, 13, 14];
  for (const from of lines) {
    await row(from).hover();
    await row(from).locator("[data-test=source-talk]").click();
    await page.fill("[data-test=source-composer] textarea", `à reprendre ${from}`);
    await page.click("[data-test=review-form-add]");
  }
  const notes = page.locator("[data-view=formatted] [data-test=source-note-queued]");
  await page.waitForFunction(() => document.querySelectorAll("[data-view=formatted] [data-test=source-note-queued]").length === 3 && [...document.querySelectorAll("[data-view=formatted] .source__inset")].every((e) => e.style.top));
  const measure = () => page.evaluate((froms) => {
    const box = (e) => { const r = e.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, width: r.width }; };
    const insets = [...document.querySelectorAll("[data-view=formatted] .source__inset")];
    return {
      notes: insets.map(box), position: insets.map((e) => getComputedStyle(e).position),
      rows: froms.map((n) => box(document.querySelector(`[data-view=formatted] [data-from="${n}"]`))),
      column: box(document.querySelector("[data-view=formatted] p")),
      badges: [...document.querySelectorAll("[data-view=formatted] [data-test=review-note-n]")].map((e) => e.textContent.trim()),
      tags: froms.map((n) => document.querySelector(`[data-view=formatted] [data-from="${n}"] [data-test=source-tag]`)?.textContent.trim()),
    };
  }, lines);
  const wide = await measure();
  assert.equal(wide.notes.length, 3, JSON.stringify(wide));
  assert.ok(wide.notes.every((n) => n.left >= wide.column.right - 1), `the notes are right of the column: ${JSON.stringify(wide)}`);
  assert.ok(Math.abs(wide.notes[0].top - wide.rows[0].top) <= 8, `the first is level with its line: ${JSON.stringify(wide)}`);
  assert.deepEqual(wide.badges, wide.tags, "each badge has the number of its passage's tag");
  wide.notes.slice(1).forEach((n, i) => assert.ok(wide.notes[i].bottom <= n.top + 1, `note ${i + 1} covers note ${i}: ${JSON.stringify(wide.notes)}`));
  await notes.nth(1).hover();
  await page.locator("[data-view=formatted] [data-from=\"13\"][data-focus]").waitFor();
  // 627: the thread has the one border, so the ring of the comment pointed at is on it
  await page.waitForFunction(() => {
    const [a, b] = [...document.querySelectorAll("[data-view=formatted] .source__inset")].slice(0, 2);
    const colour = (e) => getComputedStyle(e).borderTopColor;
    const probe = a.appendChild(document.createElement("i"));
    probe.style.color = "var(--sk-accent)";
    const accent = getComputedStyle(probe).color;
    probe.remove();
    return colour(b) === accent && colour(a) !== accent;
  });
  await row(12).locator("li").first().hover();
  await page.locator("[data-view=formatted] .source__inset:has([data-test=source-note-queued]) [data-focus]").first().waitFor();
  assert.equal(await page.locator("[data-view=formatted] [data-test=source-note-queued][data-focus]").count(), 1);
  assert.ok(await notes.nth(0).evaluate((e) => e.hasAttribute("data-focus")), "the first note is lit with its line");
  await page.setViewportSize({ width: 900, height: 900 });
  await page.waitForFunction(() => getComputedStyle(document.querySelector("[data-view=formatted] .source__inset")).position === "static");
  const narrow = await measure();
  assert.deepEqual(narrow.position, ["static", "static", "static"]);
  narrow.notes.forEach((n, i) => {
    assert.ok(n.top >= narrow.rows[i].bottom - 1, `note ${i} is under its line: ${JSON.stringify(narrow)}`);
    assert.ok(Math.abs(n.left - narrow.column.left) <= 2, `note ${i} is aligned on the column: ${JSON.stringify(narrow)}`);
  });
  await page.setViewportSize({ width: 1600, height: 900 });
  await unfoldRail();
  await page.locator("[data-test=note-delete]").first().click();
  await page.waitForFunction(() => document.querySelectorAll("[data-view=formatted] [data-test=source-note-queued]").length === 2);
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("462 the header of an artifact's page, in focus, is one line: who and when, the tabs, ‹ n / N ›, Formaté / Source, « Revue », « Déplier » and the review's act; the text begins under it", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un cadrage sous une seule ligne", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  writeFileSync(path, "# Cadrage\n\nUn para\n\n- un\n- deux\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  await page.locator("[data-view=formatted]").waitFor();
  await page.locator("[data-view=formatted] [data-test=source-row][data-from=\"5\"] [data-test=proposal-conform]").click();
  await page.locator(".page-head [data-test=review-finish]").waitFor();
  const head = await page.locator(".page-head").boundingBox();
  assert.ok(head.height <= 64, `the header is one line: ${head.height}px`);
  for (const sel of ["[data-test=artifact-info]", "[data-test=card-bar-tabs]", "[data-test=card-bar-pos]", "[data-test=artifact-views]:visible", "[data-test=card-bar-review]", "[data-test=card-bar-unfold]", "[data-test=review-finish]"]) {
    const box = await page.locator(`.page-head ${sel}`).first().boundingBox();
    assert.ok(box, `${sel} is in the header`);
    assert.ok(box.y >= head.y - 1 && box.y + box.height <= head.y + head.height + 1, `${sel} is on the header's line: ${JSON.stringify([box, head])}`);
  }
  assert.equal(await page.locator("[data-test=artifact-views]:visible").count(), 1, "Formaté / Source is drawn once");
  const sheet = await page.locator("[data-view=formatted]").boundingBox();
  assert.ok(sheet.y <= head.y + head.height + 28, `the text begins under the header: ${sheet.y} / ${head.y + head.height}`);
  assert.equal(await page.locator("[data-test=artifact-tools]:visible").count(), 0, "a markdown at its last version, in focus, has no row of tools (its views are in the header)");
  assert.ok(sheet.y <= head.y + head.height + 28, `no empty row above the text: ${sheet.y}`);
  await page.locator("[data-test=artifact-views]:visible").getByText("Source").click();
  await page.locator("[data-view=source] [data-test=source-row]").first().waitFor();
  await page.locator("[data-test=artifact-views]:visible").getByText("Formaté").click();
  await page.locator("[data-view=formatted]").waitFor();
  // in between, nothing runs over the review's act: the end of the bar is left of it, or the line has wrapped under it
  for (const width of [1000, 1150, 1300]) {
    await page.setViewportSize({ width, height: 900 });
    await atRest();   // the header's margins follow the window in .18 s, and its lines may fold otherwise meanwhile
    const [end, act, line] = await Promise.all([".page-head [data-test=card-bar-unfold]", ".page-head [data-test=review-finish]", ".page-head"].map((sel) => page.locator(sel).first().boundingBox()));
    assert.ok(end.x + end.width <= act.x + 1 || end.y >= act.y + act.height - 1 || act.y >= end.y + end.height - 1, `at ${width}px « Déplier » runs over « Terminer la revue »: ${JSON.stringify([end, act])}`);
    assert.ok(act.x + act.width <= line.x + line.width + 1, `at ${width}px the act leaves the header`);
  }
  // an older version with its verdict: the header's line carries both, and nothing leaves it
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD.replace('[[states]]', '[[types.decisions]]\nid = "verdict"\nlabel = "Verdict de cadrage"\non = ["framing"]\noptions = [{ id = "go", label = "Go", green = true }]\n[[states]]') + '[[states]]\nid = "framed"\nlabel = "Cadrée"\nwhen = { decision = "verdict" }\n[[states]]\nid = "after"\nlabel = "Ensuite"\n');
  for (let i = 0; i < 100 && !(await (await gateway(`/boards/notes`)).text()).includes("Verdict de cadrage"); i++) await new Promise((r) => setTimeout(r, 200));
  const seen = String(JSON.parse(debussy("card", "show", "--id", String(id), "--json").stdout).seen);
  const decided = debussy("card", "decide", "--id", String(id), "--seen", seen, "--decision", "verdict", "--option", "go");
  assert.equal(decided.status, 0, decided.stderr);
  writeFileSync(path, "# Cadrage\n\nUn autre para\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  await page.locator(".page-head [data-test=artifact-older]").waitFor();
  await page.locator(".page-head [data-test=artifact-decision]").waitFor();
  for (const width of [1000, 1150, 1300]) {
    await page.setViewportSize({ width, height: 900 });
    await atRest();
    const line = await page.locator(".page-head").boundingBox();
    for (const sel of ["artifact-older", "artifact-decision", "artifact-info", "card-bar-unfold"]) {
      const box = await page.locator(`.page-head [data-test=${sel}]`).boundingBox();
      assert.ok(box.x >= line.x - 1 && box.x + box.width <= line.x + line.width + 1, `at ${width}px ${sel} leaves the header: ${JSON.stringify([box, line])}`);
    }
  }
  // the card's own page, in focus on an artifact, keeps its header on one line between 900 and 1100 px (its bar is above its panel, not in its header)
  await page.setViewportSize({ width: 1000, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}?vue=framing`);
  await hydrated();
  await page.locator("[data-test=card-artifact-bar]").waitFor();
  assert.ok((await page.locator(".page-head").boundingBox()).height <= 64, "the card's header is one line at 1000px");
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  await page.setViewportSize({ width: 700, height: 900 });
  for (const sel of ["[data-test=card-bar-tabs]", "[data-test=artifact-views]:visible", "[data-test=card-bar-unfold]"]) assert.ok(await page.locator(sel).first().isVisible(), `${sel} stays on a narrow screen`);
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a framing is commented in the Formatted view, blocks and a range, in one send; a block and the Source view point at the same line, whatever the line breaks", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  const asWritten = async () => { const r = await gateway(`/boards/notes`); return r.status === 200 && !(await r.text()).includes("Verdict de cadrage"); };   // a test before gave it a verdict
  for (let i = 0; i < 100 && !(await asWritten()); i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un cadrage à commenter", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  // \u2028 and \x0c are line breaks for the brick (splitlines) and not for a `\n` split: the block after them must stay on its line
  writeFileSync(path, "# Cadrage\n\nUn para\u2028graphe\n\n- un\n- deux\n\nFin\x0csuite\n\nDernier\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  const posts = [];
  page.on("request", (r) => { if (r.method() === "POST" && /\/cards\/\d+\/comments$/.test(r.url())) posts.push(r.url()); });
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  const row = (from) => page.locator(`[data-view=formatted] [data-test=source-row][data-from="${from}"]`);
  const comment = async (text) => {
    await page.fill("[data-test=source-composer] textarea", text);
    await page.click("[data-test=review-form-add]");
  };
  assert.equal(await page.locator("[data-view=formatted] [data-test=source-n], [data-view=formatted] [data-test=source-add]").count(), 0);
  const [frame, first] = [await page.locator("[data-view=formatted]").boundingBox(), await row(3).locator("p").first().boundingBox()];
  assert.ok(first.x - frame.x < 40, `the paragraph starts ${first.x - frame.x}px from the sheet's left edge`);
  // the title: a triple-click takes its block and not the next one (the selection overflows to offset 0 of the next block)
  await row(1).locator("h1, h2, h3").first().click({ clickCount: 3 });
  await page.locator("[data-test=source-ask]").waitFor();
  assert.equal(await page.locator("[data-test=source-composer]").count(), 0, "a selection alone opens no field");
  await page.click("[data-test=source-ask]");
  await comment("Le titre.");
  const para = await row(3).locator("p").first().boundingBox();
  await page.mouse.move(para.x + 4, para.y + para.height / 4);
  await page.mouse.down();
  await page.mouse.move(para.x + para.width / 2, para.y + (para.height * 3) / 4, { steps: 8 });
  await page.mouse.up();
  await page.locator("[data-test=source-ask]").waitFor();
  await page.click("[data-test=source-ask]");
  await comment("Ce paragraphe.");
  const [from, to] = [await row(6).locator("li, .md").first().boundingBox(), await row(7).locator("li, .md").first().boundingBox()];
  await page.mouse.move(from.x + 4, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 8 });
  await page.mouse.up();
  await page.locator("[data-test=source-ask]").waitFor();
  assert.equal(await page.locator("[data-test=source-composer]").count(), 0, "a selection alone opens no field");
  await page.click("[data-test=source-ask]");
  await comment("Cette liste.");
  await unfoldRail();   // what the rail holds is made once it is shown
  assert.equal(await page.locator("[data-test=card-buffered]").count(), 3);
  assert.equal(posts.length, 0, "nothing is sent by itself");
  await page.click(".page-head [data-test=review-finish]");
  await page.click("[data-test=review-finish-pop] [data-test=card-buffer-send]");
  await page.locator("[data-test=card-buffer-none]").waitFor();
  assert.equal(posts.length, 1, "one send, one request");
  const journal = debussy("journal", "--scope", `card:${id}`);
  assert.equal(journal.status, 0, journal.stderr);
  assert.match(journal.stdout, /:6-7 sur « un deux » : Cette liste\./);
  assert.match(journal.stdout, /:3-4 sur « Un paragraphe » : Ce paragraphe\./);   // the block takes lines 3 and 4 of the brick: the \u2028 breaks it
  assert.match(journal.stdout, /:1 sur « Cadrage » : Le titre\./);
  assert.equal((journal.stdout.match(/ : (Le titre|Ce paragraphe|Cette liste)\./g) ?? []).length, 3, journal.stdout);
  await page.locator("[data-test=artifact-views]:visible").getByText("Source").click();   // the views are in the header's line in focus, in the page's row of tools out of it: the one in view
  await page.locator("[data-view=source] [data-test=source-row]").first().waitFor();
  assert.equal(await page.locator("[data-test=source-note-sent]", { hasText: "Cette liste." }).count(), 1);
  assert.equal(await page.locator("[data-view=source] [data-test=source-row]").count(), 12);
  assert.match(await page.locator("#L9").innerText(), /Fin/);
  assert.match(await page.locator("#L10").innerText(), /suite/);
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a passage of a framing is invalidated in the Formatted view: selection, « Commenter », 👎, Échap, then « Envoyer » records the mark and the line says « invalidée »", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un cadrage à trancher", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  writeFileSync(path, "# Cadrage\n\nUn para\n\n- un\n- deux\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  const para = await page.locator(`[data-view=formatted] [data-test=source-row][data-from="3"] p`).first().boundingBox();
  await page.mouse.move(para.x + 4, para.y + para.height / 2);
  await page.mouse.down();
  await page.mouse.move(para.x + para.width / 2, para.y + para.height / 2, { steps: 8 });
  await page.mouse.up();
  await page.locator("[data-test=source-ask]").waitFor();
  await page.click("[data-test=source-ask]");
  await page.click("[data-test=review-form-adjust]");
  await page.locator("[data-test=review-form-armed]").waitFor();
  await page.press("[data-test=source-composer] textarea", "Escape");
  await unfoldRail();
  await page.locator("[data-test=card-buffered]").waitFor();
  assert.match(await page.locator("[data-test=card-buffered] [data-test=note-kind]").innerText(), /invalidée/i);   // a mark alone says no words: its kind is what the note says
  await page.click(".page-head [data-test=review-finish]");
  await page.click("[data-test=review-finish-pop] [data-test=card-buffer-send]");
  await unfoldRail();
  await page.locator("[data-test=card-buffer-none]").waitFor();
  const journal = debussy("journal", "--scope", `card:${id}`);
  assert.equal(journal.status, 0, journal.stderr);
  assert.match(journal.stdout, /cadrage\.md:3 : invalidée/);
  const shown = debussy("card", "show", "--id", String(id), "--json");
  assert.match(shown.stdout, /"mark":\s*"adjust"/);
  assert.match(shown.stdout, /"line":\s*3/);
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("a framing with [Pn] proposals counts them: ✓ lowers « à trancher », ✗ keeps a mark alone, and the send cites the marker", EACH, async () => {
  writeFileSync(join(instance, "boards", "notes.toml"), NOTES_BOARD);
  for (let i = 0; i < 100 && (await gateway(`/boards/notes`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un cadrage à trancher par repères", board: "notes" }) })).json();
  const path = join(tmp, "cadrage.md");
  writeFileSync(path, "# Cadrage\n\n- [P1] une seule liste\n- [P2] pas de courriel\n- [P3] un export\n\nUn mot libre.\n" + "\nEncore un paragraphe.\n".repeat(40));
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "framing", "--file", path).status, 0);
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto(`${BASE}/boards/notes/cards/${id}/artifacts/framing/1`);
  await hydrated();
  const tally = page.locator("[data-test=source-tally]");
  assert.equal(await tally.innerText(), "3 à trancher");
  // the bar follows the reading: it is still in view at the foot of the text
  await page.locator("[data-view=formatted] [data-test=source-row]").last().scrollIntoViewIfNeeded();
  await page.waitForFunction(() => { const r = document.querySelector("[data-test=margin-bar]").getBoundingClientRect(); return r.top >= 0 && r.bottom <= window.innerHeight; });
  await page.locator("[data-view=formatted] [data-test=source-row]").first().scrollIntoViewIfNeeded();
  const row = (from) => page.locator(`[data-view=formatted] [data-test=source-row][data-from="${from}"]`);
  await row(3).locator("[data-test=proposal-conform]").click();
  await unfoldRail();
  await page.locator("[data-test=card-buffered]").waitFor();
  assert.equal(await tally.innerText(), "2 à trancher");
  assert.equal(await row(3).getAttribute("data-proposal"), "conform");
  await row(4).locator("[data-test=proposal-adjust]").click();
  await page.locator("[data-test=review-form-armed]").waitFor();
  await page.press("[data-test=source-composer] textarea", "Escape");
  await page.waitForFunction(() => document.querySelector("[data-test=source-tally]")?.innerText.trim() === "1 à trancher");
  await page.click(".page-head [data-test=review-finish]");
  await page.click("[data-test=review-finish-pop] [data-test=card-buffer-send]");
  await page.locator("[data-test=card-buffer-none]").waitFor();
  const shown = debussy("card", "show", "--id", String(id), "--json");
  assert.match(shown.stdout, /"id":\s*"P2"/);
  const marks = JSON.parse(shown.stdout);
  const proposals = JSON.stringify(marks).match(/"proposals":\s*\[[^\]]*\]/)[0];
  assert.match(proposals, /"id":\s*"P1"[^}]*"mark":\s*"conform"/);
  assert.match(proposals, /"id":\s*"P2"[^}]*"mark":\s*"adjust"/);
  assert.match(proposals, /"id":\s*"P3"[^}]*"mark":\s*null/);
  await page.reload();
  await hydrated();
  assert.equal(await tally.innerText(), "1 à trancher", "the marks sent settle their proposals once the page is read again");
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("the reader chooses their language in Apparence: no reload, it survives a reload and a new context, another instance's cookie is ignored", EACH, async () => {
  const [name, value] = [cookie.split("=")[0], cookie.slice(cookie.indexOf("=") + 1)];
  const session = { name, value, url: BASE, httpOnly: true };
  const seen = [];
  const watch = (p) => { p.on("pageerror", (e) => seen.push(e.message)); p.on("console", (m) => ["error", "warning"].includes(m.type()) && seen.push(m.text())); };
  const open = async (context) => {
    const p = await context.newPage();
    watch(p);
    await p.goto(`${BASE}/observability/sessions`);
    await p.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    return p;
  };
  const lang = (p) => p.locator("html").getAttribute("lang");
  const choose = async (p, language) => { await p.click("[data-test=appearance]"); await p.locator("[data-test=appearance-language] button", { hasText: language }).click(); await p.keyboard.press("Escape"); };
  const mine = await browser.newContext();
  await mine.addCookies([session]);
  const p = await open(mine);
  assert.equal(await lang(p), "fr");
  await p.evaluate(() => { window.__same = true; });   // a reload would lose it: no `load` event
  await choose(p, "English");
  await p.locator("[data-test=tab-Cards]").waitFor();
  assert.equal(await lang(p), "en");
  assert.equal(await p.evaluate(() => window.__same), true, "the page was not reloaded");
  assert.match(await p.title(), /^(\(\d+\) )?Sessions · Observability · Démo/);   // an earlier test renames the instance « Démo II »: the title's language is what is checked
  assert.ok((await mine.cookies()).some((c) => c.name === "debussy-lang-demo" && c.value === "en"));
  await p.reload();
  await p.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  assert.equal(await lang(p), "en");   // the server drew it in English: kept across the reload
  const other = await browser.newContext();
  await other.addCookies([session, ...(await mine.cookies()).filter((c) => c.name === "debussy-lang-demo").map((c) => ({ name: c.name, value: c.value, url: BASE }))]);
  const bare = await browser.newContext();
  await bare.addCookies([session]);
  const [a, b] = [await open(other), await open(bare)];
  assert.deepEqual([await lang(a), await lang(b)], ["en", "fr"], "two contexts, each its own language");
  await a.context().close();
  const foreign = await browser.newContext();   // the cookie of an instance with another id counts for nothing
  await foreign.addCookies([session, { name: "debussy-lang-elsewhere", value: "en", url: BASE }]);
  assert.equal(await lang(await open(foreign)), "fr");
  await choose(p, "Français");
  await p.locator("[data-test=tab-Cartes]").waitFor();
  assert.equal(await lang(p), "fr");
  assert.deepEqual(seen.filter((e) => !/401/.test(e)), [], "no hydration warning");
  for (const c of [mine, bare, foreign]) await c.close();
});

test("the page Library, reached from the sidebar: a skill written in skills/, opened, its SKILL.md edited, ticked on an agent, dropped once off it", EACH, async () => {
  const created = debussy("agent", "create", "--name", "Scribe", "--json");   // an agent is born at an id the system emits (ADR 0076)
  assert.equal(created.status, 0, created.stderr);
  const scribeFile = join(instance, "agents", `${JSON.parse(created.stdout).id}.toml`);
  assert.equal(debussy("skills", "write", "--skill", "relecture", "--description", "Relire un texte").status, 0);
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);   // the Director's, run alone
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.click("[data-test=nav-library]");
  await page.waitForURL(/\/library\/skills$/);
  await page.goto(`${BASE}/skills?tab=libraries`);
  await page.waitForURL(/\/library\/sources$/);
  await page.locator("[data-test=library-sources]").waitFor();
  await page.goto(`${BASE}/skills/relecture`);
  await page.waitForURL(/\/library\/skills\/relecture$/);
  await page.goto(`${BASE}/library/skills`);
  const row = page.locator("[data-test=skills-row]", { hasText: "relecture" });
  await row.waitFor();
  assert.match(await row.innerText(), /Relire un texte[\s\S]*de l'instance[\s\S]*aucun agent/);
  await row.locator("[data-test=skills-open]").click();
  await page.waitForURL(/\/library\/skills\/relecture$/);
  await page.locator("[data-test=skill-edit]").click();
  await page.locator("[data-test=skill-draft] textarea, textarea[data-test=skill-draft]").fill("---\nname: relecture\ndescription: Relire deux fois\n---\n# Relecture\n\nDeux passes.");
  await page.locator("[data-test=skill-save]").click();
  await page.locator("[data-test=skill-text]", { hasText: "Deux passes." }).waitFor();
  assert.match(readFileSync(join(instance, "skills", "relecture", "SKILL.md"), "utf8"), /Relire deux fois/);
  const scribe = page.locator("[data-test=skill-agent]", { hasText: /^Scribe/ }).locator("input");
  await scribe.check();
  for (let i = 0; i < 600 && !readFileSync(scribeFile, "utf8").includes("relecture"); i++) await new Promise((r) => setTimeout(r, 100));
  assert.match(readFileSync(scribeFile, "utf8"), /^skills = \["relecture"\]/m);
  const drop = async () => { for (const button of ["[data-test=skill-drop-open]", "button[type=submit]:has-text('Supprimer son dossier')"]) await page.press(`${button}:enabled`, "Enter"); };   // from the keyboard: a toast stands over them for 10 s
  await drop();
  await page.getByText(/relecture est installé sur /).waitFor();
  await expected(409, "/api/skills/drop");
  await page.keyboard.press("Escape");
  await scribe.uncheck();
  for (let i = 0; i < 600 && readFileSync(scribeFile, "utf8").includes("relecture"); i++) await new Promise((r) => setTimeout(r, 100));
  await drop();
  await page.waitForURL(/\/library\/skills$/);
  assert.equal(existsSync(join(instance, "skills", "relecture")), false);
});

test("an agent's Skills tab by the keyboard: « / » searches, Enter opens the skill, installing keeps the dialog open, Escape gives the focus back to its card, now installed", EACH, async () => {
  const created = debussy("agent", "create", "--name", "Lecteur", "--json");
  assert.equal(created.status, 0, created.stderr);
  const { id } = JSON.parse(created.stdout);
  const file = join(instance, "agents", `${id}.toml`);
  for (const [name, description] of [["relecture", "Relire un texte"], ["tri", "Trier des fichiers"]]) {
    assert.equal(debussy("skills", "write", "--skill", name, "--description", description).status, 0);
  }
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.goto(`${BASE}/agents/${id}?view=skills`);
  await hydrated();
  await page.locator("[data-skill=relecture]").waitFor();
  await page.locator("[data-skill=tri]").waitFor();
  await page.keyboard.press("/");
  assert.equal(await page.evaluate(() => document.activeElement?.closest("[data-search]") !== null || document.activeElement?.hasAttribute("data-search")), true, "« / » focuses the search");
  await page.keyboard.type("relec");
  await page.locator("[data-skill=tri]").waitFor({ state: "detached" });
  assert.equal(await page.locator("[data-skill=relecture]").count(), 1);
  const onCard = () => page.evaluate(() => document.activeElement?.getAttribute("data-skill"));
  for (let i = 0; i < 12 && (await onCard()) !== "relecture"; i++) await page.keyboard.press("Tab");
  assert.equal(await onCard(), "relecture", "Tab reaches the card's name");
  await page.keyboard.press("Enter");
  const screen = page.locator("[data-test=skill-screen]");
  await screen.locator("[data-test=skill-screen-body]").waitFor();
  assert.match(await screen.innerText(), /Relire un texte/);
  await screen.locator("[data-test=agent-skill-install]").click();
  await screen.locator("[data-test=agent-skill-remove]").waitFor();
  assert.match(readFileSync(file, "utf8"), /^skills = \["relecture"\]/m);
  await page.keyboard.press("Escape");
  await screen.waitFor({ state: "detached" });
  await page.locator("[data-test=agent-skills-installed] [data-skill=relecture]").waitFor();
  assert.equal(await onCard(), "relecture", "the focus is back on the card, now among the installed");
  // What it wrote goes, as the test above does: the Library's counts after it are its sources' alone.
  writeFileSync(file, readFileSync(file, "utf8").replace(/^skills = \["relecture"\]\n/m, ""));
  const dropped = debussy("skills", "drop", "--skill", "relecture", "--skill", "tri");
  assert.equal(dropped.status, 0, dropped.stderr);
});

test("one bar on the nine views of the Library: the current tab, the old addresses, the header kept as it scrolls, a row that scrolls at 390 px", EACH, async () => {
  const views = [["skills", "Skills"], ["connectors", "Connecteurs"], ["avatars", "Avatars"], ["agents", "Agents"], ["personas", "Personas"], ["boards", "Boards"], ["skins", "Skins"], ["sources", "Sources"], ["updates", "Mises à jour"]];
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.setViewportSize({ width: 1280, height: 720 });
  for (const [path, label] of views) {
    await page.goto(`${BASE}/library/${path}`);
    await hydrated();
    const nav = page.locator("nav[aria-label='Vues de la Bibliothèque']");
    await nav.waitFor();
    assert.equal((await nav.locator("a[aria-current=page]").innerText()).replace(/\s*(\d+|–|\d+ définis? · \d+ du compte)$/, ""), label, `${path}: its own tab is the current one`);
    assert.equal(await nav.locator("a").count(), 9, `${path}: the same nine tabs`);
    assert.equal(await page.locator("[data-test=library-back]").count(), 0, `${path}: no way back, the bar is it`);
  }
  assert.notEqual(await page.locator("[data-test=tab-Sources]").getAttribute("data-apart"), null, "Sources has its rule");
  for (const [from, to] of [["/library", "/library/skills"], ["/library?kind=avatars", "/library/avatars"], ["/library?kind=personas", "/library/personas"], ["/library?tab=sources", "/library/sources"], ["/library?tab=updates", "/library/updates"], ["/skills?tab=libraries", "/library/sources"]]) {
    await page.goto(`${BASE}${from}`);
    await page.waitForURL((u) => u.pathname + u.search === to);
  }
  await page.goto(`${BASE}/instance`);
  await hydrated();
  await page.goto(`${BASE}/library/skills`);
  await hydrated();
  await page.evaluate(() => { document.body.style.paddingBottom = "3000px"; });   // a page long enough to scroll
  await page.mouse.wheel(0, 1200);
  await page.locator(".page[data-compact]").waitFor();
  assert.equal(await page.locator(".page[data-compact] nav[aria-label='Vues de la Bibliothèque']").isVisible(), true, "the compact header keeps the bar");
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto(`${BASE}/library/sources`);
  await hydrated();
  const nav = page.locator("nav[aria-label='Vues de la Bibliothèque']");
  await nav.waitFor();
  assert.notEqual(await nav.getAttribute("data-fade"), null, "eight tabs do not fit in 390 px: the row says it scrolls");
  for (const b of await page.locator(".page-head__actions button").all()) {
    const box = await b.boundingBox();
    assert.ok(box && box.x >= 0 && box.x + box.width <= 390, "an action stays on the screen");
  }
  assert.ok((await page.locator(".page-head").boundingBox()).height < 200, "the header stays short at 390 px");
  await page.setViewportSize({ width: 1280, height: 720 });
});

test("the Library reads its eight lists once, on the arrival: none when a tab is clicked", EACH, async () => {
  // The lists of the view opened come with the page, read by the server; the browser asks for the others, which its tabs count.
  const OTHERS = ["/api/avatars", "/api/personas/offered", "/api/templates", "/api/palettes", "/api/styles"];
  const LISTS = ["/api/skills", "/api/skills/sources", "/api/library/boards", ...OTHERS];
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  const reads = [];
  const onRead = (r) => { const u = new URL(r.url()); if (r.method() === "GET" && LISTS.includes(u.pathname)) reads.push(u.pathname); };
  /** What the browser asks as it arrives on `path`, whose server read `given`; again where that took more than the moment a page waits for, which a busy machine may pass. */
  const arrival = async (path, given) => {
    for (let i = 0; ; i++) {
      reads.length = 0;
      await page.goto(`${BASE}${path}`);
      for (const tab of ["Boards", "Skins"]) await page.locator(`[data-test=tab-count-${tab}]`).filter({ hasNotText: "–" }).waitFor();
      if (i === 4 || !given.some((list) => reads.includes(list))) return [...reads].sort();
    }
  };
  page.on("request", onRead);
  try {
    assert.deepEqual(await arrival("/library/skills", ["/api/skills", "/api/skills/sources"]), ["/api/library/boards", ...OTHERS].sort(), "one read of each list the server has not read, on the arrival");
    reads.length = 0;
    for (const tab of ["Boards", "Skins", "Sources", "Skills"]) {
      await page.locator(`[data-test=tab-${tab}]`).click();
      await page.waitForURL(new RegExp(`/library/${tab.toLowerCase()}$`));
      await hydrated();
      await page.locator(".page-head").waitFor();
    }
    await page.waitForTimeout(500);   // a read a click would start has begun by now
    assert.deepEqual(reads, [], "a tab's click reads no list again");
    await page.goto(`${BASE}/instance`);   // out of the Library, and back: the next arrival reads again
    assert.deepEqual(await arrival("/library/boards", ["/api/library/boards"]), ["/api/skills", "/api/skills/sources", ...OTHERS].sort(), "the arrival after a visit elsewhere reads them again");
  } finally {
    page.off("request", onRead);
  }
});

test("Library bar: each view a tab at the same rank; Boards reached by the keyboard; a source says its boards in words", EACH, async () => {
  // A source plugged by hand, as `plug` leaves it: its line in library.toml, its copy in the runtime (a repository at a commit), offering a board.
  const copy = join(tmp, "runtime", "library", "sources", "acme--templates");
  mkdirSync(join(copy, "boards"), { recursive: true });
  writeFileSync(join(copy, "boards/tailles.toml"), '[board]\nname = "Tailles"\n');
  execFileSync("git", ["init", "-q", copy]);
  execFileSync("git", ["add", "."], { cwd: copy });
  execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "-m", "t"], { cwd: copy });
  writeFileSync(join(instance, "library.toml"), '[[source]]\nsource = "acme/templates"\n');
  try {
    await page.goto(`${BASE}/library/skills`);
    await hydrated();
    const tabs = page.locator("nav[aria-label='Vues de la Bibliothèque'] a");
    const boards = page.locator("[data-test=tab-Boards]");
    await boards.waitFor();
    await page.locator("[data-test=tab-count-Boards]").filter({ hasText: /^1$/ }).waitFor();
    assert.deepEqual((await tabs.allInnerTexts()).map((t) => t.replace(/\s*(\d+|–|\d+ définis? · \d+ du compte)$/, "")), ["Skills", "Connecteurs", "Avatars", "Agents", "Personas", "Boards", "Skins", "Sources", "Mises à jour"]);
    await page.locator("[data-test=tab-Personas]").focus();
    await page.keyboard.press("Tab");
    assert.equal(await boards.evaluate((b) => b === document.activeElement), true, "Tab reaches Boards");
    await page.keyboard.press("Enter");
    await page.waitForURL(/\/library\/boards$/);
    await page.goto(`${BASE}/library/sources`);
    await page.locator("[data-test=sources-kind]").filter({ hasText: /boards/i }).waitFor();
    const column = (await page.locator("[data-test=sources-kind]").allInnerTexts()).findIndex((h) => /boards/i.test(h));
    assert.ok(column >= 0, "Sources heads a column Boards");
    assert.equal(await page.locator("[data-test=library-source] [data-test=sources-offer]").nth(column).innerText(), "1");
  } finally {
    rmSync(join(instance, "library.toml"), { force: true });
    rmSync(copy, { recursive: true, force: true });
  }
});

/** A source plugged by hand, as `plug` leaves it: its line in library.toml, its copy in the runtime (a repository at a commit) with `files`; returns what undoes it.
 *  With `upstream`, the copy is a clone of a repository of its own, which a check can read again (and where a commit is made to be found). */
function handSource(owner, name, files, upstream = "") {
  const copy = join(tmp, "runtime", "library", "sources", `${owner}--${name}`);
  const origin = upstream ? join(upstream, `${owner}--${name}`) : copy;
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(origin, path)), { recursive: true });
    writeFileSync(join(origin, path), text);
  }
  execFileSync("git", ["init", "-q", "-b", "main", origin]);
  execFileSync("git", ["add", "."], { cwd: origin });
  execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "-m", "t"], { cwd: origin });
  if (upstream) { mkdirSync(dirname(copy), { recursive: true }); execFileSync("git", ["clone", "-q", origin, copy]); }
  appendFileSync(join(instance, "library.toml"), `[[source]]\nsource = "${owner}/${name}"\n`);
  return () => { rmSync(copy, { recursive: true, force: true }); rmSync(origin, { recursive: true, force: true }); };
}
const skillFile = (name) => `---\nname: ${name}\ndescription: ${name}.\n---\n`;

test("a source filters the eight views: the address, the counts of the tabs, the links, a reload and the back button; a name clicked, a source unplugged, 390 px", EACH, async () => {
  const undo = [
    handSource("acme", "templates", { "boards/tailles.toml": '[board]\nname = "Tailles"\n', "skills/relecture/SKILL.md": skillFile("relecture") }),
    handSource("beta", "kit", { "boards/audit.toml": '[board]\nname = "Audit"\n', "skills/revue/SKILL.md": skillFile("revue"), "skills/revue-bis/SKILL.md": skillFile("revue-bis") }),
  ];
  const select = page.locator("[data-test=library-source-select]");
  const settled = async (tab, n) => page.locator(`[data-test=tab-count-${tab}]`).filter({ hasText: new RegExp(`^${n}$`) }).waitFor();
  try {
    await page.goto(`${BASE}/library/skills`);
    await hydrated();
    await settled("Skills", 3);
    await settled("Boards", 2);
    await select.locator("option", { hasText: "beta/kit · 3 éléments" }).waitFor({ state: "attached" });   // the sources are a read of their own; an option of a closed list is never visible
    assert.deepEqual(await select.locator("option").allInnerTexts(), ["Toutes les sources", "acme/templates · 2 éléments", "beta/kit · 3 éléments"]);
    await select.selectOption("beta/kit");
    await page.waitForURL((u) => u.pathname === "/library/skills" && u.searchParams.get("source") === "beta/kit");
    await settled("Skills", 2);
    await settled("Boards", 1);
    assert.equal(await page.locator("[data-test=skills-row]").count(), 2, "Skills shows the lines its tab counts");
    for (const tab of ["Skills", "Avatars", "Agents", "Personas", "Boards", "Skins", "Sources", "Mises à jour"]) {
      assert.match(await page.locator(`[data-test="tab-${tab}"]`).getAttribute("href"), /\?source=beta%2Fkit$/, `the link of ${tab} keeps the source`);
    }
    await page.locator("[data-test=tab-Boards]").click();
    await page.waitForURL((u) => u.pathname === "/library/boards" && u.searchParams.get("source") === "beta/kit");
    await page.locator("[data-test=library-board]").first().waitFor();
    assert.equal(await page.locator("[data-test=library-board]").count(), 1, "Boards shows the line its tab counts");
    assert.equal(await select.inputValue(), "beta/kit");
    await page.goBack();   // the choice was a `replace`: back leaves the tab, with the source it had
    await page.waitForURL((u) => u.pathname === "/library/skills" && u.searchParams.get("source") === "beta/kit");
    await hydrated();
    assert.equal(await select.inputValue(), "beta/kit", "the back button keeps the source");
    await page.goForward();
    await page.waitForURL((u) => u.pathname === "/library/boards");
    await page.reload();
    await hydrated();
    await settled("Boards", 1);
    assert.equal(await select.inputValue(), "beta/kit", "a reload keeps the source");
    await select.selectOption("");
    await page.waitForURL((u) => !u.searchParams.has("source"));
    await settled("Boards", 2);
    await page.goto(`${BASE}/library/boards`);
    await hydrated();
    await page.locator("[data-test=library-board] [data-test=library-by]", { hasText: "acme/templates" }).click();
    await page.waitForURL((u) => u.searchParams.get("source") === "acme/templates");
    await settled("Boards", 1);
    await page.setViewportSize({ width: 390, height: 800 });
    const box = await page.locator(".library-bar__find").boundingBox();
    assert.ok(box && box.x >= 0 && box.x + box.width <= 390, "the band stays on the screen");
    assert.ok((await page.locator(".page-head").boundingBox()).height < 200, "the header stays under 200 px at 390 px");
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.locator("[data-test=tab-Sources]").click();
    await page.waitForURL((u) => u.pathname === "/library/sources" && u.searchParams.get("source") === "acme/templates");
    await page.locator("[data-test=library-source]").first().waitFor();
    assert.equal(await page.locator("[data-test=library-source]").count(), 1, "Sources shows the source chosen alone");
    await page.locator("[data-test=skills-unplug]").click();
    await page.waitForURL((u) => !u.searchParams.has("source"));
    assert.equal(await select.inputValue(), "");
  } finally {
    writeFileSync(join(instance, "library.toml"), "");
    for (const u of undo) u();
  }
});

test("search everywhere: « / » puts the focus in the field, a term counts on each tab without reading a list, an empty view says where to look, Escape and Enter", EACH, async () => {
  const LISTS = ["/api/skills", "/api/skills/sources", "/api/avatars", "/api/personas/offered", "/api/templates", "/api/library/boards", "/api/palettes", "/api/styles"];
  const undo = handSource("acme", "muses", { "personas/farrenc.toml": 'name = "Farrenc"\npersonality = "Intraitable sur la justesse"\n' });
  const field = page.locator("[data-test=library-search]");
  const count = (tab, n) => page.locator(`[data-test=tab-count-${tab}]`).filter({ hasText: new RegExp(`^${n}$`) }).waitFor();
  const reads = [];
  const onRead = (r) => { const u = new URL(r.url()); if (r.method() === "GET" && LISTS.includes(u.pathname)) reads.push(u.pathname); };
  try {
    await page.goto(`${BASE}/library/skills`);
    await hydrated();
    await count("Personas", 1);
    page.on("request", onRead);
    await page.keyboard.press("/");
    assert.equal(await field.evaluate((f) => f === document.activeElement), true, "« / » puts the focus in the field of the bar");
    await page.keyboard.type("JUSTESSE");   // the case and the accent of the term are not the persona's
    await page.waitForURL((u) => u.pathname === "/library/skills" && u.searchParams.get("q") === "JUSTESSE");
    await count("Personas", 1);
    await count("Skills", 0);
    await page.waitForTimeout(500);   // a read the typing would start has begun by now
    assert.deepEqual(reads, [], "typing reads no list");
    page.off("request", onRead);
    const empty = page.locator("[data-test=library-empty]");
    await empty.waitFor();
    assert.match(await empty.innerText(), /Rien ne répond dans Skills[\s\S]*Personas\s*1/);
    assert.equal(await page.locator("[data-test=skills-search]").count(), 0, "Skills has no field of its own");
    await empty.locator("a", { hasText: "Personas" }).click();
    await page.waitForURL((u) => u.pathname === "/library/personas" && u.searchParams.get("q") === "JUSTESSE");
    await hydrated();
    assert.equal(await field.inputValue(), "JUSTESSE", "the term follows the click on a tab");
    assert.equal(await page.locator("[data-test=library-persona]").count(), 1, "Personas shows the line its tab counts");
    await field.focus();
    await page.keyboard.press("Escape");
    await page.waitForURL((u) => !u.searchParams.has("q"));
    assert.equal(await field.inputValue(), "", "Escape clears the term");
    await page.goto(`${BASE}/library/skills?q=justesse`);
    await hydrated();
    assert.equal(await field.inputValue(), "justesse");
    await page.locator("[data-test=library-empty]").waitFor();
    await count("Personas", 1);   // Enter goes to the first view that answers: nowhere until one is read
    await field.focus();
    await page.keyboard.press("Enter");
    await page.waitForURL((u) => u.pathname === "/library/personas" && u.searchParams.get("q") === "justesse");
  } finally {
    page.off("request", onRead);
    writeFileSync(join(instance, "library.toml"), "");
    undo();
  }
});

test("after Vérifier on Sources, Boards is up to date: a board that came into a source's copy is on its tab, with no reload", EACH, async () => {
  const upstream = join(tmp, "upstream");
  const undo = handSource("acme", "templates", { "boards/tailles.toml": '[board]\nname = "Tailles"\n' }, upstream);
  const copy = join(upstream, "acme--templates");   // where the source moves; the copy in the runtime is read again by the check
  try {
    await page.goto(`${BASE}/library/boards`);
    await hydrated();
    await page.locator("[data-test=tab-count-Boards]").filter({ hasText: /^1$/ }).waitFor();
    writeFileSync(join(copy, "boards/audit.toml"), '[board]\nname = "Audit"\n');
    execFileSync("git", ["add", "."], { cwd: copy });
    execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "-m", "audit"], { cwd: copy });
    await page.locator("[data-test=tab-Sources]").click();
    await page.waitForURL(/\/library\/sources$/);
    await page.locator("[data-test=skills-check]").click();
    await page.locator("[data-test=tab-count-Boards]").filter({ hasText: /^2$/ }).waitFor();
    await page.locator("[data-test=tab-Boards]").click();
    await page.waitForURL(/\/library\/boards$/);
    await page.locator("[data-test=library-board]").nth(1).waitFor();
    assert.equal(await page.locator("[data-test=library-board]").count(), 2);
  } finally {
    writeFileSync(join(instance, "library.toml"), "");
    undo();
  }
});

test("on Sources, the ↻ of a row reads that source alone: one request for it, the row shows its version moving, and the page is not busy", EACH, async () => {
  const upstream = join(tmp, "upstream");
  const undo = handSource("acme", "templates", { "boards/tailles.toml": '[board]\nname = "Tailles"\n' }, upstream);
  const copy = join(upstream, "acme--templates");
  const bodies = [];
  const onRequest = (r) => { if (r.method() === "POST" && r.url().endsWith("/api/skills/sources/update")) bodies.push(r.postData()); };
  try {
    await page.goto(`${BASE}/library/sources`);
    await hydrated();
    const row = page.locator("[data-test=library-source]").filter({ hasText: "acme/templates" });
    const before = (await row.locator(".src-ver").innerText()).trim().replace(/^@/, "").split(/\s/)[0];
    writeFileSync(join(copy, "boards/audit.toml"), '[board]\nname = "Audit"\n');
    execFileSync("git", ["add", "."], { cwd: copy });
    execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "-m", "audit"], { cwd: copy });
    page.on("request", onRequest);
    await row.locator("[data-test=sources-reread]").click();
    await row.locator(".src-ver__new").waitFor();
    assert.deepEqual(bodies.map((b) => JSON.parse(b)), [{ source: "acme/templates" }]);
    assert.equal((await row.locator(".src-ver__old").innerText()).trim(), `@${before}`);
    assert.notEqual((await row.locator(".src-ver__new").innerText()).trim(), `@${before}`);
    assert.notEqual(await page.locator("[data-test=skills-check]").getAttribute("data-loading"), "true", "the page's Vérifier never turned");
  } finally {
    page.off("request", onRequest);
    writeFileSync(join(instance, "library.toml"), "");
    undo();
  }
});

test("the Library's skins: a palette and a style pulled from /library/skins are chosen in Appearance and dress <html>; a style that no longer reads is offered no more", EACH, async () => {
  // A source acme/templates, a repository git finds in place of github.com/acme/ (as acme/demo), offering a palette and a style, plugged as the
  // Director does it. The palette gives the colours of Contraste (every token, both modes); the style is Orbite's, its corners and its depth changed.
  const templates = join(aside, "github", "acme", "templates");
  const TOKENS = JSON.parse(python("import json; from debussy.instance.palette import TOKENS; print(json.dumps(TOKENS))").stdout);
  const contraste = readFileSync(join(consoleDir, "app/assets/css/theme/palettes/contraste.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  const tokens = (dark) => Object.fromEntries([...(new RegExp(`^html${dark ? "\\.dark" : ""}\\[data-palette="contraste"\\]\\s*\\{([^}]*)\\}`, "m").exec(contraste)?.[1] ?? "").matchAll(/--sk-([a-z0-9-]+)\s*:\s*([^;]+);/g)].map(([, k, v]) => [k, v.trim()]));
  const light = tokens(false), dark = { ...light, ...tokens(true) };
  const rows = (mode) => TOKENS.map((k) => `${k} = "${mode[k]}"\n`).join("");
  const palette = `name = "Aube"\n[light]\n${rows(light)}[dark]\n${rows(dark)}`;
  const style = 'name = "Sobre"\nbase = "orbite"\nradius = 4\npanel-radius = 4\nelevation = "flat"\ntexture = "dots"\ntexture-size = 20\nstroke = 2\n';
  for (const [path, text] of [["palettes/aube.toml", palette], ["styles/sobre.toml", style]]) {
    mkdirSync(dirname(join(templates, path)), { recursive: true });
    writeFileSync(join(templates, path), text);
  }
  execFileSync("git", ["init", "-q", "-b", "main", templates]);
  execFileSync("git", ["add", "."], { cwd: templates });
  execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "-m", "skins"], { cwd: templates });
  const plugged = debussy("library", "source", "add", "--source", "acme/templates");
  assert.equal(plugged.status, 0, plugged.stderr);
  const dataset = (key) => page.evaluate((k) => document.documentElement.dataset[k], key);
  const appearance = async (group) => {
    if (!(await page.locator(`[data-test=appearance-${group}]`).isVisible())) await page.locator("#rail [data-test=appearance]").click();
    return page.locator(`[data-test=appearance-${group}]`);
  };
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  try {
    await page.goto(`${BASE}/library/skills`);
    await hydrated();
    await page.locator("[data-test=tab-Skins]").waitFor();
    await page.locator("[data-test=tab-count-Skins]").filter({ hasText: /^2$/ }).waitFor();
    assert.equal(await page.locator("[data-test=tab-Palettes]").count(), 0);
    await page.goto(`${BASE}/library/palettes`);
    await page.waitForURL(/\/library\/skins$/);
    await hydrated();
    for (const [kind, word, title] of [["palette", "aube", "Aube"], ["style", "sobre", "Sobre"]]) {
      const row = page.locator(`[data-test=library-${kind}]`, { hasText: title });
      await row.locator(`[data-test=library-${kind}-open]`).click();
      await page.locator(`[data-test=${kind}-screen]`).waitFor();
      await page.locator("[role=dialog] button[type=submit]").click();
      await page.locator(`[data-test=${kind}-screen]`).waitFor({ state: "detached" });
      await row.locator(`[data-test=library-${kind}-open]`).waitFor({ state: "detached" });
      assert.ok(existsSync(join(instance, `${kind}s`, `${word}.toml`)), `${kind}s/${word}.toml is written`);
    }
    await (await appearance("palette")).getByRole("button", { name: "Aube" }).click();
    await page.waitForFunction(() => document.documentElement.dataset.palette === "library:aube");
    await (await appearance("style")).getByRole("button", { name: "Sobre" }).click();
    await page.waitForFunction(() => document.documentElement.dataset.style === "orbite" && getComputedStyle(document.documentElement).getPropertyValue("--sk-radius").trim() === "4px");   // its base dresses it, its values over it
    const radius = () => page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--sk-radius").trim());
    assert.equal(await radius(), "4px");
    const stroke = () => page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--sk-stroke").trim());
    assert.equal(await stroke(), "2px");
    await page.keyboard.press("Escape");
    await page.reload();
    await page.locator("#rail").waitFor();
    assert.equal(await dataset("palette"), "library:aube");
    assert.equal(await dataset("style"), "orbite");
    assert.equal(await radius(), "4px");
    assert.equal(await stroke(), "2px");
    // The style's file no longer reads: it is offered no more, and the cookie that names it falls back to the default style.
    writeFileSync(join(instance, "styles", "sobre.toml"), style.replace("radius = 4\n", "radius = 99\n"));
    await page.reload();
    await page.locator("#rail").waitFor();
    assert.notEqual(await radius(), "4px");   // data-style is Orbite's either way: the radius tells the style has fallen back
    const styles = await appearance("style");
    assert.equal(await styles.getByRole("button", { name: "Sobre" }).count(), 0);
    await page.keyboard.press("Escape");
  } finally {
    await page.context().addCookies(["debussy-palette", "debussy-style"].map((name) => ({ name, value: "orbite", url: BASE })));   // the next tests begin from the default
    debussy("library", "source", "remove", "--source", "acme/templates");
    for (const path of [join(instance, "palettes"), join(instance, "styles"), templates]) rmSync(path, { recursive: true, force: true });
  }
});

test("the Library pulls a board and its dependencies in one gesture: its agent, read with Bash in its grants, its skill and its avatar, its repository named", EACH, async () => {
  // A source acme/templates, a repository of its own that git finds in place of github.com/acme/ (as acme/demo), plugged as the Director does it.
  const templates = join(aside, "github", "acme", "templates");
  const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64");
  const developer = 'instructions = "Tu développes. Lis ta carte : `debussy card show --id 3`."\nallowed_tools = ["Bash", "Read"]\nskills = ["manage-card", "tdd"]\n';
  for (const [path, text] of [
    // the board of the templates, cut to what this test reads: generic, its team named by words, its steward and its handler the package's
    ["boards/tailles.toml", '[board]\nname = "Tailles"\ndescription = "Trois tailles de carte."\nrecruits = ["developer"]\nsteward = { agents = "board-steward", brief = "Tu es le steward de ce board." }\n\n'
      + '[[states]]\nid = "framing"\nlabel = "Cadrage"\n\n[[states]]\nid = "build"\nlabel = "Construction"\nfrom = ["framing"]\n\n[[states]]\nid = "delivered"\nlabel = "Livrée"\nfrom = ["build"]\nend = "success"\n\n'
      + '[[types]]\nid = "m"\nlabel = "M"\nhandler = "card-handler"\n\n'
      + '[[repositories]]\nid = "produit"\nrepository = ""\nrole = "le dépôt du produit"\ndefault = true\n'],
    ["agents/developer.toml", developer],
    ["personas/vivaldi.toml", 'name = "Vivaldi"\nface = "avatars/vivaldi.png"\n'],
    ["cast.toml", 'developer = "vivaldi"\n'],   // the source says who plays its template: the screen reads the face there
    ["skills/manage-card/SKILL.md", "---\nname: manage-card\ndescription: Tenir sa carte.\n---\n"],
  ]) {
    mkdirSync(dirname(join(templates, path)), { recursive: true });
    writeFileSync(join(templates, path), text);
  }
  mkdirSync(join(templates, "avatars"));
  writeFileSync(join(templates, "avatars", "vivaldi.png"), PNG);
  execFileSync("git", ["init", "-q", "-b", "main", templates]);
  execFileSync("git", ["add", "."], { cwd: templates });
  execFileSync("git", [...NO_SIGN, "-c", "user.name=e2e", "-c", "user.email=e2e@example.org", "commit", "-q", "-m", "t"], { cwd: templates });
  const plugged = debussy("library", "source", "add", "--source", "acme/templates");
  assert.equal(plugged.status, 0, plugged.stderr);
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.goto(`${BASE}/library/boards`);
  await hydrated();
  await page.locator("[data-test=library-board]", { hasText: "tailles" }).locator("[data-test=library-board-open]").click();
  const agent = page.locator("[data-test=dependency][data-kind=agent]", { hasText: "developer" });
  await agent.waitFor();
  assert.deepEqual(await agent.locator("[data-test=dependency-tool]").allInnerTexts(), ["Bash", "Read"]);
  const pull = page.locator("[role=dialog] button[type=submit]");
  assert.equal((await pull.innerText()).trim(), "Tirer le board et ses 3 dépendances");
  const slot = page.locator("[data-test=screen-slot]", { hasText: "le dépôt du produit" }).locator("input");
  assert.equal(await pull.isDisabled(), true, "closed while its slot is empty");
  await slot.fill("acme");
  assert.equal(await pull.isDisabled(), true, "closed while its slot is no owner/name");
  await slot.fill("acme/app");
  assert.equal(await pull.isDisabled(), false);
  await pull.click();
  await page.locator("[data-test=board-screen]").waitFor({ state: "detached" });
  await page.locator("#rail nav a[data-test^=nav-board-]", { hasText: "Tailles" }).waitFor();
  const agents = readdirSync(join(instance, "agents")).filter((f) => readFileSync(join(instance, "agents", f), "utf8") === developer);
  assert.equal(agents.length, 1, "agents/ holds the agent, at the text of its source");
  const board = readdirSync(join(instance, "boards")).map((f) => readFileSync(join(instance, "boards", f), "utf8")).find((t) => t.includes('name = "Tailles"'));
  assert.match(board, /\[\[repositories\]\]\nid = "produit"\nrepository = "acme\/app"\n/);
  assert.deepEqual(readFileSync(join(instance, "avatars", "vivaldi.png")), PNG);
  await page.goto(`${BASE}/library/skills`);
  await hydrated();
  assert.match(await page.locator("[data-test=skills-row]", { hasText: "manage-card" }).innerText(), /tiré · \w{7}/);
});

// Every test before has run its pages: none left an error in the browser's console (the stop below closes them).
test("reword a draft: frozen then proposed beside the original, accepted (Ctrl/Cmd+Z puts it back), or rejected; nothing is sent, and the session is the Observabilité's", EACH, async () => {
  await page.locator(`#rail nav a[data-test=nav-board-${SELF}]`).click();
  await page.waitForURL(new RegExp(`/boards/${SELF}$`));
  await page.click("[data-test=board-new-card]");
  const brief = page.locator("[data-test=board-new-card-brief]");
  const reword = page.locator("[data-test=reword]");
  assert.equal(await reword.isDisabled(), true, "nothing to reword in an empty draft");
  await brief.fill("une page qui liste les cartes");
  await reword.click();
  await page.locator("[data-test=reword-proposal]").waitFor();
  assert.match(await page.locator("[data-test=reword-proposal]").innerText(), /Réponse à :/);
  assert.equal(await brief.inputValue(), "une page qui liste les cartes", "the original stays while the proposal is shown");
  await page.keyboard.press("Escape");   // rejects: the dialog stays, the text is intact
  await page.locator("[data-test=reword-proposal]").waitFor({ state: "detached" });
  assert.equal(await brief.inputValue(), "une page qui liste les cartes");
  await reword.click();
  await page.locator("[data-test=reword-accept]").click();
  assert.match(await brief.inputValue(), /^Réponse à :/);
  await brief.focus();
  await page.keyboard.press(`${metaKey()}+z`);
  assert.equal(await brief.inputValue(), "une page qui liste les cartes", "Ctrl/Cmd+Z puts the original back");
  assert.equal(await page.locator("[data-test=board-card]", { hasText: "Réponse à" }).count(), 0, "nothing was sent");
  const made = (await (await gateway("/assignments?owner=reword:card-brief&all=true")).json()).assignments;
  assert.equal(made.length >= 2, true, "one assignment each, owned by the surface");
  const session = (await (await gateway(`/sessions/${made[0].name}`)).json()).session;
  assert.equal(session.owner, made[0].key, "its session is the assignment's");
  await page.goto(`${BASE}/observability/sessions/${session.id}`);
  assert.equal((await page.locator("[data-test=meta] [data-test=owner]").innerText()).trim(), "Mission de reword");   // what it is for, in words, never « owner » (UX 80)
});

// The Home's tests make conversations, a board and a learning card, which stay in the instance: they run after the tests that read it as it began
// ("Aucune session.", the lists of cards and boards), and before the check of the browser's console.
test("the home band counts what awaits the Director, and is calm, a tick that says so, when nothing does", EACH, async () => {
  const board = await boardNamed("À trancher", () => LIVRAISON.replace('name = "Livraison"\n', 'name = "À trancher"\n').replace('label = "La démo"', 'label = "La démo"\noptional = true'));
  const { id } = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte qui attend", board }) })).json();
  await page.goto(BASE);
  await page.locator("[data-test=home-band]").waitFor();
  await page.locator("[data-test=home-band]:not([aria-busy])").waitFor();
  const awaiting = await (await page.request.get(`${BASE}/api/cards/awaiting`)).json();
  assert.ok(awaiting.cards.some((c) => c.card.id === id), "a card awaits, which the band counts");
  const hand = page.locator("[data-test=home-band] [data-filter=hand]");
  const total = await page.locator("[data-test=home-total]").count();   // the card's and the instance's own: the calm needs both at nothing
  assert.deepEqual(await page.locator("[data-test=home-band] button[data-filter]").evaluateAll((b) => b.map((x) => x.dataset.filter)), ["hand", "agent", "queued", "failed"]);
  if (total === 0) {
    assert.equal(await hand.locator(".band__n").innerText(), "✓");
    await hand.getByText("Rien ne vous attend").waitFor();
    assert.equal(await page.locator("[data-test=home-band]").getAttribute("data-calm"), "");
  } else {
    assert.equal(await page.locator("[data-test=home-band]").getAttribute("data-calm"), null);
    assert.ok(Number(await hand.locator(".band__n").innerText()) >= awaiting.cards.length, "the hand counts the cards that await, and the threads at the Director's hand with them");
  }
  await hand.click();
  assert.equal(await hand.getAttribute("aria-pressed"), "true");
  await hand.click();
  assert.equal(await hand.getAttribute("aria-pressed"), "false");
  await gateway(`/cards/${id}/archive`, { method: "POST", headers: json, body: "{}" });
});

test("the home has a line for each working board, and none for a post's board nor for the instance's own", EACH, async () => {
  const work = await boardNamed("Ligne de travail", () => '[board]\nname = "Ligne de travail"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  const post = await boardNamed("Courrier du steward", () => '[board]\nmodel = "poste"\nname = "Courrier du steward"\n');
  await page.goto(BASE);
  await page.locator(`[data-test=home-board-${work}]`).waitFor();
  assert.equal(await page.locator(`[data-test=home-board-${work}-name]`).innerText(), "Ligne de travail");
  assert.equal(await page.locator(`[data-test=home-board-${post}]`).count(), 0, "a post's board has no line");
  assert.equal(await page.locator(`[data-test=home-board-${SELF}]`).count(), 0, "the instance's own board has no line");
  assert.equal(await page.locator(`[data-test=home-board-${work}-hand]`).count(), 0, "nothing waits: the hand is only a zero");
});

test("a conversation with an agent, answered by the fake claude, is a thread at the head of the Home under « À vous », shows no emitted id, and is read beside the list", EACH, async () => {
  const id = agentNamed("Fil du soir");
  const told = await gateway(`/agents/${id}/conversations`, { method: "POST", headers: json, body: JSON.stringify({ text: "Parle-moi du fil du soir." }) });
  assert.ok(told.ok, `the conversation is asked: ${told.status}`);
  const [cookieName, ...cookieValue] = cookie.split("=");
  await page.context().addCookies([{ name: cookieName, value: cookieValue.join("="), url: BASE }]);
  await page.goto(BASE);
  const row = page.locator("[data-test=thread]", { hasText: "Parle-moi du fil du soir." });
  await row.waitFor();
  await page.locator("[data-test=thread][data-state=director] [data-test=thread-open]", { hasText: "Parle-moi du fil du soir." }).waitFor();
  assert.equal(await page.locator("[data-test=thread]").first().getAttribute("data-state"), "director", "yours come first");
  assert.match(await row.locator("[data-test=thread-agent]").innerText(), /Fil du soir/);
  assert.equal((await row.innerText()).includes(id), false, "no emitted id in the row");
  await page.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^À vous/ }).click();
  await row.waitFor();
  await row.locator("[data-test=thread-open]").click();
  const read = page.locator("[data-test=home-read]");
  await read.locator("[data-test=thread-title]").waitFor();
  await read.locator("[data-test=chat]").getByText("Réponse à : Parle-moi du fil du soir.").first().waitFor();
  assert.equal(await read.locator("[data-test=message]").count(), 0, "the field is the Home's, not the session's");
  assert.equal(await read.locator("[data-test=read-reply]").count(), 1, "the reading replies");
  assert.match(await read.locator("[data-test=thread-page]").getAttribute("href"), /^\/observability\/sessions\//);
});

test("a reply written in place under a conversation at the Director's hand sends it by its door and the thread goes back to work (« En cours »)", EACH, async () => {
  const id = agentNamed("Fil de réponse");
  const told = await gateway(`/agents/${id}/conversations`, { method: "POST", headers: json, body: JSON.stringify({ text: "Ouvre le fil de réponse." }) });
  assert.ok(told.ok, `the conversation is asked: ${told.status}`);
  const [cookieName, ...cookieValue] = cookie.split("=");
  await page.context().addCookies([{ name: cookieName, value: cookieValue.join("="), url: BASE }]);
  await page.goto(BASE);
  const row = page.locator("[data-test=thread][data-state=director]", { hasText: "Ouvre le fil de réponse." });
  await row.waitFor();
  assert.ok((await row.locator("[data-test=thread-said]").innerText()).length > 0, "what the agent said is shown above the composer");
  const run = heldRun("thread");
  await row.scrollIntoViewIfNeeded();   // far from the screen, a row has no field yet
  await row.locator("textarea").fill(`Continue. ${run.words}`);
  await row.locator("textarea").press("Control+Enter");
  await page.locator("[data-test=thread][data-state=agent]", { hasText: "Ouvre le fil de réponse." }).waitFor();
  assert.equal(await page.locator("[data-test=thread][data-state=director]", { hasText: "Ouvre le fil de réponse." }).count(), 0, "it is no longer at the Director's hand");
  run.release();
});

test("631:C6 ✓ on the row of a thread closes a conversation as done: it says « Clos, fait » where it was", EACH, async () => {
  const id = agentNamed("Fil à clore");
  const told = await gateway(`/agents/${id}/conversations`, { method: "POST", headers: json, body: JSON.stringify({ text: "Un fil à clore." }) });
  assert.ok(told.ok, `the conversation is asked: ${told.status}`);
  const [cookieName, ...cookieValue] = cookie.split("=");
  await page.context().addCookies([{ name: cookieName, value: cookieValue.join("="), url: BASE }]);
  await page.goto(BASE);
  const row = page.locator("[data-test=thread]", { hasText: "Un fil à clore." });
  await page.locator("[data-test=thread][data-state=director]", { hasText: "Un fil à clore." }).waitFor();
  await row.scrollIntoViewIfNeeded();   // far from the screen, a row has no closing yet
  await row.locator("[data-act=close-done]").click();
  await page.locator("[data-test=thread][data-state=closed]", { hasText: "Un fil à clore." }).waitFor();
  const closed = page.locator("[data-test=thread][data-state=closed]", { hasText: "Un fil à clore." });
  assert.match(await closed.locator("[data-test=thread-open] .sr-only").innerText(), /Clos, fait/, "its row says how it ended");
  assert.equal(await closed.getAttribute("data-outcome"), "done");
});

test("631:C7 the reading of a conversation closes it as done: the row says « Clos, fait », the assignment reads `done`, and reopened it offers no closing", EACH, async () => {
  const id = agentNamed("Fil clos du panneau");
  const told = await gateway(`/agents/${id}/conversations`, { method: "POST", headers: json, body: JSON.stringify({ text: "Un fil clos depuis le panneau." }) });
  assert.ok(told.ok, `the conversation is asked: ${told.status}`);
  const [cookieName, ...cookieValue] = cookie.split("=");
  await page.context().addCookies([{ name: cookieName, value: cookieValue.join("="), url: BASE }]);
  await page.goto(BASE);
  const open = page.locator("[data-test=thread][data-state=director]", { hasText: "Un fil clos depuis le panneau." });
  await open.waitFor();
  await open.locator("[data-test=thread-open]").click();
  const acts = page.locator("[data-test=home-read] .closer");
  await acts.waitFor();
  assert.match(await acts.innerText(), /Clore/);
  assert.match(await acts.locator("[data-act=close-done]").innerText(), /Terminer/);
  assert.match(await acts.locator("[data-act=close-dropped]").innerText(), /Abandonner/);
  await page.waitForTimeout(600);   // a closing within 600 ms of the opening is taken for the second click of a double-click
  await acts.locator("[data-act=close-done]").click();
  // The instance is shared: the reading shows the next conversation of those left here, or stays on this one with its outcome. Either way it is then put away.
  await page.locator("[data-test=thread][data-state=closed]", { hasText: "Un fil clos depuis le panneau." }).waitFor();
  await page.locator("[data-test=thread-hide]").click();
  await page.locator("[data-test=home-read]").waitFor({ state: "detached" });
  const closed = page.locator("[data-test=thread][data-state=closed]", { hasText: "Un fil clos depuis le panneau." });
  await closed.waitFor();
  assert.equal(await closed.getAttribute("data-outcome"), "done");
  assert.match(await closed.locator("[data-test=thread-open] .sr-only").innerText(), /Clos, fait/);
  const read = await (await gateway("/instance/conversations")).json();
  const mine = read.conversations.find((c) => c.assignment.role === id && c.assignment.outcome === "done");
  assert.ok(mine, "the assignment reads `done`");
  await page.waitForTimeout(600);   // a row clicked within 600 ms of a closing is taken for a double-click
  await closed.locator("[data-test=thread-open]").click();
  await page.locator("[data-test=read-state]").waitFor();
  assert.equal(await page.locator("[data-test=home-read] .closer").count(), 0, "a closed conversation offers no closing");
  assert.equal(await page.locator("[data-test=thread-hide]").getAttribute("aria-label"), "Fermer la lecture");
});

test("`agent learn` makes a thread « apprentissage » on the Home, at its stage, with no emitted id and a page to lead to", EACH, async () => {
  const id = agentNamed("Fil d'apprentissage");
  const told = await gateway(`/agents/${id}/conversations`, { method: "POST", headers: json, body: JSON.stringify({ text: "Une mission pour apprendre." }) });
  assert.ok(told.ok, `the agent has an assignment to learn from: ${told.status}`);
  const learn = await gateway(`/agents/${id}/learn`, { method: "POST", headers: json, body: JSON.stringify({ among: "last", last: 5 }) });
  assert.equal(learn.status, 201, "the learning card is born on the instance's own board");
  const card = (await learn.json()).id;
  const [cookieName, ...cookieValue] = cookie.split("=");
  await page.context().addCookies([{ name: cookieName, value: cookieValue.join("="), url: BASE }]);
  await page.goto(BASE);
  const row = page.locator(`[data-test=thread][data-key="card:${card}"]`);
  await row.waitFor();
  assert.equal(await row.locator("[data-test=thread-type]").getAttribute("title"), "Apprentissage");
  assert.match(await row.locator("[data-test=thread-step]").innerText(), /Brouillon/, "its stage is the board's first state");
  assert.match(await row.locator("[data-test=thread-step] .sr-only").innerText(), /Étape 1 sur \d+ : Brouillon/);
  assert.equal((await row.innerText()).includes(id), false, "no emitted id in the row");
  assert.equal(await page.locator(`[data-test=home-group-${SELF}]`).count(), 0, "its card is no group of « À traiter »");
  await row.locator("[data-test=thread-open]").click();
  await page.waitForURL(new RegExp(`/cards/${card}$`));
});

test("« + Demande » to a board's steward makes a new thread, marked in the list, and what waits for the Director is on the rail and in the tab's title", EACH, async () => {
  const work = await boardNamed("Demande au steward", () => '[board]\nname = "Demande au steward"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  const [cookieName, ...cookieValue] = cookie.split("=");
  await page.context().addCookies([{ name: cookieName, value: cookieValue.join("="), url: BASE }]);
  await page.goto(BASE);
  await page.locator("[data-test=home-demand-open]").click();
  const dialog = page.locator("[role=dialog]", { has: page.locator("[data-test=home-demand-kind]") });
  await dialog.getByLabel("Board", { exact: true }).selectOption(work);   // the list is reached by its label (UX 3)
  const field = dialog.locator("[data-test=home-demand-text]");
  assert.equal(await field.evaluate((e) => document.getElementById(e.getAttribute("aria-describedby"))?.textContent.trim()), "Écrivez votre demande");
  await dialog.locator("[data-test=home-demand-text]").fill("Ajoute une colonne Revue.");
  await dialog.locator("button[type=submit]").click();
  const row = page.locator("[data-test=thread][data-fresh]", { hasText: "Ajoute une colonne Revue." });
  await row.waitFor();
  assert.equal((await row.innerText()).includes(work), false, "no emitted id in the row");
  await page.locator("[data-test=thread][data-fresh][data-state=director]").waitFor();
  const badge = page.locator("[data-test=nav-home-badge]");
  await badge.waitFor();
  const n = (await badge.locator("span[aria-hidden]").innerText()).trim();
  assert.ok(Number(n) >= 1);
  assert.match(await page.title(), new RegExp(`^\\(${n}\\) Accueil`));
  await page.goto(`${BASE}/observability/sessions`);   // away from the Home the same figure is counted from the counts and the conversations, first drawn as they stood a moment ago
  await page.locator("[data-test=nav-home-badge] span[aria-hidden]", { hasText: new RegExp(`^\\s*${n}\\s*$`) }).waitFor();
  await page.waitForFunction((n) => document.title.startsWith(`(${n}) `), n);
});

/** Nothing of the page draws wider than the screen, and no section does: what is too wide scrolls in itself (the contents, the editor), never the document. */
const noSideways = (label) => page.waitForFunction(() => {
  const doc = document.documentElement;
  const wide = [...document.querySelectorAll("[data-grammar]")].filter((x) => x.scrollWidth > x.clientWidth).map((x) => x.getAttribute("data-test"));
  const past = [...document.querySelectorAll("body *")].filter((x) => x.getBoundingClientRect().right > doc.clientWidth + 0.5 && x.getBoundingClientRect().width > 0)
    .map((x) => `${x.tagName.toLowerCase()}${x.getAttribute("data-test") ? `[${x.getAttribute("data-test")}]` : ""}.${String(x.className).slice(0, 40)} ${Math.round(x.getBoundingClientRect().right)}`).slice(0, 8);
  const bar = [...document.querySelectorAll(".topbar, .topbar > *, .topbar__tools > *")].map((x) => `${x.className || x.tagName} ${Math.round(x.getBoundingClientRect().left)}-${Math.round(x.getBoundingClientRect().right)}`);
  window.__wide = { doc: doc.scrollWidth - doc.clientWidth, sections: wide, past, bar };
  return doc.scrollWidth <= doc.clientWidth && wide.length === 0;
}).catch(async () => assert.fail(`${label} scrolls sideways: ${JSON.stringify(await page.evaluate(() => window.__wide))}`));
const RICHE = (watcher) => [
  '[board]\nname = "Riche"\ndescription = "Un board qui dit tout : de quoi mettre la page à l\'épreuve d\'un téléphone."',
  '[[repositories]]\nid = "app"\nrepository = "acme/application-mobile-et-son-long-nom"\nrole = "l\'application mobile, avec une description assez longue pour passer à la ligne"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"',
  '[activity]\nfirst = "failed"\nlate = 60',
  '[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "build"\nlabel = "Chantier"\nfrom = ["todo"]\n[[states]]\nid = "done"\nlabel = "Fait"\nfrom = ["todo", "build"]\nend = "success"\nwhen = { children = "ended" }',
  '[[types]]\nid = "carte"\nlabel = "Carte"\n[[types]]\nid = "large"\nlabel = "Grande"',
  `[watch]\nsteward = "${watcher}"\nstalled = "30m"\npool = 3`,
  '[targets]\ncost = { carte = 8 }\nstay = { build = "15m" }',
  '[[routines]]\nid = "hygiene"\nlabel = "Hygiène"\nevery = "30m"\ntitle = "Hygiène de l\'architecture, une routine au titre bien long"\n[routines.when]\nquota = "ok"\nplaces = 1',
  '[[presets]]\nid = "calme"\nlabel = "Calme"\ncapacity = 1\n[presets.states]\nbuild = 1',
  '[[test]]\nid = "pytest"\nrun = "uv run pytest --cov --cov-report=term-missing --maxfail=1 -p no:cacheprovider"\ncwd = "core"',
].join("\n") + "\n";

test("on a phone, the configuration page draws nothing wider than the screen, in the view and in the file, every section unfolded; pictures at 1280, 900 and 375 px", EACH, async () => {
  const gardien = agentNamed("Gardien");
  const riche = await boardNamed("Riche", () => RICHE(gardien));
  try {
    for (const board of [SELF, riche]) {
      for (const [width, height] of [[1280, 900], [900, 900], [375, 800]]) {
        await page.setViewportSize({ width, height });
        for (const vue of ["", "?vue=fichier"]) {
          await page.goto(`${BASE}/instance/boards/${board}${vue}`);
          await hydrated();
          await page.locator(vue ? "[data-test=board-editor]" : "[data-test=board-grid-file]").waitFor();
          if (!vue) {
            for (const f of await page.locator("[data-grammar]").all()) assert.equal(await f.getAttribute("data-open"), null);
            await page.click("[data-test=board-settings-all]");
            await page.waitForFunction(() => [...document.querySelectorAll("[data-grammar]")].every((f) => f.hasAttribute("data-open")));
          }
          if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `configure-${board === SELF ? "self" : "riche"}-${width}-${vue ? "fichier" : "vue"}.png`), fullPage: true });   // for a demo, not a check
          if (width === 375) await noSideways(`${board}${vue} at ${width}px`);
        }
      }
    }
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("the table of the states reads at 1280, 900 and 375 px: no word broken letter by letter, no sideways scroll of the page", EACH, async () => {
  const gardien = agentNamed("Gardien");
  const riche = await boardNamed("Riche", () => RICHE(gardien));
  try {
    for (const [width, height] of [[1280, 900], [900, 900], [375, 800]]) {
      await page.setViewportSize({ width, height });
      await page.goto(`${BASE}/instance/boards/${riche}`);
      await hydrated();
      await page.click("[data-test=board-tile-states]");
      await page.locator("[data-test=board-state-build]").waitFor();
      const broken = await page.evaluate(() => {
        const table = document.querySelector("[data-test=board-settings-states] .board-t");
        const walker = document.createTreeWalker(table, NodeFilter.SHOW_TEXT);
        const out = [];
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          const box = node.parentElement;
          if (box.closest("thead") && getComputedStyle(box.closest("thead")).position === "absolute") continue;   // the phone's labels are said by each cell
          for (const m of node.textContent.matchAll(/[^\s-]+-?/g)) {   // a compound (« sous-cartes ») may break after its hyphen: it is its pieces that stay whole
            const range = document.createRange();
            range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length);
            if (new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size > 1) out.push(m[0]);
          }
        }
        return out;
      });
      assert.deepEqual(broken, [], `words broken at ${width}px`);
      const doc = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      assert.ok(doc <= 0, `the page scrolls sideways at ${width}px (${doc})`);
    }
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("a post's board shows its banner, its lock and its section Identité, and nothing else: no grid, no mode, no file", EACH, async () => {
  const post = await boardNamed("Un poste", () => '[board]\nmodel = "poste"\nname = "Un poste"\n');
  await page.goto(`${BASE}/instance/boards/${post}`);
  await hydrated();
  await page.locator("[data-test=board-post-model]").waitFor();
  await page.locator("[data-test=board-health]").waitFor();
  assert.deepEqual(await page.locator("[data-grammar]").evaluateAll((all) => all.map((x) => x.getAttribute("data-test"))), ["board-settings-board"]);
  assert.match(await page.locator("[data-key='board.name']").innerText(), /Un poste/);
  for (const gone of ["board-grid-file", "board-toc", "board-mode", "board-editor", "board-health-tally"]) assert.equal(await page.locator(`[data-test=${gone}]`).count(), 0, gone);
  await page.goto(`${BASE}/instance/boards/${post}?vue=fichier`);
  await hydrated();
  await page.locator("[data-test=board-post-model]").waitFor();
  assert.equal(await page.locator("[data-test=board-editor]").count(), 0);
  await page.goto(`${BASE}/instance/boards`);
});

test("a board whose definition no longer reads says why and keeps what the ledger knows: its groups, its clones and its pace, with no link into the file", EACH, async () => {
  const broken = await boardNamed("Cassé", () => '[board]\nname = "Cassé"\n[[states]]\nid = "todo"\n[[types]]\nid = "carte"\n');
  const put = await gateway(`/boards/${broken}/groups`, { method: "PUT", headers: json, body: JSON.stringify({ id: "backlog", label: "À cadrer" }) });
  assert.equal(put.status, 200);
  assert.equal((await gateway(`/boards/${broken}/capacity`, { method: "PUT", headers: json, body: JSON.stringify({ value: 2 }) })).status, 200);
  const old = '[board]\nname = "Cassé"\n[[states]]\nid = "todo"\n[[decisions]]\nid = "go"\noptions = [{ id = "ok", green = true }]\n';   // ADR 0021's decisions: a card type's since 0022
  writeFileSync(join(instance, "boards", `${broken}.toml`), old);
  const wrote = python("import sys; from debussy.kernel.settings import Settings; from debussy.schema import open_ledger; "
    + "db = open_ledger(Settings.from_env().ledger).db; db.execute('UPDATE boards SET definition=? WHERE id=?', (sys.argv[1], sys.argv[2])); db.commit()", old, broken);   // as a grammar that changed since the board was adopted leaves it (the pass adopts only what reads)
  assert.equal(wrote.status, 0, wrote.stderr);
  await page.goto(`${BASE}/instance/boards/${broken}`);
  await hydrated();
  await page.locator("[data-test=board-health-status]", { hasText: "ne se lit plus" }).waitFor();
  assert.equal(await page.locator("[data-test=board-unreadable]").count(), 0);
  assert.doesNotMatch(await page.locator("[data-test=board-health]").innerText(), /plus haut/);
  await expected(422, "/api/boards/check");   // the browser asks the brick to draw the draft, which does not read: the refusal, which it said
  assert.match(await page.locator("[data-test=board-health-nolink]").innerText(), /aucun lien vers le fichier : sa définition ne se lit pas/i);
  assert.equal(await page.locator("[data-test=board-health]").getAttribute("data-tone"), "bad");
  assert.equal(await page.locator("[data-test=board-tile-types]").getAttribute("data-status"), "bad");
  assert.equal(await page.locator("[data-test=board-tile-states]").getAttribute("data-status"), "unchecked");
  assert.equal(await page.locator("[data-test=board-settings-states] [data-test=board-flow-state-todo], [data-test=board-flow-hint]").count(), 0);
  await page.click("[data-test=board-tile-groups]");
  await page.locator("[data-test=board-settings-groups] [data-test=board-group-backlog]").waitFor();
  assert.equal(await page.locator("[data-test=board-settings-groups] [data-test=board-groups-none]").count(), 0);
  assert.equal(await page.locator("[data-test=board-tile-groups]").getAttribute("data-status"), "set");
  await page.click("[data-test=board-tile-presets]");
  assert.match(await page.locator("[data-test=board-settings-presets] [data-test=board-pace-capacity]").innerText(), /2/);
  await page.locator("[data-test=board-settings-repositories] [data-test=board-clone-block]").waitFor({ state: "attached" });
  assert.equal(await page.locator("[data-test=board-settings-reveal], [data-test=board-setting-reveal]").count(), 0);
  await page.goto(`${BASE}/instance/boards`);
});

test("no error reached the browser's console", EACH, () => assert.deepEqual(errors, []));

// Each page is read whole once the network rests.
test("the console shows no emitted id: no page of the Director's reads one of the registry's", EACH, async () => {
  // A board, a card and two agents of one name, all asked for by their names: the system emits their ids (ADR 0076).
  const [verdi, autreVerdi] = [agentNamed("Verdi"), agentNamed("Verdi")];
  const anonyme = agentNamed("Anonyme");
  writeFileSync(join(instance, "agents", `${anonyme}.toml`), 'model = "opus"\n');
  writeFileSync(join(instance, "cast.toml"), readFileSync(join(instance, "cast.toml"), "utf8").split("\n").filter((l) => !l.includes(anonyme)).join("\n"));   // an agent with no persona, no role and no template: nothing names it, and its id must not stand for it
  const garde = await boardNamed("Garde", () => LIVRAISON.replace('name = "Livraison"\n', `name = "Garde"\nrecruits = ["${verdi}"]\n`));
  const made = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte sous garde", board: garde, brief: "Livre." }) })).json();
  // A card at work, as the page of a card and of a session show it: its handler, and the stage steward of the state it entered (their
  // sessions, their titles and their labels are born of the board's id, and say the board's name).
  const [lucie, verdiQuai, ravel] = [agentNamed("Lucie"), agentNamed("Verdi"), agentNamed("Ravel")];
  const quai = await boardNamed("Quai", () => [
    `[board]\nname = "Quai"\nsteward = "${ravel}"`,
    `[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "landing"\nlabel = "Atterrissage"\nfrom = ["todo"]\nsteward = "${verdiQuai}"\n[[states]]\nid = "done"\nlabel = "Fait"\nfrom = ["landing"]`,
    `[[types]]\nid = "carte"\nlabel = "Carte"\nhandler = "${lucie}"`,
  ].join("\n") + "\n");
  const run = heldRun("quai");   // at work for as long as the pages are read
  const quaiCard = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte à quai", board: quai, brief: `Livre. ${run.words}` }) })).json();
  assert.equal(debussy("card", "state", "--id", String(quaiCard.id), "--to", "landing").status, 0);
  await gateway(`/cards/${quaiCard.id}/relaunch`, { method: "POST", headers: json, body: "{}" });
  let stage;
  for (let n = 0; n < 150 && !stage; n++) {
    stage = ((await (await gateway("/sessions?size=100")).json()).sessions ?? []).find((x) => /^stage-/.test(x.name));
    if (!stage) await new Promise((r) => setTimeout(r, 300));
  }
  assert.ok(stage, "the stage steward of landing was told the card and has a session");
  const ids = emittedIds();
  for (const id of [garde, verdi, autreVerdi, anonyme, quai, lucie, verdiQuai, ravel]) assert.ok(ids.includes(id), `the CLI lists ${id}`);
  const pages = ["/", `/boards/${garde}`, `/boards/${garde}?view=delivered`, `/boards/${garde}/stats`, `/boards/${garde}/cards?state=delivered`, `/boards/${garde}/cards/${made.id}`, `/cards/${quaiCard.id}`,
    `/cards/${quaiCard.id}?vue=echange&lecture=relations`, `/observability/sessions/${stage.id}`, "/agents", `/agents/${verdi}`, `/agents/${autreVerdi}`, `/agents/${anonyme}`, `/agents/${anonyme}?view=connectors`,
    "/observability/sessions", "/observability/assignments", "/observability/host", "/observability/queue", "/observability/quota", "/instance", `/instance/boards/${garde}`, `/instance/boards/${garde}?vue=fichier`];
  for (const path of pages) {
    await page.goto(`${BASE}${path}`);
    await hydrated();
    await page.waitForLoadState("networkidle");
    if (path === "/observability/sessions") {   // with the preview of a mission's session open in the rail
      await page.locator("[data-test=session-row]", { hasText: "Une carte à quai" }).first().locator("[data-test=status]").click();
      await page.locator("[data-test=peek]").waitFor();
      assert.match(await page.locator("[data-test=peek]").innerText(), /Une carte à quai/);
    }
    await readsNoId(path, ids);
  }
  run.release();
  // An agent nothing names says so, in its title and in the browser's tab.
  await page.goto(`${BASE}/agents/${anonyme}`);
  await hydrated();
  await page.getByRole("heading", { level: 1, name: "agent sans nom" }).waitFor();
  assert.match(await page.title(), /^(\(\d+\) )?agent sans nom/);
  // The card's trail names its board (its header says its number and its type), and the star of its relations keeps its room (its panel stacks under it when the page's width is
  // short) and says its centre's agent once: the label already begins with it.
  await page.goto(`${BASE}/cards/${quaiCard.id}?vue=echange&lecture=relations`);
  await hydrated();
  await crumbs().getByRole("link", { name: "Quai", exact: true }).waitFor();
  const star = page.locator("[data-test=relations]");
  await star.waitFor();
  const [starBox, panelBox] = [await star.boundingBox(), await page.locator(".card-rel__summary").boundingBox()];
  assert.ok(panelBox.y >= starBox.y + starBox.height - 1 || panelBox.x >= starBox.x + starBox.width, "the star and its panel share no room");
  assert.ok(starBox.width >= 200, `the star keeps room to be read: ${starBox.width}px`);
  // stacked (900 px), the same 12px separates the star from the summary and, once the centre's Tools ring is open, from the instruments' panel.
  const wide = page.viewportSize();
  await page.setViewportSize({ width: 900, height: 900 });
  try {
    const under = (sel) => page.evaluate((s) => document.querySelector(s).getBoundingClientRect().top - document.querySelector("[data-test=relations]").getBoundingClientRect().bottom, sel);   // both at once: the star's height follows its width a frame later
    await page.locator(".card-rel__summary").waitFor();
    assert.ok(Math.abs((await under(".card-rel__summary")) - 12) <= 1, `the summary stands 12px under the star: ${await under(".card-rel__summary")}px`);
    // pressed from the keyboard: a click at the middle of a ring falls in its hole, on the star's svg
    await star.locator("[data-test=relations-ring][data-kind=tools]").first().press("Enter");
    await page.locator(".card-rel__used").waitFor();
    assert.ok(Math.abs((await under(".card-rel__used")) - 12) <= 1, `the instruments' panel stands 12px under the star: ${await under(".card-rel__used")}px`);
  } finally {
    await page.setViewportSize(wide);
  }
  const centre = (await star.locator("[data-center] text").allTextContents()).join(" ");
  assert.equal(centre.match(/Lucie/g)?.length, 1, `the centre says its agent once: « ${centre} »`);
});

// After the guard of the ids: a relief writes the names of the sessions it passes the hand between into the board's journal, which the instance page shows.
test("the Relèves of a stage steward: seven reliefs fold to four, the relay says →2, and nothing scrolls sideways at 480 and 360 px", EACH, async () => {
  const [lucie, verdi, ravel] = [agentNamed("Lucie"), agentNamed("Verdi"), agentNamed("Ravel")];
  const relais = await boardNamed("Relais", () => [
    `[board]\nname = "Relais"\nsteward = "${ravel}"`,
    `[[states]]\nid = "todo"\nlabel = "À faire"\n[[states]]\nid = "landing"\nlabel = "Atterrissage"\nfrom = ["todo"]\nsteward = "${verdi}"\n[[states]]\nid = "done"\nlabel = "Fait"\nfrom = ["landing"]`,
    `[[types]]\nid = "carte"\nlabel = "Carte"\nhandler = "${lucie}"`,
  ].join("\n") + "\n");
  const enter = async (title) => {
    const made = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title, board: relais, brief: "Livre." }) })).json();
    assert.ok(made.id, JSON.stringify(made));
    const moved = debussy("card", "state", "--id", String(made.id), "--to", "landing");
    assert.equal(moved.status, 0, moved.stderr + moved.stdout);
    return made.id;
  };
  const longTitle = "Une carte au titre très long qui doit se replier sans jamais faire déborder le fil des relèves, même sur un téléphone";
  const first = await enter(longTitle);
  const stewards = async () => (await (await gateway(`/boards/${relais}/stewards`)).json()).stewards.find((m) => m.id === "stage:landing");
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  for (let n = 0; n < 150 && !(await stewards())?.agents?.length; n++) await sleep(300);
  for (let relieved = 1; relieved <= 6; relieved++) {   // the Director relieves it, each time once the run has ended (WORKING until then)
    let done = false;
    for (let n = 0; n < 200 && !done; n++) {
      const res = await gateway(`/boards/${relais}/stewards/stage%3Alanding/relieve`, { method: "POST", headers: json, body: JSON.stringify({ reason: `relève ${relieved}` }) });
      if (res.status === 200) done = true;
      else await sleep(300);
    }
    assert.ok(done, `relief ${relieved} was relieved once its run ended`);
  }
  const second = await enter("Une seconde carte");
  for (let n = 0; n < 150 && (await stewards())?.reliefs?.length < 7; n++) await sleep(300);
  assert.equal((await stewards()).reliefs.length >= 7, true, "the thread holds seven reliefs");
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.goto(`${BASE}/boards/${relais}`);
  await hydrated();
  await page.locator("[data-test=board-stage-mark]").click();
  const panel = page.locator(".stewards-panel");
  await panel.locator("[data-test=reliefs]").waitFor();
  assert.equal(await panel.locator("[data-test=relief]").count(), 4, "four reliefs drawn");
  assert.match(await panel.locator("[data-test=reliefs-older]").innerText(), /3 relèves plus anciennes/);
  const seventh = panel.locator("[data-test=relief]").filter({ hasText: "#7" });
  await seventh.locator("[data-test=relief-rows]").waitFor();
  assert.match(await seventh.innerText(), /Une seconde carte/);
  const link = seventh.locator("[data-test=relief-session] a.sess-link");
  const sessionText = await link.innerText();
  assert.doesNotMatch(sessionText, /^stage-/, `the session is shown by its label, never its name: « ${sessionText} »`);
  await panel.locator("[data-test=reliefs-older]").click();
  const dump = JSON.stringify((await stewards()).reliefs.map((r) => ({ n: r.n, cards: r.cards.map((h) => [h.card, h.outcome, h.came_from, h.passed_to]) })));
  const firstUnder1 = panel.locator("[data-test=relief]").filter({ hasText: "#1" }).first();
  assert.match(await firstUnder1.innerText(), new RegExp(`${first}\\s*→2`), `the first card, under #1, says →2: ${await firstUnder1.innerText()} / ${dump}`);
  for (const width of [480, 360]) {
    await page.setViewportSize({ width, height: 800 });
    const fit = await page.evaluate(() => {
      const body = document.querySelector(".stewards-panel__body");
      const thread = document.querySelector("[data-test=reliefs]");
      const right = thread.getBoundingClientRect().right;
      return {
        body: [body.scrollWidth, body.clientWidth], thread: [thread.scrollWidth, thread.clientWidth],
        over: [...thread.querySelectorAll(".chip")].filter((c) => c.getBoundingClientRect().right > right + 0.5).length,
      };
    });
    assert.ok(fit.body[0] <= fit.body[1], `${width}px: the panel's body does not scroll sideways ${fit.body}`);
    assert.ok(fit.thread[0] <= fit.thread[1], `${width}px: the thread does not scroll sideways ${fit.thread}`);
    assert.equal(fit.over, 0, `${width}px: every chip fits in the thread`);
  }
  await page.setViewportSize({ width: 1200, height: 800 });
  // A card's page names the relief in its journal, and shows no id the system emitted.
  const ids = emittedIds();
  for (const n of [first, second]) {
    await page.goto(`${BASE}/cards/${n}`);
    await hydrated();
    await page.waitForLoadState("networkidle");
    await readsNoId(`/cards/${n}`, ids);
  }
});

test("a question of the handler is a bubble in the conversation, the field answers it and the card leaves « À vous »; from another tab, the foot leads back to it", EACH, async () => {
  const board = await boardNamed("Question", () => LIVRAISON.replace('name = "Livraison"\n', 'name = "Question"\n').replace('id = "answer"', 'id = "answer"\nanswers = "question"').replace(
    "[[types.journal]]", '[[types.journal]]\nid = "question"\nlabel = "Question"\nby = "director"\n\n[[types.journal]]'));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une question en cours de route", board }) })).json();
  const waiting = async () => ((await (await gateway(`/cards/${id}`)).json()).waiting ?? []);
  assert.equal(debussy("card", "write", "--id", String(id), "--kind", "question", "Une page ou deux ?").status, 0);
  await page.goto(`${BASE}/cards/${id}`);
  await hydrated();
  await page.locator(".card-split[data-talk]").waitFor();
  const ask = page.locator("[data-test=card-talk-asks] [data-test^=card-ask-][data-state=pending]");
  await ask.waitFor();
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-284-question-echange.png") });   // for a demo, not a check   // the question is a bubble at the end of the conversation, whether or not the thread is there yet
  assert.match(await ask.innerText(), /Attend votre réponse[\s\S]*Une page ou deux \?/);
  assert.equal(await page.locator("[data-test=card-waiting]").count(), 0, "the foot does not repeat it on the conversation");
  assert.equal(await page.locator("[data-test=card-talk-chip]").count(), 1);
  await page.fill("[data-test=card-tell]", "Une seule.");
  await page.click(".card-talk-field button[type=submit]");
  for (let i = 0; i < 100 && (await waiting()).length; i++) await new Promise((r) => setTimeout(r, 200));
  assert.equal((await waiting()).length, 0, "the card no longer awaits the Director");
  const journal = (await (await gateway(`/cards/${id}`)).json()).journal;
  const asked = journal.find((l) => l.kind === "question"), answer = journal.find((l) => l.kind === "answer");
  assert.equal(answer?.text, "Une seule.");
  assert.equal(answer?.to, asked?.id, "the answer names the line it answers");
  await ask.waitFor({ state: "detached" });
  assert.equal(debussy("card", "write", "--id", String(id), "--kind", "question", "Et le tri ?").status, 0);
  await goTab("journal");
  await page.locator("[data-test=card-waiting]").waitFor();
  assert.equal(await page.locator("[data-test^=card-ticket-]").count(), 0, "no dashed ticket");
  await page.click("[data-test=card-waiting-open]");
  await page.waitForURL(/echange/);
  await page.locator("[data-test=card-talk-asks] [data-test^=card-ask-][data-state=pending]", { hasText: "Et le tri ?" }).waitFor();
  assert.equal(await page.locator("[data-test=card-waiting]").count(), 0);
});

test("`?vue=` wins over the tab a card opens on, even with a verdict awaited", EACH, async () => {
  const board = await boardNamed("Vue", () => coding(LIVRAISON).replace('name = "Livraison"\n', 'name = "Vue"\n'));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une vue demandée", board }) })).json();
  const demo = join(tmp, `vue-${id}.png`);
  writeFileSync(demo, PIXEL);
  const schema = join(tmp, `vue-${id}.svg`);
  writeFileSync(schema, '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20" fill="white"/></svg>');
  const deposit = debussy("card", "artifact", "--id", String(id), "--type", "demo", "--file", demo, "--file", schema);
  assert.equal(deposit.status, 0, deposit.stderr);
  await page.goto(`${BASE}/cards/${id}`);
  await page.locator("[data-test=card-line-demo][aria-current=true]").waitFor({ state: "attached" });
  await page.goto(`${BASE}/cards/${id}?vue=diff`);
  await hydrated();
  await page.locator("[data-test=card-tab-diff][aria-selected=true]").waitFor({ state: "attached" });
});

test("a validation with no before / after (the demo is optional) opens the card on its talk, never its journal, and « À vous » leads to the Journal", EACH, async () => {
  const board = await boardNamed("Sans preuve", () => LIVRAISON.replace('name = "Livraison"\n', 'name = "Sans preuve"\n').replace('label = "La démo"', 'label = "La démo"\noptional = true'));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Une validation sans captures", board }) })).json();
  assert.equal((await (await gateway(`/cards/${id}`)).json()).awaited.length, 1, "the Validation is awaited with nothing deposited");
  await page.goto(`${BASE}/cards/${id}`);
  await hydrated();
  await page.locator("[data-test=card-bar-talk][aria-pressed=true]").waitFor({ state: "attached" });   // « À vous » lists the journal's text as the proof, but the page opens on the talk
  if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-284-validation-journal.png") });   // for a demo, not a check
  await page.click("[data-test=card-rail-next]");   // « À vous 1 » leads to the Journal, where the proof is
  await page.waitForURL(/vue=journal/);
});

test("a questionnaire is a bubble in the conversation: an option is chosen there, « Autre… » is written in the field, and the answers go from the thread", EACH, async () => {
  writeFileSync(join(instance, "boards", "livraison.toml"), LIVRAISON);
  for (let i = 0; i < 100 && (await gateway(`/boards/livraison`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const { id } = await (await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un choix en cours de route", board: "livraison" }) })).json();
  const file = join(tmp, `choice-${id}.toml`);
  writeFileSync(file, "[[questions]]\nid = 'tri'\ntext = 'Quel tri par défaut ?'\ncontext = 'Le tri de la liste.'\noptions = [{id = 'a', label = 'Activité'}, {id = 'c', label = 'Création'}]\nrecommend = 'a'\n");
  assert.equal(debussy("card", "artifact", "--id", String(id), "--type", "questions", "--file", file).status, 0);
  await page.goto(`${BASE}/cards/${id}`);
  await hydrated();
  await page.locator("[data-test=card-bar-talk]").click();   // the Échange leads the bar as a button of its own, not as a tab
  await page.locator("[data-test=card-bar-talk][aria-pressed=true]").waitFor({ state: "attached" });
  const bubble = page.locator("[data-test=card-talk-asks] [data-test^=card-ask-][data-state=pending]", { hasText: "Quel tri par défaut ?" });
  await bubble.waitFor();
  assert.equal(await bubble.locator("[data-test=composer]").count(), 0, "no field of its own in the bubble");
  await bubble.locator("[data-test=card-answer-other-tri]").click();
  await page.locator("[data-test=card-talk-chip]", { hasText: "Autre" }).waitFor();
  await page.fill("[data-test=card-tell]", "Par priorité.");
  await page.click(".card-talk-field button[type=submit]");
  await page.locator("[data-test=card-talk-chip]").waitFor({ state: "detached" });
  await bubble.locator("[data-test=card-other-note]", { hasText: "Par priorité." }).waitFor();
  assert.equal(JSON.parse(debussy("card", "show", "--id", String(id), "--json").stdout).journal.filter((l) => l.kind === "answer").length, 0);
  await bubble.locator("[data-test=card-answer-tri-a]").click();
  await bubble.locator("[data-test=card-recap]").waitFor();
  await bubble.locator("[data-test=card-send]").click();
  await bubble.waitFor({ state: "detached" });   // it waits no more; « answered » shows only until a run begins after the answer, which may be at once
  await openPiece("questions");
  await page.locator("[data-test=card-answered-tri]", { hasText: "Activité" }).waitFor();
});

test("two Directors act on one card: the journal signs each by their name (a login without one), and /director says who asks", EACH, async () => {
  const invited = python("from debussy.kernel.settings import Settings; print(Settings.from_env().directors.invite('carol', 'Carol'))");
  assert.equal(invited.status, 0, invited.stderr);
  const welcome = await fetch(`${BASE}/api/director/welcome`, { method: "POST", headers: json, body: JSON.stringify({ secret: invited.stdout.trim(), password: "le mot de passe de carol" }) });
  assert.equal(welcome.status, 204);
  const carol = welcome.headers.getSetCookie()[0].split(";")[0];
  const as = (badge, path, init = {}) => fetch(`http://127.0.0.1:${GATEWAY}${path}`, { ...init, headers: { ...json, ...init.headers, cookie: badge } });
  const who = async (badge) => (await (await as(badge, "/director")).json()).login;
  assert.deepEqual([await who(cookie), await who(carol)], ["jc", "carol"]);
  const made = await as(cookie, "/cards", { method: "POST", body: JSON.stringify({ title: "Une carte à deux Directeurs" }) });
  assert.equal(made.status, 201);
  const { id } = await made.json();
  assert.equal((await as(carol, `/cards/${id}/archive`, { method: "POST", body: JSON.stringify({ reason: "en double" }) })).status, 200);
  assert.equal((await as(cookie, `/cards/${id}/unarchive`, { method: "POST" })).status, 200);
  const journal = (await (await as(carol, `/cards/${id}`)).json()).journal;
  assert.deepEqual(journal.filter((l) => ["created", "archived", "unarchived"].includes(l.kind)).map((l) => [l.actor, l.actor_name]),
    [["director:jc", "jc"], ["director:carol", "Carol"], ["director:jc", "jc"]]);
  const [name, ...value] = cookie.split("=");
  await page.context().addCookies([{ name, value: value.join("="), url: BASE }]);   // the page is opened with jc's badge, whichever test ran before
  await page.goto(`${BASE}/cards/${id}?vue=journal`);
  await page.locator("[data-test=journal] li", { hasText: /Carol a archivé la carte/ }).waitFor();
  await page.locator("[data-test=journal] li", { hasText: /jc a désarchivé la carte/ }).waitFor();
});

/** The final measures of ten finished cards, written into the ledger as `debussy card measure` would have: the first of the full suite (hollow on the trend), nine of the fast one whose `lines` are 10, 12, 11, 13, 12, 11, 14, 12 and 400 (the last far from the band, which rests at the edge of the chart). */
const TREND_LINES = [["full", 9], ["fast", 10], ["fast", 12], ["fast", 11], ["fast", 13], ["fast", 12], ["fast", 11], ["fast", 14], ["fast", 12], ["fast", 400]];

test("the trend of a board is read: the band of a tracked figure, a far value at the edge with its figure, a hover that names the card and a click that opens it", EACH, async () => {
  writeFileSync(join(instance, "boards", "tendance.toml"),
    '[board]\nname = "Tendance"\n[[states]]\nid = "build"\nlabel = "En cours"\n[[states]]\nid = "done"\nlabel = "Finie"\nend = "success"\n'
    + '[[types]]\nid = "autre"\nlabel = "Autre"\n[targets.usual]\nlines = { side = "high" }\n');
  for (let i = 0; i < 100 && (await gateway(`/boards/tendance`)).status !== 200; i++) await new Promise((r) => setTimeout(r, 200));
  const ids = [];
  for (const i of TREND_LINES.keys()) {
    const made = await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: `Mesurée ${i + 1}`, board: "tendance" }) });
    assert.equal(made.status, 201, await made.clone().text());
    ids.push((await made.json()).id);
  }
  const measures = TREND_LINES.map(([suite, lines], i) => [String(ids[i]), `2026-11-${String(10 + i).padStart(2, "0")}T10:00:00Z`, suite, String(lines), String(49_000 + i * 40)]);
  const written = python([
    "import json, sys",
    "from debussy.journal import Entry, Journal",
    "from debussy.kernel.caller import DIRECTOR",
    "from debussy.kernel.settings import Settings",
    "from debussy.schema import open_ledger",
    "ledger = open_ledger(Settings.from_env().ledger)",
    "with ledger.lock, ledger.transaction():",
    "    for card, at, suite, added, lines in json.loads(sys.argv[1]):",
    "        data = {'commit': 'c' + card, 'suite': suite, 'source_added': added, 'source_removed': '0', 'source_lines': lines, 'reference': ''}",
    "        Journal(ledger).write(Entry('card:' + card, at, DIRECTOR, 'measured', 'mesure', data=data, state='build'))",
  ].join("\n"), JSON.stringify(measures));
  assert.equal(written.status, 0, written.stderr);
  for (const id of ids) assert.equal(debussy("card", "state", "--id", String(id), "--to", "done").status, 0);
  const before = errors.length;
  const read = async (language) => {
    await page.context().addCookies([{ name: "debussy-lang-demo", value: language, url: BASE }]);
    await page.goto(`${BASE}/boards/tendance`);
    await hydrated();
    await openFold(language === "fr" ? "Qualité" : "Quality");
    await page.locator("[data-test=quality-series]").first().waitFor();
  };
  try {
    await read("fr");
    const lines = page.locator("[data-test=quality-series]", { hasText: "Lignes nettes" });
    await lines.waitFor();
    assert.equal(await lines.locator(".line-chart__band").count(), 1, "the tracked figure has its band");
    assert.match(await lines.innerText(), /plage habituelle 7,6 – 16,4 \(n 9\)/);
    assert.equal(await lines.locator(".line-chart__point--hollow").count(), 1, "the point of the other suite is hollow");
    assert.equal(await lines.locator(".line-chart__edge").count(), 1, "the far value rests at the edge, marked");
    const names = await lines.locator(".line-chart__point title").allTextContents();
    assert.ok(names.includes(`#${ids[9]} · 400`), `the hover names the card and its exact figure: ${names}`);
    assert.ok(names.includes(`#${ids[0]} · 9 (non comptée)`), names.join(" | "));
    assert.equal(await page.locator("[data-test=quality-table].sr-only table").count() >= 2, true, "a table for the screen reader");
    for (const dark of [true, false]) {
      await page.evaluate((on) => document.documentElement.classList.toggle("dark", on), dark);
      const fill = await lines.locator(".line-chart__band").evaluate((el) => getComputedStyle(el).fill);
      assert.ok(fill && fill !== "none" && !/rgba\(0, 0, 0, 0\)/.test(fill), `band fill in ${dark ? "dark" : "light"}: ${fill}`);
    }
    await page.evaluate(() => document.documentElement.classList.add("dark"));
    await read("en");
    const english = page.locator("[data-test=quality-series]", { hasText: "Net lines" });
    assert.match(await english.innerText(), /usual range 7\.6 – 16\.4 \(n 9\)/);
    assert.match(await english.locator(".line-chart__point title").last().textContent(), /^#\d+ · 400$/);
    assert.match(await page.locator("[data-test=quality-table] caption").first().textContent(), /value of each card/);
    await english.locator(".line-chart__point").nth(4).click();   // 13, which no other card has: those that end in the same second stand on one another where their figures are the same
    await page.waitForURL(`**/cards/${ids[4]}`);
  } finally {
    await page.context().addCookies([{ name: "debussy-lang-demo", value: "fr", url: BASE }]);
    await page.evaluate(() => document.documentElement.classList.add("dark"));
  }
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

// These two leave state behind (a board, a card and its handler's session; an agent and a discussion with the instance's steward). Tests above read the instance as it is (the instance's first subject, the team's table, the registry's ids on every page): they run last, before the services are stopped.
test("a card's Échange loaded by its address draws the handler's thread, and says what is told it, with no hydration mismatch (card 312)", EACH, async () => {
  const before = errors.length;
  const board = await boardNamed("Lecture", () => LIVRAISON.replace('name = "Livraison"\n', 'name = "Lecture"\n'));
  const r = await gateway(`/cards`, { method: "POST", headers: json, body: JSON.stringify({ title: "Un échange à lire en direct", board }) });
  const { id } = await r.json();
  for (let i = 0; i < 100 && ((await (await gateway(`/cards/${id}`)).json()).handler?.runs ?? 0) < 1; i++) await new Promise((r) => setTimeout(r, 200));
  await page.goto(`${BASE}/cards/${id}?vue=echange`);
  await hydrated();
  await page.locator("[data-test=thread] [data-test=chat]").waitFor();
  await page.fill("[data-test=card-tell]", "Un mot pour le handler.");
  await page.getByRole("button", { name: "Dire au handler" }).click();
  await page.locator("[data-test=chat]", { hasText: "Un mot pour le handler." }).waitFor();
  assert.deepEqual(errors.slice(before).filter((e) => /Hydration/.test(e)), [], "no hydration mismatch on the Échange");
});

test("the conversation of a board's steward, of an agent and a session page open with no hydration mismatch, and a draft survives its panel (card 312)", EACH, async () => {
  const before = errors.length;
  const hydra = agentNamed("Hydra");
  const board = await boardNamed("Veille", () => LIVRAISON.replace('name = "Livraison"\n', `name = "Veille"\nsteward = "${hydra}"\n`));
  await page.goto(`${BASE}/boards/${board}`);
  await hydrated();
  const pill = page.locator(".page-head [data-test=board-steward-pill]");
  await pill.click();
  const field = page.locator("[data-test=board-talk]");
  await field.fill("un début de message");
  await page.keyboard.press("Escape");
  await field.waitFor({ state: "detached" });
  await pill.click();
  assert.equal(await page.locator("[data-test=board-talk]").inputValue(), "un début de message", "the steward's draft outlives its panel");
  await page.keyboard.press("Escape");
  const told = await gateway(`/agents/${hydra}/discuss`, { method: "POST", headers: json, body: JSON.stringify({ text: "Que fais-tu ?" }) });
  assert.equal(told.status, 201);
  await page.goto(`${BASE}/agents/${hydra}`);
  await hydrated();
  await page.locator("[data-test=agent-discussions] [data-test=discussion-open]").first().click();
  await page.locator("[role=dialog] [data-test=chat]").waitFor();
  await page.keyboard.press("Escape");
  const sessions = (await (await gateway("/sessions?size=100")).json()).sessions ?? [];
  assert.ok(sessions.length > 0, "a session exists");
  await page.goto(`${BASE}/observability/sessions/${sessions[0].id}`);
  await hydrated();
  await page.locator("[data-test=message]").waitFor();
  assert.deepEqual(errors.slice(before).filter((e) => /Hydration/.test(e)), [], "no hydration mismatch on the steward's, the agent's and the session's conversation");
});

test("637: a lot's steward is talked to from the board, by chip and by lane, and the board stays as it was left", EACH, async () => {
  const steward = agentNamed("Satie");
  const board = await boardNamed("Couloirs", () => `${LIVRAISON.replace('name = "Livraison"\n', 'name = "Couloirs"\n')}\n[lots]\nsteward = "${steward}"\n`);
  for (const name of ["Lot A", "Lot B"]) assert.equal(debussy("board", "lot", "--id", board, "--name", name).status, 0);
  const { id } = await (await gateway("/cards", { method: "POST", headers: json, body: JSON.stringify({ title: "Une carte du premier lot", board }) })).json();
  const carried = debussy("card", "lot", "--id", String(id), "--to", "Lot A");
  assert.equal(carried.status, 0, carried.stderr);
  const panel = page.locator("[data-test=lot-panel]");
  const field = panel.locator("[data-test=lot-talk-composer]");
  const button = (name) => page.getByRole("button", { name: `Parler au steward du lot ${name}`, exact: true });
  const focused = () => page.evaluate(() => document.activeElement?.getAttribute("aria-label") ?? document.activeElement?.tagName);
  try {
    await page.setViewportSize({ width: 1440, height: 600 });
    await page.goto(`${BASE}/boards/${board}`);
    await hydrated();

    // In columns, the empty lot: written to, then found again on its page, the board unfiltered.
    await button("Lot B").click();
    await field.waitFor();
    await page.waitForFunction(() => document.activeElement?.tagName === "TEXTAREA");
    await field.fill("Prépare ce lot.");
    await field.press("Control+Enter");
    await panel.locator("[data-test=chat]").getByText("Prépare ce lot.").first().waitFor();
    assert.equal(new URL(page.url()).searchParams.get("lot"), null);
    await panel.locator("[data-test=lot-panel-page]").click();
    await page.locator("[data-test=lot-talk] [data-test=chat]").getByText("Prépare ce lot.").first().waitFor();

    // By lanes: opened, walked with `]`, closed with Escape, the folds and the scroll as they were.
    await page.goto(`${BASE}/boards/${board}?q=carte`);   // a filter set: it stays
    await hydrated();
    await page.locator("[data-test=board-by-lot]").click();
    await button("Lot A").waitFor();
    assert.equal(await page.locator("[data-test=board-lotstrip] [data-test=talk-button]").count(), 0);
    const state = () => page.evaluate(() => JSON.stringify({ folds: [...document.querySelectorAll("[data-test=lane-fold]")].map((b) => b.getAttribute("aria-expanded")), x: window.scrollX, y: window.scrollY, columns: document.querySelector(".columns")?.scrollLeft, url: location.href }));
    const before = await state();
    await button("Lot A").click();
    await field.waitFor();
    assert.equal(await button("Lot A").getAttribute("aria-expanded"), "true");
    await panel.locator("[data-test=lot-panel-head]").click();   // out of the field: `]` is a command
    await page.keyboard.press("]");
    await panel.locator(".lot-panel__name", { hasText: "Lot B" }).waitFor();
    await panel.locator("[data-test=chat]").getByText("Prépare ce lot.").first().waitFor();
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-637-lanes-panel.png") });   // for a demo, not a check
    await page.keyboard.press("Escape");
    await panel.waitFor({ state: "detached" });
    assert.equal(await focused(), "Parler au steward du lot Lot A");
    assert.equal(await state(), before);

    // Escape from the field closes it too.
    await button("Lot A").click();
    await page.waitForFunction(() => document.activeElement?.tagName === "TEXTAREA");
    await page.keyboard.press("Escape");
    await panel.waitFor({ state: "detached" });
    assert.equal(await focused(), "Parler au steward du lot Lot A");

    // A popover of the board takes Escape alone: the panel stays.
    await button("Lot A").click();
    await field.waitFor();
    await page.locator("[data-test=board-lotpick]").first().click();
    await page.getByRole("menu").waitFor();
    await page.keyboard.press("Escape");
    await page.getByRole("menu").waitFor({ state: "detached" });
    await atRest();
    assert.equal(await panel.count(), 1, "Escape closed the menu and the panel with it");

    // A landed lot has no field: the panel takes the focus, and keeps it through Reopen.
    assert.equal(debussy("board", "lot", "--id", board, "--name", "Lot A", "--landed").status, 0);
    for (const reopen of [false, true]) {
      await page.goto(`${BASE}/boards/${board}`);
      await hydrated();
      await button("Lot A").click();
      await panel.locator("[data-test=lot-talk-landed]").waitFor();
      if (reopen) {
        await panel.locator("[data-test=lot-talk-reopen]").click();
        await field.waitFor();
        await atRest();
      }
      await page.keyboard.press("Escape");
      await panel.waitFor({ state: "detached" });
      assert.equal(await focused(), "Parler au steward du lot Lot A");
    }

    // On a phone, a drawer over the board.
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE}/boards/${board}`);
    await hydrated();
    await button("Lot A").click();
    await page.locator("[role=dialog] [data-test=lot-panel]").waitFor();
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, "card-637-phone-drawer.png") });   // for a demo, not a check
    await page.locator("[data-test=lot-panel-close]").click();
    await panel.waitFor({ state: "detached" });
    await page.waitForFunction(() => document.activeElement?.getAttribute("aria-label") === "Parler au steward du lot Lot A");
  } finally {
    await page.evaluate(() => { for (const c of document.cookie.split(";")) if (c.trim().startsWith("board-by-lot-")) document.cookie = `${c.split("=")[0].trim()}=; max-age=0; path=/`; }).catch(() => {});
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("an agent's views fit in their bar at 1440 px with the rail open, the others under « Plus », which says the one that is open", EACH, async () => {
  const id = agentNamed("Fauré");
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);
  await page.setViewportSize({ width: 1440, height: 900 });
  try {
    await page.goto(`${BASE}/agents/${id}`);
    await hydrated();
    const tabs = page.locator("[data-test=agent-tab]");
    assert.ok(await page.locator("[data-test=agent-persona]").isVisible(), "the rail is open");
    for (const view of ["", "?view=delegations"]) {
      await page.goto(`${BASE}/agents/${id}${view}`);
      await hydrated();
      const bar = await tabs.locator(".segmented").evaluate((el) => ({ scroll: el.scrollWidth, client: el.clientWidth }));
      assert.ok(bar.scroll <= bar.client, `the bar scrolls: ${bar.scroll} > ${bar.client}`);
    }
    await page.goto(`${BASE}/agents/${id}`);
    await hydrated();
    assert.equal(await tabs.getByText("Délégations").count(), 0, "it gave none: no tab for them");
    await page.click("[data-test=agent-tab-more]");
    await page.getByRole("menuitem", { name: /^Documents/ }).click();
    await page.waitForURL(/view=documents/);
    assert.match(await page.locator("[data-test=agent-tab-more]").innerText(), /Documents · 0/);
  } finally {
    await page.setViewportSize({ width: 1200, height: 800 });
  }
});

test("663:C1 a lot is renamed from its page: the address, the title, the crumbs and the strip follow, the focus is on the pencil, and Back returns to the board", EACH, async () => {
  const before = errors.length;
  const board = await boardNamed("Rebaptême", () => LIVRAISON.replace('name = "Livraison"\n', 'name = "Rebaptême"\n'));
  assert.equal(debussy("board", "lot", "--id", board, "--name", "1.9.0").status, 0);
  const lotAt = (name) => `${BASE}/boards/${board}/lots/${name}`;
  await page.context().addCookies([{ name: cookie.split("=")[0], value: cookie.slice(cookie.indexOf("=") + 1), url: BASE, httpOnly: true }]);   // run alone, no test before opened the door
  await page.goto(`${BASE}/boards/${board}`);
  await hydrated();
  await page.locator("[data-test=board-lotstrip]").getByRole("button", { name: /^1\.9\.0/ }).click();
  await page.getByRole("link", { name: "Ouvrir la page du lot 1.9.0" }).click();
  await page.locator("[data-test=lot-name]", { hasText: "1.9.0" }).waitFor();
  await page.locator("[data-test=lot-rename-edit]").click();
  await page.locator("[data-test=lot-rename-field]").fill("1.10.0");
  await answered(page, "[data-test=lot-rename-save]");
  await page.waitForURL(lotAt("1.10.0"));
  await page.locator("[data-test=lot-name]", { hasText: "1.10.0" }).waitFor();
  await page.locator("h1", { hasText: "1.10.0" }).waitFor();
  await crumbs().locator("[aria-current=page]", { hasText: "1.10.0" }).waitFor();
  await page.waitForFunction(() => document.activeElement?.getAttribute("data-test") === "lot-rename-edit");
  assert.equal(await page.locator("[data-test=lot-unknown]").count(), 0);
  await page.goBack();
  await page.waitForURL((url) => url.pathname === `/boards/${board}`);
  await page.locator("[data-test=board-lotstrip]").getByRole("button", { name: /^1\.10\.0/ }).waitFor();
  await page.goto(lotAt("1.9.0"));
  await page.locator("[data-test=lot-unknown]").waitFor();
  assert.equal(errors.length, before, errors.slice(before).join("\n"));
});

test("`debussy stop` stops the gateway and the console, and `debussy start` with them", EACH, async () => {
  const stop = spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env, encoding: "utf8" });
  assert.equal(stop.status, 0, stop.stderr);
  assert.match(stop.stdout, /stopped \(pid \d+\)/);
  await new Promise((r) => (procs[0].exitCode === null ? procs[0].once("exit", r) : r()));
  assert.equal(procs[0].exitCode, 0);
  for (const url of [`http://127.0.0.1:${GATEWAY}/health`, BASE]) await assert.rejects(fetch(url));
});
