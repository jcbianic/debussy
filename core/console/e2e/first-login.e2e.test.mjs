// The first login: a hub with no login, the console's door founding it on the key the link of `debussy start` carries. One throwaway hub, the four tests one after the other.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium } from "playwright";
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
  browser = await chromium.launch();
  page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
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
  second = await browser.newPage();   // another tab, left on the form: the next tests found meanwhile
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
