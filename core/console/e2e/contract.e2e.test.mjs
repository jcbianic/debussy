// End to end, a card's contract grid (card 309): a capture that cites a criterion in its `expect` makes the Capture box « à voir » and a click opens
// the captures at that step; a finding `[Rn: Cn]` of the review contests its row, whatever its test says, and a click opens the review at the
// finding's line; a finding naming no criterion lands in « Hors contrat ». Everything is started by `debussy start` (ledger, gateway, console), with
// a real browser, and stopped by `debussy stop`. Run alone: `node --test e2e/contract.e2e.test.mjs` (through `debussy run`).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";
import { solid } from "./png.mjs";

const BOARD = "cn7bd1";   // a board's file at an id of the emitted form, which a new ledger adopts (ADR 0076)
const TOML = `[board]
name = "Le contrat"
[[types]]
id = "work"
[[types.artifacts]]
id = "framing"
label = "Cadrage"
contract = "Critères d'acceptation"
[[types.artifacts]]
id = "review"
label = "Revue"
findings = true
[[types.artifacts]]
id = "screens"
label = "Les écrans"
form = "captures"
axes = { device = ["mobile", "desktop"] }
[[states]]
id = "framing"
label = "Cadrage"
`;
const FRAMING = "# Cadrage\n\n## Critères d'acceptation\n\n- [C1: test] le tri tient les égalités\n- [C2: capture] l'accueil se lit\n";
const REVIEW = "# Revue\n\n- [R1: C1] le tri oublie les égalités\n- [R2] une remarque hors contrat\n";

let instance, browser, page, card;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });   // the first `debussy start` builds the console
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0, "the board is not adopted");
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const made = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Le tri", "--type", "work", "--json"));
  card = JSON.parse(made.stdout).id;
  const dir = join(instance.instance, "..", "depot");
  mkdirSync(dir, { recursive: true });
  const files = { framing: join(dir, "cadrage.md"), review: join(dir, "revue.md"), manifest: join(dir, "manifeste.toml"), accueil: join(dir, "accueil.png") };
  writeFileSync(files.framing, FRAMING);
  writeFileSync(files.review, REVIEW);
  writeFileSync(files.accueil, solid(40, 60, [90, 120, 160]));
  writeFileSync(files.manifest, `commit = "c0ffee2"\n[[shots]]\nfile = "accueil.png"\nkey = "accueil"\ndescription = "L'accueil"\nexpect = "C2 : l'accueil se lit"\nconfig = "device=desktop"\nside = "after"\nref = "card-${card}"\n`);
  const deposit = (...args) => assert.equal(instance.debussy("card", "artifact", "--id", String(card), ...args).status, 0, `deposit ${args}`);
  deposit("--type", "framing", "--file", files.framing);
  deposit("--type", "review", "--file", files.review);
  deposit("--type", "screens", "--file", files.manifest, "--file", files.accueil);
  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await instance.signIn(context);
  page = await context.newPage();
}, { timeout: 900_000 });
after(stopAll);

const grid = async () => {
  await page.goto(`${instance.url}/cards/${card}?vue=contract`);
  await page.locator("[data-test=card-contract]").waitFor();
};

test("309:C2 a box to see opens the captures at its step", { timeout: 120_000 }, async () => {
  await grid();
  const box = page.locator("[data-criterion=C2] [data-test=card-contract-cell-capture]");
  assert.match(await box.innerText(), /à voir/);
  await box.locator("[data-test=card-contract-shot]").click();
  await page.waitForURL("**/cards/*?vue=screens*");
  await page.locator("[data-test=card-id-name]").waitFor();
  assert.match(await page.locator("[data-test=card-id-name]").innerText(), /L'accueil/);
});

test("309:C3 a contested box opens the review at the finding", { timeout: 120_000 }, async () => {
  await grid();
  const row = page.locator("[data-criterion=C1]");
  assert.equal(await row.getAttribute("data-contested"), "true");
  assert.equal(await row.locator("[data-test=card-contract-cell-review]").getAttribute("data-tone"), "alert");
  assert.match(await row.locator("[data-test=card-contract-cell-review]").innerText(), /contesté/);
  await row.locator("[data-test=card-contract-finding]").click();
  await page.waitForURL("**/artifacts/review/1?*#L3");
  await page.locator("#L3").waitFor();
  assert.match(await page.locator("#L3").innerText(), /le tri oublie les égalités/);
});

test("309:C3 a finding naming no criterion is listed off contract, in a neutral tone", { timeout: 120_000 }, async () => {
  await grid();
  const off = page.locator("[data-test=card-contract-off]");
  assert.equal(await off.getAttribute("data-tone"), "neutral");
  assert.match(await off.innerText(), /Constats hors contrat · 1/);
  assert.match(await off.locator("[data-test=card-contract-off-item]").innerText(), /R2/);
  assert.equal(await page.locator("[data-criterion=C2]").getAttribute("data-contested"), null);
});
