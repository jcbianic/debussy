// The demo walk of the mentions search (card 447): the composer of the Home's « + Demande », its list of suggestions open after `@` (an agent) and `#` (a card)
// with a typo, or an accent left out. It plays on a throwaway instance of the code it is given (`E2E_CORE`: the base's for the before pass, the tree's own
// otherwise) and says only WHAT to show; the shots are the whole page. It uses only `data-test`s that exist on both sides.
// Not a check of the search (its tests are): nothing is sent, a shot that reads wrong is a failure of the demo.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { appendFileSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";
import { solid } from "../png.mjs";

const BOARD = "mentns";   // an id of the emitted form (6 characters), adopted below
const AGENTS = { xm7fc1: ["Vivaldi", "vivaldi"], g22xge: ["Tchaïkovski", "tchaikovsky"], d2sxs8: ["Schubert", "schubert"] };
const TOML = '[board]\nname = "Mentions"\nsteward = { agents = "d2sxs8", brief = "Tu es le steward." }\n[[types]]\nid = "work"\n[[states]]\nid = "framing"\n';

let instance, browser;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

test("the suggestions after @ and #, with a typo or a missing accent", { timeout: 300_000 }, async () => {
  for (const d of ["boards", "agents", "avatars", "personas"]) mkdirSync(join(instance.instance, d), { recursive: true });
  Object.entries(AGENTS).forEach(([id, [name, face]], i) => {
    writeFileSync(join(instance.instance, "avatars", `${face}.png`), solid(64, 64, [[200, 80, 60], [60, 90, 200], [60, 160, 90]][i]));
    writeFileSync(join(instance.instance, "agents", `${id}.toml`), 'department = "Demo"\n');
    writeFileSync(join(instance.instance, "personas", `${id}.toml`), `name = "${name}"\nface = "avatars/${face}.png"\n`);
    appendFileSync(join(instance.instance, "cast.toml"), `${id} = "${id}"\n`);
  });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  for (const title of ["Évolution du plan", "Autre sujet"]) await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", title, "--json"));

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: "light" });   // desktop, light
  await context.addInitScript(() => localStorage.setItem("nuxt-color-mode", "light"));
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.locator("[data-test=home-demand-open]").click();
  const text = page.locator("[data-test=home-demand-dialog] textarea").first();
  await text.waitFor({ timeout: 60_000 });

  const shot = async (key, typed, description, expect) => {
    await text.fill("");
    await text.pressSequentially(typed, { delay: 40 });
    await page.waitForTimeout(1200);   // the list reads the agents or asks the search, then draws
    const side = process.env.E2E_SIDE;
    const dir = process.env.E2E_SHOTS;
    if (!dir) return;
    mkdirSync(dir, { recursive: true });
    const file = `${key}-${side}.png`;
    await page.screenshot({ path: join(dir, file), fullPage: true });
    const q = (s) => JSON.stringify(s);
    appendFileSync(join(dir, "manifeste.toml"), `[[shots]]\nfile = ${q(file)}\nkey = ${q(key)}\nside = ${q(side)}\n${process.env.E2E_REF ? `ref = ${q(process.env.E2E_REF)}\n` : ""}description = ${q(description)}\nexpect = ${q(expect)}\n\n`);
  };
  await shot("agent-faute", "@vivadli", "« @vivadli » (une faute) dans le compositeur", "Avant, aucune suggestion ; après, Vivaldi est proposé.");
  await shot("agent-accent", "@tchaikov", "« @tchaikov » (sans le tréma de Tchaïkovski)", "Avant, aucune suggestion ; après, Tchaïkovski est proposé.");
  await shot("carte-faute", "#evolutoin", "« #evolutoin » (une faute sur « Évolution du plan »)", "Avant, aucune carte ; après, la carte « Évolution du plan » est proposée.");
});
