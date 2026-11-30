// The demo walk of the captures viewer (card 238, T3): what a card's captures page shows on each side's band. It plays on a throwaway instance of the
// code it is given (`E2E_CORE`: the base's, for the before pass; the tree's own otherwise) and says only WHAT to show; `demoShot` says on which side.
// It must hold on both sides: it shows the page where the change appears, and clicks nothing that exists only after it.
// Not a check of the viewer (its component test is): a shot that reads wrong is a failure of the demo, and nothing is deposited.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";
import { solid } from "../png.mjs";

const BOARD = "captur";   // an id of the emitted form (6 characters), adopted below
const TOML = `[board]
name = "Écrans"
[[types]]
id = "work"
[[types.artifacts]]
id = "screens"
label = "Les écrans"
form = "captures"
axes = { viewport = ["desktop", "mobile"], theme = ["light", "dark"] }
default = { viewport = "desktop", theme = "light" }
[[states]]
id = "review"
label = "En revue"
`;
const SHOT = (file, side) => `[[shots]]\nfile = "${file}"\nkey = "board"\ndescription = "Le board"\nexpect = "La colonne Activité tient sans déborder."\nside = "${side}"\nref = "${side === "before" ? "v5" : "card-8"}"\n`;

let instance, browser, folder;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

test("the captures of a card, as its viewer shows them", { timeout: 300_000 }, async () => {
  mkdirSync(join(instance.instance, "boards"));
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const created = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Des captures à voir", "--json"));
  const id = String(JSON.parse(created.stdout).id);
  folder = mkdtempSync(join(tmpdir(), "debussy-demo-fixture-"));
  const files = [["avant.png", [200, 80, 60], "before"], ["apres.png", [60, 160, 90], "after"]];
  for (const [name, rgb] of files) writeFileSync(join(folder, name), solid(900, 560, rgb));
  writeFileSync(join(folder, "manifeste.toml"), `commit = "c0ffee1"\n${files.map(([name, , side]) => SHOT(name, side)).join("")}`);
  const deposit = instance.debussy("card", "artifact", "--id", id, "--type", "screens", "--file", join(folder, "manifeste.toml"), ...files.flatMap(([name]) => ["--file", join(folder, name)]));
  assert.equal(deposit.status, 0, deposit.stderr);

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/boards/${BOARD}/cards/${id}/artifacts/screens/1`);
  await page.locator("[data-test=card-captures]").waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await demoShot(page, {
    key: "captures",
    description: "La visionneuse des captures d'une carte, l'avant et l'après",
    expect: "Le bandeau de chaque côté dit d'où vient la capture.",
  });
});
