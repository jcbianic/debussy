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
  await page.goto(`${instance.url}${path}`);
  await page.waitForFunction(() => document.querySelector("#__nuxt")?.__vue_app__?.$nuxt?.isHydrating === false);
  return { page, close: () => context.close() };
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
