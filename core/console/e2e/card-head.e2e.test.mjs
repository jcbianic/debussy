// A card's header is one line (card 641): nothing in it lies over anything else, with all it can show at once, on a desktop as on a phone.
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { chromium } from "playwright";
import { ALONE } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 120_000 };
const BOARD = "liens1";
const toml = (handler) => `[board]
name = "Cartes liées"
[[types]]
id = "work"
label = "Travail"
handler = "${handler}"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "framing"
label = "Cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]
[[states]]
id = "framing"
label = "Cadrage"
[[states]]
id = "plan"
label = "Plan"
when = [{ decision = "framing" }, { blockers = "done" }]
[[states]]
id = "done"
label = "Livrée"
end = "success"
`;

let instance, browser, context, card;

before(async () => {
  instance = await throwaway();
  const d = (...args) => {
    const r = instance.debussy(...args);
    assert.equal(r.status, 0, `debussy ${args.join(" ")} : ${r.stderr}${r.stdout}`);
    return r.stdout;
  };
  const agent = JSON.parse(d("agent", "create", "--name", "Ravel", "--json")).id;
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), toml(agent));
  assert.equal(instance.adopt("board", BOARD).status, 0);
  for (let i = 0; i < 100 && instance.debussy("board", "show", "--id", BOARD).status; i++) await sleep(200);
  const make = (title) => String(JSON.parse(d("card", "create", "--board", BOARD, "--title", title, "--json")).id);
  const blockers = [make("Poser le schéma des liens"), make("Exposer l'API des liens")];
  card = make("Montrer les dépendances de chaque carte sur sa page et sur le board");
  for (const by of blockers) d("card", "block", "--id", card, "--by", by);
  const framing = join(instance.instance, "..", "framing.md");
  writeFileSync(framing, "# Cadrage\n");
  const deposit = (id) => d("card", "artifact", "--id", id, "--type", "framing", "--file", framing);
  deposit(card);
  d("card", "decide", "--id", card, "--decision", "framing", "--option", "go", "--seen", String(JSON.parse(d("card", "show", "--id", card, "--json")).seen));
  deposit(blockers[0]);   // another card awaits a verdict: the header adds « À vous : 1 · suivante »
  browser = await chromium.launch(ALONE);
  context = await browser.newContext();
  await instance.signIn(context);
});

after(async () => {
  await browser?.close();
  await instance?.stop();
});

/** The pairs of the header's items whose visible parts cross: each box is cut by the ancestors that clip it. */
const crossings = () => {
  const head = document.querySelector(".page-head");
  const items = head.querySelectorAll(".card-title__text, .card-title button, [data-test=card-meta] > *, .page-head__actions > *");
  const boxes = [...items].map((el) => {
    let { left, right, top, bottom } = el.getBoundingClientRect();
    for (let up = el.parentElement; up && up !== head.parentElement; up = up.parentElement) {
      if (getComputedStyle(up).overflowX === "visible") continue;
      const clip = up.getBoundingClientRect();
      [left, right, top, bottom] = [Math.max(left, clip.left), Math.min(right, clip.right), Math.max(top, clip.top), Math.min(bottom, clip.bottom)];
    }
    // On a narrow header the actions scroll under the column, stuck to their right (card-column.css): what is under it is not seen.
    const column = head.querySelector(".card-column");
    if (column && getComputedStyle(column).position === "sticky" && el.parentElement === column.parentElement && el !== column) right = Math.min(right, column.getBoundingClientRect().left);
    return { name: `${el.className} « ${el.textContent.trim()} »`, left, right, top, bottom };
  }).filter((b) => b.right - b.left > 1 && b.bottom - b.top > 1);
  return boxes.flatMap((a, i) => boxes.slice(i + 1)
    .filter((b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1)
    .map((b) => `${a.name} × ${b.name}`));
};

for (const [width, height] of [[1280, 800], [1440, 900], [390, 844]]) {
  test(`641:C9 nothing in a card's header lies over anything else at ${width} px`, EACH, async () => {
    const page = await context.newPage();
    await page.setViewportSize({ width, height });
    await page.goto(`${instance.url}/cards/${card}`);
    await page.locator("[data-test=card-wait-pill]").waitFor();
    await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
    await page.evaluate(() => document.fonts.ready);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `card-head-${width}.png`) });
    assert.deepEqual(await page.evaluate(crossings), []);
    await page.close();
  });
}
