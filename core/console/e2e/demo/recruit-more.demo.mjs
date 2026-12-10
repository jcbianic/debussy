// The demo walk of the « +N » chip of a board's header (card 454): the team goes past five faces, so « +N » shows beside the « ⋯ » button, and it is round like it.
// It plays on a throwaway instance of the code it is given (`E2E_CORE`: the base's, for the before pass; the tree's own otherwise) and says only WHAT to show;
// `demoShot` says on which side. `DEMO_AVATARS`: a folder of images named `<face>.png` for the agents' faces, otherwise a plain colour each.
// Not a check of the page (its components' tests are): a shot that reads wrong is a failure of the demo, and nothing is deposited.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { appendFileSync, copyFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";
import { solid } from "../png.mjs";

const BOARD = "rr0xwy";
const AGENTS = { nv44jn: ["Beethoven", "beethoven"], e3vfdd: ["Bach", "bach"], bzqavy: ["Clara Schumann", "clara-schumann"], nnr11q: ["Chopin", "chopin"], d7tkfy: ["Farrenc", "louise-farrenc"], xm7fc1: ["Vivaldi", "vivaldi"], f411hp: ["Lili Boulanger", "lili-boulanger"], g22xge: ["Tchaïkovski", "tchaikovsky"] };
const q = (l) => `[${l.map((x) => `"${x}"`).join(", ")}]`;
// The recruits are the board's (`recruits`), posted in its states (`[[states]] recruits`): seven of them, so five faces, then « +2 ».
const TOML = `[board]
name = "Debussy"
description = "Faire évoluer le produit Debussy."
icon = "music"
color = "orange"
recruits = ${q(["bzqavy", "nnr11q", "d7tkfy", "xm7fc1", "f411hp", "g22xge", "e3vfdd"])}
steward = { agents = "nv44jn", brief = "Tu es le steward de ce board." }
[[states]]
id = "framing"
label = "Cadrage"
recruits = ${q(["bzqavy", "nnr11q", "d7tkfy", "xm7fc1"])}
[[states]]
id = "plan"
label = "Plan"
from = ["framing"]
recruits = ${q(["f411hp", "g22xge", "e3vfdd"])}
[[states]]
id = "delivered"
label = "Livrée"
from = ["plan"]
end = "success"
[[columns]]
id = "all"
label = "Cartes"
states = ["framing", "plan", "delivered"]
[[types]]
id = "work"
handler = { agents = "e3vfdd", brief = "Tu orchestres." }
`;

let instance, browser;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

test("the « +N » chip of a board's header, round beside the « ⋯ » button", { timeout: 300_000 }, async () => {
  for (const d of ["boards", "agents", "avatars", "personas"]) mkdirSync(join(instance.instance, d), { recursive: true });
  const colours = [[200, 80, 60], [60, 160, 90], [60, 90, 200], [180, 140, 40], [140, 60, 180], [40, 150, 160], [200, 90, 140], [90, 90, 90]];
  Object.entries(AGENTS).forEach(([id, [name, face]], i) => {
    const from = process.env.DEMO_AVATARS && join(process.env.DEMO_AVATARS, `${face}.png`);
    if (from && existsSync(from)) copyFileSync(from, join(instance.instance, "avatars", `${face}.png`));
    else writeFileSync(join(instance.instance, "avatars", `${face}.png`), solid(64, 64, colours[i % colours.length]));
    writeFileSync(join(instance.instance, "agents", `${id}.toml`), 'department = "Demo"\n');
    writeFileSync(join(instance.instance, "personas", `${id}.toml`), `name = "${name}"\nface = "avatars/${face}.png"\n`);
    appendFileSync(join(instance.instance, "cast.toml"), `${id} = "${id}"\n`);
  });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: Number(process.env.DEMO_WIDTH) || 1440, height: Number(process.env.DEMO_HEIGHT) || 1000 } });
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/boards/${BOARD}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  const chip = page.locator("[data-test=board-recruit-more]");
  await chip.waitFor({ timeout: 60_000 });
  assert.match(await chip.innerText(), /\+\d/, "the team goes past five faces: the chip says « +N »");
  await demoShot(page, { key: "pastille", description: "L'en-tête du board, équipe de plus de cinq agents", expect: "La pastille « +N » est ronde, comme le bouton « ⋯ » voisin." });
});
