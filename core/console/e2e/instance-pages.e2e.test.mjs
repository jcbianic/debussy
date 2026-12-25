// The instance's pages laid out as the Director sees them: what only a real browser measures (an anchor under the compact header, a table that fits its page).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { appendFileSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { launched } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 120_000 };
const BOARD = "b8stat";   // an id of the emitted form (ADR 0076)
const POST = "reqpst";
const STATES = ["Cadrage", "Go", "Construction", "Relecture", "À valider", "À fusionner", "Livrée", "Fermée"];
let hub, browser, page;

const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);

before(async () => {
  hub = await throwaway({ core: process.env.E2E_CORE || undefined });
  const adopted = hub.adopt("board", BOARD, POST);
  assert.equal(adopted.status, 0, adopted.stderr);
  mkdirSync(join(hub.instance, "boards"), { recursive: true });
  writeFileSync(join(hub.instance, "boards", `${BOARD}.toml`), `[board]\nname = "Boutique"\n${STATES.map((label, i) => `[[states]]\nid = "s${i}"\nlabel = "${label}"\n${i > 5 ? 'end = "success"\n' : ""}`).join("")}[[types]]\nid = "carte"\nlabel = "Carte"\n`);
  writeFileSync(join(hub.instance, "boards", `${POST}.toml`), '[board]\nmodel = "poste"\nname = "Un poste"\n');
  for (const id of [BOARD, POST]) {   // the engine's next pass adopts them: a test run alone would get there first
    while (hub.debussy("board", "show", "--id", id).status !== 0) await new Promise((r) => setTimeout(r, 200));
  }
  browser = await launched(chromium);
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "fr-FR" });
  await hub.signIn(context);
  page = await context.newPage();
}, { timeout: 900_000 });

after(async () => { await browser?.close(); await hub?.stop(); });

test("UX 90: at 1440 px the boards' table shows every column, the actions included, with no sideways scroll", EACH, async () => {
  await page.goto(`${hub.url}/instance/boards`);
  await hydrated();
  const row = page.locator("[data-test=board-row]", { hasText: "Boutique" });
  await row.waitFor();
  assert.match(await row.innerText(), /8 états, de Cadrage à Fermée/);
  const { scroll, client } = await page.locator(".table-wrap:has([data-test=board-row])").evaluate((e) => ({ scroll: e.scrollWidth, client: e.clientWidth }));
  assert.ok(scroll <= client, `the table is ${scroll} px wide in ${client}`);
  for (const remove of await page.locator("[data-test=board-remove-open]").all()) {
    const box = await remove.boundingBox();
    assert.ok(box && box.x + box.width <= 1440, "the action is on screen");
  }
  await row.locator("[data-test=board-more]").click();
  const [menu, wrap] = [await page.locator("[data-test=board-more-menu]").boundingBox(), await page.locator(".table-wrap:has([data-test=board-row])").boundingBox()];
  assert.ok(menu.x >= wrap.x && menu.x + menu.width <= wrap.x + wrap.width, "its menu opens inside the table");
  await page.keyboard.press("Escape");
});

test("UX 89: the way to the Instance Steward leaves its section's title in sight, under the compact header", EACH, async () => {
  await page.setViewportSize({ width: 1200, height: 500 });
  await page.goto(`${hub.url}/observability/sessions`);
  await hydrated();
  await page.locator("[data-test=nav-instance-steward]").click();
  await page.waitForURL(`${hub.url}/instance#instance-sessions`);
  const title = page.locator("#instance-sessions h2");
  await title.waitFor();
  await page.locator("[data-test=setup]").waitFor();   // above the section, and read by its own region: it must not come after the scroll
  await page.waitForFunction(() => {   // once the scroll has settled: what is drawn at the title's middle is the title, not the header over it
    const box = document.querySelector("#instance-sessions h2").getBoundingClientRect();
    return box.top >= 0 && document.elementFromPoint(box.left + 4, box.top + box.height / 2)?.closest("#instance-sessions h2");
  });
  await page.locator("[data-test=instance-sessions-none]", { hasText: "Aucun sujet ouvert" }).waitFor();
});

// Card 677, a board's versions. The tests follow one another: the instance is no repository, then becomes one.
const versions = async () => {
  await page.goto(`${hub.url}/instance/boards/${BOARD}?vue=versions`);
  await hydrated();
};
const git = (...args) => execFileSync("git", ["-C", hub.instance, "-c", "user.name=Commit Author", "-c", "user.email=author@example.invalid", ...args], { encoding: "utf8", env: { ...process.env, GIT_CONFIG_GLOBAL: "/dev/null", GIT_CONFIG_SYSTEM: "/dev/null" } });
const LONG = "une-ligne-de-configuration-sans-aucune-espace-".repeat(4);

test("677:C8 in an instance that is no git repository, the reason stands in place of the list", EACH, async () => {
  await versions();
  await page.locator("[data-test=board-versions-absent]", { hasText: "n'est pas un dépôt git" }).waitFor();
  assert.equal(await page.locator("[data-test=board-versions]").count(), 0);
});

test("677:C1 677:C6 with no remote, the page lists the commits of `git log`, each saying its author is not recorded, never the commit's", EACH, async () => {
  const file = join(hub.instance, "boards", `${BOARD}.toml`);
  git("init", "-q");
  for (const [i, said] of ["La boutique naît", "Une note", "Une longue note pour le téléphone, qui dit en une phrase assez longue ce que ce commit change et pourquoi"].entries()) {
    if (i) appendFileSync(file, `# note ${i} ${LONG}\n`);
    git("add", `boards/${BOARD}.toml`);
    git("commit", "-q", "-m", said);
  }
  await versions();
  const rows = page.locator("[data-test=board-version]");
  await rows.first().waitFor();
  for (const head of await page.locator("[data-test=board-version] .disclosure__head").all()) await head.click();
  assert.deepEqual(await page.locator("[data-test=board-version] .mono:not(.diff)").allInnerTexts(), git("log", "-50", "--format=%h", "--", `boards/${BOARD}.toml`).trim().split("\n"));
  await page.locator("[data-test=board-versions-unsigned]", { hasText: "auteur non enregistré" }).waitFor();
  assert.equal(await page.locator(".board-version__who").count(), 0);
  assert.equal(await rows.filter({ hasText: "auteur non enregistré" }).count(), 3);
  assert.doesNotMatch(await page.locator("[data-test=board-versions]").innerText(), /Commit Author/);
});

test("677 with the rail open at 1280 px and at 375 px, a signed version takes two lines: the message has the line, no author is cut", EACH, async () => {
  appendFileSync(join(hub.instance, "boards", `${BOARD}.toml`), `# signée ${LONG}\n`);
  git("add", `boards/${BOARD}.toml`);
  git("commit", "-q", "-m", `board describe Boutique\n\nDebussy-By: director boards/${BOARD}.toml`);
  try {
    for (const width of [1280, 375]) {
      await page.setViewportSize({ width, height: 900 });
      await versions();
      const rows = page.locator("[data-test=board-version]");
      await rows.first().waitFor();
      const oldest = rows.last();
      await oldest.locator(".disclosure__head").click();
      await oldest.locator("pre.diff").waitFor();
      for (const said of await page.locator(".board-version__said").all()) assert.ok((await said.boundingBox()).width > 250, `at ${width} px the message has ${(await said.boundingBox()).width} px`);
      const cut = await page.locator(".board-version__name, .board-version__text").evaluateAll((all) => all.filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent.trim()));
      assert.deepEqual(cut.filter((t) => ["Directeur", "auteur non enregistré", "board describe Boutique", "La boutique naît"].includes(t)), [], `cut at ${width} px`);
      const over = await page.evaluate(() => [document.documentElement, ...document.querySelectorAll("[data-test=board-versions], [data-test=board-versions] pre.diff")].map((e) => e.scrollWidth - e.clientWidth));
      assert.deepEqual(over.filter((px) => px > 0), [], `sideways at ${width} px`);
      if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${width}.png`, fullPage: true });
    }
  } finally {
    await page.setViewportSize({ width: 1440, height: 900 });
  }
});

test("677 a post's board has neither the mode nor the list, and its banner says it keeps no history", EACH, async () => {
  await page.goto(`${hub.url}/instance/boards/${POST}?vue=versions`);
  await hydrated();
  await page.locator("[data-test=board-post-model]", { hasText: "pas d'historique ici" }).waitFor();
  for (const gone of ["board-mode", "board-versions", "board-versions-absent"]) assert.equal(await page.locator(`[data-test=${gone}]`).count(), 0, gone);
});
