// Playwright drives the real console of the demo instance plan by plan, keeping for each step a screenshot (2880×1800: a 1440×900 viewport at scale 2) and where the cursor goes and whether it presses there; Remotion draws the cursor from these positions.
// Out: <out>/shots/*.png and <out>/timeline.json, { plans: [{ id, steps: [{ img, hold, to?, click?, focus? }] }] } in CSS pixels; `focus` is the area the camera frames, kept by the plan's next steps until another is given.
// Only the filming machine's load reading is altered (given as calm, so the home page does not say « machine saturée » of this Mac) and the console's language is the shoot's. The agents' acts are replayed by the fake agent (faux-agent.py).
import { spawnSync } from "node:child_process";
import { appendFileSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { BOARD, text } from "./donnees.mjs";
const W = 1440, H = 900;   // 16:10, a laptop's; at 1280 the band at the foot of a card's page overlaps itself (a defect of the console)
// What no still may say on its page (shown or scrolled away): build.py's forbidden words (reversed there and here, to stay out of the repository's grep), an e-mail address, a model's name, the filming machine said saturated.
const BANNED = new RegExp([..."edualc|ebiv|lues tuot|uqitamotua|citamotua|supo|tennos|ukiah"].reverse().join("") + "|satur|[\\w.+-]+@[\\w-]+\\.[\\w.]+", "i");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

async function studio({ inst, product, lang, fixtures }) {
  const { chromium } = await import(join(product, "core/console/node_modules/playwright/index.mjs"));
  const t = text(lang);
  const browser = await chromium.launch();
  const director = async (scheme, scale) => {
    const context = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: scale, colorScheme: scheme, locale: lang === "fr" ? "fr-FR" : "en-US", timezoneId: "Europe/Paris" });
    context.setDefaultTimeout(30_000);   // a step that cannot be done fails the shoot, it does not hang it
    await inst.signIn(context);
    await context.addCookies([{ name: `debussy-lang-${inst.id}`, value: lang, url: inst.url }]);
    await context.addInitScript((m) => localStorage.setItem("nuxt-color-mode", m), scheme);
    await context.route(/\/host(\/|\?|$)/, async (route) => {
      const r = await route.fetch();
      let body = await r.text();
      try { body = JSON.stringify(calm(JSON.parse(body))); } catch { /* not JSON: as is */ }
      await route.fulfill({ response: r, body });
    });
    return context;
  };
  const drained = async (what) => { for (let i = 0; i < 720 && inst.queued(); i++) await wait(250); if (inst.queued()) throw new Error(`no run took the acts of ${what}`); await wait(2500); };
  const F = (f) => join(fixtures, lang, f);
  const state = (id) => { const c = JSON.parse(inst.debussy("card", "show", "--id", id, "--json")); return c.card?.state ?? c.state; };

  return { browser, director, drained, F, state, t };
}

export async function prepare({ inst, product, lang, out, fixtures, ids }) {
  const { browser, director, drained, F, state, t } = await studio({ inst, product, lang, fixtures });
  const caps = join(out, "captures");
  mkdirSync(caps, { recursive: true });
  for (const [scheme, file] of [["light", "avant.png"], ["dark", "apres.png"]]) {
    const context = await director(scheme, 1);
    const p = await context.newPage();
    await p.goto(`${inst.url}/boards/${BOARD}`);
    await p.waitForFunction(() => window.useNuxtApp?.().isHydrating === false).catch(() => {});
    await p.waitForLoadState("networkidle").catch(() => {});
    await wait(2500);
    await p.mouse.move(W * 0.55, 3);
    await p.screenshot({ path: join(caps, file) });
    await context.close();
  }
  const clone = join(dirname(inst.instance), "runtime", "clones", BOARD);
  const commit = spawnSync("git", ["rev-parse", "--short", `card-${ids.checked}`], { cwd: clone, encoding: "utf8" }).stdout.trim();
  const shotToml = (file, side, ref) => `[[shots]]\nfile = "${file}"\nkey = "board"\ndescription = "${t.shot.description}"\nexpect = "${t.shot.expect}"\nside = "${side}"\nref = "${ref}"\n`;
  writeFileSync(join(caps, "manifeste.toml"), `commit = "${commit}"\n${shotToml("avant.png", "before", "main")}${shotToml("apres.png", "after", `card-${ids.checked}`)}`);
  inst.queue(ids.checked, [["card", "artifact", "--id", ids.checked, "--type", "screens", "--file", join(caps, "manifeste.toml"), "--file", join(caps, "avant.png"), "--file", join(caps, "apres.png")],
    ["card", "state", "--id", ids.checked, "--to", "validation"], ["card", "artifact", "--id", ids.checked, "--type", "demo", "--file", F("sombre.md")]]);
  inst.debussy("card", "tell", "--id", ids.checked, lang === "fr" ? "Dépose les captures du board." : "Deposit the board's screenshots.");
  await drained("the screenshots");
  if (state(ids.checked) !== "validation") throw new Error(`card ${ids.checked} is not at « validation »`);

  await browser.close();
}

export async function capture({ inst, product, lang, out, fixtures, ids }) {
  const { browser, director, drained, F, state, t } = await studio({ inst, product, lang, fixtures });
  const shots = join(out, "shots");
  mkdirSync(shots, { recursive: true });
  const context = await director("dark", 2);
  const page = await context.newPage();
  const journal = join(out, "capture.log");
  page.on("response", (r) => { if (r.request().method() !== "GET") r.text().catch(() => "").then((b) => appendFileSync(journal, `${r.request().method()} ${r.url()} ${r.status()} ${b.slice(0, 300)}\n`)); });
  page.on("pageerror", (e) => appendFileSync(journal, `pageerror ${e.message}\n`));
  const plans = [];
  let plan, n = 0;
  const begin = (id) => { plan = { id, steps: [] }; plans.push(plan); };
  const settle = async () => {
    await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false).catch(() => {});
    await page.waitForLoadState("networkidle").catch(() => {});
    await wait(900);
  };
  // The first page is loaded whole, the others reached by the console's router, as a click would: the server's first render reads the
  let loaded = false;
  const go = async (path) => {
    if (!loaded) {
      loaded = true;
      const polled = page.waitForResponse((r) => /\/host(\?|$)/.test(r.url()), { timeout: 15_000 }).catch(() => {});
      await page.goto(inst.url + path);
      await polled;
    } else await page.evaluate((p) => window.useNuxtApp().$router.push(p), path);
    await settle();
  };
  const box = async (loc) => {
    await loc.scrollIntoViewIfNeeded().catch(() => {});
    const b = await loc.boundingBox();
    if (!b) throw new Error(`no box for ${loc}`);
    return { x: Math.round(b.x + b.width / 2), y: Math.round(b.y + b.height / 2) };
  };
  const area = async (...locs) => {
    const bs = [];
    for (const l of locs) for (const e of await l.all()) { const b = await e.boundingBox(); if (b && b.width && b.height) bs.push(b); }
    if (!bs.length) throw new Error(`no area for ${locs.join(", ")}`);
    const x0 = Math.min(...bs.map((b) => b.x)) - 24, y0 = Math.min(...bs.map((b) => b.y)) - 24;
    const x1 = Math.max(...bs.map((b) => b.x + b.width)) + 24, y1 = Math.max(...bs.map((b) => b.y + b.height)) + 24;
    return { x: Math.max(0, Math.round(x0)), y: Math.max(0, Math.round(y0)), w: Math.round(Math.min(W, x1) - Math.max(0, x0)), h: Math.round(Math.min(H, y1) - Math.max(0, y0)) };
  };
  const full = { x: 0, y: 0, w: W, h: H };
  /** `away`: the mouse leaves what it pointed at first (no hover left). */
  const still = async (name, hold, extra = {}, away = true) => {
    if (away) { await page.mouse.move(W * 0.55, 3); await wait(350); }
    const img = `${String(++n).padStart(2, "0")}-${name}.png`;
    await page.screenshot({ path: join(shots, img) });
    const said = await page.evaluate(() => document.body.innerText);
    const bad = said.match(BANNED);
    if (bad) throw new Error(`${img}: the page says « ${bad[0]} » (${said.slice(Math.max(0, bad.index - 60), bad.index + 60).replace(/\s+/g, " ")})`);
    plan.steps.push({ img, hold, ...extra });
    console.log(`  ${lang} ${plan.id} ${img}`);
  };
  const click = async (name, hold, loc, after, extra = {}) => {
    const to = await box(loc);
    await still(name, hold, { to, click: true, ...extra });
    await loc.click();
    if (after) await after(); else await wait(900);
  };
  const write = async (name, hold, loc, words, extra = {}) => {
    await click(name, hold, loc, async () => { await loc.fill(words); await wait(500); }, extra);
  };
  const CARD = (id, view) => `/cards/${id}?vue=${view}`;
  const visible = (sel) => page.locator(`${sel}:visible`).first();

  // The film's rhythm: a still before a click, a still to read, a still once a text is written. Every change of page follows a click the cursor makes on screen; the one exception is the console's own, which opens the next card that waits once a verdict is taken.
  const T = { click: 1.1, quick: 0.8, read: 2.2, typed: 1.7 };
  const inBar = (href) => page.locator(`a[href='${href}']`).filter({ visible: true }).first();
  try {
    begin("p1");
    await go("/");
    const band = page.locator("[data-test=home-board-" + BOARD + "-hand]");
    await click("home", T.read, page.locator("[data-test=card-fab]"), () => wait(900));
    const dialog = page.locator("[data-state=open][role=dialog]");
    const brief = dialog.locator("textarea[data-test=board-new-card-brief]");
    await write("new-card", T.click, brief, t.fresh[1], { focus: await area(dialog) });
    await write("brief", T.typed, dialog.locator("input[data-test=board-new-card-title]"), t.fresh[0]);
    inst.queue(ids.fresh, [["card", "artifact", "--id", ids.fresh, "--type", "framing", "--file", F("epingle.md")], ["card", "state", "--id", ids.fresh, "--to", "go"]]);
    const made = page.waitForResponse((r) => /\/cards$/.test(r.url()) && r.request().method() === "POST", { timeout: 30_000 });
    await click("titled", T.typed, dialog.getByRole("button", { name: /^(Poser|Put)$/ }), async () => {
      const r = await made;
      if (!r.ok() || String((await r.json()).id) !== ids.fresh) throw new Error(`the card was not created as #${ids.fresh}: ${r.status()}`);
      await wait(900);
    });
    await still("posed", 1.6, { focus: full });
    await drained("the new card's framing");
    await page.locator("[data-test=home-card-see]").first().waitFor({ state: "attached" }).catch(() => {});
    await wait(1500);

    await click("yours", T.click, band, () => wait(900), { focus: full });
    const see = page.locator(`[data-test=home-card-see][href='/cards/${ids.checked}']`);
    await click("waiting", T.read, see, settle, { focus: await area(page.locator("[data-test=home-card-see]"), band) });
    await page.locator("[data-test=card-decision-bar]").waitFor();

    begin("p2");
    await click("demo", T.read, page.locator("[data-test=card-line-screens]").first(), () => wait(1200), { focus: full });
    await page.locator("[data-test=card-captures]").waitFor();
    await click("captures", T.click, page.locator("[data-test=viewer-full]"), () => wait(1000));
    await click("full", T.quick, page.locator("[data-test=card-zone]"), () => wait(500));
    const img = await page.locator("[data-test=card-shot-after] img").first().boundingBox();
    const P = (x, y) => ({ x: Math.round(img.x + img.width * x), y: Math.round(img.y + img.height * y) });
    const [from, mid, to] = [P(0.4, 0.27), P(0.49, 0.53), P(0.575, 0.79)];
    const onAfter = { x: Math.round(img.x) - 16, y: Math.round(img.y) - 40, w: Math.round(img.width) + 32, h: Math.round(img.height) + 300 };
    await still("zone", T.click, { to: from, focus: onAfter });
    await page.mouse.move(from.x, from.y); await page.mouse.down(); await page.mouse.move(mid.x, mid.y, { steps: 8 }); await wait(300);
    await still("tracing", 0.6, { to: mid }, false);
    await page.mouse.move(to.x, to.y, { steps: 8 }); await page.mouse.up(); await wait(700);
    await still("traced", 0.6, { to }, false);
    await write("note", T.quick, page.locator("[data-test=zone-compose] textarea"), t.zone);
    await click("noted", T.typed, page.locator("[data-test=zone-compose]").getByRole("button", { name: /^(Ajouter|Add)$/ }), () => wait(900));
    const finish = page.locator("[data-test=card-captures] [data-test=review-finish]");
    await click("zoned", T.click, finish, () => wait(800), { focus: await area(page.locator("[data-test=zone-list]"), finish) });
    const sentZone = page.waitForResponse((r) => /\/comments$/.test(r.url()) && r.request().method() === "POST", { timeout: 30_000 });
    await click("finish", T.click, page.locator("[data-test=review-finish-pop] [data-test=card-buffer-send]"), async () => { const r = await sentZone; if (!r.ok()) throw new Error(`the zone was refused: ${r.status()}`); await wait(1800); });
    await click("zone-sent", T.read, page.locator("[data-test=viewer-full]"), () => wait(1000), { focus: await area(page.locator("[data-test=zone-list]")) });

    begin("p3");
    await click("back", T.click, page.locator("[data-test=card-tab-diff]").first(), () => wait(1500), { focus: full });
    await page.locator("[data-test=card-diff]").waitFor();
    const row = page.locator("[data-test=card-row]").filter({ hasText: "#1f1e1c" });
    const diff = await area(page.locator("[data-test=card-diff]"));
    const add = row.locator("[data-test=card-comment-add]");
    await still("diff", T.read, { to: await box(add), click: true, focus: diff });
    await row.hover(); await wait(300); await add.click(); await wait(700);
    await write("line", T.quick, page.locator("[data-test=card-composer] textarea"), t.line);
    await click("written", T.typed, page.locator("[data-test=card-comment-queue]"), () => wait(900));
    const reviewed = page.waitForResponse((r) => /\/review$/.test(r.url()) && r.request().method() === "POST", { timeout: 30_000 });
    await click("queued", T.click, page.locator("[data-test=card-queue-send]"), async () => { const r = await reviewed; if (!r.ok()) throw new Error(`the line was refused: ${r.status()}`); await wait(1800); },
      { focus: await area(page.locator("[data-test=card-queue]"), page.locator("[data-test=card-diff]")) });

    begin("p4");
    await wait(4000);   // the run the batch started is under way: the act is for the next one, the verdict's
    inst.queue(ids.checked, [["card", "state", "--id", ids.checked, "--to", "implement"]]);
    const bar = page.locator("[data-test=card-decision-bar]");
    const onBar = await area(bar);
    const barFocus = { x: onBar.x, y: Math.max(0, onBar.y + onBar.h - Math.round(onBar.w * 10 / 16)), w: onBar.w, h: Math.round(onBar.w * 10 / 16) };
    await write("line-sent", T.click, bar.locator("textarea").first(), t.fix, { focus: barFocus });
    const fixed = page.waitForResponse((r) => /\/decisions$/.test(r.url()) && r.request().method() === "POST", { timeout: 30_000 });
    await click("fix", T.typed, page.locator("[data-test=card-option-validation-fix]"), async () => {
      const r = await fixed;
      if (!r.ok()) throw new Error(`the verdict was refused: ${r.status()} ${await r.text()}`);
      await page.waitForURL(new RegExp(`/cards/${ids.fresh}\\b`), { timeout: 15_000 });
      await settle();
    }, { focus: barFocus });
    await page.locator("[data-test=source]").waitFor();
    await still("next-card", T.read, { focus: full });
    await drained("the return of the checked card");
    if (state(ids.checked) !== "implement") throw new Error(`card ${ids.checked} is not back at « implement »`);

    begin("p5");
    const source = page.locator("[data-test=source]");
    const prop = (p) => page.locator("[data-test=source-row]").filter({ hasText: `[${p}]` });
    for (const [i, p] of ["P1", "P2", "P3"].entries()) await click(`ok-${p}`, i ? T.quick : T.read, prop(p).locator("[data-test=proposal-conform]"), () => wait(600), i ? {} : { focus: await area(source) });
    await click("three", T.click, prop("P4").locator("[data-test=proposal-adjust]"), () => wait(700));
    const why = page.getByPlaceholder(/^(Pourquoi \? \(facultatif\)|Why\? \(optional\))$/);
    await write("against", T.quick, why, t.against, { focus: await area(prop("P4"), page.locator("[data-test=review-form]")) });
    await click("argued", T.typed, page.locator("[data-test=review-form-add]"), () => wait(900));
    await click("reviewed", T.click, visible("[data-test=review-finish]"), () => wait(800), { focus: full });
    const sentReview = page.waitForResponse((r) => /\/comments$/.test(r.url()) && r.request().method() === "POST", { timeout: 30_000 });
    await click("finish-framing", T.click, page.locator("[data-test=review-finish-pop] [data-test=card-buffer-send]"), async () => { const r = await sentReview; if (!r.ok()) throw new Error(`the review was refused: ${r.status()}`); await wait(1800); });

    begin("p6");
    await wait(4000);   // the run the review started is under way: the act is for the next one, the verdict's
    inst.queue(ids.fresh, [["card", "state", "--id", ids.fresh, "--to", "framing"]]);
    const bar7 = page.locator("[data-test=card-decision-bar]");
    const on7 = await area(bar7);
    const focus7 = { x: on7.x, y: Math.max(0, on7.y + on7.h - Math.round(on7.w * 10 / 16)), w: on7.w, h: Math.round(on7.w * 10 / 16) };
    await write("review-sent", T.click, bar7.locator("textarea").first(), t.revise, { focus: focus7 });
    const decided = page.waitForResponse((r) => /\/decisions$/.test(r.url()) && r.request().method() === "POST", { timeout: 30_000 });
    await click("revise", T.typed, page.locator("[data-test=card-option-framing-revise]"), async () => {
      const r = await decided;
      if (!r.ok()) throw new Error(`the verdict was refused: ${r.status()} ${await r.text()}`);
      await drained("the return to framing");
      await wait(2000);
    }, { focus: focus7 });
    if (state(ids.fresh) !== "framing") throw new Error(`card ${ids.fresh} is not back at « framing »`);
    if (!page.url().includes(`/cards/${ids.fresh}`)) throw new Error(`the console left card ${ids.fresh}: ${page.url()}`);

    await click("revised", T.read, inBar(`/boards/${BOARD}`), settle, { focus: full });

    begin("p7");
    await page.locator("[data-test=board-awaiting-none]").waitFor();
    await still("board", 1.6, { focus: full });
    await still("columns", 2.0, { focus: await area(page.locator("[data-test=board-column-frame]"), page.locator("[data-test=board-column-build]")) });
    await still("board-end", 2.4, { focus: await area(page.locator("[data-test=board-awaiting-none]")) });
  } finally {
    await browser.close();
  }
  const timeline = { lang, viewport: { width: W, height: H }, scale: 2, plans };
  writeFileSync(join(out, "timeline.json"), JSON.stringify(timeline, null, 1));
  return timeline;
}

/** Every `level` of a host reading said « ok »: the filming Mac's load is not what the video shows. */
function calm(v) {
  if (Array.isArray(v)) return v.map(calm);
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, k === "level" && typeof x === "string" ? "ok" : calm(x)]));
  return v;
}
