// The demo walk of the Library's Sources page (card 283): a source whose copy is behind its repository, then read again by « Vérifier ».
// It plays on a throwaway instance of the code it is given (`E2E_CORE`); the source is a local repository the copy was cloned from, so nothing
// reaches the network. It holds on both sides: the page and its button exist before the change; only the « Lue » column is new.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { appendFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";

let instance, browser, folder;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });
after(stopAll);

const git = (cwd, ...args) => { const r = spawnSync("git", ["-c", "user.name=demo", "-c", "user.email=demo@example.com", ...args], { cwd, encoding: "utf8" }); assert.equal(r.status, 0, r.stderr); };
const skin = (root, dir, words) => { mkdirSync(join(root, dir), { recursive: true }); for (const w of words) writeFileSync(join(root, dir, `${w}.toml`), `name = "${w}"\n`); };

test("a source behind its repository, then read again", { timeout: 300_000 }, async () => {
  folder = mkdtempSync(join(tmpdir(), "debussy-demo-sources-"));
  const remote = join(folder, "remote");
  mkdirSync(remote);
  git(remote, "init", "-q", "-b", "main");
  skin(remote, "palettes", ["dusk", "dawn"]); skin(remote, "styles", ["mono"]);
  git(remote, "add", "-A"); git(remote, "commit", "-q", "-m", "first");
  // The instance keeps its sources' copies in <runtime>/library/sources, the runtime sitting beside the instance's folder (`instanceEnv`).
  const runtime = join(dirname(instance.instance), "runtime");
  const copy = join(runtime, "library", "sources", "acme--skins");
  mkdirSync(join(runtime, "library", "sources"), { recursive: true });
  git(folder, "clone", "-q", "--depth", "1", `file://${remote}`, copy);
  appendFileSync(join(instance.instance, "library.toml"), '[[source]]\nsource = "acme/skins"\n');
  skin(remote, "palettes", ["noon", "night", "rose", "sage", "ink"]); skin(remote, "styles", ["serif", "mono2", "round", "sharp", "soft"]);
  git(remote, "add", "-A"); git(remote, "commit", "-q", "-m", "more skins");   // the repository moved on; the copy has not

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/library/sources`);
  await page.locator("[data-test=library-source]").waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await demoShot(page, { key: "sources-stale", description: "La source branchée, sa copie en retard sur son dépôt (2 palettes, 1 style)", expect: "La ligne offre 2 palettes et 1 style ; après le changement, la colonne « Lue » dit l'âge de la copie." });
  await page.locator("[data-test=skills-check]").click();
  await page.waitForFunction(() => /7/.test(document.querySelector("[data-test=library-source]")?.textContent ?? ""), null, { timeout: 30_000 });
  await demoShot(page, { key: "sources-refreshed", description: "Après « Vérifier » : la copie a rejoint son dépôt (7 palettes, 6 styles)", expect: "La ligne offre 7 palettes et 6 styles." });
});
