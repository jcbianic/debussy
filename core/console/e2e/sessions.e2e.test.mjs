// De bout en bout : tout est démarré par `debussy start --build` (registre, build neuf de la console, passerelle, console), avec un faux
// `claude` et un vrai navigateur, et arrêté par `debussy stop`. Prérequis : `uv sync` dans core/ et `pnpm install` ici. Lancer : `pnpm e2e`.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawn, spawnSync } from "node:child_process";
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
let tmp, env, browser, page, errors;

async function until(url, what) {
  for (let i = 0; i < 600; i++) {   // la première fois, `debussy start` construit la console
    try { if ((await fetch(url)).ok) return; } catch { /* pas encore */ }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`${what} ne répond pas (${url})`);
}

before(async () => {
  tmp = mkdtempSync(join(tmpdir(), "debussy-e2e-"));
  // Le dossier de travail des sessions est un dépôt (sans commit) : le rail dit son dépôt et sa branche.
  execFileSync("git", ["init", "-q", "-b", "e2e-branch"], { cwd: tmp });
  execFileSync("git", ["remote", "add", "origin", "https://github.com/example/demo.git"], { cwd: tmp });
  // L'état (le registre, les journaux des runs) va dans un dossier jetable ; le code reste celui du dépôt.
  env = { ...process.env, DEBUSSY_RUNTIME: join(tmp, "runtime"), DEBUSSY_CLAUDE: join(here, "fake-claude.py") };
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
  for (const p of procs) if (p.exitCode === null) p.kill("SIGINT");   // si `debussy stop` n'a pas tout arrêté : Ctrl-C
  await new Promise((r) => setTimeout(r, procs.every((p) => p.exitCode !== null) ? 0 : 3000));
  if (tmp) rmSync(tmp, { recursive: true, force: true });
});

// The answer is also in the rail ("Résultat"): look for it in the thread.
const said = (text) => page.locator("[data-test=chat]").getByText(text);
const row = (name) => page.locator("[data-test=session-row]", { hasText: name });
// Choose a row: a click in its first cell's margin, away from its link and its fold.
const choose = (r) => r.click({ position: { x: 4, y: 4 } });

test("`debussy start` created the ledger in the runtime folder", () => {
  assert.ok(existsSync(join(tmp, "runtime", "debussy.sqlite")));
});

test("the index is empty at first, with the shell of the V2: sidebar and header", async () => {
  await page.goto(BASE);
  await page.getByText("Aucune session.").waitFor();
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
  await said("Réponse à : bonjour la session").waitFor({ timeout: 20000 });
  assert.match(await page.locator("[data-test=status]").innerText(), /done/);
  assert.match(await page.locator("[data-test=id]").innerText(), /^[0-9a-f-]{36}$/);
  const head = await page.locator("[data-test=meta]").innerText();
  assert.match(head, /owner director/);
  assert.match(head, /fil fil-1/);
  assert.match(await page.locator("nav[aria-label=\"Fil d'Ariane\"]").innerText(), /Sessions\s+demo/);
});

test("the index shows the session's characteristics: thread, folder, model, cost; its row, chosen, shows the rest in the rail", async () => {
  await page.goto(BASE);
  const r = row("demo");
  await r.waitFor();
  const text = await r.innerText();
  assert.match(text, /done/);
  assert.match(text, /fil-1/);
  assert.match(text, /sonnet/);
  assert.match(text, /\$0\.03/);
  assert.match(await r.locator("[data-test=duration]").innerText(), /\d+ s/);
  assert.match(await page.locator("[data-test=state]").innerText(), /done\s+1/);   // no session chosen: the state of the sessions
  await choose(r);
  const peek = page.locator("[data-test=peek]");
  assert.match(await peek.innerText(), /ID\s+[0-9a-f-]{36}/);
  assert.match(await peek.innerText(), /Owner\s+director/);
  assert.match(await peek.innerText(), /Demandée par\s+director/);
  await page.click("[data-test=peek-close]");
  await page.locator("[data-test=state]").waitFor();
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

test("a session created by a session is under its mother, which unfolds; flat, it says who created it; the rail lists it", async () => {
  const api = `http://127.0.0.1:${GATEWAY}`;
  const r = await fetch(`${api}/sessions`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name: "enfant", text: "aide-moi", start: { cwd: tmp, owner: "session:demo" } }) });
  assert.equal(r.status, 201);
  for (let i = 0; i < 100 && (await (await fetch(`${api}/sessions/enfant`)).json()).session.status !== "done"; i++) await new Promise((ok) => setTimeout(ok, 200));
  await page.goto(BASE);
  const mother = row("demo");
  await mother.waitFor();
  assert.equal(await page.locator("[data-test=session-row]").count(), 1);   // a mother alone, folded: it says how many it created
  assert.equal(await mother.locator("[data-test=children]").innerText(), "1");
  await choose(mother);
  await page.getByRole("button", { name: "Les afficher dans la table" }).click();   // the rail unfolds the mother in the table, and lists its children
  await page.locator("[data-test=kids] li", { hasText: "enfant" }).waitFor();
  await page.locator("[data-test=session-row][data-depth='1']", { hasText: "enfant" }).waitFor();
  await page.click("[data-test=peek-close]");
  await mother.locator("[data-test=fold]").click();
  await row("enfant").waitFor({ state: "detached" });
  await mother.locator("[data-test=fold]").click();
  await row("enfant").waitFor();
  await mother.locator("[data-test=fold]").click();
  await page.fill("[data-test=search]", "enfant");
  await page.waitForURL(/q=enfant/);
  assert.match(await row("enfant").innerText(), /créée par demo/);
  await page.fill("[data-test=search]", "");
  await page.waitForFunction(() => !location.search.includes("q="));
});

test("the rail filters the table by a status, and the headers sort it", async () => {
  await page.locator("[data-test=state] button", { hasText: "done" }).click();
  await page.waitForURL(/status=done/);
  await page.waitForFunction(() => document.querySelectorAll("[data-test=session-row]").length === 2);   // a status lists every session, children too
  await page.locator("[data-test=state] button", { hasText: "done" }).click();
  await page.waitForFunction(() => !location.search.includes("status="));
  await page.getByRole("button", { name: "Nom", exact: true }).click();
  await page.waitForURL(/sort=name&asc=1/);
  await page.getByRole("button", { name: "Nom", exact: true }).click();
  await page.waitForURL((u) => u.search.includes("sort=name") && !u.search.includes("asc="));
  await page.goto(BASE);
});

test("a message sent from the detail page is answered by a new run", async () => {
  await row("demo").locator("a").click();
  await page.waitForURL("**/sessions/demo");
  await page.fill("[data-test=message]", "deuxième message");
  await page.click("button:has-text('Envoyer')");
  await said("Réponse à : deuxième message").waitFor({ timeout: 20000 });
  assert.equal(await page.locator("[data-test=bubble]").count(), 4);   // each run: what was asked, what it answered
});

test("the tool calls of every run are folded in its answer, and unfold on a click", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  const all = page.locator("[data-test=tools]");
  await all.first().waitFor();
  assert.equal(await all.count(), 2);   // demo has two runs: each keeps its own tools, not only the latest
  const tools = all.last();
  assert.match(await tools.innerText(), /5 appels d'outils/);
  assert.match(await tools.innerText(), /Read, Skill, Edit, Write, Bash/);   // the summary, while folded
  assert.equal(await tools.locator("[data-test=tool]").count(), 0);
  await tools.getByRole("button", { name: /5 appels d'outils/ }).click();
  assert.equal(await tools.locator("[data-test=tool]").count(), 5);
  await tools.locator("[data-test=tool]").first().getByRole("button").click();
  await tools.getByText("/work/notes.md").last().waitFor();   // what the tool was given, in full
  await tools.getByText("contenu de notes.md").waitFor();   // and what it answered
  const bash = tools.locator("[data-test=tool]").last();
  assert.match(await bash.innerText(), /échec/);   // a failed call says so
  await bash.getByRole("button").first().click();
  await tools.getByText("boom").waitFor();
});

test("the thread opens on the latest message, and the run bar jumps between runs", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  await page.locator("[data-test=runnav]").waitFor();
  const gap = () => page.evaluate(() => { const e = document.querySelector("[data-test=chat]"); return e.scrollHeight - e.scrollTop - e.clientHeight; });
  await page.waitForFunction(() => document.querySelector("[data-test=runnav] [aria-current] b")?.textContent === "run 2");   // the bottom is the last run
  assert.ok(await gap() < 40, "the latest message is at the bottom");
  await page.locator("[data-test=runnav]").getByRole("button", { name: /run 1/ }).click();
  await page.waitForFunction(() => document.querySelector("[data-test=runnav] [aria-current] b")?.textContent === "run 1");
});

test("the rail says where the session works, how full its context is, its permissions and its skills", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  const env = page.locator("[data-test=env]");
  await env.waitFor();
  assert.match(await env.innerText(), /example\/demo/);   // the repository, from the folder's remote
  assert.match(await env.innerText(), /e2e-branch/);   // and its branch, though it has no commit yet
  assert.match(await page.locator("[data-test=context]").innerText(), /50 %/);   // 100k of the 200k window
  assert.match(await page.locator("[data-test=access]").innerText(), /bypassPermissions/);
  assert.match(await page.locator("[data-test=access]").innerText(), /Bash/);
  assert.match(await page.locator("[data-test=skills]").innerText(), /tdd/);
  await page.getByRole("button", { name: /Connecteurs/ }).click();   // folded by default
  assert.match(await page.locator("[data-test=connectors]").innerText(), /github/);
  assert.match(await page.locator("[data-test=connectors]").innerText(), /non utilisé/);
});

test("the files the session changed are listed and unfold into their diff", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  const changes = page.locator("[data-test=changes]");
  await changes.waitFor();
  assert.match(await changes.innerText(), /notes\.md/);
  assert.match(await changes.innerText(), /new\.txt/);
  assert.equal(await page.locator(".diff").count(), 0);
  await page.locator("[data-test=change]").first().getByRole("button").first().click();
  await page.locator(".diff [data-kind=add]").first().waitFor();
  assert.match(await page.locator(".diff").first().innerText(), /\+nouveau/);
  assert.match(await page.locator(".diff").first().innerText(), /-ancien/);
});

test("the rail folds as a whole and section by section", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  await page.locator("[data-test=env]").waitFor();
  assert.match(await page.locator("[data-test=metrics]").innerText(), /coût/i);
  await page.getByRole("button", { name: "Tout replier" }).click();
  await page.locator("[data-test=env]").waitFor({ state: "hidden" });
  await page.locator("[data-test=metrics]").waitFor({ state: "hidden" });
  await page.getByRole("button", { name: "Environnement" }).click();
  await page.locator("[data-test=env]").waitFor();   // one section back, the other still folded
  assert.equal(await page.locator("[data-test=metrics]").isVisible(), false);
  await page.getByRole("button", { name: "Tout déplier" }).click();
  await page.locator("[data-test=metrics]").waitFor();
});

test("a page opened while a run is live hydrates without error and shows the run going", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  await page.fill("[data-test=message]", "un run un peu long [lent]");
  await page.click("button:has-text('Envoyer')");
  await page.locator(".bubble__typing").waitFor();
  const before = errors.length;
  await page.reload();   // the duration of a live run is computed from the clock: server and browser must agree
  await page.locator(".bubble__typing").waitFor();
  await page.waitForTimeout(1500);
  assert.deepEqual(errors.slice(before), []);
  await said("Réponse à : un run un peu long [lent]").waitFor({ timeout: 20000 });
  await page.locator(".bubble__typing").waitFor({ state: "hidden" });
});

test("an unknown session says so", async () => {
  await page.goto(`${BASE}/sessions/fantome`);
  await page.getByText("Session introuvable : fantome").waitFor();
});

test("stopping interrupts the run and keeps the session; archiving takes it off the index", async () => {
  await page.goto(`${BASE}/sessions/demo`);
  await page.fill("[data-test=message]", "encore un");
  await page.click("button:has-text('Envoyer')");
  await page.click("button:has-text('Arrêter')");
  await page.waitForSelector("[data-test=status]:has-text('stopped')");
  assert.equal(await page.locator("button:has-text('Arrêter')").count(), 0);   // nothing left to stop
  await said("arrêté : arrêtée depuis la console").waitFor();   // the reason of the stop, in the thread
  await page.click("button:has-text('Archiver')");
  await page.waitForURL(`${BASE}/sessions`);
  await page.getByText("Aucune session.").waitFor();
  await page.locator("[data-test=show-archived]").check();
  await row("demo").waitFor();
  assert.match(await row("demo").innerText(), /archivée/);
});

test("an archived session is woken by a message, and stays archived", async () => {
  await row("demo").locator("a").click();
  await page.waitForURL("**/sessions/demo");
  await page.fill("[data-test=message]", "réveille-toi");
  await page.click("button:has-text('Envoyer')");
  await said("Réponse à : réveille-toi").waitFor({ timeout: 20000 });
  assert.equal(await page.locator("button:has-text('Archiver')").count(), 0);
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
  await said("Réponse à : sans nom").waitFor({ timeout: 20000 });
  assert.match(await page.locator("[data-test=env]").innerText(), /opus · high/);   // the model and effort are in the rail
});

test("the table is paged by the gateway, and the page, the search and the size live in the URL", async () => {
  const api = `http://127.0.0.1:${GATEWAY}`;
  for (let i = 1; i <= 12; i++) {   // more than a page of 10 (the gateway holds what the cap does not let run)
    const r = await fetch(`${api}/sessions`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name: `pg-${String(i).padStart(2, "0")}`, text: "page", start: { cwd: tmp } }) });
    assert.equal(r.status, 201);
  }
  const { total } = await (await fetch(`${api}/sessions?limit=1&top=true`)).json();   // the table lists the mothers
  assert.ok(total > 10);
  const rows = page.locator("[data-test=session-row]");
  const range = page.locator("[data-test=range]");
  await page.goto(`${BASE}/sessions?size=10`);
  await range.waitFor();
  assert.equal((await range.innerText()).trim(), `1–10 sur ${total}`);
  assert.equal(await rows.count(), 10);
  await page.getByRole("button", { name: "Page suivante" }).click();
  await page.waitForURL(/page=2/);
  await page.waitForFunction((t) => document.querySelector("[data-test=range]")?.textContent?.trim().startsWith("11–") && document.querySelectorAll("[data-test=session-row]").length === Math.min(10, t - 10), total);
  await page.reload();   // the page is in the address: a reload keeps it
  await page.waitForFunction(() => document.querySelector("[data-test=range]")?.textContent?.trim().startsWith("11–"));
  await page.fill("[data-test=search]", "pg-07");   // a search goes back to the first page, and is in the address too
  await page.waitForURL(/q=pg-07/);
  assert.ok(!page.url().includes("page="));
  await page.waitForFunction(() => document.querySelectorAll("[data-test=session-row]").length === 1);
  assert.equal((await range.innerText()).trim(), "1–1 sur 1");
  await page.fill("[data-test=search]", "");
  await page.waitForFunction(() => !location.search.includes("q="));
  await page.locator(".pager__size select").selectOption("50");
  await page.waitForURL(/size=50/);
  await page.waitForFunction((t) => document.querySelectorAll("[data-test=session-row]").length === t, total);
});

test("no error reached the browser's console", () => assert.deepEqual(errors, []));

test("`debussy stop` stops the gateway and the console, and `debussy start` with them", async () => {
  const stop = spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env, encoding: "utf8" });
  assert.equal(stop.status, 0, stop.stderr);
  assert.match(stop.stdout, /stopped \(pid \d+\)/);
  await new Promise((r) => (procs[0].exitCode === null ? procs[0].once("exit", r) : r()));
  assert.equal(procs[0].exitCode, 0);
  for (const url of [`http://127.0.0.1:${GATEWAY}/health`, BASE]) await assert.rejects(fetch(url));
});
