// Demo walk of a card's walkthrough: its first step read (why, point of attention, rows of the diff, context folded), then a step gone stale when a second commit moves the lines an anchor designated. The world is a local git repository (the board's clone, a branch of the card, no network) and a visit deposited at the branch's head, so that every anchor resolves; the data is the prototype's.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { chromium } from "playwright";
import { demoShot, onKilled } from "../env.mjs";
import { throwaway } from "../instance.mjs";

const BOARD = "visite";   // an id of the emitted form (6 characters), adopted below
const TOML = `[board]
name = "Visite"
[[repositories]]
id = "demo"
repository = "acme/demo"
role = "le produit"
default = true
[[types]]
id = "work"
[[types.artifacts]]
id = "walkthrough"
label = "La visite"
walkthrough = true
[[states]]
id = "implement"
`;

const GITHUB_BASE = `"""What the core still asks of GitHub itself."""
import subprocess

def pr_state(url):
    out = subprocess.run(["gh", "pr", "view", url, "--json", "state"], capture_output=True, text=True, timeout=3)
    return out.stdout
`;
const GITHUB_WORK = `"""What the core still asks of GitHub itself."""
import asyncio

class Unavailable(Exception):
    """GitHub did not answer in time."""


async def pr_state(url):
    proc = await asyncio.create_subprocess_exec("gh", "pr", "view", url, "--json", "state", stdout=asyncio.subprocess.PIPE)
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=3)
    except asyncio.TimeoutError:
        proc.kill()
        raise Unavailable(url)
    return out.decode()
`;
const SERVICE_BASE = `class Cards:
    def trace(self, key):
        with self._lock:
            card = self._live(key)
            return github.pr_state(card.url)
`;
const SERVICE_WORK = `class Cards:
    async def trace(self, key):
        with self._lock:
            card = self._live(key)
        return await github.pr_state(card.url)
`;
const SERVICE_MOVED = `from debussy.git import github
from debussy.kernel import clock

${SERVICE_WORK}`;

// Two long files more in the first step: its story must stay beside the third file's diff.
const LONG = (what) => Array.from({ length: 50 }, (_, i) => `    ${what}_${i + 1} = ${i + 1}`).join("\n") + "\n";
const RETRY_WORK = `def delays():\n${LONG("delay")}`;
const TEST_WORK = `def test_pr_state():\n${LONG("expected")}`;

const F = "```";
// The loaded step (card 624): twelve pieces in two files, each with a legend long enough for the list to outgrow its half of the panel.
const PIECES = ["git/retry.py", "tests/test_github.py"].flatMap((path) => [3, 11, 19, 27, 35, 43].map((line) => `${F}diff ${path}:${line} : la valeur de la ligne ${line}, à comparer avec ce que la reprise attend avant d'abandonner\n${F}`)).join("\n\n");
const VISIT = `# Lire l'état d'une PR sans bloquer la passerelle

Deux changements pour que la console cesse d'attendre GitHub : l'appel devient asynchrone, et la carte ne tient plus son verrou pendant qu'elle l'attend.

## L'appel à GitHub devient asynchrone

\`gh pr view\` prend de 0,8 à 3 s. Appelé en synchrone, il gelait la boucle de la passerelle : chaque lecture de la console attendait derrière lui.

On le lance avec \`asyncio.create_subprocess_exec\` : la boucle sert les autres requêtes pendant l'attente. Le délai devient une erreur \`Unavailable\` au lieu d'une exception non typée.

> [!WARNING] \`proc.kill()\` sans \`await proc.wait()\` : le processus reste zombie jusqu'à sa collecte. Acceptable ici (rare, court) ; à trancher si vous préférez l'attendre.

${F}diff git/github.py:2-5
${F}

${F}diff git/github.py:8-10
${F}

${F}diff git/github.py:12-14
${F}

${F}diff git/retry.py:1-51
${F}

${F}diff tests/test_github.py:1-51
${F}

${F}python git/github.py:1-3
"""What the core still asks of GitHub itself."""
import asyncio
${F}

## La reprise et ses essais, ligne à ligne : les délais attendus avant d'abandonner la lecture d'une PR

Les délais de reprise et les valeurs attendues se lisent un à un : douze morceaux dans deux fichiers.

${PIECES}

## La carte lit GitHub hors verrou

Une lecture qui touche le réseau se fait verrou relâché. Avant, \`Cards.trace\` tenait le verrou de la brique pendant l'appel : une écriture sur une autre carte attendait jusqu'à 3 s.

On lit le registre sous le verrou, puis on attend GitHub une fois le verrou rendu.

${F}diff card/service.py:2-5
${F}

${F}diff card/service.py:5
${F}
`;

let instance, browser, folder;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);
before(async () => { instance = await throwaway({ core: process.env.E2E_CORE || undefined }); }, { timeout: 900_000 });   // the first `debussy start` builds the console
after(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

const current = (page, id) => page.waitForFunction((want) => [...document.querySelectorAll("[aria-current=location]")].map((e) => e.id).join() === want, id, { timeout: 5000 });
const underTheBar = (page, id) => page.waitForFunction((anchor) => Math.abs(document.getElementById(anchor).getBoundingClientRect().top - document.querySelector(".card-walk__bar").getBoundingClientRect().bottom) < 2, id, { timeout: 5000 });

// The anchor read and « Valider l'étape » stay on screen, in the zone that scrolls: the list, or the whole story in a panel too low.
const inSight = (page, zone) => page.waitForFunction((zone) => {
  const on = document.querySelector("#etape-2 [aria-current=location]"), box = document.querySelector(`#etape-2 ${zone}`);
  const a = on.getBoundingClientRect(), b = box.getBoundingClientRect();
  return box.scrollTop > 0 && a.top >= b.top - 1 && a.bottom <= b.bottom + 1;
}, zone, { timeout: 5000 });

async function readTheLoadedStep(page) {
  const walkTo = async (from, to) => {
    for (let j = from; j <= to; j++) {
      await page.keyboard.press("Shift+J");
      await current(page, `etape-2-lien-${j}`);
    }
    await inSight(page, ".card-walk__files");
  };
  // Amid the step: the story holds under the bar, and the list alone has scrolled.
  await walkTo(2, 8);
  const bar = await page.locator(".card-walk__bar").boundingBox();
  const story = await page.locator("#etape-2 [data-test=walk-story]").boundingBox();
  assert.ok(Math.abs(story.y - (bar.y + bar.height + 12)) < 2, `the why stays (story ${story.y}, bar ${bar.y + bar.height})`);
  assert.equal(await page.locator("#etape-2 .card-walk__files").getAttribute("data-fade"), "both", "it goes on above and below");
  await demoShot(page, {
    key: "walkthrough-loaded",
    description: "Une étape chargée : douze morceaux dans deux fichiers, au huitième",
    expect: "Le pourquoi reste en haut ; la liste a défilé seule jusqu'au morceau allumé, fondue en haut et en bas ; « Valider l'étape » est à l'écran.",
  });
  // At its last anchor the step ends and takes its story along: the anchor read and « Valider » are still there.
  await walkTo(9, 12);
  const seen = await page.locator("#etape-2 [data-test=walk-seen]").boundingBox();
  assert.ok(seen.y + seen.height <= page.viewportSize().height, `« Valider l'étape » stays on screen (${seen.y})`);
  // A panel too low (under 520px; the card keeps its panel from a window of 700px): the whole story scrolls, as before.
  await page.setViewportSize({ width: 1400, height: 700 });
  assert.ok(await page.locator(".card-panel").evaluate((el) => el.clientHeight < 520), "the panel is under the threshold");
  await page.keyboard.press("Shift+K");
  await current(page, "etape-2-lien-11");
  await inSight(page, "[data-test=walk-story]");
  // The list keeps all its height there: the buttons stay under its last anchor, on this step and on the first.
  for (const step of [1, 2]) {
    const under = await page.locator(`#etape-${step}`).evaluate((el) => el.querySelector("[data-test=walk-actions]").getBoundingClientRect().top - [...el.querySelectorAll(".card-walk__files li")].at(-1).getBoundingClientRect().bottom);
    assert.ok(under >= -1, `the buttons are clear of the anchors, step ${step} (${under} px)`);
  }
  await page.setViewportSize({ width: 1400, height: 900 });
  // Its long title and the « Validée » pill on a panel barely tall enough for the zones: the column does not hold it all, so it scrolls, and the why keeps its lines.
  await page.keyboard.press("v");
  await page.locator("#etape-2 [data-test=walk-validated]").waitFor();
  await page.setViewportSize({ width: 1400, height: 730 });
  await page.keyboard.press("Shift+K");
  await current(page, "etape-2-lien-10");
  await inSight(page, "[data-test=walk-story]");
  const column = await page.locator("#etape-2 [data-test=walk-story]").evaluate((story) => {
    const why = story.querySelector("[data-test=walk-why]"), over = story.scrollHeight - story.clientHeight;
    story.scrollTop = story.scrollHeight;
    return { over, why: why.clientHeight, all: why.scrollHeight, cut: story.querySelector("[data-test=walk-actions]").getBoundingClientRect().bottom - story.getBoundingClientRect().bottom };
  });
  assert.ok(column.over > 0, `the case is played: the column overflows (${column.over})`);
  assert.ok(column.why >= column.all - 1, `the why is whole (${column.why} of ${column.all})`);
  assert.ok(column.cut <= 1, `« Valider l'étape » is reached by scrolling (${column.cut} px cut)`);
  await page.setViewportSize({ width: 1400, height: 900 });
}

async function walkThePieces(page) {
  await page.locator("#etape-1-lien-3").click();
  await underTheBar(page, "etape-1-ancre-3");
  await current(page, "etape-1-lien-3");
  await page.keyboard.press("Shift+K");
  await current(page, "etape-1-lien-2");
  await page.keyboard.press("Shift+K");
  await current(page, "etape-1-lien-1");
  for (const j of [2, 3, 4, 5]) {
    await page.keyboard.press("Shift+J");
    await current(page, `etape-1-lien-${j}`);
  }
  await page.keyboard.press("Shift+J");
  await current(page, "etape-1-lien-5");   // stops at the step's last
  await page.keyboard.press("k");
  await current(page, "etape-1-lien-4");
  await page.keyboard.press("ArrowRight");
  await current(page, "etape-2-lien-1");
  await readTheLoadedStep(page);
  await page.keyboard.press("ArrowRight");
  await current(page, "etape-3-lien-1");
  await page.keyboard.press("Shift+J");
  await current(page, "etape-3-lien-2");
  // By the wheel, to the bottom of the page: the last piece is the one lit.
  await page.locator(".card-walk__bar").hover();
  await page.mouse.wheel(0, -20_000);
  await current(page, "etape-1-lien-1");
  await page.locator("[data-test=walk-diffs]").first().hover();
  await page.mouse.wheel(0, 20_000);
  await current(page, "etape-3-lien-2");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await page.locator("#etape-1-ancre-5 [data-test=walk-row]").first().waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.locator("#etape-1-lien-2").click();
  await underTheBar(page, "etape-1-ancre-2");
  await current(page, "etape-1-lien-2");
  // The place in the step ends the header, a button on a narrow screen: it leads back to the list, on that piece. Only where the page has it.
  const back = page.locator("#etape-1-ancre-2 button.card-walk__at");
  if (await back.count()) {
    assert.match(await back.innerText(), /2\/5/);
    await demoShot(page, {
      key: "walkthrough-narrow",
      description: "La visite à 390 px, au deuxième morceau de l'étape 1",
      expect: "L'en-tête qui colle au-dessus du code finit par le bouton « 2/5 » ; le nom du fichier reste lisible.",
    });
    await back.click();
    await page.waitForFunction(() => document.activeElement?.id === "etape-1-lien-2");
    await current(page, "etape-1-lien-2");
    assert.ok(await page.locator("#etape-1-lien-2").isVisible());
  }
  await page.setViewportSize({ width: 1400, height: 900 });
  await page.locator("[data-test=walk-file]").nth(2).locator("a").first().click();
  await current(page, "etape-1-lien-5");
}

test("the visit of a card: its first step read, then a step gone stale", { timeout: 300_000 }, async () => {
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const created = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Lire l'état d'une PR sans bloquer la passerelle", "--type", "work", "--json"));
  const id = String(JSON.parse(created.stdout).id);

  const clone = join(dirname(instance.instance), "runtime", "clones", BOARD);
  const git = (...args) => execFileSync("git", ["-c", "user.name=demo", "-c", "user.email=demo@example.org", "-c", "commit.gpgsign=false", ...args], { cwd: clone, encoding: "utf8" });
  const write = (file, text) => { mkdirSync(dirname(join(clone, file)), { recursive: true }); writeFileSync(join(clone, file), text); };
  mkdirSync(clone, { recursive: true });
  git("init", "-q", "-b", "main");
  write("git/github.py", GITHUB_BASE); write("card/service.py", SERVICE_BASE);
  git("add", "-A"); git("commit", "-qm", "base");
  git("update-ref", "refs/remotes/origin/main", "HEAD");
  git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main");
  git("checkout", "-q", "-b", `card-${id}-async-pr-state`);
  write("git/github.py", GITHUB_WORK); write("card/service.py", SERVICE_WORK); write("git/retry.py", RETRY_WORK); write("tests/test_github.py", TEST_WORK);
  git("add", "-A"); git("commit", "-qm", "Read the state of a PR without blocking the gateway");

  folder = mkdtempSync(join(tmpdir(), "debussy-demo-fixture-"));
  writeFileSync(join(folder, "visite.md"), VISIT);
  const deposit = instance.debussy("card", "artifact", "--id", id, "--type", "walkthrough", "--file", join(folder, "visite.md"), "--commit", git("rev-parse", "HEAD").trim());
  assert.equal(deposit.status, 0, deposit.stderr);

  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, colorScheme: "light" });
  await context.addInitScript(() => localStorage.setItem("nuxt-color-mode", "system"));   // the console is dark by default: « Auto » follows the light scheme above
  await instance.signIn(context);
  const page = await context.newPage();
  const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  const address = `${instance.url}/boards/${BOARD}/cards/${id}?vue=walkthrough`;

  await page.goto(address);
  await page.locator("[data-test=walk-step]").first().waitFor();
  await hydrated();
  assert.equal(await page.locator("[data-test=walk-outdated]").count(), 0);
  await page.keyboard.press("v");   // marks the first step read on the page of the visit; the page before has no such key, and nothing happens
  await demoShot(page, {
    key: "walkthrough",
    description: "La visite d'une carte, première étape lue",
    expect: "Le pourquoi, le point d'attention, les rangées de diff de chaque ancre et le contexte plié ; aucune étape n'est périmée.",
  });

  // A step opens on its point of attention, read without scrolling (card 624: the list gives way first).
  await page.locator("#etape-1").evaluate((el) => el.scrollIntoView({ block: "start" }));
  await page.waitForTimeout(500);
  const heed = await page.locator("#etape-1 [data-test=walk-story]").evaluate((story) => {
    const box = story.getBoundingClientRect(), a = story.querySelector("[data-test=walk-attention]").getBoundingClientRect();
    return { scrolled: story.scrollTop, under: a.bottom - Math.min(box.bottom, innerHeight) };
  });
  assert.ok(heed.scrolled === 0 && heed.under <= 1, `the point of attention is read at the opening (${heed.under} px under the fold)`);

  // The story stays beside the third file's diff: a click on the third file of the list brings its diff under the bar; the file lit follows.
  await page.waitForFunction(() => document.getElementById("etape-1-ancre-5")?.getBoundingClientRect().height > 400);   // the rows of the long diffs are drawn: the click aims at their place
  await page.locator("[data-test=walk-file]").nth(2).locator("a").click();
  await page.waitForTimeout(1500);
  await page.waitForFunction(() => document.querySelectorAll("[data-test=walk-file]")[2]?.hasAttribute("data-reading"), null, { timeout: 5000 });
  const bar = await page.locator(".card-walk__bar").boundingBox();
  const story = await page.locator("[data-test=walk-story]").first().boundingBox();
  assert.ok(Math.abs(story.y - (bar.y + bar.height + 12)) < 2, `the story sticks under the bar (story ${story.y}, bar ${bar.y + bar.height})`);
  assert.match(await page.locator("[data-test=walk-bar-rank]").innerText(), /1\s*\/\s*3/, "still the first step");
  await demoShot(page, {
    key: "walkthrough-sticky",
    description: "La visite au troisième fichier de l'étape 1, l'explication collée à gauche",
    expect: "L'explication, la liste des fichiers et « Valider l'étape » restent sous la barre ; le troisième fichier est surligné dans la liste.",
  });

  // The pieces of a file (card 624): a click brings one under the bar, ⇧J and ⇧K walk them all, the last one lights even too short to reach the bar. Only where the page lists them (the page before does not).
  if (await page.locator("[data-test=walk-chunk]").count()) await walkThePieces(page);

  // A fold of unchanged lines opens on a click, only where the page has such folds (the page before has none).
  const fold = page.locator("[data-test=walk-fold]").first();
  if (await fold.count()) await fold.click();

  // A second commit pushes the lines of the second step's anchor down: that step is told outdated, its why stays.
  write("card/service.py", SERVICE_MOVED);
  git("commit", "-qam", "Import what the trace needs");
  await page.goto(address);
  await page.locator("[data-test=walk-step]").first().waitFor();
  await hydrated();
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  await page.locator("[data-test=walk-outdated]").first().waitFor();
  assert.match(await page.locator("[data-test=walk-why]", { hasText: "verrou relâché" }).first().innerText(), /verrou relâché/);
  // Frames the stale step itself (its pill, its anchor's notice, its why) at the top of the page, whatever the layout of the code under test.
  await page.locator("[data-test=walk-step]", { has: page.locator("[data-test=walk-outdated]") }).first().evaluate((el) => el.scrollIntoView({ block: "start" }));
  await demoShot(page, {
    key: "outdated",
    description: "Une étape périmée : un second commit a déplacé les lignes de son ancre",
    expect: "L'étape porte la pastille « périmée », son ancre dit qu'elle n'est plus lisible au commit courant, et son pourquoi reste lu.",
  });
});
