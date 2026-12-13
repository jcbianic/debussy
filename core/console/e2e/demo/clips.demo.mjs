// The demo walk of a proof made of clips (card 507, T1): a board of captures, two filmed clips deposited, the card's tab showing them side by side.
// It plays on a throwaway instance of the code it is given (`E2E_CORE`) and says only WHAT to show; `demoShot` says on which side. The shot is a PNG,
// not a clip: until the instance runs the code that accepts a clip, it could not deposit its own proof in that format (card 507, R1).
// On the base, the deposit of a clip is refused: the walk tolerates that refusal and no other (status 0, or `IMAGE` in stderr), and then shows a page with
// no capture; on the tree it shows two players, the curtain and the zone off. It clicks nothing.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";
import { filmed } from "../webm.mjs";

const BOARD = "clipsx";   // an id of the emitted form (6 characters), adopted below
const TOML = `[board]
name = "Clips"
[[types]]
id = "work"
[[types.artifacts]]
id = "screens"
label = "Les parcours"
form = "captures"
[[states]]
id = "review"
label = "En revue"
`;
const SHOT = (file, side) => `[[shots]]\nfile = "${file}"\nkey = "parcours"\ndescription = "Le parcours"\nexpect = "Les deux clips se lisent côte à côte."\nside = "${side}"\nref = "${side === "before" ? "v5" : "card-507"}"\n`;

let instance, browser, folder;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

test("a proof of two clips, as the card's tab shows it", { timeout: 300_000 }, async () => {
  mkdirSync(join(instance.instance, "boards"));
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const created = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Un parcours à comparer", "--json"));
  const id = String(JSON.parse(created.stdout).id);
  browser = await chromium.launch();
  folder = mkdtempSync(join(tmpdir(), "debussy-demo-fixture-"));
  const files = [["x-before.webm", [200, 80, 60], "before"], ["x-after.webm", [60, 160, 90], "after"]];
  for (const [name, rgb] of files) await filmed(browser, join(folder, name), { seconds: 2, rgb });
  writeFileSync(join(folder, "manifeste.toml"), `commit = "c0ffee1"\n${files.map(([name, , side]) => SHOT(name, side)).join("")}`);
  const deposit = instance.debussy("card", "artifact", "--id", id, "--type", "screens", "--file", join(folder, "manifeste.toml"), ...files.flatMap(([name]) => ["--file", join(folder, name)]));
  // The base refuses a clip (`IMAGE`): that refusal is the "before", and the only failure the walk tolerates.
  assert.ok(deposit.status === 0 || /IMAGE/.test(deposit.stderr), deposit.stderr);

  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/boards/${BOARD}/cards/${id}/artifacts/screens/1`);
  await page.locator("[data-test=card-captures]").waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await demoShot(page, {
    key: "clips",
    description: "Deux clips côte à côte ; le Balayage et la Zone sont indisponibles, la console dit pourquoi",
    expect: "Deux lecteurs vidéo, l'avant et l'après, et la ligne « indisponibles sur une vidéo ».",
  });
});
