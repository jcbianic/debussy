// What a board's page keeps readable at its width (UX 17, 19, 22, 24, 25): a title of an ended column on a desktop, one column a screen on a phone, a top bar no card
// reads through, one « … » in the header, and the floating « + » above a card's review bar.
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { chromium } from "playwright";
import { launched } from "./env.mjs";
import { throwaway } from "./instance.mjs";
import { solid } from "./png.mjs";

const EACH = { timeout: 120_000 };
const BOARD = "boutique1";
const OWN = "medicis1";   // the instance's own board: where an evolution is asked
const MOTHER = "Tunnel de commande : paiement en trois fois sans frais";
const ENDED = "Mode sombre de la boutique ok.";   // 30 characters
const toml = (handler) => `[board]
name = "Boutique"
recruits = ["${handler}"]
[[types]]
id = "work"
label = "Travail"
handler = "${handler}"
[[types.artifacts]]
id = "screens"
label = "Les écrans"
form = "captures"
axes = { device = ["mobile", "desktop"] }
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["screens"]
options = [{ id = "go", label = "Go", green = true }]
[[states]]
id = "framing"
label = "Cadrage"
[[states]]
id = "build"
label = "Construction"
[[states]]
id = "review"
label = "À valider"
[[states]]
id = "landing"
label = "Mise en ligne"
[[states]]
id = "done"
label = "Livrée"
end = "success"
when = { children = "ended" }
`;

let instance, browser, context, review;

before(async () => {
  instance = await throwaway();
  const d = (...args) => {
    const r = instance.debussy(...args);
    assert.equal(r.status, 0, `debussy ${args.join(" ")} : ${r.stderr}${r.stdout}`);
    return r.stdout;
  };
  const agent = JSON.parse(d("agent", "create", "--name", "Chopin", "--json")).id;
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), toml(agent));
  assert.equal(instance.adopt("board", BOARD).status, 0);
  for (let i = 0; i < 100 && instance.debussy("board", "show", "--id", BOARD).status; i++) await sleep(200);
  writeFileSync(join(instance.instance, "boards", `${OWN}.toml`), toml(agent).replace('name = "Boutique"', 'name = "Atelier"\nself = true'));
  assert.equal(instance.adopt("board", OWN).status, 0);
  for (let i = 0; i < 100 && instance.debussy("board", "show", "--id", OWN).status; i++) await sleep(200);
  d("card", "request", "--from", `board:${BOARD}`, "Une seule question par tour au cadrage, et un titre assez long pour que la ligne soit coupée");
  const make = (title) => String(JSON.parse(d("card", "create", "--board", BOARD, "--title", title, "--json")).id);
  const move = (id, to) => d("card", "state", "--id", String(id), "--to", to);
  move(make(ENDED), "done");
  const mother = make(MOTHER);
  const cut = ["Le schéma de paiement", "L'échéancier du client", "Les relances"].map((title) => JSON.parse(d("card", "create", "--board", BOARD, "--type", "work", "--parent", mother, "--title", title, "--json")));
  move(cut[0].id, "build");
  move(cut[1].id, "review");
  for (let i = 1; i <= 8; i++) make(`Purge des comptes inactifs, lot ${i}`);
  review = make("La fiche produit");
  const shots = ["avant.png", "apres.png"].map((name, i) => { const f = join(instance.instance, "..", name); writeFileSync(f, solid(300, 500, i ? [60, 160, 90] : [200, 80, 60])); return f; });
  const manifest = join(instance.instance, "..", "manifeste.toml");
  writeFileSync(manifest, `commit = "c0ffee1"\n${["before", "after"].map((side, i) => `[[shots]]\nfile = "${i ? "apres" : "avant"}.png"\nkey = "fiche"\ndescription = "La fiche"\nexpect = ""\nconfig = "device=mobile"\nside = "${side}"\nref = "${i ? "card" : "next"}"\n`).join("")}`);
  d("card", "artifact", "--id", review, "--type", "screens", "--file", manifest, ...shots.flatMap((f) => ["--file", f]));
  browser = await launched(chromium);
  context = await browser.newContext();
  await instance.signIn(context);
});

after(async () => {
  await browser?.close();
  await instance?.stop();
});

const open = async (path, width, height, ready) => {
  const page = await context.newPage();
  await page.setViewportSize({ width, height });
  await page.goto(`${instance.url}${path}`);
  await page.locator(ready).first().waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.evaluate(() => document.fonts.ready);
  return page;
};
const shot = (page, name) => process.env.E2E_SHOTS && page.screenshot({ path: join(process.env.E2E_SHOTS, `board-layout-${name}.png`) });

test("at 1440 px a title of 30 characters in an ended column is written whole", EACH, async () => {
  const page = await open(`/boards/${BOARD}`, 1440, 900, "[data-test=board-card]");
  await shot(page, "1440");
  const title = page.locator("[data-test=board-column-done] .cardtile__title", { hasText: ENDED });
  const cut = await title.evaluate((el) => ({ wide: el.scrollWidth - el.clientWidth, high: el.scrollHeight - el.clientHeight }));
  assert.ok(cut.wide <= 0 && cut.high <= 1, `the title is cut by ${cut.wide} × ${cut.high} px`);
  await page.close();
});

test("the header says its open cards and has one « … », which leads to the team", EACH, async () => {
  const page = await open(`/boards/${BOARD}`, 1440, 900, "[data-test=board-card]");
  assert.match(await page.locator("[data-test=board-open-count]").innerText(), /^\d+ ouvertes$/);
  const dots = await page.locator(".page-head__actions button").evaluateAll((all) => all.filter((b) => /^[·….]+$/.test(b.textContent.trim()) || b.querySelector("[class*=ellipsis]")).length);
  assert.equal(dots, 1, "one « … »");
  assert.equal(await page.locator("[data-test=board-arm]").count(), 0);
  await page.locator("[data-test=board-more]").click();
  await page.locator("[data-test=board-team-open]").click();
  await page.locator("[data-test=board-team]").waitFor();
  await page.close();
});

test("669:C1 both pages of a board have the request in their « … », and at 390 px the open menu stays on the screen", EACH, async () => {
  for (const [path, ready] of [[`/boards/${BOARD}`, "[data-test=board-card]"], [`/instance/boards/${BOARD}`, "[data-test=board-tools]"]]) {
    for (const [width, height] of [[1440, 900], [390, 844]]) {
      const page = await open(path, width, height, ready);
      assert.equal(await page.locator("[data-test=board-evolve-ask]").count(), 0, "nothing more in the header");
      await page.locator("[data-test=board-more]").click();
      await page.locator("[data-test=board-evolve-ask]").waitFor();
      await page.locator("[data-test=board-requests]").waitFor();
      await shot(page, `evolve-${path.startsWith("/instance") ? "config" : "cards"}-${width}`);
      const box = await page.locator("[data-test=board-more-menu]").boundingBox();
      assert.ok(box.x >= 0 && box.x + box.width <= width, `${path} at ${width}: the menu spans ${box.x} to ${box.x + box.width}`);
      await page.locator("[data-test=board-evolve-learn]").click();
      await page.locator("[data-test=board-learn-tally]").waitFor();
      await shot(page, `learn-${path.startsWith("/instance") ? "config" : "cards"}-${width}`);
      await page.close();
    }
  }
});

test("scrolled, no card reads through the shell's top bar", EACH, async () => {
  const page = await open(`/boards/${BOARD}`, 1440, 700, "[data-test=board-card]");
  await page.evaluate(() => scrollTo(0, 500));
  await sleep(300);
  await shot(page, "scrolled");
  const ground = await page.locator(".topbar").evaluate((el) => { const c = document.createElement("canvas").getContext("2d"); c.fillStyle = getComputedStyle(el).backgroundColor; c.fillRect(0, 0, 1, 1); return c.getImageData(0, 0, 1, 1).data[3]; });
  assert.equal(ground, 255, "the bar's ground is opaque");
  await page.close();
});

test("on a phone a column takes the screen, its tabs lead to the next, and a mother's band writes her whole title in the window", EACH, async () => {
  const page = await open(`/boards/${BOARD}`, 390, 844, "[data-test=board-card]");
  await shot(page, "390");
  const grid = page.locator("[data-test=board-columns]");
  assert.equal(await grid.evaluate((e) => getComputedStyle(e).scrollSnapType), "x mandatory");
  assert.ok(await page.evaluate(() => document.scrollingElement.scrollWidth <= innerWidth), "the page itself never scrolls sideways");
  const [left, right] = await page.locator(".page__main").evaluate((e) => { const r = e.getBoundingClientRect(), pad = parseFloat(getComputedStyle(e).paddingRight); return [Math.round(r.left), Math.round(innerWidth - r.right + pad)]; });
  assert.equal(right, left, "the rail is a drawer: the page keeps the same margin on both sides");
  const inside = (sel) => page.locator(sel).first().evaluate((e) => { const r = e.getBoundingClientRect(); return { left: Math.round(r.left), right: Math.round(r.right), cut: e.scrollWidth - e.clientWidth }; });
  const column = await inside("[data-test=board-column-framing]");
  assert.ok(column.left >= 0 && column.right <= 390, `the first column spans ${column.left} to ${column.right}`);
  const seen = await inside("[data-test=board-columns]");
  const band = await inside("[data-test=split-band] .splitband__title");
  assert.ok(band.left >= seen.left && band.right <= seen.right && band.cut <= 0, `the band's title spans ${band.left} to ${band.right}, cut by ${band.cut}`);
  const tabs = page.locator("[data-test=board-column-tab]");
  assert.equal(await tabs.count(), 5);
  assert.equal(await tabs.first().getAttribute("aria-current"), "true");
  await tabs.nth(1).click();
  await page.waitForFunction(() => { const r = document.querySelector("[data-test=board-column-build]").getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth; });
  await page.waitForFunction(() => document.querySelectorAll("[data-test=board-column-tab]")[1].getAttribute("aria-current") === "true");
  await shot(page, "390-build");
  await page.close();
});

test("on a phone the floating « + » never covers the review bar of Before / After, nor the bar of the verdict, before the page lives as after", EACH, async () => {
  const underFab = (page) => page.evaluate(() => {
    const fab = document.querySelector("[data-test=card-fab]").getBoundingClientRect();
    return [...document.querySelectorAll("[data-test=card-progress], .card-foot")].map((e) => [e.className, e.getBoundingClientRect()])
      .filter(([, r]) => Math.min(fab.right, r.right) > Math.max(fab.left, r.left) && Math.min(fab.bottom, r.bottom) > Math.max(fab.top, r.top)).map(([name, r]) => `${name} ${Math.round(r.top)}-${Math.round(r.bottom)} under ${Math.round(fab.top)}-${Math.round(fab.bottom)}`);
  });
  const bare = await context.newPage();   // its scripts never come: it stays as the server drew it
  await bare.setViewportSize({ width: 390, height: 844 });
  await bare.route(/\/_nuxt\/.*\.js$/, (route) => route.abort());
  await bare.goto(`${instance.url}/cards/${review}?vue=demo`, { waitUntil: "domcontentloaded" });
  await bare.locator("[data-test=card-progress]").waitFor();
  assert.deepEqual(await underFab(bare), [], "before the page lives");
  await bare.close();
  const page = await open(`/cards/${review}?vue=demo`, 390, 844, "[data-test=card-progress]");
  for (const at of ["top", "bottom"]) {
    await page.evaluate((end) => new Promise((done) => { scrollTo(0, end === "top" ? 0 : document.scrollingElement.scrollHeight); requestAnimationFrame(() => requestAnimationFrame(done)); }), at);   // the button is lifted at the scroll's own frame, however late it comes
    await sleep(300);
    await shot(page, `390-demo-${at}`);
    assert.deepEqual(await underFab(page), [], `scrolled to the ${at}`);
  }
  await page.close();
});
