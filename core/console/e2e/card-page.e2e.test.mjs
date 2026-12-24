// The card's page at the widths a Director reads it: what a layout alone can break, measured in a browser on a real card (the audit of the console, #1377).
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { chromium } from "playwright";
import { cardCase } from "./card-case.mjs";
import { launched } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 120_000 };
let instance, browser, ids, signed;

before(async () => {
  instance = await throwaway();
  ids = await cardCase(instance);
  browser = await launched(chromium);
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
  const boxes = await page.evaluate(() => [...document.querySelectorAll(".card-title__text, .card-title .base-rename__edit, .card-head__n, .card-head__type, .card-head__director, .page-head__actions > *")]
    .map((e) => ({ name: e.className, ...e.getBoundingClientRect().toJSON() })).filter((b) => b.width > 1 && b.height > 1));
  for (const [i, a] of boxes.entries()) for (const b of boxes.slice(i + 1)) assert.ok(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top || b.bottom <= a.top, `${a.name} is laid over ${b.name}`);
  for (const name of ["base-rename__edit", "card-head__n"]) assert.ok(boxes.some((b) => b.name === name), `${name} is drawn`);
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
    await page.locator("[data-test=capture-tile]").first().click();   // the captures open on their sheet
    await page.waitForFunction(() => { const shots = [...document.querySelectorAll("[data-test=card-shots] img")]; return shots.length && shots.every((i) => i.naturalWidth); });   // a picture pushes the field down when it comes
    const field = page.locator("[data-test=card-feedback] textarea");
    await field.click();
    const seen = await field.evaluate((e) => { const r = e.getBoundingClientRect(); return [r.top + 4, r.bottom - 4].map((y) => document.elementFromPoint(r.left + r.width / 2, y)?.className ?? null); });
    const own = await field.evaluate((e) => e.className);
    assert.deepEqual(seen, [own, own]);
    await close();
  });
}

test("at 1440 px a table of four columns shows its last one, past the measure of the prose; on a phone it fades at its edge until it is scrolled (UX 54)", EACH, async () => {
  const path = `/cards/${ids.card}/artifacts/handover/1`;
  const stays = ".source__table--md .md__table";   // the text is drawn once before its lines are read, and its table goes with it
  const wide = await open(path, 1440, 900);
  const measured = await wide.page.locator(stays).evaluate((t) => ({ over: t.scrollWidth - t.clientWidth, table: t.getBoundingClientRect().width, prose: document.querySelector(".md--page p").getBoundingClientRect().width }));
  assert.ok(measured.over <= 1 && measured.table > measured.prose, JSON.stringify(measured));
  assert.ok(await wide.page.getByRole("columnheader", { name: "Action principale" }).isVisible());
  await wide.close();
  const narrow = await open(path, 390, 844);
  const table = narrow.page.locator(stays);
  const fades = (to) => narrow.page.waitForFunction((at) => getComputedStyle(document.querySelector(".source__table--md .md__table")).getPropertyValue("--sk-fade") === at, to);   // how far it is scrolled is heard from the next frame on
  assert.ok(await table.evaluate((t) => t.scrollWidth > t.clientWidth + 1), "it overflows here");
  await fades("40px");
  await table.evaluate((t) => { t.scrollLeft = t.scrollWidth; });
  await fades("0px");
  await narrow.close();
});

test("on a phone an artifact takes the screen: 12 px of margin, a header that leaves with the scroll, and the hint of a finger (UX 59)", EACH, async () => {
  const { page, close } = await open(`/cards/${ids.card}/artifacts/framing/2`, 390, 844, { hasTouch: true, isMobile: true });
  const text = await page.locator(".source__table--md .md--page p").first().boundingBox();   // the text that stays, as above
  assert.deepEqual([Math.round(text.x), Math.round(390 - text.x - text.width)], [12, 12]);
  assert.equal(await page.locator("[data-test=source-hint-touch]").innerText(), "Touchez une ligne pour la commenter");
  await page.evaluate(() => scrollTo(0, 600));
  await page.waitForFunction(() => scrollY > 500);
  const head = await page.evaluate(() => Math.max(...[...document.querySelectorAll("header, .page-head")].map((e) => e.getBoundingClientRect()).filter((r) => r.height && r.top < 1 + 52 && r.bottom > 0 && r.bottom < innerHeight).map((r) => r.bottom), 0));
  assert.ok(head <= 844 / 4, `the header holds ${head} px of 844`);
  await page.locator(".md--page p").nth(3).tap();
  await page.locator("[data-test=source-composer]").waitFor();   // a tap opens the field, as the hint says
  await close();
});

test("a sub-card names the card it was cut from, in its header and in its trail (UX 47)", EACH, async () => {
  const cut = instance.debussy("card", "split", "--id", ids.asking, "--title", "Blocage du compte", "--title", "Message au client", "--json");
  assert.equal(cut.status, 0, cut.stderr);
  const [sub] = JSON.parse(cut.stdout);
  const { page, close } = await open(`/cards/${sub.id}`, 1440, 900);
  const mother = page.locator("[data-test=card-mother]");
  assert.equal(await mother.innerText(), `Sous-carte de n° ${ids.asking}`);
  assert.equal(await mother.getAttribute("href"), `/cards/${ids.asking}`);
  assert.match(await page.locator("nav.crumbs").innerText(), /Limite de tentatives/);
  await close();
});
