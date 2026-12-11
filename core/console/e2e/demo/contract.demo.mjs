// The demo walk of the contract's grid (card 308, T3): what the page of a `work` card with three criteria shows on each side's band. It plays on a throwaway
// instance of the code it is given (`E2E_CORE`: the base's, for the before pass; the tree's own otherwise) and says only WHAT to show; `demoShot` says on which side.
// The base does not know the key `contract` and refuses it: the board is written without it before, with it after (`E2E_SIDE`). On both sides the framing
// holds the same three criteria, and the page is the card's own: after, the Contrat line and its matrix; before, the same page, with no such line.
// Not a check of the grid (its tests are): a shot that reads wrong is a failure of the demo, and nothing is deposited but the framing.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";

const BOARD = "gridof";   // an id of the emitted form (6 characters), adopted below
const AFTER = process.env.E2E_SIDE === "after";
const TOML = `[board]
name = "Contrat"
[[types]]
id = "work"
[[types.artifacts]]
id = "framing"
label = "Cadrage"
form = "file"
${AFTER ? 'contract = "Critères d\'acceptation"\n' : ""}[[states]]
id = "review"
label = "En revue"
`;
const FRAMING = `# Cadrage

## Critères d'acceptation

- [C1: test, capture] La grille de la promesse se lit sur la page de la carte
- [C2: test] Un cadrage mal formé est refusé avec sa ligne
- [C3: structure] Le cœur ne nomme aucun type de carte
`;

let instance, browser, folder;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

test("the contract of a card, as its page shows it", { timeout: 300_000 }, async () => {
  mkdirSync(join(instance.instance, "boards"));
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const created = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Une promesse à lire", "--json"));
  const id = String(JSON.parse(created.stdout).id);
  folder = mkdtempSync(join(tmpdir(), "debussy-demo-fixture-"));
  writeFileSync(join(folder, "cadrage.md"), FRAMING);
  const deposit = instance.debussy("card", "artifact", "--id", id, "--type", "framing", "--file", join(folder, "cadrage.md"));
  assert.equal(deposit.status, 0, deposit.stderr);

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/cards/${id}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.locator("[data-test=card-tab-framing]").waitFor({ state: "attached" });
  if (AFTER) {
    if (await page.locator("[data-test=card-course-toggle]").isVisible()) await page.click("[data-test=card-course-toggle]");   // in focus the course is a popover (card 459)
    await page.click("[data-test=card-tab-contract]");
    await page.locator("[data-test=card-contract-row]").first().waitFor();
  }
  await demoShot(page, {
    key: "contract",
    description: "La page d'une carte work à trois critères : l'onglet Contrat après le cadrage",
    expect: "Après, la ligne Contrat ouvre la grille : trois critères, leurs preuves promises ; avant, la page n'a pas cette ligne.",
  });
});
