// End to end, a card in focus keeps its course in a column beside a view held to a reading measure (card 522): a plan at 1440 px, narrowed step by step
// and widened again without a reload, the popover that closes when the room comes back, the Diff that keeps « Parcours ▾ », `f`, and under 900 px.
// Everything is started by `debussy start` on a throwaway instance, with a real browser. Run alone: `node --test e2e/card-focus.e2e.test.mjs` (through `debussy run`).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const BOARD = "fc5a2e";   // a board's file at an id of the emitted form, which a new ledger adopts (ADR 0076)
const TOML = `[board]
name = "Le focus"
[[types]]
id = "work"
[[types.artifacts]]
id = "plan"
label = "Plan"
form = "file"
[[states]]
id = "plan"
label = "Plan"
`;
const PLAN = "# Le plan\n\n" + Array.from({ length: 6 }, (_, i) => `Le paragraphe ${i + 1} du plan court sur la ligne et doit se replier à la mesure de lecture de la colonne. `.repeat(6)).join("\n\n") + "\n";
const THRESHOLD = 290 + 24 + 48 * 16;   // the card's width from which the column holds (card.css), in px

let instance, browser, page, card;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0, "the board is not adopted");
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const made = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Le focus", "--type", "work", "--json"));
  card = JSON.parse(made.stdout).id;
  const dir = join(instance.instance, "..", "depot");
  mkdirSync(dir, { recursive: true });
  const plan = join(dir, "plan.md");
  writeFileSync(plan, PLAN);
  assert.equal(instance.debussy("card", "artifact", "--id", String(card), "--type", "plan", "--file", plan).status, 0, "the plan is not deposited");
  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await instance.signIn(context);
  page = await context.newPage();
}, { timeout: 900_000 });
after(stopAll);

const course = () => page.locator("[data-test=card-course]");
const toggle = () => page.locator("[data-test=card-course-toggle]");
const sheetP = () => page.locator(".source[data-view=formatted] p, .card-doc--md p").first();
const open = async (vue = "plan", width = 1440) => {
  await page.setViewportSize({ width, height: 900 });
  await page.goto(`${instance.url}/cards/${card}?vue=${vue}`);
  await page.locator("[data-test=card-panel]").waitFor();
  await page.waitForFunction(() => document.querySelector(".page[data-rail]")?.hasAttribute("data-focus"));
  await page.evaluate(() => document.fonts.ready);
};
/** The first paragraph's width and the width its own `max-width` computes to. */
const measure = () => sheetP().evaluate((p) => ({ width: p.getBoundingClientRect().width, max: parseFloat(getComputedStyle(p).maxWidth) }));
const column = async () => (await course().isVisible()) && !(await toggle().isVisible());

test("522:C1 at 1440 the plan's course is a column, « Parcours ▾ » is absent and the text keeps its column", { timeout: 120_000 }, async () => {
  await open();
  assert.equal(await course().isVisible(), true);
  assert.equal(await toggle().isVisible(), false);
  const [c, s] = [await course().boundingBox(), await page.locator("[data-test=card-panel]").boundingBox()];
  assert.ok(c.x + c.width <= s.x + 1, "the course ends at the left of the sheet");
  const m = await measure();
  assert.ok(m.max > 400, `the paragraph has a measure of its own (${m.max}px)`);
  assert.ok(Math.abs(m.width - m.max) < 1.5, `the paragraph keeps its column: ${m.width}px for ${m.max}px`);
});

test("522:C2 narrowed step by step, the course goes into « Parcours ▾ » under the threshold and comes back above, without reload", { timeout: 300_000 }, async () => {
  await open();
  await page.evaluate(() => { window.__522 = true; });
  const widths = [];
  for (let w = 1440; w >= 1000; w -= 20) widths.push(w);
  const back = [...widths].reverse();
  const seen = { column: new Set(), popover: new Set() };
  for (const w of [...widths, ...back]) {
    await page.setViewportSize({ width: w, height: 900 });
    await page.waitForTimeout(80);
    const inColumn = await course().isVisible();
    const card_ = (await page.locator(".card-dash").boundingBox()).width;
    assert.equal(await toggle().isVisible(), !inColumn, `${w} px: « Parcours ▾ » is there if and only if the column is not`);
    assert.equal(inColumn, card_ >= THRESHOLD, `${w} px: the column holds from ${THRESHOLD}px of card (${card_}px)`);
    (inColumn ? seen.column : seen.popover).add(w);
    if (inColumn) { const m = await measure(); assert.ok(Math.abs(m.width - m.max) < 1.5, `${w} px: the paragraph keeps its width (${m.width} for ${m.max})`); }
  }
  assert.ok(seen.column.size > 0 && seen.popover.size > 0, "the sweep crosses the threshold");
  assert.equal(await page.evaluate(() => window.__522), true, "no reload");
});

test("522 a popover open while the window widens closes, says so and hands the focus to the selected line", { timeout: 120_000 }, async () => {
  await open("plan", 1100);
  assert.equal(await column(), false);
  await toggle().click();
  assert.equal(await course().isVisible(), true);
  assert.equal(await toggle().getAttribute("aria-expanded"), "true");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForFunction(() => document.querySelector("[data-test=card-course-toggle]")?.getBoundingClientRect().width === 0);
  assert.equal(await toggle().getAttribute("aria-expanded"), "false");
  assert.equal(await page.evaluate(() => document.activeElement?.matches(".card-course [role=tab][aria-selected=true]")), true, "the selected line has the keyboard focus");
  assert.equal(await column(), true);
});

test("522:C3 at 1440 the Diff keeps « Parcours ▾ »", { timeout: 120_000 }, async () => {
  await open("diff");
  assert.equal(await toggle().isVisible(), true);
  assert.equal(await course().isVisible(), false);
});

test("522:C4 f unfolds the rail then folds it; the course stays in view both times", { timeout: 120_000 }, async () => {
  await open();
  assert.equal(await course().isVisible(), true);
  await page.keyboard.press("f");
  await page.waitForFunction(() => !document.querySelector(".page[data-rail]").hasAttribute("data-focus"));
  assert.equal(await course().isVisible(), true, "the rail unfolded");
  await page.keyboard.press("f");
  await page.waitForFunction(() => document.querySelector(".page[data-rail]").hasAttribute("data-focus"));
  assert.equal(await course().isVisible(), true, "the rail folded");
  assert.equal(await toggle().isVisible(), false);
});

test("522:C5 under 900 px, in focus, « Parcours ▾ » as before", { timeout: 120_000 }, async () => {
  await open("plan", 880);
  assert.equal(await toggle().isVisible(), true);
  assert.equal(await course().isVisible(), false);
  await toggle().click();
  assert.equal(await course().isVisible(), true);
});
