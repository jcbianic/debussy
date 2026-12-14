// End to end, the guard of card 532: what is drawn does not move without a gesture of the Director. For each screen (the board's Cartes, a card on its Échange, a card on an
// artifact; the Home is read, never guarded) at 1200 and at 1440 px, loaded directly and reached by a click inside the console, the layout shifts with no recent input
// (`shift.mjs`) are added up over 3 s. A screen above THRESHOLD fails, unless PENDING owes it to the ticket that fixes it: the list only shrinks, and the last ticket removes it.
// Every measure is reported (`t.diagnostic`): its score, its main movers, and the time a click takes to reach the board. Run alone: `node --test e2e/layout-shift.e2e.test.mjs` (through `debussy run`).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";
import { watch, read, markLeaving, withoutArrivalFold, shiftScore, shiftSources, shiftTable } from "./shift.mjs";

const THRESHOLD = 0.02;
const WINDOW = 3000;   // ms after the arrival on the screen
/** What is measured and not guarded yet: `screen@width/mode` → the ticket of card 532 that fixes it. It only shrinks; empty, it is deleted. */
const PENDING = {};   // empty since T3a: the last ticket merged deletes it, with the test below

const BOARD = "shiftb";   // an id of the emitted form, which a new ledger adopts (ADR 0076)
const TOML = `[board]
name = "Les décalages"
${["a", "b", "c", "d", "e"].map((s, i) => `[[states]]\nid = "${s}"\nlabel = "Étape ${i + 1}"\n${s === "b" ? 'when = { decision = "validation" }\n' : ""}`).join("")}[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "plan"
label = "Plan"
form = "file"
[[types.artifacts]]
id = "demo"
label = "La démo"
form = "file"
[[types.decisions]]
id = "validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }]
[[routines]]
id = "hygiene"
label = "Hygiène"
every = "30m"
title = "Hygiène"
brief = "Passer en revue."
`;
const PLAN = "# Le plan\n\n" + Array.from({ length: 6 }, (_, i) => `Le paragraphe ${i + 1} du plan court sur la ligne. `.repeat(6)).join("\n\n") + "\n";

let instance, browser, withPlan, withoutPlan, third;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}
const create = async (title) => JSON.parse((await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", title, "--type", "work", "--json"))).stdout).id;

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0, "the board is not adopted");
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  withoutPlan = await create("Une carte sans plan");
  withPlan = await create("Une carte avec un plan");
  third = await create("Une troisième carte");
  const dir = join(instance.instance, "..", "depot");
  mkdirSync(dir, { recursive: true });
  const plan = join(dir, "plan.md");
  writeFileSync(plan, PLAN);
  assert.equal(instance.debussy("card", "artifact", "--id", String(withPlan), "--type", "plan", "--file", plan).status, 0, "the plan is not deposited");
  browser = await chromium.launch();
  for (const id of [withPlan, third]) for (let i = 0; i < 150 && await handlerRuns(id) < 1; i++) await settle(200);   // the handler of each has said something: a message not read, which a card opens on (card 459, cardOpening)
}, { timeout: 900_000 });
after(stopAll);

/** How many times a card's handler has run (the page's own read of the card). */
async function handlerRuns(id) {
  const context = await browser.newContext();
  try {
    await instance.signIn(context);
    const read = await context.request.get(`${instance.url}/api/cards/${id}`);
    return read.ok() ? Number((await read.json()).handler?.runs ?? 0) : 0;
  } finally { await context.close(); }
}
const hydrated = (page) => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
const settle = (ms) => new Promise((done) => setTimeout(done, ms));

/** The screens: where they are, what says they are drawn, and (for the console's own clicks) where they come from and what is clicked there. */
const SCREENS = {
  home: { path: () => "/", ready: "[data-test=page-rail], main", from: { screen: "board", click: () => `a[href="/"]` } },
  board: { path: () => `/boards/${BOARD}`, ready: "[data-test=board-new-card], [data-test=board-card]", from: { screen: "home", click: () => `a[href="/boards/${BOARD}"]` } },
  "card-echange": { path: () => `/cards/${withoutPlan}`, ready: "[data-test=card-panel]", from: { screen: "board", click: () => `a.cardtile__title:has-text("Une carte sans plan")` } },
  "card-artifact": { path: () => `/cards/${withPlan}?vue=plan`, ready: "[data-test=card-panel]", from: { screen: "board", click: () => `.cardtile:has-text("Une carte avec un plan") a.cardtile__deposit` } },
};

/** One measure: `{ score, sources, entries, reached }` for `screen` at `width`, `direct` (a first page of the console, then the address) or `nav` (a click in the page the screen comes from). */
async function measure(screen, width, mode) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  try {
    await instance.signIn(context);
    await watch(context);
    const page = await context.newPage();
    const s = SCREENS[screen];
    let from = 0, reached = null;
    if (mode === "direct") {
      await page.goto(`${instance.url}/`);   // the Director comes through the door first
      await hydrated(page);
      await page.goto(`${instance.url}${s.path()}`);
    } else {
      await page.goto(`${instance.url}${SCREENS[s.from.screen].path()}`);
      await hydrated(page);
      await page.locator(SCREENS[s.from.screen].ready).first().waitFor();
      await settle(1500);   // what the page before shifts is its own measure
      // An untrusted click (`el.click()`): a real one opens the 500 ms of `hadRecentInput` and hides what the page does by itself.
      await markLeaving(page);
      from = await page.locator(s.from.click()).first().evaluate((el) => { const t = performance.now(); el.click(); return t; });
    }
    await page.locator(s.ready).first().waitFor();
    if (mode === "nav") reached = Math.round(await page.evaluate((t) => performance.now() - t, from));
    await settle(Math.max(0, from + WINDOW - await page.evaluate(() => performance.now())) + 100);
    const entries = mode === "nav" ? withoutArrivalFold(await read(page), from) : await read(page);   // the sidebar folding for a wide page follows the click
    return { score: shiftScore(entries, from, from + WINDOW), sources: shiftSources(entries, from, from + WINDOW, 3), reached, timeline: entries.filter((e) => e.time >= from && e.time < from + WINDOW).map((e) => `+${Math.round(e.time - from)}ms ${e.value.toFixed(3)} ${e.sources.map((x) => `${x.node}(${Math.round(x.dx)},${Math.round(x.dy)})`).join(" ")}`) };
  } finally {
    await context.close();
  }
}

const rows = [];
const GUARDED = ["board", "card-echange", "card-artifact"];
for (const width of [1200, 1440]) {
  for (const mode of ["direct", "nav"]) {
    for (const screen of ["home", ...GUARDED]) {
      if (screen === "home" && mode === "nav") continue;   // the Home is measured when it is the first page, never reached
      const key = `${screen}@${width}/${mode}`;
      test(`532 ${key} no shift without a gesture in the first ${WINDOW / 1000} s`, { timeout: 120_000 }, async (t) => {
        const m = await measure(screen, width, mode);
        rows.push({ screen: key, score: m.score, sources: m.sources });
        if (m.score > THRESHOLD) t.diagnostic(`${key} timeline\n${m.timeline.join("\n")}`);
        t.diagnostic(`${key} score ${m.score.toFixed(3)}${m.reached === null ? "" : `, reached in ${m.reached} ms`}; ${m.sources.map((x) => `${x.node} ${x.moved}px`).join(", ") || "-"}`);
        if (screen === "home" || key in PENDING) return;   // measured, not guarded (the Home: « mesure seulement »; PENDING: a ticket owes it)
        assert.ok(m.score <= THRESHOLD, `${key}: ${m.score.toFixed(3)} > ${THRESHOLD}\n${shiftTable([{ screen: key, score: m.score, sources: m.sources }])}`);
      });
    }
  }
}

test("532 every PENDING measure is above the threshold: the list only shrinks", { timeout: 30_000 }, (t) => {
  t.diagnostic(`report\n${shiftTable(rows)}`);
  for (const key of Object.keys(PENDING)) {
    const row = rows.find((r) => r.screen === key);
    assert.ok(row, `${key} is pending but not measured`);
    assert.ok(row.score > THRESHOLD, `${key} is under ${THRESHOLD} (${row.score.toFixed(3)}): ${PENDING[key]} has done its work, remove it from PENDING`);
  }
});

// Criterion 2: the board's rail has the width it keeps from the first draw: the same just after the page is there and 2 s later, loaded directly and reached by a click.
for (const mode of ["direct", "nav"]) {
  test(`532 criterion 2: the board's rail does not change its width after the first draw (1200, ${mode})`, { timeout: 120_000 }, async () => {
    const context = await browser.newContext({ viewport: { width: 1200, height: 900 } });
    try {
      await instance.signIn(context);
      const page = await context.newPage();
      const rail = () => page.locator("[data-test=page-rail]").evaluate((el) => el.getBoundingClientRect().width);
      if (mode === "direct") {
        await page.goto(`${instance.url}/`);
        await hydrated(page);
        await page.goto(`${instance.url}${SCREENS.board.path()}`);
      } else {
        await page.goto(`${instance.url}/`);
        await hydrated(page);
        await page.locator(SCREENS.board.from.click()).first().evaluate((el) => el.click());
      }
      await page.locator("[data-test=page-rail]").waitFor();
      const first = await rail();
      await settle(2000);
      assert.equal(await rail(), first, "the rail changed its width after its first draw");
    } finally {
      await context.close();
    }
  });
}

// Criterion 5: on a board left open, a card that becomes « à vous » moves no tile already drawn: the pills announce it, the columns keep their order; a reload pins it.
test("532 criterion 5: a card that becomes due while the board is open moves no tile; a reload pins it", { timeout: 120_000 }, async (t) => {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  try {
    await instance.signIn(context);
    await watch(context);
    const page = await context.newPage();
    await page.goto(`${instance.url}/`);
    await hydrated(page);
    await page.goto(`${instance.url}${SCREENS.board.path()}`);
    await hydrated(page);
    await page.locator("[data-test=board-card]").first().waitFor();
    assert.equal(await page.locator("[data-test=board-pinned]").count(), 0, "a card is already pinned: the fixture is not at rest");
    const boxes = () => page.locator("[data-test=board-card]").evaluateAll((els) => els.map((el) => { const r = el.getBoundingClientRect(); return [el.querySelector("a.cardtile__title")?.getAttribute("href"), r.x, r.y, r.height]; }));
    const before = await boxes();
    const demo = join(instance.instance, "..", "depot", "demo.md");
    writeFileSync(demo, "# La démo\n");
    const deposited = await page.evaluate(() => performance.now());
    assert.equal(instance.debussy("card", "artifact", "--id", String(third), "--type", "demo", "--file", demo).status, 0, "the demo is not deposited");
    await page.locator("[data-test=board-to-decide]").waitFor({ timeout: 60_000 });   // the pill announces the card, read again by the page itself
    await settle(1500);
    const after = await boxes();
    assert.equal(await page.locator("[data-test=board-pinned]").count(), 0, "the card was pinned while the page was open");
    assert.deepEqual(after.map(([n]) => n), before.map(([n]) => n), "the tiles changed");
    // A tile is pushed only by what its own predecessors in the column gain (the card that became due shows its verdict: that is its state, not a jump); the fixture keeps its cards in one column.
    let grown = 0;
    for (const [i, [name, x, y, h]] of before.entries()) {
      assert.ok(Math.abs(after[i][1] - x) <= 2 && Math.abs(after[i][2] - (y + grown)) <= 2, `${name} moved from ${x},${y} to ${after[i][1]},${after[i][2]} (expected y ${y + grown})`);
      grown += after[i][3] - h;
    }
    const entries = await read(page);
    const score = shiftScore(entries, deposited, Infinity);
    t.diagnostic(`score while the card arrives ${score.toFixed(3)}; ${shiftSources(entries, deposited, Infinity, 3).map((x) => `${x.node} ${x.moved}px`).join(", ") || "-"}`);
    assert.ok(score <= THRESHOLD, `the board shifted ${score.toFixed(3)} while the card arrived`);
    await page.reload();
    await hydrated(page);
    await page.locator("[data-test=board-pinned]").waitFor();
  } finally {
    await context.close();
  }
});

// Criterion 3 (Q1): the tab clicked stays under the pointer. The tabs are in the bar, which is always drawn (523): the one clicked is within 2 px of where it was, going and coming back (the Échange button and a piece).
// The clicks are the Director's own (trusted).
for (const width of [1440, 1200]) {
  test(`532 criterion 3: the tab clicked stays under the pointer (${width})`, { timeout: 120_000 }, async (t) => {
    const context = await browser.newContext({ viewport: { width, height: 900 } });
    try {
      await instance.signIn(context);
      const page = await context.newPage();
      await page.goto(`${instance.url}/`);
      await hydrated(page);
      await page.goto(`${instance.url}/cards/${withPlan}?vue=echange`);
      await hydrated(page);
      await page.locator("[data-test=card-panel]").waitFor();
      await settle(1000);
      for (const tab of ["plan", "echange", "plan"]) {
        const el = page.locator(`[data-test=card-artifact-bar] [data-tab="${tab}"]`).first();
        const before = await el.boundingBox();
        await el.click();
        await page.waitForFunction((x) => new URL(location.href).searchParams.get("vue") === x, tab);
        await settle(600);   // the settle of the page
        const after = await el.boundingBox();
        t.diagnostic(`${width} ${tab}: moved ${(after.x - before.x).toFixed(1)},${(after.y - before.y).toFixed(1)}`);
        assert.ok(Math.abs(after.x - before.x) <= 2 && Math.abs(after.y - before.y) <= 2, `${tab}: the tab clicked moved from ${before.x},${before.y} to ${after.x},${after.y}`);
      }
    } finally {
      await context.close();
    }
  });
}

// H6: a card opened on no tab of the address opens on the one the server drew; if the browser then picks another (a message not read, the « vu » of the browser), the content changes with no gesture.
// The tab shown is logged from the first mutation of the page on (`window.__opened`): the sequence must be one tab, from the first draw to 2 s later.
for (const mode of ["direct", "nav"]) {
  test(`532 H6: a card whose handler spoke keeps the tab it opens on (${mode})`, { timeout: 120_000 }, async (t) => {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    try {
      await instance.signIn(context);
      await context.addInitScript(() => {
        window.__opened = [];
        const log = () => {
          const talk = !!document.querySelector(".card-split[data-talk]");
          const has = !!document.querySelector(".card-split");
          if (has && window.__opened.at(-1) !== talk) window.__opened.push(talk);
        };
        new MutationObserver(log).observe(document, { subtree: true, childList: true, attributes: true });
      });
      const page = await context.newPage();
      await page.goto(`${instance.url}${mode === "direct" ? "/" : SCREENS.board.path()}`);
      await hydrated(page);
      if (mode === "direct") { await page.evaluate(() => { window.__opened = []; }); await page.goto(`${instance.url}/cards/${withPlan}`); }
      else { await page.locator("a.cardtile__title:has-text(\"Une carte avec un plan\")").first().evaluate((el) => el.click()); }
      await page.locator("[data-test=card-panel]").waitFor();
      await settle(2000);
      const opened = await page.evaluate(() => window.__opened);
      const runs = await handlerRuns(withPlan);
      t.diagnostic(`${mode}: the handler has run ${runs} time(s); the card shows « Échange » (true) or an artifact (false): ${JSON.stringify(opened)}`);
      assert.ok(Number(runs) >= 1, "the fixture is not at rest: the handler has not spoken, so the card has no message to read");
      assert.ok(opened.length <= 1, `the tab changed after the first draw: ${JSON.stringify(opened)}`);
      if (mode === "direct") assert.ok(await page.locator("[data-test=card-foryou-item][data-tab=echange]").count(), "the message not read is not in « À toi »: it was lost with the tab kept");
    } finally {
      await context.close();
    }
  });
}

// Criterion 4 (Q2, Q4): along a column walked by ›, the arrows keep their x (±1 px) once each page has arrived, whatever the tab each card opens on (an artifact in focus, or the Échange): the page that arrives by `move` keeps the rail's fold.
for (const width of [1200, 1440]) {
  test(`532 criterion 4: the arrows of a card stay where they are along a walk (${width})`, { timeout: 120_000 }, async (t) => {
    const context = await browser.newContext({ viewport: { width, height: 900 } });
    try {
      await instance.signIn(context);
      const page = await context.newPage();
      await page.goto(`${instance.url}/`);
      await hydrated(page);
      await page.goto(`${instance.url}${SCREENS["card-echange"].path()}`);
      await hydrated(page);
      const next = page.locator("[data-test=card-column-next]");
      const arrow = async () => { await page.locator(".page:not([data-move])").waitFor(); await settle(300); return (await next.boundingBox()).x; };
      const previous = page.locator("[data-test=card-column-previous]");
      for (let i = 0; i < 5 && await previous.getAttribute("aria-disabled") !== "true"; i++) { const url = page.url(); await previous.click(); await page.waitForFunction((u) => location.href !== u, url); await arrow(); }   // back to the head of the column
      const first = await arrow();
      const walk = [`${width}: ${first.toFixed(1)}`];
      let steps = 0;
      while (await next.getAttribute("aria-disabled") !== "true" && steps < 5) {
        const url = page.url();
        await next.click();
        await page.waitForFunction((u) => location.href !== u, url);
        const x = await arrow();
        steps++;
        walk.push(`${new URL(page.url()).pathname} ${x.toFixed(1)}`);
        assert.ok(Math.abs(x - first) <= 1, `the arrow moved from ${first} to ${x} at ${page.url()}`);
      }
      t.diagnostic(`${walk.join(" | ")}`);
      assert.ok(steps >= 2, `the walk is too short (${steps}): the column of the fixture has fewer than 3 cards`);
    } finally {
      await context.close();
    }
  });
}
