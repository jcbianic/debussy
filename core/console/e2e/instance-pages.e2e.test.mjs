// The instance's pages laid out as the Director sees them: what only a real browser measures (an anchor under the compact header, a table that fits its page).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { ALONE } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 120_000 };
const BOARD = "b8stat";   // an id of the emitted form (ADR 0076)
const STATES = ["Cadrage", "Go", "Construction", "Relecture", "À valider", "À fusionner", "Livrée", "Fermée"];
let hub, browser, page;

const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);

before(async () => {
  hub = await throwaway({ core: process.env.E2E_CORE || undefined });
  const adopted = hub.adopt("board", BOARD);
  assert.equal(adopted.status, 0, adopted.stderr);
  mkdirSync(join(hub.instance, "boards"), { recursive: true });
  writeFileSync(join(hub.instance, "boards", `${BOARD}.toml`), `[board]\nname = "Boutique"\n${STATES.map((label, i) => `[[states]]\nid = "s${i}"\nlabel = "${label}"\n${i > 5 ? 'end = "success"\n' : ""}`).join("")}[[types]]\nid = "carte"\nlabel = "Carte"\n`);
  browser = await chromium.launch(ALONE);
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "fr-FR" });
  await hub.signIn(context);
  page = await context.newPage();
}, { timeout: 900_000 });

after(async () => { await browser?.close(); await hub?.stop(); });

test("UX 90: at 1440 px the boards' table shows every column, the actions included, with no sideways scroll", EACH, async () => {
  await page.goto(`${hub.url}/instance/boards`);
  await hydrated();
  const row = page.locator("[data-test=board-row]", { hasText: "Boutique" });
  await row.waitFor({ timeout: 60_000 });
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
  }, null, { timeout: 5000 });
  await page.locator("[data-test=instance-sessions-none]", { hasText: "Aucun sujet ouvert" }).waitFor();
});
