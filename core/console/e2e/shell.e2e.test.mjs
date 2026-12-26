// The console's shell, seen as a person sees it (audit UX): the colour and the size of its words, the names of the folded sidebar, the new-card button
// that covers nothing of a rail, a phone, an address no page has, a board read in English, and an answer that comes once its reader has gone.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { chromium } from "playwright";
import { launched } from "./env.mjs";
import { throwaway } from "./instance.mjs";

const EACH = { timeout: 120_000 };
const BOARD = "coque1";
const artifacts = Array.from({ length: 14 }, (_, i) => `[[types.artifacts]]\nid = "piece-${i}"\nlabel = "Pièce ${i}"\n`).join("");   // a rail longer than its window
const toml = (handler) => `[board]
name = "Coque"
[[types]]
id = "work"
label = "Travail"
handler = "${handler}"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
${artifacts}[[types.decisions]]
id = "framing"
label = "Cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]
[[states]]
id = "framing"
label = "En attente du Go"
[[states]]
id = "plan"
label = "Plan"
when = [{ decision = "framing" }]
[[states]]
id = "done"
label = "Livrée"
end = "success"
[[columns]]
id = "work"
label = "Travail"
states = ["framing", "plan"]
[[columns]]
id = "over"
label = "Fini"
states = ["done"]
`;

let instance, browser, context, card, agent;

before(async () => {
  instance = await throwaway();
  const d = (...args) => {
    const r = instance.debussy(...args);
    assert.equal(r.status, 0, `debussy ${args.join(" ")} : ${r.stderr}${r.stdout}`);
    return r.stdout;
  };
  agent = JSON.parse(d("agent", "create", "--name", "Ravel", "--json")).id;
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), toml(agent));
  assert.equal(instance.adopt("board", BOARD).status, 0);
  for (let i = 0; i < 100 && instance.debussy("board", "show", "--id", BOARD).status; i++) await sleep(200);
  card = String(JSON.parse(d("card", "create", "--board", BOARD, "--title", "Dessiner la coque", "--json")).id);
  browser = await launched(chromium);
  context = await browser.newContext();
  await instance.signIn(context);
});

after(async () => {
  await browser?.close();
  await instance?.stop();
});

async function visit(path, { width = 1440, height = 900 } = {}) {
  const page = await context.newPage();
  await page.setViewportSize({ width, height });
  const answer = await page.goto(`${instance.url}${path}`);
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.evaluate(() => document.fonts.ready);
  return { page, answer };
}
const shot = async (page, name) => { if (process.env.E2E_SHOTS) await page.screenshot({ path: join(process.env.E2E_SHOTS, `shell-${name}.png`) }); };
const sized = (page, selector) => page.locator(selector).first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));

test("the sidebar's links and « Nouvelle carte » are not written in the colour of an error (UX 96)", EACH, async () => {
  const { page } = await visit(`/boards/${BOARD}`);
  await page.locator("[data-test=board-new-card]").waitFor();
  const { bad, links } = await page.evaluate(() => {
    const probe = document.body.appendChild(Object.assign(document.createElement("i"), { style: "color: var(--sk-bad)" }));
    const bad = getComputedStyle(probe).color;
    probe.remove();
    return { bad, links: [...document.querySelectorAll("#rail a, [data-test=board-new-card]")].map((e) => [e.dataset.test, getComputedStyle(e).color]) };
  });
  assert.ok(links.length > 6);
  assert.deepEqual(links.filter(([, color]) => color === bad), []);
  await page.close();
});

test("a page names in its first byte the fonts it is drawn with: the browser looks for none of them at its first style, so it draws the page once", EACH, async () => {
  const { page, answer } = await visit(`/boards/${BOARD}`);
  const named = [...(await answer.text()).matchAll(/<link rel="preload" as="font"[^>]* href="([^"]+)">/g)].map(([, href]) => href);
  assert.equal(named.length, 3, "the text's, the titles' and the code's");
  const asked = await page.evaluate(() => {
    const [{ startTime: drawn }] = performance.getEntriesByName("first-contentful-paint");   // the other weights and the documents' font are asked once it rests
    return performance.getEntriesByType("resource").filter((r) => r.name.includes("/_fonts/") && r.startTime < drawn).map((r) => [new URL(r.name).pathname, r.initiatorType]);
  });
  assert.deepEqual(asked.map(([path, by]) => (by === "link" ? path : `${path} (${by})`)).sort(), named.sort());
  await page.close();
});

test("a state, its birth mark and a lateness are 12 px at least, and in no spaced capitals (UX 101)", EACH, async () => {
  const { page } = await visit(`/boards/${BOARD}`);
  await page.locator("[data-test=board-card]").first().waitFor();
  await shot(page, "board");
  assert.ok(await sized(page, ".columns__state-head") >= 12);
  assert.ok(await sized(page, ".columns__state-head small") >= 12);
  assert.equal(await page.locator(".columns__state-head").first().evaluate((e) => getComputedStyle(e).textTransform), "none");
  await page.locator(".cardtile__band").first().evaluate((band) => band.append(Object.assign(document.createElement("span"), { className: "cardtile__late", textContent: "en retard" })));   // no card here is late: its badge, drawn
  assert.ok(await sized(page, ".cardtile__late") >= 12);
  await page.close();
});

test("every link of the folded sidebar has an accessible name (UX 100)", EACH, async () => {
  const { page } = await visit("/agents");
  await page.locator("#rail .rail__fold").click();
  await page.locator("#rail[data-slim]").waitFor();
  const names = await page.locator("#rail a").evaluateAll((links) => links.map((a) => [a.getAttribute("href"), (a.getAttribute("aria-label") ?? a.textContent).trim()]));
  assert.ok(names.length > 6);
  assert.deepEqual(names.filter(([, name]) => !/\p{L}/u.test(name)), [], "a name says a word, not a number alone");
  assert.equal(await page.locator("[data-test=nav-organisation]").getAttribute("aria-label"), "Agents");
  await page.locator("#rail .rail__fold").click();   // kept by the browser: unfolded again for the tests after
  await page.close();
});

/** What a page asks of `address` is held until the call of what this gives. */
async function hold(page, address) {
  let go;
  const held = new Promise((done) => { go = done; });
  await page.route(address, async (route) => { await held; await route.continue(); });
  return go;
}

/** A page as the server drew it: it has run no script before `run()`. */
async function drawn(path) {
  const page = await context.newPage();
  await page.setViewportSize({ width: 1440, height: 900 });
  const run = await hold(page, "**/_nuxt/*.js");
  await page.goto(`${instance.url}${path}`, { waitUntil: "commit" });
  return { page, run };
}

test("what is pressed and typed on a page the server drew, before it has run a script, is answered once it is live", EACH, async () => {
  const { page, run } = await drawn("/observability/sessions");
  const search = page.locator("[data-test=search] input, input[data-test=search]");
  await search.pressSequentially("coque");
  await page.locator("#rail .rail__fold").click();
  assert.equal(await page.locator("#rail[data-slim]").count(), 0, "nothing hears it yet");
  run();
  await page.locator("#rail[data-slim]").waitFor();
  await page.waitForURL(/[?&]q=coque/);
  assert.equal(await search.inputValue(), "coque");
  await page.locator("#rail .rail__fold").click();   // kept by the browser: unfolded again for the tests after
  await page.close();
});

test("a menu that has the focus and a button the pointer rests on before the page has run a script open once it is live", EACH, async () => {
  const { page, run } = await drawn(`/agents/${agent}`);
  const fold = page.locator("#rail .rail__fold");
  await page.locator("[data-test=agent-tab-more]").focus();
  await fold.hover();
  run();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  const at = await fold.boundingBox();
  await page.mouse.move(at.x + at.width / 2 + 2, at.y + at.height / 2 + 2);
  await page.getByRole("tooltip").waitFor();
  await page.keyboard.press("ArrowDown");
  await page.getByRole("menuitem").first().waitFor();
  await page.close();
});

/** The words of the rail that show (nothing but the button lies over them) and that the button crosses. */
const covered = () => {
  const fab = document.querySelector("[data-test=card-fab]");
  const b = fab.getBoundingClientRect();
  const found = [];
  const walk = document.createTreeWalker(document.querySelector("#page-rail"), NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.textContent.trim()) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    for (const r of range.getClientRects()) {
      const [x0, x1, y0, y1] = [Math.max(r.left, b.left), Math.min(r.right, b.right), Math.max(r.top, b.top), Math.min(r.bottom, b.bottom)];
      if (x1 - x0 <= 1 || y1 - y0 <= 1) continue;
      const under = document.elementsFromPoint((x0 + x1) / 2, (y0 + y1) / 2).find((e) => !fab.contains(e));
      if (under && under.contains(n.parentElement) === false && !n.parentElement.contains(under)) continue;   // hidden by something else already
      if (getComputedStyle(under, "::after").position === "sticky") continue;   // the rail's own strip lies over it
      found.push(n.textContent.trim());
    }
  }
  return found;
};

for (const path of [() => `/boards/${BOARD}`, () => `/cards/${card}`]) {
  test(`the new-card button covers no word of the rail, scrolled or not (UX 111): ${String(path).includes("boards") ? "a board" : "a card"}`, EACH, async () => {
    const { page } = await visit(path());
    const rail = page.locator("#page-rail");
    await rail.waitFor();
    const folded = rail.locator("button[aria-expanded=false]:not([aria-haspopup])");   // its sections and an agent's sessions; not the icons of the folded rail, hidden while it is open
    await folded.evaluateAll((buttons) => { for (const b of buttons) b.click(); });
    await folded.first().waitFor({ state: "detached" });
    await page.locator("[data-test=card-fab]").waitFor();
    const end = await rail.evaluate((e) => e.scrollHeight - e.clientHeight);
    for (let at = 0; at <= end + 40; at += 40) {
      await rail.evaluate((e, y) => { e.scrollTop = y; }, at);
      assert.deepEqual(await page.evaluate(covered), [], `scrolled by ${at} of ${end}`);
    }
    await shot(page, String(path).includes("boards") ? "rail-board" : "rail-card");
    await page.close();
  });
}

test("on a phone, the page's title shows whole, nothing of the header leaves the window, and one button opens the pills (UX 108)", EACH, async () => {
  const phone = { width: 390, height: 844 };
  for (const path of ["/agents", "/observability/sessions", "/plan", "/instance", `/boards/${BOARD}`]) {
    const { page } = await visit(path, phone);
    await page.locator("[data-test=status-open]").waitFor();
    await page.waitForTimeout(500);   // the header's tools are read in the browser
    const head = await page.evaluate(() => {
      const title = document.querySelector(".crumbs__cur:last-child");
      const out = [...document.querySelectorAll(".topbar *")].filter((e) => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth + 0.5).map((e) => e.className);
      return { cut: title.scrollWidth - title.clientWidth, seen: title.getBoundingClientRect().right <= title.parentElement.getBoundingClientRect().right + 0.5, out };
    });
    await shot(page, `phone${path.replaceAll("/", "-")}`);
    assert.deepEqual(head, { cut: 0, seen: true, out: [] }, path);
    await page.close();
  }
  const { page } = await visit("/agents", phone);
  await page.locator("[data-test=host-card]").waitFor({ state: "attached" });
  assert.equal(await page.locator("[data-test=host-card]").isVisible(), false);
  await page.click("[data-test=status-open]");
  await page.locator("[data-test=host-card]").waitFor();
  await shot(page, "phone-status");
  await page.close();
});

test("on a phone, the sessions and the agents fit the width: name, status and cost, with no scroll sideways (UX 108)", EACH, async () => {
  assert.equal(instance.debussy("session", "tell", "--create", "--name", "un-nom-de-session-assez-long-pour-deborder", "bonjour").status, 0);
  for (const [path, table, cells] of [["/observability/sessions", "[data-test=sessions]", [".sess-name", ".sess-status", ".sess-cost"]], ["/agents", "[data-test=agents]", ["tr[data-test=agent-row] td:first-child", "tr[data-test=agent-row] td.num"]]]) {
    const { page } = await visit(path, { width: 390, height: 844 });
    await page.locator(`${table} tbody tr`).first().waitFor();
    await shot(page, `phone-table${path.replaceAll("/", "-")}`);
    const wide = await page.locator(table).evaluate((t) => { const w = t.closest(".table-wrap"); return w.scrollWidth - w.clientWidth; });
    assert.equal(wide, 0, `${path} scrolls sideways`);
    for (const cell of cells) {
      const box = await page.locator(`${table} tbody ${cell}`).first().boundingBox();
      assert.ok(box && box.width > 0 && box.x >= 0 && box.x + box.width <= 390, `${path} ${cell} ${JSON.stringify(box)}`);
    }
    await page.close();
  }
});

test("an address no page has answers 404 in the console, with its sidebar, in the reader's language, and a link leads out of it (UX 114)", EACH, async () => {
  const { page, answer } = await visit("/nope");
  assert.equal(answer.status(), 404);
  assert.equal(await page.locator(".page-head h1").innerText(), "Cette page n'existe pas");
  assert.match(await page.locator("[data-test=page-error]").innerText(), /\/nope/);
  assert.ok(await page.locator("#rail [data-test=nav-organisation]").isVisible());
  await shot(page, "404");
  await page.locator("[data-test=page-error] a", { hasText: "Agents" }).click();
  await page.waitForURL("**/agents");
  await page.locator("[data-test=agents]").waitFor();
  await page.close();
  await english(async () => {
    const { page: en } = await visit("/nope");
    assert.equal(await en.locator(".page-head h1").innerText(), "This page does not exist");
    await en.close();
  });
});

/** `act` with the console read in English: its cookie is the instance's (`languageCookie`). */
async function english(act) {
  const name = "debussy-lang-apercu";
  await context.addCookies([{ name, value: "en", url: instance.url }]);
  try { await act(); } finally { await context.clearCookies({ name }); }
}

test("in English, a tile says what its card waits for in English (UX 107)", EACH, async () => {
  await english(async () => {
    const { page } = await visit(`/boards/${BOARD}`);
    await page.locator("[data-test=board-card]").first().waitFor();
    const said = await page.locator("[data-test=board-columns]").innerText();
    await shot(page, "board-en");
    assert.doesNotMatch(said, /déposer|attend|naissance|en retard/i);
    await page.close();
  });
});

test("a page loaded anew is found where it was read, opened by its address or reached by a link: its long list is drawn down to there", EACH, async () => {
  const whole = (page) => page.waitForFunction(() => window.useNuxtApp?.()?.isHydrating === false && document.documentElement.scrollHeight > 4000);
  for (const by of ["address", "link"]) {
    const { page } = await visit(by === "address" ? "/instance/shortcuts" : "/instance");
    if (by === "link") await page.locator("[data-test=instance-shortcuts-link]").click();
    await whole(page);
    await page.evaluate(() => window.scrollTo(0, 2500));
    await page.waitForTimeout(300);
    const read = () => page.locator("[data-test=shortcuts] li").evaluateAll((rows) => rows.find((r) => r.getBoundingClientRect().top > 200).innerText);
    const [place, row] = [await page.evaluate(() => window.scrollY), await read()];
    assert.ok(place > 2000, `the page is long enough (${place})`);
    await page.reload();
    await whole(page);
    await page.waitForTimeout(300);
    const back = await page.evaluate(() => window.scrollY);
    assert.ok(Math.abs(back - place) <= 40, `${by}: back at ${back}, left at ${place}`);
    assert.equal(await read(), row, by);
    await page.close();
  }
});

test("a gesture answered late leads the reader who stayed to its page, never one who clicked elsewhere meanwhile, be that page there or still to come", EACH, async () => {
  for (const reader of ["stayed", "gone", "going"]) {
    const { id } = JSON.parse(instance.debussy("card", "create", "--title", "Une carte à archiver", "--json").stdout);
    const { page } = await visit(`/cards/${id}`);
    const archiving = `**/api/cards/${id}/archive`, answer = await hold(page, archiving);
    const settings = page.locator(".fold__head", { hasText: "Réglages" });
    if ((await settings.getAttribute("aria-expanded")) === "false") await settings.click();
    await page.click("[data-test=archive]");
    await page.press("[data-test=archive-reason]", "Enter");
    await page.evaluate(() => { window.asked = []; window.useNuxtApp().$router.beforeEach((to) => { window.asked.push(to.path); }); });
    const arrive = reader === "going" ? await hold(page, "**/_nuxt/*.js") : () => {};
    if (reader !== "stayed") await page.click("[data-test=nav-organisation]");
    if (reader === "gone") await page.waitForURL("**/agents");
    const answered = page.waitForResponse(archiving);
    answer();
    await (await answered).finished();
    await page.evaluate(() => fetch("/api/director").then((r) => r.text()));   // a whole round trip later, the gesture has led where it had to
    if (reader === "going") assert.equal(new URL(page.url()).pathname, `/cards/${id}`, "the page clicked is still to come");
    const to = reader === "stayed" ? "/observability/cards" : "/agents";
    assert.deepEqual(await page.evaluate(() => window.asked), [to], reader);
    arrive();
    await page.waitForURL(`**${to}`);
    await page.close();
  }
});

// Last: from here the instance's steward is an agent with a name of its own.
test("the sidebar names the agent that holds the instance's post, and the browser hydrates onto what the server drew (UX 99)", EACH, async () => {
  const made = instance.debussy("agent", "create", "--name", "Satie", "--json");
  assert.equal(made.status, 0, made.stderr);
  const file = join(instance.instance, "debussy.toml");
  const said = readFileSync(file, "utf8");
  assert.match(said, /^\[instance\]$/m);
  writeFileSync(file, said.replace(/^\[instance\]$/m, `[instance]\nsteward = "${JSON.parse(made.stdout).id}"`));
  const asked = await visit("/instance");   // the post is read when the instance starts: the page says so, and restarts it
  const restart = asked.page.locator("[data-test=attention-act-restart]");
  await restart.click();
  await restart.filter({ hasText: "Confirmer le redémarrage" }).click();
  await asked.page.locator("[data-test=transition-outcome]", { hasText: "Redémarré" }).waitFor({ timeout: 90_000 });
  await asked.page.close();
  const page = await context.newPage();
  const errors = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${instance.url}/instance`);
  await page.locator("nav").getByText("Satie · Instance Steward").first().waitFor();
  assert.deepEqual(errors, []);
  await page.close();
});
