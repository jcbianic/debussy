// The capture: Playwright drives the real console of the demo instance, plan by plan, and keeps for each step a screenshot (2880×1800: a viewport
// of 1440×900 at device scale 2) and where the cursor goes, and whether it presses there. Playwright films no cursor: Remotion draws it from these positions.
// Out: <out>/shots/*.png and <out>/timeline.json, { plans: [{ id, steps: [{ img, hold, to?, click?, focus? }] }] } in CSS pixels of the viewport; `focus`, the area
// the camera frames (Remotion zooms on it), kept by the plan's next steps until another is given.
//
// What is altered, and only that: the reading of the filming machine (its load, not the product's) is given as calm, so the home page does not say
// « machine saturée » of this Mac; and the console's language is the shoot's. Everything else is the console as the nightly draws it. The agents'
// acts (a framing deposited, a state changed, screenshots deposited) are replayed by the fake agent (faux-agent.py), as the card's handler.
import { spawnSync } from "node:child_process";
import { appendFileSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { BOARD, text } from "./donnees.mjs";
const W = 1440, H = 900;   // 16:10, a laptop's; at 1280 the band at the foot of a card's page overlaps itself (a defect of the console)
// What no still may say anywhere on its page (shown or scrolled away): src/build.py's forbidden words (kept reversed there, spelled out here
// would put them in the repository's grep: same trick), an e-mail address, a model's name, the filming machine said saturated.
const BANNED = new RegExp([..."edualc|ebiv|lues tuot|uqitamotua|citamotua|supo|tennos|ukiah"].reverse().join("") + "|satur|[\\w.+-]+@[\\w-]+\\.[\\w.]+", "i");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/** What both the preparation and the capture use: a browser, the Director's contexts, the wait for the agents' replayed acts, a card's state. */
async function studio({ inst, product, lang, fixtures }) {
  const { chromium } = await import(join(product, "core/console/node_modules/playwright/index.mjs"));
  const t = text(lang);
  const browser = await chromium.launch();
  /** A context of the Director, signed in, in the shoot's language, the console in `scheme` (dark: the film's). */
  const director = async (scheme, scale) => {
    const context = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: scale, colorScheme: scheme, locale: lang === "fr" ? "fr-FR" : "en-US", timezoneId: "Europe/Paris" });
    context.setDefaultTimeout(30_000);   // a step that cannot be done fails the shoot, it does not hang it
    await inst.signIn(context);
    await context.addCookies([{ name: `debussy-lang-${inst.id}`, value: lang, url: inst.url }]);
    await context.addInitScript((m) => localStorage.setItem("nuxt-color-mode", m), scheme);
    // The filming machine's reading, given calm (see above): every level the host routes answer becomes « ok ».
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

/** Off camera, before the capture: the checked card's screenshots, the board as the console draws it in light (before) and in dark
 *  (after), deposited by its handler with the commit of its branch and its demo; then it moves the card to « To validate ». */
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
  // machine itself (not through the browser), so the first page waits for the browser's next reading of it.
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
  /** The area around what `locs` show, padded: what the camera frames. */
  const area = async (...locs) => {
    const bs = [];
    for (const l of locs) for (const e of await l.all()) { const b = await e.boundingBox(); if (b && b.width && b.height) bs.push(b); }
    if (!bs.length) throw new Error(`no area for ${locs.join(", ")}`);
    const x0 = Math.min(...bs.map((b) => b.x)) - 24, y0 = Math.min(...bs.map((b) => b.y)) - 24;
    const x1 = Math.max(...bs.map((b) => b.x + b.width)) + 24, y1 = Math.max(...bs.map((b) => b.y + b.height)) + 24;
    return { x: Math.max(0, Math.round(x0)), y: Math.max(0, Math.round(y0)), w: Math.round(Math.min(W, x1) - Math.max(0, x0)), h: Math.round(Math.min(H, y1) - Math.max(0, y0)) };
  };
  const full = { x: 0, y: 0, w: W, h: H };
  /** A still: what the page shows now, held `hold` seconds. `away`: the mouse leaves what it pointed at first (no hover left). */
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
  /** A still, then the cursor goes to `loc` and clicks it; what follows is the next still. */
  const click = async (name, hold, loc, after, extra = {}) => {
    const to = await box(loc);
    await still(name, hold, { to, click: true, ...extra });
    await loc.click();
    if (after) await after(); else await wait(900);
  };
  /** A still, then the cursor goes to `loc` and a text is written there (the next still shows it written). */
  const write = async (name, hold, loc, words, extra = {}) => {
    await click(name, hold, loc, async () => { await loc.fill(words); await wait(500); }, extra);
  };
  const CARD = (id, view) => `/cards/${id}?vue=${view}`;
  const visible = (sel) => page.locator(`${sel}:visible`).first();

  // The film's rhythm: a still before a click, a still to read, a still once a text is written. Every change of page follows a click the
  // cursor makes on screen (a link, a tab, a button of the console); the one exception is the console's own: once a verdict is taken, it
  // opens the next card that waits for you.
  const T = { click: 1.1, quick: 0.8, read: 2.2, typed: 1.7 };
  const inBar = (href) => page.locator(`a[href='${href}']`).filter({ visible: true }).first();
  try {
    // 1 · (a) Home, « Yours »: one card waits. « + »: a new card, put on the board. Its handler frames it: « Yours » counts two; it unfolds,
    //     and the card to validate is opened first.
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

    // 2 · (b) The card to validate: its demo, then its screenshots, full screen: a zone traced on the after, its note, the review sent.
    begin("p2");
    await click("demo", T.read, page.locator("[data-test=card-tab-screens]").first(), () => wait(1200), { focus: full });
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

    // 3 · (b) Its diff, from the card's rail: a line commented, queued, the batch sent to its handler.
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

    // 4 · (b) The verdict « Validation »: « Fix », with its note. The console opens the next card that waits for you: the new one, on its framing.
    begin("p4");
    await wait(4000);   // the run the batch started is under way: the act is for the next one, the verdict's
    inst.queue(ids.checked, [["card", "state", "--id", ids.checked, "--to", "implement"]]);
    const bar = page.locator("[data-test=card-decision-bar]");
    const onBar = await area(bar);
    const barFocus = { x: onBar.x, y: Math.max(0, onBar.y + onBar.h - Math.round(onBar.w * 10 / 16)), w: onBar.w, h: Math.round(onBar.w * 10 / 16) };
    await write("line-sent", T.click, bar.locator("textarea").first(), t.fix, { focus: barFocus });   // the camera goes with the cursor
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

    // 5 · (c) The new card's framing: three proposals validated, the fourth invalidated with its reason, the review sent.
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

    // 6 · (c) The verdict « Revise the framing », with its note: its handler takes the card back to « Framing » (the queued act).
    begin("p6");
    await wait(4000);   // the run the review started is under way: the act is for the next one, the verdict's
    inst.queue(ids.fresh, [["card", "state", "--id", ids.fresh, "--to", "framing"]]);
    const bar7 = page.locator("[data-test=card-decision-bar]");
    const on7 = await area(bar7);
    const focus7 = { x: on7.x, y: Math.max(0, on7.y + on7.h - Math.round(on7.w * 10 / 16)), w: on7.w, h: Math.round(on7.w * 10 / 16) };
    await write("review-sent", T.click, bar7.locator("textarea").first(), t.revise, { focus: focus7 });   // the camera goes with the cursor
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

    // 7 · (d) The board, reached by its crumb: the new card in « Framing », the other back at work; its rail: nothing waits for you.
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
