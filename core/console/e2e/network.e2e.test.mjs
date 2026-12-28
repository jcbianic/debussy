// The page Réseau replaying a day (card 671): the same minute draws the same network however it is reached, its lines are the journal's,
// and the replay holds in a phone's width.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { chromium } from "playwright";
import { launched, onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 120_000 };
const DAY = "2026-03-02";
const BOARD = "n3tw0k";
const MINUTES = 6;

let instance, browser, page, journal;
const run = (...args) => {
  const done = instance.debussy(...args);
  assert.equal(done.status, 0, `${args.join(" ")}\n${done.stderr}`);
  return done.stdout;
};

before(async () => {
  instance = await throwaway();
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`),
    '[board]\nname = "La forge"\ncolor = "teal"\n[[states]]\nid = "draft"\nlabel = "Brouillon"\n[[states]]\nid = "done"\nlabel = "Fini"\nend = "success"\n[[types]]\nid = "carte"\nlabel = "Carte"\n');
  assert.equal(instance.adopt("board", BOARD).status, 0);
  for (let i = 0; i < 100 && instance.debussy("board", "show", "--id", BOARD).status; i++) await new Promise((r) => setTimeout(r, 200));   // read by the gateway's next pass, and no card is created on it before
  for (const n of [1, 2, 3, 4]) run("card", "create", "--board", BOARD, "--type", "carte", "--title", `Ouvrage ${n}`);
  for (const [n, id] of [1, 2, 1, 3, 4, 2, 3, 1].entries()) run("card", "progress", "--id", String(id), `point ${n}`);
  // The lines are written now: they are spread over six minutes of a past day.
  const db = new DatabaseSync(join(instance.instance, "..", "runtime", "debussy.sqlite"));
  const guards = db.prepare("SELECT name, sql FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'journal'").all();
  for (const g of guards) db.exec(`DROP TRIGGER ${g.name}`);   // a journal is never rewritten: the seed alone does, then puts the guards back
  const ids = db.prepare("SELECT id FROM journal ORDER BY id").all();
  const put = db.prepare("UPDATE journal SET at = ? WHERE id = ?");
  for (const [k, { id }] of ids.entries()) put.run(`${DAY}T09:0${Math.floor((k * MINUTES) / ids.length)}:00Z`, id);
  for (const g of guards) db.exec(g.sql);
  db.close();
  journal = JSON.parse(run("journal", "--scope", "*", "--day", DAY, "--json")).lines;
  browser = await launched(chromium);
  const context = await browser.newContext({ viewport: { width: 1200, height: 900 }, timezoneId: "UTC" });
  await instance.signIn(context);
  page = await context.newPage();
}, { timeout: 600_000 });   // the first `debussy start` builds the console

const teardown = async () => { await browser?.close(); await instance?.stop(); };
onKilled(teardown);
after(teardown);

const cursor = () => page.locator(".day-player input[type=range]");
/** The places of the nodes once none moves any more. */
async function atRest() {
  await page.waitForFunction(() => {
    const now = [...document.querySelectorAll("[data-node]")].map((e) => `${e.dataset.node} ${e.getAttribute("transform")}`).sort().join("|");
    const still = now === window.__places;
    window.__places = now;
    return still;
  }, null, { polling: 300 });
  return page.locator("[data-node]").evaluateAll((all) => all.map((e) => [e.dataset.node, ...e.getAttribute("transform").match(/-?[\d.]+/g).map(Number)]).sort((a, b) => a[0].localeCompare(b[0])));
}

test("671: a minute draws one network, by the cursor or by playing, and lists the journal's lines", EACH, async () => {
  await page.goto(`${instance.url}/observability/network?day=${DAY}`);
  await cursor().waitFor();
  assert.equal(await cursor().inputValue(), String(MINUTES - 1), "a past day opens at its end");
  await cursor().fill("3");
  const jumped = await atRest();
  const lines = journal.filter((l) => l.at === `${DAY}T09:03:00Z`);
  assert.ok(lines.length, "the minute has lines");
  const rows = await page.locator("[data-test=day-row]").allTextContents();
  assert.equal(rows.length, lines.length);
  for (const [k, l] of [...lines].sort((a, b) => a.id - b.id).entries()) assert.ok(!l.text.startsWith("point") || rows[k].includes(l.text), `${rows[k]} says ${l.text}`);

  await cursor().fill(String(MINUTES - 1));
  await atRest();
  await page.locator("[data-node][tabindex='0']").focus();
  await page.keyboard.press("Space");   // from the end, the day starts over
  await page.waitForFunction(() => document.querySelector(".day-player input[type=range]").value === "3", null, { polling: "raf" });
  await page.keyboard.press("Space");
  assert.equal(await cursor().inputValue(), "3");
  const played = await atRest();
  assert.deepEqual(played.map((p) => p[0]), jumped.map((p) => p[0]));
  for (const [k, [id, x, y]] of played.entries()) assert.ok(Math.hypot(x - jumped[k][1], y - jumped[k][2]) < 1, `${id} stands where it stood`);
});

test("671: at 390 px the network, the replay and the panel stand one under the other, the controls 44 px high", EACH, async () => {
  await page.setViewportSize({ width: 390, height: 844 });
  await atRest();
  const boxes = [];
  for (const part of [".day-net", ".day-player", ".day-side"]) boxes.push(await page.locator(part).boundingBox());
  for (const [k, box] of boxes.entries()) {
    assert.ok(box.x >= 0 && box.x + box.width <= 390, `part ${k} holds in the width`);
    if (k) assert.ok(box.y >= boxes[k - 1].y + boxes[k - 1].height, `part ${k} is under the one before`);
  }
  for (const control of await page.locator(".day-player button, .day-pick button").all()) assert.ok((await control.boundingBox()).height >= 44, `${await control.evaluate((e) => e.outerHTML.slice(0, 120))} is ${(await control.boundingBox()).height} px`);
  assert.ok(await page.locator("[data-test=day-now]").isVisible());
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= 390));
});
