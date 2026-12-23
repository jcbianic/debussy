// The card's page at the widths a Director reads it: what a layout alone can break, measured in a browser on a real card (the audit of the console, #1377).
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { chromium } from "playwright";
import { cardCase } from "./card-case.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 120_000 };
let instance, browser, ids, signed;

before(async () => {
  instance = await throwaway();
  ids = await cardCase(instance);
  browser = await chromium.launch();
  const door = await browser.newContext();
  await instance.signIn(door);
  signed = await door.cookies();
  await door.close();
});

after(async () => {
  await browser?.close();
  await instance?.stop();
});

/** A page of the instance at a size, hydrated: `path` is under its address. */
const open = async (path, width, height, more = {}) => {
  const context = await browser.newContext({ viewport: { width, height }, ...more });
  await context.addCookies(signed);
  const page = await context.newPage();
  const answer = await page.goto(`${instance.url}${path}`);
  await page.waitForFunction(() => document.querySelector("#__nuxt")?.__vue_app__?.$nuxt?.isHydrating === false);
  return { page, status: answer.status(), close: () => context.close() };
};

for (const [width, height] of [[390, 844], [768, 1024]]) {
  test(`at ${width} × ${height} the thread of a card has a height, its composer is on the screen and the course is folded (UX 32)`, EACH, async () => {
    const { page, close } = await open(`/cards/${ids.card}?vue=echange`, width, height);
    const box = (selector) => page.locator(selector).first().boundingBox();
    assert.ok((await box("[data-test=card-panel] .chat__scroll")).height >= 200);
    const foot = await box("[data-test=card-panel] .chat__footer textarea");
    assert.ok(foot.y >= 0 && foot.y + foot.height <= height, `the composer is at ${foot.y}, in a window of ${height}`);
    assert.equal(await page.locator("[data-test=card-course]").isVisible(), false);
    await page.locator("[data-test=card-course-fold]").click();
    assert.equal(await page.locator("[data-test=card-course]").isVisible(), true);
    assert.ok(await page.evaluate(() => document.documentElement.scrollHeight > innerHeight), "the page scrolls");
    await close();
  });
}

test("at 1440 × 900, the rail open, a long title and the header's words are not laid over each other, and the title keeps its pencil (UX 34)", EACH, async () => {
  const { page, close } = await open(`/cards/${ids.card}?vue=journal`, 1440, 900);
  assert.equal(await page.locator(".page[data-rail]:not([data-folded])").count(), 1, "the rail is open");
  const boxes = await page.evaluate(() => [...document.querySelectorAll(".card-title__text, .card-title__edit, .card-head__n, .card-head__type, .card-head__director, .page-head__actions > *")]
    .map((e) => ({ name: e.className, ...e.getBoundingClientRect().toJSON() })).filter((b) => b.width > 1 && b.height > 1));
  for (const [i, a] of boxes.entries()) for (const b of boxes.slice(i + 1)) assert.ok(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top || b.bottom <= a.top, `${a.name} is laid over ${b.name}`);
  for (const name of ["card-title__edit", "card-head__n"]) assert.ok(boxes.some((b) => b.name === name), `${name} is drawn`);
  await close();
});

test("the page of a type the card has no artifact of says so, and leads back to the card (UX 39)", EACH, async () => {
  const { page, close, status } = await open(`/cards/${ids.card}/artifacts/nope/1`, 1280, 800);
  assert.equal(status, 200);
  assert.match(await page.locator("[data-test=artifact-none]").innerText(), /Cette carte n'a pas d'artefact « nope »/);
  await page.locator("[data-test=artifact-none-back]").click();
  await page.waitForURL(new RegExp(`/cards/${ids.card}$`));
  await close();
});

test("at 1440 px each tab of a card's artifacts can be reached, and the versions of one are on its page (UX 41 49)", EACH, async () => {
  const { page, close } = await open(`/cards/${ids.card}/artifacts/framing/2`, 1440, 900);
  const hidden = await page.locator("[data-test=card-bar-tabs]").evaluate((strip) => {
    const box = strip.getBoundingClientRect();
    return [...strip.querySelectorAll("[role=tab]")].filter((t) => { const r = t.getBoundingClientRect(); return r.left < box.left - 1 || r.right > box.right + 1; }).map((t) => t.textContent.trim());
  });
  assert.deepEqual(hidden, []);
  await page.locator("[data-test=card-version-tab-1]").click();
  await page.waitForURL(/\/artifacts\/framing\/1$/);
  await close();
});

test("the server draws a card under its board and its title, at once (UX 58)", EACH, async () => {
  for (const path of [`/cards/${ids.card}`, `/cards/${ids.card}/artifacts/framing/1`]) {
    const html = await (await fetch(`${instance.url}${path}`, { headers: { cookie: signed.map((c) => `${c.name}=${c.value}`).join("; ") } })).text();
    const crumbs = html.match(/<nav[^>]*class="crumbs"[\s\S]*?<\/nav>/)[0].replace(/<[^>]*>/g, " ").replace(/\s+/g, " ");
    assert.match(crumbs, /Boutique .*Tunnel de commande/);
    assert.doesNotMatch(crumbs, /Observabilité/);
  }
});

for (const height of [900, 620]) {
  test(`at 1440 × ${height} the field of a capture is not under the bar docked at its foot (UX 44)`, EACH, async () => {
    const { page, close } = await open(`/cards/${ids.card}?vue=demo`, 1440, height);
    const field = page.locator("[data-test=card-feedback] textarea");
    await field.click();
    const seen = await field.evaluate((e) => { const r = e.getBoundingClientRect(); return [r.top + 4, r.bottom - 4].map((y) => document.elementFromPoint(r.left + r.width / 2, y)?.className ?? null); });
    const own = await field.evaluate((e) => e.className);
    assert.deepEqual(seen, [own, own]);
    await close();
  });
}
