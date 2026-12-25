// The Home holds from 375 to 2560 px: one page, resized; what is checked are relations between boxes, never pixels of text. The case is `home-case.mjs`.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium, webkit } from "playwright";
import { launched, onKilled } from "./env.mjs";
import { consoleOf, drawsHome, gatewayBehind, throwaway } from "./instance.mjs";
import { homeCase, threadsCase } from "./home-case.mjs";

const WIDTHS = [[2560, 1000], [1920, 1000], [1280, 900], [1024, 900], [390, 844], [375, 812]];
const PANELS = ["[data-test=home-band]", "[data-test=home-threads]", "[data-test=home-boards]", ".home-group"];

let instance, front, own, browser, context, page, made;
const stopAll = async () => {
  await context?.unrouteAll({ behavior: "ignoreErrors" });   // a read still in one of the case's routes would fail the file once its tests are over
  await browser?.close();
  own?.stop();
  front?.stop();
  await instance?.stop();
};
onKilled(stopAll);
before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });   // the first `debussy start` builds the console
  front = await gatewayBehind(instance.gatewayUrl);
  own = await consoleOf(front.url, process.env.E2E_CORE || undefined);
  browser = await launched(chromium);
  context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await instance.signIn(context);
  made = await homeCase(instance, front.forced);
  await drawsHome(own.url, (await context.cookies()).map((c) => `${c.name}=${c.value}`).join("; "));   // each visit below is of a warm console
  page = await context.newPage();
  await page.goto(`${own.url}/`);
}, { timeout: 900_000 });
after(stopAll);

async function settle(width, height) {
  await page.setViewportSize({ width, height });
  await page.locator("[data-test=home-band]:not([aria-busy])").waitFor();
  await page.locator(`[data-test=home-board-${made.work}-failed]`).waitFor();
  await page.locator("[data-test=home-threads] [data-test=thread-step]").first().waitFor();
  if (width > 900) assert.equal(await page.locator(".shell[data-slim]").count(), 0, "the sidebar is folded: the column measured is not the one of the contract");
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

// Under « À vous » three conversations of the case, the pointer free to leave the list.
async function threeToClose(run) {
  const mine = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await instance.signIn(mine);
    const made = await threadsCase(mine, front.forced);
    const tab = await mine.newPage();
    await tab.goto(own.url);
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^À vous/ }).click();
    const row = (title) => tab.locator("[data-test=home-threads] [data-test=thread]", { hasText: title });
    await row(made.titles[0]).waitFor();
    const drawn = () => tab.locator("[data-test=home-threads] [data-test=thread]").evaluateAll((rows) => rows.map((r) => r.getAttribute("data-key")));
    await run({ ...made, tab, row, drawn });
  } finally { await mine.close(); }
}

test("631:C6 ✓ on a row greys it in place with its outcome; it leaves once the pointer is out of the list, and is found under « Clos »", { timeout: 180_000 }, async () => {
  await threeToClose(async ({ tab, row, drawn, titles, closed }) => {
    const before = await drawn();
    await row(titles[1]).locator("[data-act=close-done]").click();
    // Read at once: a row closed stays 3 s after the pointer's last move, no more.
    const greyed = await (await tab.waitForFunction(() => {
      const rows = [...document.querySelectorAll("[data-test=home-threads] [data-test=thread]")], closed = rows.find((r) => r.matches("[data-trace]"));
      const outcome = closed?.querySelector("[data-test=thread-outcome]")?.innerText;
      return outcome && { keys: rows.map((r) => r.getAttribute("data-key")), key: closed.getAttribute("data-key"), outcome };
    })).jsonValue();
    assert.deepEqual(greyed, { keys: before, key: "b", outcome: "fait" }, "nothing moved under the pointer");
    assert.deepEqual(closed, [{ key: "b", outcome: "done" }]);
    await tab.mouse.move(5, 5);
    await row(titles[1]).waitFor({ state: "detached" });
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^Clos/ }).click();
    await row(titles[1]).waitFor();
  });
});

test("631:C8 a double-click on ✕ closes one conversation and opens none", { timeout: 180_000 }, async () => {
  await threeToClose(async ({ tab, row, titles, closed }) => {
    await row(titles[0]).locator("[data-act=close-dropped]").dblclick();
    await row(titles[0]).and(tab.locator("[data-trace]")).waitFor();
    assert.deepEqual(closed, [{ key: "a", outcome: "dropped" }]);
    assert.equal(await tab.locator("[data-test=home-read]").count(), 0, "no reading");
  });
});

// The reading beside the list, on the three conversations of the case.
async function reading(run, hands) {
  const mine = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  try {
    await instance.signIn(mine);
    const made = await threadsCase(mine, front.forced, hands);
    const tab = await mine.newPage();
    await tab.goto(own.url);
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: hands ? /^Tout/ : /^À vous/ }).click();
    const row = (title) => tab.locator("[data-test=home-threads] [data-test=thread]", { hasText: title });
    const read = tab.locator("[data-test=home-read]");
    const title = (t) => read.locator(`[data-test=thread-title]:text("${t}")`);
    const at = async () => (await read.locator("[data-test=pile-at]").innerText()).replace(/\s+/g, "");
    await row(made.titles[0]).waitFor();
    // An opening goes on once its title shows: a frame later the page scrolls to keep the row in place, which folds the header (.18 s), and all under it slides.
    // A click begun then scrolls back to the head, the header unfolds, and the button leaves from under the pointer between the press and the release: no click.
    // The header folds when an observer tells the page its sentinel is gone: one of the test's own, made after the scroll, is told after it.
    const atRest = async () => {
      await tab.evaluate(() => new Promise((told) => requestAnimationFrame(() => new IntersectionObserver((_, o) => { o.disconnect(); told(); }).observe(document.querySelector(".page__sentinel")))));
      await tab.evaluate(() => Promise.all(document.querySelector(".page-head").getAnimations().map((a) => a.finished.catch(() => undefined))));
    };
    const open = async (i) => {
      await row(made.titles[i]).locator("[data-test=thread-open]").click();
      await title(made.titles[i]).waitFor();
      await read.locator("[data-test=thread-reading]").waitFor({ state: "detached" });   // the exchange read, the region draws its field again
      await atRest();
    };
    await run({ ...made, tab, row, read, title, at, atRest, open });
  } finally { await mine.close(); }
}

test("631:C4 at 1440 px the list and the reading stand side by side, the field is in sight and the row clicked stays under the pointer", { timeout: 180_000 }, async () => {
  await reading(async ({ tab, row, read, titles, open }) => {
    const before = (await row(titles[1]).boundingBox()).y;
    await open(1);
    const [list, pane, field] = await Promise.all([tab.locator("[data-test=home-threads]").boundingBox(), read.boundingBox(), read.locator("[data-test=read-reply]").boundingBox()]);
    assert.ok(list.x + list.width <= pane.x, "side by side");
    assert.ok(list.width >= 289 && list.width <= 461, `the list is ${list.width} wide`);
    assert.ok(field.y + field.height <= 900, `the field ends at ${field.y + field.height}`);
    await read.locator("[data-test=read-reply]").waitFor();
    // the list is put back a frame after the reading is drawn
    await tab.waitForFunction(([key, y]) => Math.abs(document.querySelector(`[data-test=home-threads] [data-key="${key}"]`).getBoundingClientRect().top - y) <= 2, ["b", before]);
    assert.equal(await row(titles[1]).getAttribute("aria-current"), "true");
    await open(2);   // the list stays clickable
  });
});

test("631:C5 next and j go to the conversation drawn just after; on the last, next is inactive; in the field j is a letter", { timeout: 180_000 }, async () => {
  await reading(async ({ tab, read, titles, title, at, open }) => {
    await open(0);
    assert.equal(await at(), "1/3");
    await read.locator("[data-act=pile-next]").click();
    await title(titles[1]).waitFor();
    const reply = read.locator("[data-test=read-reply]");
    await reply.press("j");
    assert.equal(await reply.inputValue(), "j");
    assert.equal(await at(), "2/3");
    await read.locator("[data-test=thread-title]").click();
    await tab.keyboard.press("j");
    await title(titles[2]).waitFor();
    assert.equal(await read.locator("[data-act=pile-next]").isDisabled(), true);
    assert.equal(await tab.locator("[data-test=pile-end]").count(), 0);
    await tab.keyboard.press("k");
    await title(titles[1]).waitFor();
  });
});

test("631:C7 « Terminer » in the reading shows the next conversation; the last stays with its outcome, and « Relire » goes back", { timeout: 180_000 }, async () => {
  await reading(async ({ tab, read, titles, title, open, closed }) => {
    await open(1);
    await tab.waitForTimeout(600);   // a closing within 600 ms of an opening, or of another closing, is taken for the second click of a double-click
    await read.locator("[data-act=close-done]").click();
    await title(titles[2]).waitFor();
    assert.match(await read.locator("[data-test=read-last]").innerText(), /fait/);
    await tab.waitForTimeout(600);
    await read.locator("[data-act=close-dropped]").click();
    await read.locator("[data-test=read-state]", { hasText: "abandonné" }).waitFor();
    await title(titles[2]).waitFor();
    assert.equal(await read.locator("[data-act=pile-next]").isDisabled(), true);
    assert.deepEqual(closed, [{ key: "b", outcome: "done" }, { key: "c", outcome: "dropped" }]);
  });
});

test("631:C8 a double-click on « Terminer » in the reading closes one conversation", { timeout: 180_000 }, async () => {
  await reading(async ({ tab, read, titles, title, open, closed }) => {
    await open(0);
    await tab.waitForTimeout(600);
    await read.locator("[data-act=close-done]").dblclick();
    await title(titles[1]).waitFor();
    assert.deepEqual(closed, [{ key: "a", outcome: "done" }]);
  });
});

test("a double-click on a conversation opens it and closes none, though the page slides and puts « Terminer » under the pointer", { timeout: 180_000 }, async () => {
  await reading(async ({ tab, row, read, titles, title, atRest, open, closed }) => {
    // Where the first conversation's ✓ comes, once it is read; then the page anew, at its top: a reload would come back to where it was read, its header folded already.
    await open(0);
    const done = await row(titles[0]).locator("[data-act=close-done]").boundingBox();
    await tab.goto(own.url);
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^À vous/ }).click();
    const name = await row(titles[0]).locator("[data-test=thread-open]").boundingBox();
    const [x, y] = [done.x + done.width / 2, name.y + name.height / 2];
    const under = () => tab.evaluate(([x, y]) => { const b = document.elementFromPoint(x, y)?.closest("button"); return b?.dataset.act ?? b?.dataset.test; }, [x, y]);
    assert.equal(await under(), "thread-open");
    await tab.clock.setFixedTime(new Date());   // the two clicks are one double-click, however long the machine takes between them
    await tab.mouse.click(x, y);
    await title(titles[0]).waitFor();
    await atRest();
    assert.equal(await under(), "close-done", "the page slid: without that, the second click proves nothing");
    await tab.mouse.click(x, y);
    await tab.clock.setFixedTime(new Date(Date.now() + 60_000));
    await read.locator("[data-act=close-dropped]").click();
    await title(titles[1]).waitFor();
    assert.deepEqual(closed, [{ key: "a", outcome: "dropped" }], "closed by the button pressed for it, not by the second click");
  });
});

test("a double-click on « Fil suivant » closes nothing, though the page slides to show the next row and puts « Abandonner » under the pointer", { timeout: 180_000 }, async () => {
  await reading(async ({ tab, row, read, titles, title, atRest, open, closed }) => {
    await open(0);
    await tab.waitForTimeout(600);   // the opening's own 600 ms are over
    const [next, drop] = await Promise.all([read.locator("[data-act=pile-next]").boundingBox(), read.locator("[data-act=close-dropped]").boundingBox()]);
    const [x, y] = [next.x + next.width / 2, next.y + next.height / 2];
    // The window's foot cuts the next row by what lies between the two buttons: the page scrolls that far to show it whole.
    const second = await row(titles[1]).boundingBox();
    await tab.setViewportSize({ width: 1440, height: Math.round(second.y + second.height - (drop.y + drop.height / 2 - y)) });
    await atRest();
    const under = () => tab.evaluate(([x, y]) => document.elementFromPoint(x, y)?.closest("button")?.dataset.act, [x, y]);
    assert.equal(await under(), "pile-next");
    await tab.clock.setFixedTime(new Date());
    await tab.mouse.click(x, y);
    await title(titles[1]).waitFor();
    await atRest();
    assert.equal(await under(), "close-dropped", "the page slid: without that, the second click proves nothing");
    await tab.mouse.click(x, y);
    await tab.clock.setFixedTime(new Date(Date.now() + 60_000));
    await read.locator("[data-act=close-done]").click();
    await title(titles[2]).waitFor();
    assert.deepEqual(closed, [{ key: "b", outcome: "done" }], "closed by the button pressed for it, not by the second click");
  });
});

test("631:C11 one draft for the row and the reading, found again after a detour", { timeout: 180_000 }, async () => {
  await reading(async ({ row, read, titles, title, open }) => {
    await row(titles[0]).locator("textarea").fill("Commencé sur la ligne");
    await open(0);
    const reply = read.locator("[data-test=read-reply]");
    assert.equal(await reply.inputValue(), "Commencé sur la ligne");
    assert.equal(await row(titles[0]).locator("textarea").isVisible(), false, "the row's field folds");
    await reply.fill("Fini dans la lecture");
    await read.locator("[data-act=pile-next]").click();
    await title(titles[1]).waitFor();
    assert.equal(await reply.inputValue(), "");
    await read.locator("[data-act=pile-prev]").click();
    await title(titles[0]).waitFor();
    assert.equal(await reply.inputValue(), "Fini dans la lecture");
    await read.locator("[data-test=thread-hide]").click();
    assert.equal(await row(titles[0]).locator("textarea").inputValue(), "Fini dans la lecture");
  });
});

// Toasts leave on their own (card 633): the pause a toast takes under the mouse or the focus must be lifted, in Chromium and in WebKit, Safari's engine.
const TOASTS = "ol[data-slot=viewport] > li";

async function onToasts(engine, path, run) {
  const other = engine === webkit ? await launched(webkit) : null;
  const mine = await (other ?? browser).newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await instance.signIn(mine);
    const made = await threadsCase(mine, front.forced);
    const tab = await mine.newPage();
    await tab.goto(`${own.url}${path}`);
    const toasts = tab.locator(TOASTS);
    const away = () => tab.mouse.move(20, 600);
    const gone = () => toasts.first().waitFor({ state: "detached" });   // a toast lives 5 s, 10 s for a warning (a reply held)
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
  test(`633:C2 two replies, one toast closed by its ×, the mouse out at once: the other leaves on its own (${name})`, { timeout: 180_000 }, () => onToasts(engine, "/", async ({ tab, toasts, away, gone, titles }) => {
    const replied = [];   // held, not delivered: a reply that goes through says so on its row, with no toast (card 631)
    await tab.route(/\/api\/sessions\/s-[abc]\/messages$/, (route) => { replied.push(route.request().url().split("/").at(-2).slice(2)); return route.fulfill({ json: { outcome: "held", why: "la file est en pause" } }); });
    for (const [at, title] of [titles[1], titles[2]].entries()) {   // in the rows of the list, one after the other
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
// Whether a finger at the middle of each edge of the 44 px square around `el` reaches it, and no other control.
const reached = (el) => el.evaluate((node) => {
  node.scrollIntoView({ block: "center" });
  const box = node.getBoundingClientRect();
  const [x, y] = [box.left + box.width / 2, box.top + box.height / 2];
  const missed = [[-21, 0], [21, 0], [0, -21], [0, 21]].filter(([dx, dy]) => document.elementFromPoint(x + dx, y + dy)?.closest("button, a") !== node);
  return missed.length ? `${node.getAttribute("data-act") || node.getAttribute("data-test") || node.getAttribute("type")} ${Math.round(box.width)}x${Math.round(box.height)} missed at ${JSON.stringify(missed)}` : "";
});

test("631:C15 at 390 px the reading takes the list's place, « ← » gives it back at the same height, nothing scrolls sideways and each button offers 44 px", { timeout: 180_000 }, async () => {
  const mine = await browser.newContext({ viewport: { width: 390, height: 600 }, hasTouch: true });
  try {
    await instance.signIn(mine);
    const { titles } = await threadsCase(mine, front.forced, { b: "failed" });
    // A card that asks a question, for the buttons only its row has.
    const asked = { id: 900, board: "brd631", board_name: "Paiement", title: "Carte à question" };
    const line = { id: 1, actor: "agent:ag1", at: new Date().toISOString(), kind: "question", label: "Question", text: "Lequel ?", answerable: [{ id: "answer", label: "Réponse", answers: "question", by: "director" }] };
    front.forced["/cards/awaiting"] = () => ({ cards: [{ card: asked, since: line.at, word: "asks", waiting: [line] }] });
    const tab = await mine.newPage();
    await tab.goto(own.url);
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^À vous/ }).click();
    const row = tab.locator("[data-test=home-threads] [data-test=thread]", { hasText: titles[2] });
    const read = tab.locator("[data-test=home-read]");
    await row.waitFor();
    for (const button of ["[data-act=close-done]", "[data-act=close-dropped]", "[data-test=thread-menu]", "[data-test=composer] button[type=submit]", "[data-test=reword]"]) assert.equal(await reached(row.locator(button)), "");
    await row.evaluate((node) => node.scrollIntoView({ block: "center" }));
    // The height to come back to is the one at the click: the driver may scroll before it.
    await tab.evaluate(() => document.addEventListener("click", () => { window.__was = window.scrollY; }, { capture: true, once: true }));
    await row.locator("[data-test=thread-open]").click();
    const was = await tab.evaluate(() => window.__was);
    assert.ok(was > 0, "the list is scrolled, or the height proves nothing");
    await read.locator("[data-test=read-reply]").waitFor();
    for (const gone of ["[data-test=home-threads]", ".band", ".home__side", ".page-head", ".card-fab"]) assert.equal(await tab.locator(gone).first().isVisible(), false, gone);
    await tab.waitForFunction(() => document.activeElement?.matches("[data-test=thread-title]")).catch(async () => assert.fail(`no focus on the title: ${await tab.evaluate(() => document.activeElement?.outerHTML.slice(0, 200))}`));
    await read.locator("[data-test=thread-reading]").waitFor({ state: "detached" });
    await tab.waitForTimeout(500);   // the exchange read, the region draws its field again
    await tab.screenshot({ path: "/tmp/t631-390-read.png" });
    const [bar, pane, field] = await Promise.all([tab.locator(".topbar").boundingBox(), read.boundingBox(), read.locator("[data-test=read-reply]").boundingBox()]);
    assert.ok(pane.y >= bar.y + bar.height - 1 && field.y + field.height <= 600, `under the bar: ${pane.y}, the field ends at ${field.y + field.height}`);
    assert.equal(await tab.evaluate(() => document.documentElement.scrollWidth), 390);
    for (const button of ["[data-test=read-back]", "[data-act=pile-prev]", "[data-act=close-done]", "[data-act=close-dropped]", "[data-test=composer] button[type=submit]", "[data-test=reword]"]) assert.equal(await reached(read.locator(button)), "");
    await read.locator("[data-test=read-back]").click();
    await row.waitFor();
    await tab.screenshot({ path: "/tmp/t631-390-list.png" });
    await tab.waitForFunction((y) => Math.abs(window.scrollY - y) <= 2 && document.activeElement?.matches("[data-test=thread-open]"), was)
      .catch(async () => assert.fail(`not back: ${await tab.evaluate(() => `${window.scrollY} ${document.activeElement?.outerHTML.slice(0, 200)}`)} wanted ${was}`));
    // Every button under a row offers it too: « Répondre » and « Annuler » of a card's question, « Annuler » after « Relancer ».
    await tab.locator("[data-test=home-threads] [data-test=threads-scope] button", { hasText: /^Tout/ }).click();
    const card = tab.locator("[data-test=home-threads] [data-test=thread]", { hasText: asked.title });
    assert.equal(await reached(card.locator("[data-test=question-reply]")), "");
    await card.locator("[data-test=question-reply]").click();
    for (const button of ["[data-test=question-cancel]", "[data-test=composer] button[type=submit]"]) assert.equal(await reached(card.locator(button)), "");
    const failed = tab.locator("[data-test=home-threads] [data-test=thread]", { hasText: titles[1] });
    await failed.locator("[data-test=thread-menu]").click();
    await failed.locator("[data-act=relaunch]").click();
    assert.equal(await reached(failed.locator("[data-test=thread-reply-cancel]")), "");
  } finally { delete front.forced["/cards/awaiting"]; await mine.close(); }
});

test("a reply's field is as wide as its row, whatever the agent's name it says while empty or the link pasted in it", { timeout: 180_000 }, async () => {
  const mine = await browser.newContext({ viewport: { width: 390, height: 900 } });
  try {
    await instance.signIn(mine);
    await threadsCase(mine, front.forced);
    const given = front.forced["/instance/conversations"];
    front.forced["/instance/conversations"] = () => { const said = given(); for (const { assignment } of said.conversations) assignment.role_name = "Instance Steward de la Démo"; return said; };
    const tab = await mine.newPage();
    await tab.goto(own.url);
    const field = tab.locator("[data-test=home-threads] [data-test=thread-reply]").first();
    await field.waitFor();
    assert.match(await field.getAttribute("placeholder"), /Instance Steward de la Démo/);
    for (const width of [390, 1280]) {
      await tab.setViewportSize({ width, height: 900 });
      for (const text of ["", `https://example.com/${"chemin/".repeat(12)}page`]) {
        await field.fill(text);
        const [row, form, page] = await field.evaluate((e) => [e.closest("[data-test=thread]").getBoundingClientRect().right, e.closest("[data-test=composer]").getBoundingClientRect().right, document.documentElement.scrollWidth]);
        assert.ok(form <= row && page <= width, `at ${width} px, ${text ? "a link pasted" : "empty"}: the row ends at ${row}, its field at ${form}, the page at ${page}`);
      }
    }
  } finally { await mine.close(); }
});

test("631:C16 each closing button names its conversation; Échap closes the reading but from a field, gives the row its focus and « Boards » its place", { timeout: 180_000 }, async () => {
  await reading(async ({ tab, row, read, titles, open }) => {
    const boards = tab.locator(".home__side");
    const place = async () => { const b = await boards.boundingBox(); return [Math.round(b.x), Math.round(b.width)]; };
    const before = await place();
    for (const act of ["close-done", "close-dropped"]) assert.match(await row(titles[1]).locator(`[data-act=${act}]`).getAttribute("aria-label"), new RegExp(`« ${titles[1]} »`));
    await open(1);
    await read.locator("[data-test=read-reply]").press("Escape");
    assert.equal(await read.count(), 1, "from the field, the reading stays");
    await row(titles[1]).locator("[data-test=thread-menu]").click();
    await tab.keyboard.press("Escape");
    assert.equal(await row(titles[1]).locator("[role=menu]").count(), 0);
    assert.equal(await read.count(), 1, "the menu took it");
    await read.locator("[data-test=thread-title]").click();
    await tab.keyboard.press("Escape");
    await read.waitFor({ state: "detached" });
    await tab.waitForFunction((key) => document.activeElement?.closest("[data-key]")?.getAttribute("data-key") === key, "b");
    assert.deepEqual(await place(), before);
  });
});

test("631:C9 « Relancer » on a failed row, while another conversation is read, opens it in the reading with its field", { timeout: 180_000 }, async () => {
  await reading(async ({ row, read, titles, title, open }) => {
    await open(0);
    await row(titles[1]).locator("[data-test=thread-menu]").click();
    await row(titles[1]).locator("[data-act=relaunch]").click();
    await title(titles[1]).waitFor();
    assert.equal(await read.locator("[data-test=read-reply]").isVisible(), true);
  }, { b: "failed" });
});

// A long exchange, over the case's first conversation: forty messages, one more once it is replied to.
async function longExchange(context, replied) {
  const at = "2026-01-01T00:00:00Z";
  const message = (id, text) => ({ id, at, sender: "director", sender_name: "Directeur", body: text, text, state: "delivered", run: "r1", files: [] });
  await context.route(/\/api\/sessions\/s-a(\?.*)?$/, async (route) => {
    if (route.request().method() !== "GET") return route.fallback();
    const messages = Array.from({ length: 40 }, (_, i) => message(i + 1, `Échange numéro ${i + 1}, assez long pour tenir sur sa propre ligne.`));
    if (replied.length) messages.push(message(41, "La toute dernière arrivée"));
    await route.fulfill({ json: { session: { id: "s-a", name: "s-a", title: "Premier fil", status: "done", owner: "", archived: false }, runs: [{ id: "r1", n: 1, status: "done", started_at: at, ended_at: at, result: "ok", cost_usd: 0, models: [] }], messages } });
  });
}

test("631:C4 631:C5 a long exchange opens on its end, comes back to it from another, shows a new answer, and runs under no gap nor button", { timeout: 180_000 }, async () => {
  const mine = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await instance.signIn(mine);
    const { titles, replied } = await threadsCase(mine, front.forced);
    await longExchange(mine, replied);
    const tab = await mine.newPage();
    await tab.goto(own.url);
    const read = tab.locator("[data-test=home-read]");
    const last = (text) => read.locator("[data-test=chat]").getByText(text).last();
    const chat = read.locator("[data-test=chat]");
    const seen = async (text) => {
      await last(text).waitFor();
      let said = "";
      for (let i = 0; i < 600; i++) {
        const [box, at, [over, below, page]] = await Promise.all([chat.boundingBox(), last(text).boundingBox(), chat.evaluate((e) => [e.scrollHeight - e.clientHeight, e.scrollHeight - e.scrollTop - e.clientHeight, window.scrollY])]);
        if (over > 0 && below <= 2 && at.y >= box.y - 1 && at.y + at.height <= box.y + box.height + 1) return;
        said = `« ${text} » at ${at.y}, the exchange from ${box.y} to ${box.y + box.height}, ${over} px to scroll, ${below} px under, the page at ${page}`;
        await tab.waitForTimeout(100);
      }
      assert.fail(said);
    };
    await tab.locator("[data-test=thread]", { hasText: titles[0] }).locator("[data-test=thread-open]").click();
    await seen("Échange numéro 40,");
    const boxes = await tab.evaluate(() => {
      const box = (e) => e.getBoundingClientRect().toJSON();
      const pane = document.querySelector("[data-test=home-read]");
      return { pane: box(pane), footer: box(pane.querySelector(".chat__footer")), buttons: [...pane.querySelectorAll(".chat__footer button")].map(box), fab: box(document.querySelector(".card-fab")) };
    });
    assert.ok(boxes.pane.bottom - boxes.footer.bottom <= 2, `a band of ${boxes.pane.bottom - boxes.footer.bottom} px shows the exchange under the field`);
    for (const b of boxes.buttons) assert.ok(!(b.right > boxes.fab.left && b.left < boxes.fab.right && b.bottom > boxes.fab.top && b.top < boxes.fab.bottom), "the « + » covers a button of the field");
    // The pane is shorter at the head of the page than docked under it: the end stays in sight through both, at once (a later read of the session would put it back anyway).
    for (const y of [10_000, 0]) {
      const [was, height, below] = await tab.evaluate(async (to) => {
        const pane = document.querySelector("[data-test=home-read]");
        const chat = pane.querySelector("[data-test=chat]");
        const was = pane.getBoundingClientRect().height;
        chat.scrollTop = 0;
        chat.scrollTop = chat.scrollHeight;   // put at its end at this height: the browser has no earlier place to give back
        for (let i = 0; i < 3; i++) await new Promise((done) => requestAnimationFrame(done));
        window.scrollTo(0, to);
        for (let i = 0; i < 3; i++) await new Promise((done) => requestAnimationFrame(done));
        return [was, pane.getBoundingClientRect().height, chat.scrollHeight - chat.scrollTop - chat.clientHeight];
      }, y);
      assert.ok(Math.abs(height - was) > 50, `the pane stayed at ${height} px`);
      assert.ok(below <= 2, `${below} px of the exchange under the pane, which went from ${was} to ${height} px`);
    }
    await read.locator("[data-act=pile-next]").click();
    await read.locator(`[data-test=thread-title]:text("${titles[1]}")`).waitFor();
    await read.locator("[data-act=pile-prev]").click();
    await seen("Échange numéro 40,");
    await read.locator("[data-test=read-reply]").fill("Et maintenant ?");
    await read.locator("[data-test=read-reply]").press("Control+Enter");
    await seen("La toute dernière arrivée");
  } finally { await mine.close(); }
});
