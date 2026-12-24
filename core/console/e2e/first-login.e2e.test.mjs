// The first login: a hub with no login, the console's door founding it on the key the link of `debussy start` carries. One throwaway hub, the tests one after the other.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { ALONE } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 180_000 };
const json = { "content-type": "application/json" };
const PASSWORD = "un mot de passe assez long";
let hub, browser, page, second, first;

const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
const fill = async (fields) => { for (const [name, value] of Object.entries(fields)) await page.fill(`[data-test=found-${name}]`, value); };
const focused = () => page.evaluate(() => document.activeElement?.getAttribute("data-test"));
const open = async (fragment = "") => { await page.goto("about:blank"); await page.goto(`${hub.url}/login${fragment}`); await hydrated(); };
const found = (key, over = {}) => fetch(`${hub.url}/api/director/found`, { method: "POST", headers: json, body: JSON.stringify({ key, login: "x", password: PASSWORD, ...over }) });

before(async () => {
  hub = await throwaway({ founded: false, core: process.env.E2E_CORE || undefined });   // the first `debussy start` builds the console
  browser = await chromium.launch(ALONE);
  page = await browser.newPage({ viewport: { width: 1200, height: 800 }, locale: "fr-FR" });
  first = hub.key();
}, { timeout: 900_000 });

after(async () => { await browser?.close(); await hub?.stop(); });

test("413:C6 without the key in the link the door asks it; a wrong key founds nothing", EACH, async () => {
  await open();
  await page.locator("[data-test=found-key]").waitFor();
  assert.equal(await focused(), "found-key");
  await open("#mauvaise-cle");
  assert.equal(await page.locator("[data-test=found-key]").count(), 0);
  await fill({ login: "jc", name: "Jean", password: PASSWORD, again: PASSWORD });
  await page.click("[data-test=found-give]");
  await page.locator("[role=alert]", { hasText: "n'est pas celle du hub" }).waitFor();   // after the pause of a wrong key
  assert.equal(await page.inputValue("[data-test=found-key]"), "");
  assert.equal(await focused(), "found-key");
  assert.equal(await page.inputValue("[data-test=found-login]"), "jc");
  assert.equal(await page.inputValue("[data-test=found-password]"), PASSWORD);
  assert.doesNotMatch(hub.debussy("director", "list").stdout, /active/);
});

test("413:C3 the link opens « Créer le premier login » and the key leaves the address bar", EACH, async () => {
  await open(`#${first}`);
  assert.equal(await page.locator("h1").textContent(), "Créer le premier login");
  assert.equal(await page.locator("[data-test=found-key]").count(), 0);
  assert.equal(await page.evaluate(() => location.hash), "");
  assert.equal(await focused(), "found-login");
  second = await browser.newPage({ locale: "fr-FR" });   // another tab, left on the form: the next tests found meanwhile
  await second.goto(`${hub.url}/login#${first}`);
  await second.locator("[data-test=found-login]").waitFor();
  await second.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
});

test("413:C4, 651:C3 the first login opens the console under its name, and the printed link is dead", EACH, async () => {
  await fill({ login: "jc", name: "Jean", password: PASSWORD, again: PASSWORD });
  await page.click("[data-test=found-give]");
  await page.waitForURL(`${hub.url}/`);
  await hydrated();
  assert.match(await page.locator("[data-test=director-who]").textContent(), /Jean/);
  await page.locator("[data-test=hub-resume]").waitFor();
  await page.keyboard.press("Escape");
  await page.locator("[data-test=curtain-hub]").waitFor({ state: "detached" });
  await page.locator("h1.page-title", { hasText: "Accueil" }).waitFor();
  assert.match(hub.debussy("director", "list").stdout, /jc\s+active/);
  assert.notEqual(hub.key(), first);   // the key that was printed signs nothing any more
  assert.equal((await found(first)).status, 409);
});

test("the second tab passes to the login, the login kept", EACH, async () => {
  await second.fill("[data-test=found-login]", "jc");
  await second.fill("[data-test=found-password]", PASSWORD);
  await second.fill("[data-test=found-again]", PASSWORD);
  await second.click("[data-test=found-give]");
  await second.locator("[data-test=door-existed]").waitFor();
  assert.equal(await second.inputValue("[data-test=director-login]"), "jc");
  assert.equal(await second.evaluate(() => document.activeElement?.getAttribute("data-test")), "director-password");
  assert.equal(await second.locator("[role=alert]").count(), 0);
});

test("UX 94: a wrong password is said in the console's words, both fields pointed at, and an empty send says what is missing", EACH, async () => {
  const context = await browser.newContext({ locale: "fr-FR" });
  const visit = await context.newPage();
  await visit.goto(`${hub.url}/login`);
  await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await visit.click("[data-test=director-give]");
  await visit.locator("[role=alert]", { hasText: "Saisissez votre identifiant." }).waitFor();
  await visit.fill("[data-test=director-login]", "jc");
  await visit.fill("[data-test=director-password]", "pas le bon du tout");
  await visit.click("[data-test=director-give]");
  await visit.locator("[role=alert]", { hasText: "Identifiant ou mot de passe incorrect." }).waitFor();
  assert.equal(await visit.locator("[data-test=director-door] input[aria-invalid=true]").count(), 2);
  await context.close();
});

test("UX 94: with no cookie the door speaks the browser's language, and the console the instance's once it is past", EACH, async () => {
  const context = await browser.newContext({ locale: "en-US" });
  const visit = await context.newPage();
  const seen = [];
  visit.on("pageerror", (e) => seen.push(e.message));
  visit.on("console", (m) => m.type() === "error" && !/401/.test(m.text()) && seen.push(m.text()));
  const lang = (language) => visit.waitForFunction((l) => document.documentElement.lang === l, language);
  await visit.goto(`${hub.url}/login`);
  await visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  assert.equal(await visit.locator("html").getAttribute("lang"), "en");
  assert.equal((await visit.locator("[data-test=director-give]").innerText()).trim(), "Open the console");
  await visit.goto(`${hub.url}/`);   // drawn in the browser alone: it leads to the door, which speaks English too
  await visit.locator("[data-test=director-give]", { hasText: "Open the console" }).waitFor();
  await visit.fill("[data-test=director-login]", "jc");
  await visit.fill("[data-test=director-password]", PASSWORD);
  await visit.click("[data-test=director-give]");
  await visit.locator("[data-test=director-who]").waitFor();
  await lang("fr");
  assert.deepEqual(seen, [], "no hydration error");
  await context.close();
});

test("UX 91: /welcome with no invitation asks no password and leads to the door", EACH, async () => {
  const context = await browser.newContext({ locale: "fr-FR" });
  const visit = await context.newPage();
  await visit.goto(`${hub.url}/welcome?secret=nope`);
  await visit.locator("[data-test=welcome-uninvited]", { hasText: "Ce lien ne contient pas d'invitation." }).waitFor();
  assert.equal(await visit.locator("input").count(), 0);
  await visit.click("[data-test=welcome-login]");
  await visit.locator("[data-test=director-login]").waitFor();
  await context.close();
});

test("UX 5: a Director who enters by /welcome finds on the Home, once, a note they close, gone for good", EACH, async () => {
  const secret = hub.invite("nora", "Nora");
  const context = await browser.newContext();
  const visit = await context.newPage();
  const ready = () => visit.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await visit.goto(`${hub.url}/welcome#${secret}`);
  await visit.locator("[data-test=director-welcome]").waitFor();
  await ready();
  await visit.fill("[data-test=welcome-password]", PASSWORD);
  await visit.fill("[data-test=welcome-again]", PASSWORD);
  await visit.click("[data-test=welcome-give]");
  await visit.waitForURL(`${hub.url}/`);
  const note = visit.locator("[data-test=home-welcome]");
  await note.waitFor();
  assert.match(await note.innerText(), /Les agents demandent, vous décidez : ✋ marque ce qui vous attend\./);
  await visit.keyboard.press("Escape");   // the lake the door opens (card 651) lies over the Home: the note is closed once out of it
  await visit.locator("[data-test=curtain-hub]").waitFor({ state: "detached" });
  await visit.locator("[data-test=home-welcome-close]").click();
  await note.waitFor({ state: "detached" });
  await visit.reload();
  await ready();
  await visit.locator("[data-test=home-band]").waitFor();
  assert.equal(await note.count(), 0, "closed, it does not come back");
  await context.close();
});
