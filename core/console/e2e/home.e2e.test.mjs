// The Home holds from 375 to 2560 px: one page, resized; what is checked are relations between boxes, never pixels of text. The case is `home-case.mjs`, shared with the demo.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium, webkit } from "playwright";
import { onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";
import { homeCase, threadsCase } from "./home-case.mjs";

const WIDTHS = [[2560, 1000], [1920, 1000], [1280, 900], [1024, 900], [390, 844], [375, 812]];
const PANELS = ["[data-test=home-band]", "[data-test=home-threads]", "[data-test=home-boards]", ".home-group"];

let instance, browser, context, page, made;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);
before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });   // the first `debussy start` builds the console
  browser = await chromium.launch();
  context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await instance.signIn(context);
  made = await homeCase(instance, context);
  page = await context.newPage();
  await page.goto(`${instance.url}/`);
}, { timeout: 900_000 });
after(stopAll);

async function settle(width, height) {
  await page.setViewportSize({ width, height });
  await page.locator("[data-test=home-band]:not([aria-busy])").waitFor();
  await page.locator(`[data-test=home-board-${made.work}-failed]`).waitFor();
  await page.locator("[data-test=home-threads] [data-test=thread-step]").first().waitFor();
  if (width > 900) assert.equal(await page.locator(".shell[data-collapsed]").count(), 0, "the sidebar is folded: the column measured is not the one of the contract");
}

// The boxes that go past the right edge of `selector`, named by their classes; one clipped by an ancestor that holds in the panel (an ellipsis) does not count.
const past = (selector) => page.evaluate((sel) => {
  const named = (e) => `${e.tagName.toLowerCase()}${e.className && typeof e.className === "string" ? `.${e.className.trim().split(/\s+/).join(".")}` : ""}`;
  return [...document.querySelectorAll(sel)].flatMap((panel) => {
    const edge = panel.getBoundingClientRect().right + 0.5;
    return [...panel.querySelectorAll("*")].filter((e) => {
      const r = e.getBoundingClientRect();
      const style = getComputedStyle(e);
      if (!r.width || !r.height || r.right <= edge || style.display === "none" || style.visibility === "hidden" || e.closest(".sr-only")) return false;
      for (let a = e.parentElement; a && a !== panel.parentElement; a = a.parentElement) {
        if (getComputedStyle(a).overflowX !== "visible" && a.getBoundingClientRect().right <= edge) return false;
      }
      return true;
    }).map((e) => `${named(e)} in ${named(panel)}`);
  });
}, selector);

const rects = (selectors, within) => page.evaluate(([sels, root]) => {
  const rootEl = root ? document.querySelector(root) : document;
  return sels.map((s) => { const e = rootEl.querySelector(s); const r = e?.getBoundingClientRect(); return r ? { left: r.left, right: r.right, top: r.top, bottom: r.bottom } : null; });
}, [selectors, within]);

for (const [width, height] of WIDTHS) {
  test(`at ${width} px the Home holds: no side scroll, nothing past its panel, « + Demande » never alone`, { timeout: 120_000 }, async () => {
    await settle(width, height);
    const scroll = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }));
    assert.ok(scroll.scroll <= scroll.client, `the page scrolls sideways: ${scroll.scroll} > ${scroll.client}`);
    for (const panel of PANELS) assert.deepEqual(await past(panel), [], `boxes past the right edge of ${panel}`);
    const alone = await page.evaluate(() => {   // criterion 6: « + Demande » shares a row of the band with another box (the counters' wrapper is a `contents`)
      const demand = document.querySelector("[data-test=home-demand]");
      const boxes = (parent) => [...parent.children].flatMap((c) => (getComputedStyle(c).display === "contents" ? boxes(c) : [c]));
      const mine = demand.getBoundingClientRect();
      if (!mine.width || !demand.children.length) return "« + Demande » is not drawn";
      const share = boxes(document.querySelector("[data-test=home-band]")).filter((c) => c !== demand).some((c) => {
        const r = c.getBoundingClientRect();
        return r.width > 0 && Math.min(r.bottom, mine.bottom) - Math.max(r.top, mine.top) > 2;
      });
      return share ? "" : "« + Demande » is alone on its row";
    });
    assert.equal(alone, "");
  });
}

for (const width of [1920, 2560]) {
  test(`at ${width} px the Home reaches the right edge of the page head`, { timeout: 120_000 }, async () => {
    await settle(width, 1000);
    const [home, head] = await rects([".home", ".page-head"]);
    assert.ok(Math.abs(home.right - head.right) <= 1, `the Home ends at ${home.right}, the head at ${head.right}`);
  });
}

test("at 1280 px every line of board holds its figures", { timeout: 120_000 }, async () => {
  await settle(1280, 900);
  for (const mark of ["paused", "hand", "running", "queued", "failed", "delivered"]) await page.locator(`[data-test=home-board-${made.work}-${mark}]`).waitFor();
  const lines = await page.evaluate(() => [...document.querySelectorAll("[data-test=home-boards] .home-board__line")].map((line) => {
    const box = line.getBoundingClientRect();
    const stats = line.querySelector(".home-board__stats");
    return {
      outside: [...stats.querySelectorAll("[data-test]")].filter((m) => { const r = m.getBoundingClientRect(); return r.left < box.left - 0.5 || r.right > box.right + 0.5; }).map((m) => m.dataset.test),
      clipped: stats.scrollWidth > stats.clientWidth,
    };
  }));
  assert.ok(lines.length > 0);
  for (const l of lines) { assert.deepEqual(l.outside, [], "marks outside their line"); assert.equal(l.clipped, false, "figures cut by their box"); }
});

for (const width of [1024, 390, 375]) {
  test(`at ${width} px a thread reads on its rows: stage, place and age apart, the menu on the title's row`, { timeout: 120_000 }, async () => {
    await settle(width, width === 1024 ? 900 : 844);
    const rows = await page.evaluate(() => [...document.querySelectorAll("[data-test=home-threads] [data-test=thread]")].map((row) => {
      const box = (t) => { const r = row.querySelector(`[data-test=${t}]`)?.getBoundingClientRect(); return r ? { left: r.left, right: r.right, top: r.top, bottom: r.bottom } : null; };
      return { title: row.querySelector("[data-test=thread-open]")?.textContent?.trim(), step: box("thread-step"), place: box("thread-place"), age: box("thread-age"), menu: box("thread-menu"), open: box("thread-open") };
    }));
    const both = rows.filter((r) => r.step && r.place);
    assert.ok(both.length >= 2, `threads with a stage and a place: ${both.length}`);
    const meet = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5;
    for (const r of both) {
      for (const [x, y] of [["step", "place"], ["step", "age"], ["place", "age"]]) if (r[x] && r[y]) assert.ok(!meet(r[x], r[y]), `${x} and ${y} overlap on « ${r.title} »`);
      assert.ok(r.menu && Math.min(r.menu.bottom, r.open.bottom) - Math.max(r.menu.top, r.open.top) > 0, `the menu is not on the row of « ${r.title} »`);
    }
  });
}

test("423:C1 423:C2 423:C3 423:C5 the panel steps through the list as it was opened: 1 / 3, next, a reply leaves the order alone, and a draft is found again", { timeout: 180_000 }, async () => {
  const mine = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await instance.signIn(mine);
    const { titles, replied } = await threadsCase(mine);
    const tab = await mine.newPage();
    await tab.goto(`${instance.url}/`);
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^À toi/ }).click();
    const panel = tab.locator("[role=dialog]:not([data-test=rail-peek])");
    const at = panel.locator("[data-test=pile-at]");
    const title = panel.locator("[data-test=thread-title]");
    await tab.locator("[data-test=thread]", { hasText: titles[0] }).locator("[data-test=thread-open]").click();
    await title.waitFor();
    assert.equal((await at.innerText()).replace(/\s+/g, ""), "1/3");
    assert.equal(await panel.locator("[data-act=pile-prev]").isDisabled(), true, "nothing before the first");
    await panel.locator("[data-test=panel-reply]").fill("Brouillon du premier");
    await panel.locator("[data-act=pile-next]").click();
    await panel.locator(`[data-test=thread-title]:text("${titles[1]}")`).waitFor();
    assert.equal((await at.innerText()).replace(/\s+/g, ""), "2/3");
    assert.equal(await panel.locator("[data-test=panel-reply]").inputValue(), "", "the draft stayed with its thread");
    await panel.locator("[data-act=pile-prev]").click();
    await panel.locator(`[data-test=thread-title]:text("${titles[0]}")`).waitFor();
    assert.equal(await panel.locator("[data-test=panel-reply]").inputValue(), "Brouillon du premier");
    const sent = tab.waitForResponse((r) => r.url().includes("/messages") && r.request().method() === "POST");   // listened for first: the answer is stubbed, it comes at once
    await panel.locator("[data-test=panel-reply]").press("Control+Enter");   // the reply sends it back to work: the list below reorders, the suite does not
    await sent;
    await tab.locator("[data-test=thread][data-state=agent]", { hasText: titles[0] }).waitFor();   // it works now, and the list behind holds its place: first still
    assert.deepEqual(await tab.locator("[data-test=home-threads] [data-test=thread]").evaluateAll((rows) => rows.map((r) => r.getAttribute("data-state"))), ["agent", "director", "director"], "the list behind did not move");
    assert.deepEqual(replied, ["a"]);
    await panel.locator("[data-act=pile-next]").click();
    await panel.locator(`[data-test=thread-title]:text("${titles[1]}")`).waitFor();
    assert.equal((await at.innerText()).replace(/\s+/g, ""), "2/3", "the suite kept its order");
    await panel.locator("[data-act=pile-next]").click();
    await panel.locator(`[data-test=thread-title]:text("${titles[2]}")`).waitFor();
    assert.equal(await panel.locator("[data-act=pile-next]").isDisabled(), true, "nothing after the last");
  } finally { await mine.close(); }
});

test("423:C6 j and k step the panel outside the reply field; in the field, j is written", { timeout: 180_000 }, async () => {
  const mine = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await instance.signIn(mine);
    const { titles } = await threadsCase(mine);
    const tab = await mine.newPage();
    await tab.goto(`${instance.url}/`);
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^À toi/ }).click();
    const panel = tab.locator("[role=dialog]:not([data-test=rail-peek])");
    const at = panel.locator("[data-test=pile-at]");
    await tab.locator("[data-test=thread]", { hasText: titles[0] }).locator("[data-test=thread-open]").click();
    await panel.locator("[data-test=thread-title]").waitFor();
    const reply = panel.locator("[data-test=panel-reply]");
    await reply.fill("");
    await reply.press("j");   // in the field, j is a letter: the thread stays
    assert.equal(await reply.inputValue(), "j");
    assert.equal((await at.innerText()).replace(/\s+/g, ""), "1/3");
    await panel.locator("[data-test=thread-title]").click();
    await tab.keyboard.press("j");
    await panel.locator(`[data-test=thread-title]:text("${titles[1]}")`).waitFor();
    assert.equal((await at.innerText()).replace(/\s+/g, ""), "2/3");
    await tab.keyboard.press("k");
    await panel.locator(`[data-test=thread-title]:text("${titles[0]}")`).waitFor();
    assert.equal(await reply.inputValue(), "j", "the draft stayed with its thread");
  } finally { await mine.close(); }
});

test("423:C4 423:C8 closing from the panel shows the next thread, « 2 / 2 »; closing the last leads to the end of the pile, then back and home", { timeout: 180_000 }, async () => {
  const mine = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await instance.signIn(mine);
    const { titles, closed } = await threadsCase(mine);
    const tab = await mine.newPage();
    await tab.goto(`${instance.url}/`);
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^À toi/ }).click();
    const panel = tab.locator("[role=dialog]:not([data-test=rail-peek])");
    const at = panel.locator("[data-test=pile-at]");
    await tab.locator("[data-test=thread]", { hasText: titles[0] }).locator("[data-test=thread-open]").click();
    await panel.locator("[data-act=pile-next]").click();
    await panel.locator(`[data-test=thread-title]:text("${titles[1]}")`).waitFor();
    await panel.locator("[data-act=close-done]").click();
    await panel.locator(`[data-test=thread-title]:text("${titles[2]}")`).waitFor();
    assert.equal((await at.innerText()).replace(/\s+/g, ""), "2/2", "the closed thread left the count");
    assert.deepEqual(closed, [{ key: "b", outcome: "done" }]);
    await panel.locator("[data-act=close-dropped]").click();
    await panel.locator("[data-test=pile-end]").waitFor();
    assert.equal(await panel.locator("[data-test=pile-end-title]").innerText(), "Fin de la liste", "one thread was left behind");
    assert.deepEqual(closed.map((c) => c.outcome), ["done", "dropped"]);
    await panel.locator("[data-act=pile-back]").click();
    await panel.locator(`[data-test=thread-title]:text("${titles[0]}")`).waitFor();
    assert.equal((await at.innerText()).replace(/\s+/g, ""), "1/1");
    await panel.locator("[data-act=close-done]").click();
    assert.equal(await panel.locator("[data-test=pile-end-title]").innerText(), "Plus rien dans cette liste");
    await panel.locator("[data-act=pile-home]").click();
    await panel.waitFor({ state: "detached" });
  } finally { await mine.close(); }
});

// Toasts leave on their own (card 633): the pause a toast takes under the mouse or the focus must be lifted, in Chromium and in WebKit, Safari's engine.
const TOASTS = "ol[data-slot=viewport] > li";

async function onToasts(engine, path, run) {
  const other = engine === webkit ? await webkit.launch() : null;
  const mine = await (other ?? browser).newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await instance.signIn(mine);
    const made = await threadsCase(mine);
    const tab = await mine.newPage();
    await tab.goto(`${instance.url}${path}`);
    await tab.waitForFunction(() => document.querySelector("#__nuxt")?.__vue_app__?.config.globalProperties.$nuxt?.isHydrating === false);   // a click before would be lost
    const toasts = tab.locator(TOASTS);
    const away = () => tab.mouse.move(20, 600);
    const gone = () => toasts.first().waitFor({ state: "detached", timeout: 12_000 });   // a toast lives 5 s
    const copy = () => tab.locator("[data-test=copy-id]").first().click();
    await run({ tab, toasts, away, gone, copy, ...made });
  } finally { await mine.close(); await other?.close(); }
}
const AGENT = "/agents/instance-steward";   // a page with an id to copy, drawn from the instance's own data

test("633:C1 Escape with the mouse on a toast: the next one still leaves on its own (Chromium)", { timeout: 180_000 }, () => onToasts(chromium, AGENT, async ({ tab, toasts, away, gone, copy }) => {
  await copy();
  await toasts.first().hover();
  await tab.keyboard.press("Escape");
  await tab.waitForTimeout(600);   // the time to leave, if it leaves: since Reka UI 2.12 Escape closes the focused toast alone
  await copy();
  await away();
  await toasts.last().locator("[data-slot=progress]").waitFor();
  await toasts.nth(1).waitFor({ state: "detached" });   // 633:C6 the second copy took the first one's place
  await gone();
}));

test("633:C1 a toast closed by its ×: the next one still leaves on its own (WebKit)", { timeout: 180_000 }, () => onToasts(webkit, AGENT, async ({ toasts, away, gone, copy }) => {
  await copy();
  await toasts.first().locator("[data-slot=close]").click();
  await gone();
  await copy();
  await away();
  await toasts.first().locator("[data-slot=progress]").waitFor();
  await gone();
}));

for (const [name, engine] of [["WebKit", webkit], ["Chromium", chromium]]) {
  test(`633:C2 two replies, one toast closed by its ×, the mouse out at once: the other leaves on its own (${name})`, { timeout: 180_000 }, () => onToasts(engine, "/", async ({ tab, toasts, away, gone, titles, replied }) => {
    for (const [at, title] of [titles[1], titles[2]].entries()) {   // in the rows of the list, not the panel: its modal takes the focus back
      const field = tab.locator("[data-test=thread]", { hasText: title }).locator("[data-test=thread-reply]");
      await field.fill("Bien reçu");
      await field.press("Control+Enter");
      await toasts.nth(at).waitFor();   // one reply at a time: the field is busy until it is said
    }
    assert.deepEqual(replied, ["b", "c"]);
    await toasts.first().locator("[data-slot=close]").click();
    await away();
    await gone();
  }));
}

test("633:C3 a toast under the mouse stays past its time, and leaves once the mouse is out", { timeout: 180_000 }, () => onToasts(chromium, AGENT, async ({ tab, toasts, away, gone, copy }) => {
  await copy();
  await toasts.first().hover();
  await tab.waitForTimeout(6500);
  assert.equal(await toasts.count(), 1, "the hover holds it");
  await away();
  await gone();
}));

test("633:C3 a click on a toast's text does not hold it: it leaves once the mouse is out", { timeout: 180_000 }, () => onToasts(chromium, AGENT, async ({ toasts, away, gone, copy }) => {
  await copy();
  await toasts.first().locator("[data-slot=title]").click();
  await away();
  await gone();
}));
