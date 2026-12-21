// Demo walk of an agent's Réglages panel right after a click on another effort, where the change shows what became of the value. Plays on a throwaway instance of `E2E_CORE` (the base's for the before pass) and says only WHAT to show; `demoShot` says on which side.
// Must hold on both sides: the click is on a segment that exists on the base too, and nothing is asserted of the status that exists only after. Not a check of the panel: a shot that reads wrong is a failure of the demo.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";

const AGENT = "xm7fc1";   // an id of the emitted form, adopted below

let instance, browser;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

test("the settings of an agent, just after the Director chose another effort", { timeout: 300_000 }, async () => {
  mkdirSync(join(instance.instance, "agents"), { recursive: true });
  writeFileSync(join(instance.instance, "agents", `${AGENT}.toml`), 'model = "sonnet"\neffort = "medium"\n');
  assert.equal(instance.adopt("agent", AGENT).status, 0);

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 1400 }, colorScheme: "light" });
  await context.addInitScript(() => localStorage.setItem("nuxt-color-mode", "light"));   // the console reads its theme there, not from the browser
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/agents/${AGENT}`);
  await page.locator("[data-test=agent-rail-settings]").waitFor({ timeout: 60_000 });
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  const effort = page.locator("[data-test=agent-effort] button");
  await effort.nth(3).click();   // « Haut »: after « Défaut », « Bas » and « Moyen »
  await page.waitForFunction(() => document.querySelector("[data-test=agent-effort] button:nth-child(4)")?.getAttribute("aria-pressed") === "true");
  await page.waitForTimeout(600);
  await demoShot(page, {
    key: "reglages",
    description: "Le panneau Réglages d'un agent, juste après le choix d'un autre effort",
    expect: "À côté de l'effort, un état dit où en est la valeur et ce qui reste à faire.",
  });
});
