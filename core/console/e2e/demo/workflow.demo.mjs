// The demo walk of a board's workflow (card 277): who steps in at each state, and what it takes to enter it. It plays on a throwaway instance of the code it is
// given (`E2E_CORE`: the base's, for the before pass; the tree's own otherwise) and says only WHAT to show; `demoShot` says on which side.
// The board is the Debussy board's cycle, its states and its posts, with the recruits of its states (`[[states]] recruits`, which the base does not read: before, the page
// shows the board without them). `DEMO_AVATARS`: a folder of images named `<face>.png` for the agents' faces, otherwise a plain colour each.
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
const AGENTS = { nv44jn: ["Beethoven", "beethoven"], e3vfdd: ["Bach", "bach"], d2sxs8: ["Schubert", "schubert"], bzqavy: ["Clara Schumann", "clara-schumann"], nnr11q: ["Chopin", "chopin"], d7tkfy: ["Farrenc", "louise-farrenc"], xm7fc1: ["Vivaldi", "vivaldi"], f411hp: ["Lili Boulanger", "lili-boulanger"], g22xge: ["Tchaïkovski", "tchaikovsky"] };
const STATES = [
  ["framing", "Cadrage", [], "", ["bzqavy", "nnr11q"], ""], ["go", "En attente du Go", ["framing"], 'when = { artifact = "framing" }', [], ""],
  ["plan", "Plan", ["framing", "go"], 'when = { decision = "framing" }\ndemandable = ["prototype"]', ["d7tkfy"], ""],
  ["implement", "Implémentation", ["plan", "review", "validation"], 'when = [{ decision = "framing" }, { artifact = "build-plan" }]', ["xm7fc1"], ""],
  ["review", "Revue", ["implement"], 'when = { artifact = "pr" }', ["f411hp"], ""], ["proof", "Preuve", ["review"], 'when = { artifact = "review" }', ["g22xge"], ""],
  ["validation", "À valider", ["proof"], 'demandable = ["demo"]', [], ""],
  ["landing", "Atterrissage", ["validation"], 'when = [{ decision = "validation" }, { artifact = "pr" }]\nsteward = { agents = "d2sxs8", brief = "Atterrit." }', [], ""],
  ["delivered", "Livrée", ["landing"], 'when = { children = "ended" }\nend = "success"', [], ""],
  ["closed", "Fermée", ["framing", "go", "plan", "implement", "review", "proof", "validation", "landing"], 'end = "failure"', [], ""],
];
const q = (l) => `[${l.map((x) => `"${x}"`).join(", ")}]`;
const TOML = `[board]
name = "Debussy"
description = "Faire évoluer le produit Debussy : cadrage, verdict, construction, démo, validation, atterrissage par PR, livraison."
icon = "music"
color = "orange"
recruits = ${q(["nnr11q", "xm7fc1", "d7tkfy", "bzqavy", "f411hp", "g22xge"])}
steward = { agents = "nv44jn", brief = "Tu es le steward de ce board." }
[watch]
steward = { agents = "nv44jn", brief = "Tu surveilles ses cartes arrêtées." }
stalled = "15m"
${STATES.map(([id, label, from, extra, recruits]) => `[[states]]\nid = "${id}"\nlabel = "${label}"\n${from.length ? `from = ${q(from)}\n` : ""}${extra}\n${recruits.length ? `recruits = ${q(recruits)}\n` : ""}`).join("")}
[[columns]]
id = "frame"
label = "Cadrage"
states = ["framing", "go"]
[[columns]]
id = "build"
label = "Construction"
states = ["plan", "implement", "review", "proof"]
[[columns]]
id = "ship"
label = "Livraison"
states = ["validation", "landing", "delivered", "closed"]
[[types]]
id = "work"
handler = { agents = "e3vfdd", brief = "Tu orchestres." }
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.artifacts]]
id = "build-plan"
label = "Le plan de construction"
[[types.artifacts]]
id = "review"
label = "La revue"
[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"
[[types.artifacts]]
id = "prototype"
label = "Le prototype"
form = "prototype"
[[types.artifacts]]
id = "demo"
label = "Avant / Après"
form = "captures"
axes = { viewport = ["desktop", "mobile"], theme = ["light", "dark"] }
default = { viewport = "desktop", theme = "light" }
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser le cadrage", note = true }]
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]
[[types]]
id = "quick"
states = ["framing", "go", "implement", "validation", "landing", "delivered", "closed"]
from = { implement = ["go"], validation = ["implement"] }
handler = { agents = "e3vfdd", brief = "Tu orchestres vite." }
[[types]]
id = "large"
states = ["framing", "go", "delivered", "closed"]
from = { delivered = ["go"] }
handler = { agents = "e3vfdd", brief = "Tu découpes." }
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

test("the workflow of a board, who steps in at each state and what it takes to enter", { timeout: 300_000 }, async () => {
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  mkdirSync(join(instance.instance, "agents"), { recursive: true });
  mkdirSync(join(instance.instance, "avatars"), { recursive: true });
  const colours = [[200, 80, 60], [60, 160, 90], [60, 90, 200], [180, 140, 40], [140, 60, 180], [40, 150, 160], [200, 90, 140], [90, 90, 90], [120, 170, 60]];
  Object.entries(AGENTS).forEach(([id, [name, face]], i) => {
    const from = process.env.DEMO_AVATARS && join(process.env.DEMO_AVATARS, `${face}.png`);
    if (from && existsSync(from)) copyFileSync(from, join(instance.instance, "avatars", `${face}.png`));
    else writeFileSync(join(instance.instance, "avatars", `${face}.png`), solid(64, 64, colours[i % colours.length]));
    writeFileSync(join(instance.instance, "agents", `${id}.toml`), 'department = "Demo"\n');
    mkdirSync(join(instance.instance, "personas"), { recursive: true });
    writeFileSync(join(instance.instance, "personas", `${id}.toml`), `name = "${name}"\nface = "avatars/${face}.png"\n`);
    appendFileSync(join(instance.instance, "cast.toml"), `${id} = "${id}"\n`);
  });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: Number(process.env.DEMO_WIDTH) || 1440, height: Number(process.env.DEMO_HEIGHT) || 1000 } });
  await instance.signIn(context);
  if (process.env.DEMO_LIGHT) await context.addInitScript(() => localStorage.setItem("nuxt-color-mode", "light"));   // the theme of the prototype's first view
  const page = await context.newPage();
  await page.goto(`${instance.url}/instance/boards/${BOARD}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.locator("[data-test=board-settings-states] .board-fold__head").click();   // its section is folded by default
  await page.locator("[data-test=board-flow]").waitFor();
  await page.locator("[data-test=board-flow-state-plan]").waitFor({ timeout: 60_000 });
  const shot = async (name, key, description, expect) => { await demoShot(page, { key, description, expect }); if (process.env.DEMO_OUT) { mkdirSync(process.env.DEMO_OUT, { recursive: true }); await page.waitForTimeout(400); await page.screenshot({ path: join(process.env.DEMO_OUT, `${name}.png`), fullPage: !process.env.DEMO_VIEWPORT }); } };
  await page.evaluate(() => scrollTo(0, 0));
  await shot("0-all", "workflow", "Le workflow du board, tous les types", "Les gates, les visages et la bande se lisent sans clic.");
  await page.locator("[data-test=board-flow-type] button", { hasText: "work" }).click();
  await page.locator("[data-test=board-flow-state-plan]").click();
  await shot("1-work-plan", "workflow-work", "Le type work, l'état Plan choisi", "Votre marque sur Plan et Atterrissage, « même verdict » sur Implémentation ; les faits disent qui intervient.");
  await page.evaluate(() => scrollTo(0, 0));
  await shot("1b-top", "workflow-top", "Le haut de la page, un état choisi", "La carte d'en-tête du board reste entière, le rail dit l'état choisi.");
  await page.locator("[data-test=board-who] [data-agent=xm7fc1]").click();
  await shot("2-lit", "workflow-lit", "Vivaldi allumé", "Seuls les états de Vivaldi restent allumés ; son nom, avec sa croix, est près du sélecteur.");
  await page.locator("[data-test=board-flow-lit]").click();
  await page.locator("[data-test=board-who] [data-agent=dir]").click();
  await shot("4-director", "workflow-director", "Vous allumé", "Les gates de vos verdicts restent allumées.");
  await page.locator("[data-test=board-flow-state-review]").click();
  if (Number(process.env.DEMO_WIDTH) < 1100) {   // narrow: the rail is a panel, opened from the header
    await page.locator("[data-test=aside-open]").click();
    await page.waitForTimeout(500);
    await shot("6-rail", "workflow-rail", "Le tiroir « Board » étroit", "Les faits de l'état choisi sont dans le tiroir.");
    await page.keyboard.press("Escape");
    await page.locator("[data-test=board-steward-pill]").scrollIntoViewIfNeeded();
  }
  await page.locator("[data-test=board-steward-pill]").click();
  if (Number(process.env.DEMO_WIDTH) >= 1100) {
    await page.locator("[data-test=board-talk-docked]").waitFor();
    await page.locator("[data-test=board-flow-state-plan]").scrollIntoViewIfNeeded();
  } else await page.waitForTimeout(600);
  await shot("5-talk", "workflow-talk", "La conversation avec le Steward, à côté du dessin", "Le dessin reste visible et cliquable ; le rail est replié, la navigation en icônes.");
  if (Number(process.env.DEMO_WIDTH) >= 1100 && process.env.DEMO_STEWARD) {   // the steward born by a first message: its pill says its state
    await page.locator("[data-test=board-talk] textarea, textarea[data-test=board-talk]").first().fill("Où en est le board ?");
    await page.keyboard.press("Enter");
    await page.locator("[data-test=board-steward-presence]").waitFor({ timeout: 60_000 });
    await page.evaluate(() => scrollTo(0, 0));
    await shot("7-steward", "workflow-steward", "Le Board Steward né, sa pastille dit son état", "Visage, nom et « au repos » dans la carte d'en-tête.");
  }
});
