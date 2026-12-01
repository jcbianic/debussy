// The demo walk of the questionnaire (card 271, T1 and T3): the Questions tab of a card with three questions, and a box of a DAG opened on the
// same questions. It plays on a throwaway instance of the code it is given (`E2E_CORE`: the base's for the before pass, the tree's own
// otherwise) and says only WHAT to show; `demoShot` says on which side. It uses only `data-test`s that exist on both sides.
// Not a check of the questionnaire (its component tests are): nothing is answered, a shot that reads wrong is a failure of the demo.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";

const BOARD = "questn";   // an id of the emitted form (6 characters), adopted below
const TOML = `[board]
name = "Questions"
[[types]]
id = "work"
[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"
[[types.artifacts]]
id = "plan"
label = "Le DAG"
form = "dag"
interactive = "always"
[[states]]
id = "framing"
`;
const question = (head, id, text, why) => `${head}\nid = '${id}'\ntext = '${text}'\ncontext = 'Ce qui est demandé.'\noptions = [{id = 'x', label = 'Option X'}, {id = 'y', label = 'Option Y'}]\nrecommend = 'x'\nwhy = '${why}'\n`;
const THREE = [["q1", "Quelle portée ?", "Elle commande la suite."], ["q2", "Quelles couleurs ?", "Elles suivent la charte."], ["q3", "Quelle référence ?", "Elle sert de repère."]];
const QUESTIONS = THREE.map(([id, text, why]) => question("[[questions]]", id, text, why)).join("");
const PLAN = `[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n${THREE.map(([id, text, why]) => question("[[nodes.questions]]", id, text, why)).join("")}`;

let instance, browser, folder;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

test("the questions of a card, in its tab and in a box of its DAG", { timeout: 300_000 }, async () => {
  mkdirSync(join(instance.instance, "boards"));
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const created = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Des questions à trancher", "--json"));
  const id = String(JSON.parse(created.stdout).id);
  folder = mkdtempSync(join(tmpdir(), "debussy-demo-fixture-"));
  for (const [type, name, text] of [["questions", "questions.toml", QUESTIONS], ["plan", "plan.toml", PLAN]]) {
    writeFileSync(join(folder, name), text);
    const deposit = instance.debussy("card", "artifact", "--id", id, "--type", type, "--file", join(folder, name));
    assert.equal(deposit.status, 0, deposit.stderr);
  }
  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, colorScheme: "light" });
  await context.addInitScript(() => localStorage.setItem("nuxt-color-mode", "system"));   // the console is dark by default: « Auto » follows the light scheme above
  await instance.signIn(context);
  const page = await context.newPage();
  const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);

  await page.goto(`${instance.url}/boards/${BOARD}/cards/${id}/artifacts/questions/1`);
  await page.locator("[data-test=card-question-q1]").waitFor();
  await hydrated();
  await demoShot(page, {
    key: "questionnaire",
    description: "L'onglet Questions d'une carte à trois questions",
    expect: "Les options sont des lignes à bouton radio, la conseillée porte sa raison, les questions sont numérotées en colonne.",
  });

  await page.click("[data-test=card-answer-other-q1]");
  await demoShot(page, {
    key: "other",
    description: "« Autre… » cliqué sur la première question",
    expect: "Avant, rien ne s'ouvre et le focus reste sur le bouton ; après, le champ est ouvert sous l'option, avec le focus.",
  });

  await page.goto(`${instance.url}/boards/${BOARD}/cards/${id}?vue=plan`);
  await page.locator("[data-test=card-dag-box-a]").waitFor();
  await hydrated();
  await page.click("[data-test=card-dag-box-a]");
  await page.locator("[data-test=card-question-q1]").waitFor();
  await demoShot(page, {
    key: "dag-box",
    description: "Une boîte du DAG ouverte sur les mêmes questions",
    expect: "Les questions de la boîte ont la même apparence que celles de l'onglet Questions.",
  });
});
