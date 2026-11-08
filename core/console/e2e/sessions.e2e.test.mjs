// De bout en bout : tout est démarré par `debussy start --build` (registre, build neuf de la console, passerelle, console), avec un faux
// `claude` et un vrai navigateur. Prérequis : `uv sync` dans core/ et `pnpm install` ici. Lancer : `pnpm e2e`.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const here = dirname(fileURLToPath(import.meta.url));
const consoleDir = join(here, "..");
const core = join(consoleDir, "..");
const GATEWAY = Number(process.env.E2E_GATEWAY_PORT ?? 3161);
const CONSOLE = Number(process.env.E2E_CONSOLE_PORT ?? 3160);
const BASE = `http://127.0.0.1:${CONSOLE}`;

const procs = [];
let tmp, browser, page, errors;

async function until(url, what) {
  for (let i = 0; i < 600; i++) {   // la première fois, `debussy start` construit la console
    try { if ((await fetch(url)).ok) return; } catch { /* pas encore */ }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`${what} ne répond pas (${url})`);
}

before(async () => {
  tmp = mkdtempSync(join(tmpdir(), "debussy-e2e-"));
  // L'état (le registre, les journaux des runs) va dans un dossier jetable ; le code reste celui du dépôt.
  const env = { ...process.env, DEBUSSY_RUNTIME: join(tmp, "runtime"), DEBUSSY_CLAUDE: join(here, "fake-claude.py") };
  procs.push(spawn("uv", ["run", "debussy", "start", "--build", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: "inherit" }));
  await until(`http://127.0.0.1:${GATEWAY}/health`, "la passerelle");
  await until(BASE, "la console");
  browser = await chromium.launch();
  page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
  errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
});

after(async () => {
  await browser?.close();
  for (const p of procs) p.kill("SIGINT");   // Ctrl-C : `debussy start` stops the gateway and the console
  await new Promise((r) => setTimeout(r, 3000));
  if (tmp) rmSync(tmp, { recursive: true, force: true });
});

const row = (name) => page.locator("[data-test=session-row]", { hasText: name });

test("`debussy start` created the ledger in the runtime folder", () => {
  assert.ok(existsSync(join(tmp, "runtime", "debussy.sqlite")));
});

test("the index is empty at first, with the shell of the V2: sidebar and header", async () => {
  await page.goto(BASE);
  await page.getByText("Aucune session ouverte.").waitFor();
  assert.match(await page.locator("[data-test=capacity]").innerText(), /0\/4 en cours/);
  await page.locator("#rail").waitFor();
  assert.equal(await page.locator("#rail nav a").count(), 1);
  assert.match(page.url(), /\/sessions$/);   // l'accueil mène à la première brique
  assert.equal(await page.locator("nav[aria-label=\"Fil d'Ariane\"]").innerText(), "Sessions");
});

test("creating a session lands on its page and the answer comes", async () => {
  await page.click("[data-test=new-session]");
  assert.equal(await page.locator("button:has-text('Démarrer')").isDisabled(), true);   // the first message is the only required field
  await page.fill("textarea", "bonjour la session");
  await page.getByText("Plus d'options").click();
  await page.fill("[data-test=name]", "demo");
  await page.fill("input[placeholder=\"/chemin/du/projet\"]", tmp);
  await page.fill("input[placeholder=facultatif]", "fil-1");
  await page.click("button:has-text('Démarrer')");
  await page.waitForURL("**/sessions/demo");
  await page.getByText("Réponse à : bonjour la session").waitFor({ timeout: 20000 });
  assert.match(await page.locator("[data-test=status]").innerText(), /done/);
  assert.match(await page.locator("[data-test=id]").innerText(), /^[0-9a-f-]{36}$/);
  const head = await page.locator("[data-test=meta]").innerText();
  assert.match(head, /owner director/);
  assert.match(head, /fil fil-1/);
  assert.match(await page.locator("nav[aria-label=\"Fil d'Ariane\"]").innerText(), /Sessions\s+demo/);
});

test("the index shows the session's characteristics: id, owner, thread, folder, model", async () => {
  await page.goto(BASE);
  const r = row("demo");
  await r.waitFor();
  const text = await r.innerText();
  assert.match(text, /done/);
  assert.match(text, /director/);
  assert.match(text, /fil-1/);
  assert.match(text, /sonnet/);
  assert.match(await r.locator("[data-test=id]").innerText(), /^[0-9a-f]{8}$/);
  assert.match(text, /\$0\.03/);
});

test("the search and the status filter narrow the table", async () => {
  await page.fill("[data-test=search]", "inconnu");
  await page.getByText("Aucune session ne correspond.").waitFor();
  await page.fill("[data-test=search]", "fil-1");
  await row("demo").waitFor();
  await page.click("button:has-text('En cours')");
  await page.getByText("Aucune session ne correspond.").waitFor();
  await page.click("button:has-text('Terminées')");
  await row("demo").waitFor();
  await page.fill("[data-test=search]", "");
  await page.click("button:has-text('Toutes')");
});

test("a message sent from the detail page is answered by a new run", async () => {
  await row("demo").locator("a").click();
  await page.waitForURL("**/sessions/demo");
  await page.fill("[data-test=message]", "deuxième message");
  await page.click("button:has-text('Envoyer')");
  await page.getByText("Réponse à : deuxième message").waitFor({ timeout: 20000 });
  assert.equal(await page.locator("[data-test=thread] li").count(), 4);
});

test("an unknown session says so", async () => {
  await page.goto(`${BASE}/sessions/fantome`);
  await page.getByText("Session introuvable : fantome").waitFor();
});

test("stopping kills the run and keeps the session; closing it takes it off the index", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  await page.fill("[data-test=message]", "encore un");
  await page.click("button:has-text('Envoyer')");
  await page.click("button:has-text('Arrêter')");
  await page.waitForSelector("[data-test=status]:has-text('stopped')");
  assert.equal(await page.locator("button:has-text('Arrêter')").count(), 0);   // nothing left to stop
  await page.click("button:has-text('Fermer')");
  await page.waitForURL(`${BASE}/sessions`);
  await page.getByText("Aucune session ouverte.").waitFor();
  await page.locator("[data-test=show-closed]").check();
  await row("demo").waitFor();
  assert.match(await row("demo").innerText(), /fermée/);
});

test("the sidebar folds and remembers it", async () => {
  await page.getByRole("button", { name: "Replier la barre" }).click();
  await page.waitForSelector(".shell[data-collapsed]");
  await page.reload();
  await page.waitForSelector(".shell[data-collapsed]");
  await page.getByRole("button", { name: "Déplier la barre" }).click();
});

test("the skin is chosen in the header and remembered", async () => {
  const skin = () => page.evaluate(() => document.documentElement.dataset.skin);
  assert.equal(await skin(), "strip");
  await page.locator("[data-test=skin]").getByRole("button", { name: "Partition" }).click();
  await page.waitForFunction(() => document.documentElement.dataset.skin === "partition");
  await page.reload();
  await page.locator("#rail").waitFor();
  assert.equal(await skin(), "partition");
  const ground = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  assert.notEqual(ground, "rgba(0, 0, 0, 0)");
  await page.locator("[data-test=skin]").getByRole("button", { name: "Strip" }).click();
});

test("a session created without a name gets one, with the chosen model and effort", async () => {
  await page.goto(BASE);
  await page.click("[data-test=new-session]");
  await page.fill("textarea", "sans nom");
  await page.locator("[data-test=model]").getByRole("button", { name: "Opus" }).click();
  await page.locator("[data-test=effort]").getByRole("button", { name: "Haut", exact: true }).click();
  await page.click("button:has-text('Démarrer')");
  await page.waitForURL(/\/sessions\/session-[0-9a-f]+$/);
  await page.getByText("Réponse à : sans nom").waitFor({ timeout: 20000 });
  assert.match(await page.locator("[data-test=meta]").innerText(), /opus · high/);
});

test("a session that delegates shows its tree: the sequence, and the exact brief in the panel beside it", async () => {
  await page.goto(BASE);
  await page.click("[data-test=new-session]");
  await page.fill("textarea", "Orchestre.\nDELEGATE name=sous-a title=Tranche A : le store role=implementer brief=Écris la tranche A : le store, avec ses tests.\nMerci.");
  await page.getByText("Plus d'options").click();
  await page.fill("[data-test=name]", "mere");
  await page.fill("input[placeholder=\"/chemin/du/projet\"]", tmp);
  await page.click("button:has-text('Démarrer')");
  await page.waitForURL("**/sessions/mere");
  await page.locator("[data-test=tree]").waitFor({ timeout: 30000 });
  await page.getByText("Arbre", { exact: true }).waitFor();
  assert.equal(await page.locator("[data-test=column]").count(), 3);   // the Director's, the mother's, the sub-session's
  const names = await page.locator("[data-test=column] .seq__name").evaluateAll((els) => els.map((e) => e.textContent));
  assert.deepEqual(names, ["Directeur", "mere", "sous-a"]);
  assert.match(await page.locator("[data-test=sequence]").textContent(), /Tranche A : le store/);   // its title, under its name
  await page.locator("[data-test=arrow]", { hasText: "Écris la tranche A" }).locator(".seq__label").click();
  assert.equal(await page.locator("[data-test=link-title]").innerText(), "mere ⇄ sous-a");
  const chosen = page.locator("[data-test=link-item][data-selected] [data-test=link-body]");
  assert.equal(await chosen.innerText(), "Écris la tranche A : le store, avec ses tests.");   // word for word
  // the panel is beside the diagram, not below it
  const [seq, panel] = await Promise.all([page.locator("[data-test=sequence]").boundingBox(), page.locator("[data-test=link-panel]").boundingBox()]);
  assert.ok(panel.x >= seq.x + seq.width - 1 && Math.abs(panel.y - seq.y) < 40);
  await page.getByText("Réponse à : Écris la tranche A").waitFor({ timeout: 30000 });
});

test("on a narrow screen the link panel is a sheet that a click opens and Escape closes", async () => {
  await page.setViewportSize({ width: 600, height: 800 });
  await page.goto(`${BASE}/sessions/mere`);
  await page.locator("[data-test=tree]").waitFor();
  assert.equal(await page.locator("[data-test=link-panel]").isVisible(), false);
  await page.locator("[data-test=arrow]", { hasText: "Écris la tranche A" }).locator(".seq__label").click();
  await page.locator("[data-test=link-panel]").waitFor({ state: "visible" });
  assert.match(await page.locator("[data-test=link-body]").first().innerText(), /Écris la tranche A/);
  await page.keyboard.press("Escape");
  await page.locator("[data-test=link-panel]").waitFor({ state: "hidden" });
  await page.locator("[data-test=arrow]", { hasText: "Écris la tranche A" }).locator(".seq__label").click();
  await page.locator("[data-test=close]").click();
  await page.locator("[data-test=link-panel]").waitFor({ state: "hidden" });
  await page.setViewportSize({ width: 1200, height: 800 });
});

test("the title is edited from the page header and the tree shows the new one", async () => {
  await page.goto(`${BASE}/sessions/sous-a`);
  assert.equal(await page.locator("[data-test=title-text]").innerText(), "Tranche A : le store");
  await page.click("[data-test=title-edit]");
  await page.fill("[data-test=title-input]", "Tranche A, revue");
  await page.click("[data-test=title-save]");
  await page.waitForFunction(() => document.querySelector("[data-test=title-text]")?.textContent === "Tranche A, revue");
  await page.locator("[data-test=tree]").waitFor();
  assert.match(await page.locator("[data-test=sequence]").textContent(), /Tranche A, revue/);
  await page.click("[data-test=title-edit]");
  await page.fill("[data-test=title-input]", "");
  await page.click("[data-test=title-save]");
  await page.getByText("sans titre").waitFor();
});

test("no error reached the browser's console", () => assert.deepEqual(errors, []));
