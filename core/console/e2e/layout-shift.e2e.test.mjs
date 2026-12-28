// The guard against layout shifts: what is drawn does not move without a gesture of the Director. For each screen (the board's Cartes, a card on its Échange, a card on an artifact, the page of the instance; the Home, loaded directly) at 1200 and 1440 px, loaded directly and reached by a click inside the console, the layout shifts with no recent input (`shift.mjs`) are added up over 3 s. A screen above THRESHOLD fails.
// The way back from a card to the board is guarded by a probe of state, not by the score: the sidebar unfolds in a microtask after the card unmounts, maybe before the first paint, so the score could stay blind. Every measure is reported (`t.diagnostic`).
import { test as run, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { answered, declared, launched, onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";
import { watch, read, markLeaving, withoutArrivalFold, shiftScore, shiftSources, shiftTable } from "./shift.mjs";

// In parts, as `sessions` is, and for the same reason: each runs on an instance of its own, side by side (`scripts/e2e.mjs`).
const PART = Number(process.env.E2E_PART) || 0, elsewhere = () => {};
let test = PART > 1 ? elsewhere : run;   // node's own, so that it keeps each test's line
const part = (n) => { test = PART && PART !== n ? elsewhere : run; };

const THRESHOLD = 0.02;
const WINDOW = 3000;   // ms after the arrival on the screen

const BOARD = "shiftb";   // an id of the emitted form, which a new ledger adopts (ADR 0076)
const BOARD3 = "shift3";   // 3 columns: at 1200 px the only board whose rail changes state with the sidebar (688 px asked; 732 left folded, 496 unfolded)
const toml = (states) => `[board]
name = "Les décalages d'un board"
${states.map((s, i) => `[[states]]\nid = "${s}"\nlabel = "Étape ${i + 1}"\n${s === "b" ? 'when = { decision = "validation" }\n' : ""}`).join("")}[[types]]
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
const TOML = toml(["a", "b", "c", "d", "e"]);
const PLAN = "# Le plan\n\n" + Array.from({ length: 6 }, (_, i) => `Le paragraphe ${i + 1} du plan court sur la ligne. `.repeat(6)).join("\n\n") + "\n";

let instance, browser, withPlan, withoutPlan, third;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}
const create = async (title, board = BOARD) => JSON.parse((await until("the card", () => instance.debussy("card", "create", "--board", board, "--title", title, "--type", "work", "--json"))).stdout).id;

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  writeFileSync(join(instance.instance, "boards", `${BOARD3}.toml`), toml(["a", "b", "c"]));
  assert.equal(instance.adopt("board", BOARD, BOARD3).status, 0, "the boards are not adopted");
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  await until("the board of 3 columns", () => instance.debussy("board", "show", "--id", BOARD3));
  withoutPlan = await create("Une carte sans plan");
  withPlan = await create("Une carte avec un plan");
  third = await create("Une troisième carte");
  await create("Une carte à trois colonnes", BOARD3);
  const dir = join(instance.instance, "..", "depot");
  mkdirSync(dir, { recursive: true });
  const plan = join(dir, "plan.md");
  writeFileSync(plan, PLAN);
  assert.equal(instance.debussy("card", "artifact", "--id", String(withPlan), "--type", "plan", "--file", plan).status, 0, "the plan is not deposited");
  browser = await launched(chromium);
  // The handler of each has said something (a message not read, which a card opens on) and its run is over: one that ends while a screen is measured grows the rail (« En cours » → « À l'arrêt »).
  for (const id of [withoutPlan, withPlan, third]) for (let i = 0; i < 150 && (await handlerOf(id)).status !== "done"; i++) await settle(200);
}, { timeout: 900_000 });
after(stopAll);

async function handlerOf(id) {
  const context = await browser.newContext();
  try {
    await instance.signIn(context);
    const read = await context.request.get(`${instance.url}/api/cards/${id}`);
    return (read.ok() && (await read.json()).handler) || {};
  } finally { await context.close(); }
}
const hydrated = (page) => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
const settle = (ms) => new Promise((done) => setTimeout(done, ms));

const SCREENS = {
  home: { path: () => "/", ready: "[data-test=page-rail], main", from: { screen: "board", click: () => `a[href="/"]` } },
  board: { path: () => `/boards/${BOARD}`, ready: "[data-test=board-new-card], [data-test=board-card]", from: { screen: "home", click: () => `a[href="/boards/${BOARD}"]` } },
  "card-echange": { path: () => `/cards/${withoutPlan}`, ready: "[data-test=card-panel]", from: { screen: "board", click: () => `a.cardtile__title:has-text("Une carte sans plan")` } },
  instance: { path: () => "/instance", ready: "[data-test=attention]", from: { screen: "board", click: () => `#rail a[href="/instance"]` } },
  "card-artifact": { path: () => `/cards/${withPlan}?vue=plan`, ready: "[data-test=card-panel]", from: { screen: "board", click: () => `.cardtile:has-text("Une carte avec un plan") a.cardtile__deposit` } },
};

async function measure(screen, width, mode) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  try {
    await instance.signIn(context);
    await watch(context);
    const page = await context.newPage();
    const s = SCREENS[screen];
    let from = 0, reached = null;
    if (mode === "direct") {
      await page.goto(`${instance.url}/`);
      await hydrated(page);
      for (let i = 0; i < 5 && (i === 0 || (await declared(page)).some((read) => !read.given)); i++) await page.goto(`${instance.url}${s.path()}`);   // what the server had no time to read on a busy machine comes once the page is there, and moves what stands below it
    } else {
      await page.goto(`${instance.url}${SCREENS[s.from.screen].path()}`);
      await hydrated(page);
      await answered(page);   // on a slow machine the Home draws its figures seconds after it listens: that move would be counted on the screen that comes
      await page.locator(SCREENS[s.from.screen].ready).first().waitFor();
      await settle(1500);
      // An untrusted click (`el.click()`): a real one opens the 500 ms of `hadRecentInput` and hides what the page does by itself.
      await markLeaving(page);
      from = await page.locator(s.from.click()).first().evaluate((el) => { const t = performance.now(); el.click(); return t; });
    }
    await page.locator(s.ready).first().waitFor();
    if (mode === "nav") reached = Math.round(await page.evaluate((t) => performance.now() - t, from));
    await settle(Math.max(0, from + WINDOW - await page.evaluate(() => performance.now())) + 100);
    const entries = mode === "nav" ? withoutArrivalFold(await read(page), from) : await read(page);
    return { score: shiftScore(entries, from, from + WINDOW), sources: shiftSources(entries, from, from + WINDOW, 3), reached, timeline: entries.filter((e) => e.time >= from && e.time < from + WINDOW).map((e) => `+${Math.round(e.time - from)}ms ${e.value.toFixed(3)} ${e.sources.map((x) => `${x.node}(${Math.round(x.dx)},${Math.round(x.dy)})`).join(" ")}`) };
  } finally {
    await context.close();
  }
}

function measures(width) {
  for (const mode of ["direct", "nav"]) {
    for (const screen of Object.keys(SCREENS)) {
      if (screen === "home" && mode === "nav") continue;
      const key = `${screen}@${width}/${mode}`;
      test(`532:C1 ${key} no shift without a gesture in the first ${WINDOW / 1000} s`, { timeout: 120_000 }, async (t) => {
        const m = await measure(screen, width, mode);
        if (m.score > THRESHOLD) t.diagnostic(`${key} timeline\n${m.timeline.join("\n")}`);
        t.diagnostic(`${key} score ${m.score.toFixed(3)}${m.reached === null ? "" : `, reached in ${m.reached} ms`}; ${m.sources.map((x) => `${x.node} ${x.moved}px`).join(", ") || "-"}`);
        assert.ok(m.score <= THRESHOLD, `${key}: ${m.score.toFixed(3)} > ${THRESHOLD}\n${shiftTable([{ screen: key, score: m.score, sources: m.sources }])}`);
      });
    }
  }
}

measures(1200);

part(2);

measures(1440);

part(3);

// The board's rail has the width it keeps from the first draw: the same just after the page is there and 2 s later, loaded directly and reached by a click.
for (const mode of ["direct", "nav"]) {
  test(`532:C2 the board's rail does not change its width after the first draw (1200, ${mode})`, { timeout: 120_000 }, async () => {
    const context = await browser.newContext({ viewport: { width: 1200, height: 900 } });
    try {
      await instance.signIn(context);
      const page = await context.newPage();
      const rail = () => page.locator("[data-test=page-rail]").evaluate((el) => el.getBoundingClientRect().width);
      if (mode === "direct") {
        await page.goto(`${instance.url}/`);
        await hydrated(page);
        await page.goto(`${instance.url}${SCREENS.board.path()}`, { waitUntil: "load" });   // its first draw is the server's, read before the console takes it over
      } else {
        await page.goto(`${instance.url}/`);
        await hydrated(page);
        await page.locator(SCREENS.board.from.click()).first().evaluate((el) => el.click());
      }
      await page.locator("[data-test=page-rail]").waitFor();
      const first = await rail();
      await hydrated(page);
      await settle(2000);
      assert.equal(await rail(), first, "the rail changed its width after its first draw");
    } finally {
      await context.close();
    }
  });
}

// On a board left open, a card that becomes « à vous » moves no tile already drawn (2 px): the pills announce it, the columns keep their order, the tile keeps its height; a reload pins it.
test("532:C5 a card that becomes due while the board is open moves no tile; a reload pins it", { timeout: 120_000 }, async (t) => {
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
    const boxes = () => page.locator("[data-test=board-card]").evaluateAll((els) => els.map((el) => { const r = el.getBoundingClientRect(); return [el.querySelector("a.cardtile__title")?.getAttribute("href"), r.x, r.y, r.height, [...el.children].map((c) => `${c.className.split(" ")[0] || c.tagName}:${Math.round(c.getBoundingClientRect().height)}:${c.textContent.trim().replace(/\s+/g, " ").slice(0, 90)}`).join(" | ")]; }));
    const before = await boxes();
    const due = before.findIndex(([name]) => name === `/cards/${withoutPlan}`);
    assert.ok(due >= 0 && due < before.length - 1, `the card that becomes due must have a tile below it, or the test proves nothing (index ${due} of ${before.length})`);
    const demo = join(instance.instance, "..", "depot", "demo.md");
    writeFileSync(demo, "# La démo\n");
    const deposited = await page.evaluate(() => performance.now());
    assert.equal(instance.debussy("card", "artifact", "--id", String(withoutPlan), "--type", "demo", "--file", demo).status, 0, "the demo is not deposited");
    await page.locator("[data-test=board-to-decide]").waitFor();
    await settle(1500);
    const after = await boxes();
    assert.equal(await page.locator("[data-test=board-pinned]").count(), 0, "the card was pinned while the page was open");
    assert.deepEqual(after.map(([n]) => n), before.map(([n]) => n), "the tiles changed");
    // No tile already drawn moves by more than 2 px, with no allowance for what the tiles above gained: the card that becomes due has tiles below it, which must not slide.
    for (const [i, [name, x, y, h, parts]] of before.entries()) {
      t.diagnostic(`${name}: ${x},${y} h${h} → ${after[i][1]},${after[i][2]} h${after[i][3]}\n  before ${parts}\n  after  ${after[i][4]}`);
      assert.ok(Math.abs(after[i][1] - x) <= 2 && Math.abs(after[i][2] - y) <= 2, `${name} moved from ${x},${y} to ${after[i][1]},${after[i][2]}`);
    }
    const entries = await read(page);
    const score = shiftScore(entries, deposited, Infinity);
    t.diagnostic(`score while the card arrives ${score.toFixed(3)}; ${shiftSources(entries, deposited, Infinity, 3).map((x) => `${x.node} ${x.moved}px`).join(", ") || "-"}`);
    assert.ok(score <= THRESHOLD, `the board shifted ${score.toFixed(3)} while the card arrived`);
    await page.reload();
    await hydrated(page);
    await page.locator("[data-test=board-pinned]").waitFor();
    await page.locator("[data-test=board-pinned] [data-test=board-card-deposits]").waitFor();   // drawn first on the board of a moment ago (ADR 0126), its tile gains what came before the page
  } finally {
    await context.close();
  }
});

// What is clicked stays under the pointer, within 2 px, going and coming back: a piece in the rail, the Échange button in the bar.
// The clicks are the Director's own (trusted).
for (const width of [1440, 1200]) {
  test(`532:C3 the tab clicked stays under the pointer (${width})`, { timeout: 120_000 }, async (t) => {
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
        const el = page.locator(`[data-test=${tab === "echange" ? "card-artifact-bar" : "card-course"}] [data-tab="${tab}"]`).first();
        const before = await el.boundingBox();
        await el.click();
        await page.waitForFunction((x) => new URL(location.href).searchParams.get("vue") === x, tab);
        await settle(600);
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
  test(`532:H6 a card whose handler spoke keeps the tab it opens on (${mode})`, { timeout: 120_000 }, async (t) => {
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
      const runs = (await handlerOf(withPlan)).runs ?? 0;
      t.diagnostic(`${mode}: the handler has run ${runs} time(s); the card shows « Échange » (true) or an artifact (false): ${JSON.stringify(opened)}`);
      assert.ok(Number(runs) >= 1, "the fixture is not at rest: the handler has not spoken, so the card has no message to read");
      assert.ok(opened.length <= 1, `the tab changed after the first draw: ${JSON.stringify(opened)}`);
      if (mode === "direct") assert.ok(await page.locator("[data-test=card-rail-talk] .card-chip[data-k=new]").count(), "the message not read is not marked on « Échange »: it was lost with the tab kept");
    } finally {
      await context.close();
    }
  });
}

// Along a column walked by ›, the arrows keep their x (±1 px) once each page has arrived, whatever the tab each card opens on: the page that arrives by `move` keeps the rail's fold.
for (const width of [1200, 1440]) {
  test(`532:C4 the arrows of a card stay where they are along a walk (${width})`, { timeout: 120_000 }, async (t) => {
    const context = await browser.newContext({ viewport: { width, height: 900 } });
    try {
      await instance.signIn(context);
      const page = await context.newPage();
      await page.goto(`${instance.url}/`);
      await hydrated(page);
      await page.goto(`${instance.url}${SCREENS["card-echange"].path()}`);
      await hydrated(page);
      const next = page.locator("[data-test=card-column-next]");
      // The arrow of the page that has arrived: the one of the card the address names, alone in the window, its move over. `.page:not([data-move])` alone is also the page that is leaving (it has no move), which a slow runner measures
      // while the next one still slides in.
      const arrow = async () => {
        const id = new URL(page.url()).pathname.match(/\/cards\/(\d+)/)?.[1];
        await page.waitForFunction((n) => { const pages = document.querySelectorAll(".page"); return pages.length === 1 && !pages[0].hasAttribute("data-move") && new RegExp(`n° ${n}(?!\\d)`).test(pages[0].querySelector(".page-head")?.textContent ?? ""); }, id);
        await settle(300);
        return (await next.boundingBox()).x; };
      const previous = page.locator("[data-test=card-column-previous]");
      for (let i = 0; i < 5 && await previous.getAttribute("aria-disabled") !== "true"; i++) { const url = page.url(); await previous.click(); await page.waitForFunction((u) => location.href !== u, url); await arrow(); }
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

// Back from a card, the board keeps the sidebar the card folded; only the Director's gesture unfolds it. A probe notes the board's state at each mutation, from the first draw.
async function backFromCard(width) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  await instance.signIn(context);
  await context.addInitScript(() => {
    window.__board = [];
    const log = () => {
      const tile = document.querySelector("[data-test=board-card]");
      if (!tile) return;
      const r = tile.getBoundingClientRect();
      const now = [!!document.querySelector(".shell[data-slim]"), !!document.querySelector(".page[data-folded]"), Math.round(r.x), Math.round(r.width)].join(" ");
      if (window.__board.at(-1) !== now) window.__board.push(now);
    };
    window.__log = log;
    new MutationObserver(log).observe(document, { subtree: true, childList: true, attributes: true });
  });
  const page = await context.newPage();
  await page.goto(`${instance.url}/`);
  await hydrated(page);
  await page.goto(`${instance.url}/boards/${BOARD3}`);
  await page.locator("[data-test=board-card]").first().waitFor();
  await hydrated(page);
  assert.ok(await page.locator(".shell:not([data-slim])").count(), "the sidebar is not open at the start: the test proves nothing");
  await page.locator("[data-test=board-card] a.cardtile__title").first().click();
  await page.locator("[data-test=card-panel]").waitFor();
  await settle(1000);
  assert.ok(await page.locator(".shell[data-slim]").count(), "the card did not fold the sidebar: the test proves nothing");
  await page.evaluate(() => { window.__board = []; });
  await page.locator(`.crumbs a[href="/boards/${BOARD3}"]`).click();
  await page.locator("[data-test=board-card]").first().waitFor();
  await settle(2500);
  await page.evaluate(() => window.__log());
  return { context, page };
}

for (const width of [1200, 1440]) {
  test(`561:C1, 561:C2, 561:C5, 561:C6 back from a card, the board keeps the sidebar folded and nothing moves (${width})`, { timeout: 120_000 }, async () => {
    const { context, page } = await backFromCard(width);
    try {
      const seen = await page.evaluate(() => window.__board);
      assert.equal(seen.length, 1, `the board changed state after its first draw: ${JSON.stringify(seen)}`);
      assert.ok(seen[0].startsWith("true "), `the board is drawn with the sidebar unfolded: ${seen[0]}`);
      await page.reload();
      await hydrated(page);
      await page.locator("[data-test=board-card]").first().waitFor();
      assert.ok(await page.locator(".shell:not([data-slim])").count(), "a full load does not follow the remembered choice");
    } finally {
      await context.close();
    }
  });
}

test("561:C3 back from a card, the sidebar's button unfolds it and nothing else moves (1440)", { timeout: 120_000 }, async () => {
  const { context, page } = await backFromCard(1440);
  try {
    await page.evaluate(() => { window.__board = window.__board.slice(-1); });   // the state before the click stays first: a word that changes before it (« depuis 3 min ») adds none
    await page.locator("#rail .rail__fold").click();
    await settle(2000);
    await page.evaluate(() => window.__log());
    const seen = await page.evaluate(() => window.__board);
    assert.equal(seen.length, 2, `more than the sidebar moved: ${JSON.stringify(seen)}`);
    assert.ok(seen[1].startsWith("false "), `the button did not unfold the sidebar: ${seen[1]}`);
  } finally {
    await context.close();
  }
});
