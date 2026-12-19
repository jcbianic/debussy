// The time the console takes to show five pages, before any fix (card 577, T0). A tool of proof, not a feature: no test, no threshold in CI (the file does not end in `.e2e.test.mjs`).
// It raises a throwaway instance (`throwaway()`), fills it at the scale of medicis through the gateway (BOARDS boards of CARDS cards, a `drain` column, a plan, a few sessions, started through the gateway),
// then measures Home, a board, a card, Observabilité › Sessions and Plan: a full reload (goto to the first element of the page's content; the document's `responseStart`, which is the server's share, rendered server side included),
// a navigation (a click in the sidebar from the same starting page, to the same element), and a cold pass (a new context, empty cache). One warm-up pass thrown away, then PASSES, of which the median and the max are kept.
// For every `/api/*` answer: its duration and the `total` of its `Server-Timing`. The messages of the browser's console that say « Hydration », page by page. At the end `debussy timing top --by route` on the throwaway
// runtime, which gives the reads of the server render that the browser does not see. Then the verdicts of the hypotheses 3 to 5 of the framing (`pages.mjs`).
// Run, from core/console (it builds the console, so it is long): `debussy run --detach -- node e2e/pages.timing.mjs`
// It prints the table and writes the same in JSON to `$TMPDIR/pages-timing.json`; then it stops the instance.
import { mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";
import { median, summary, pagesTable, contention, verdictH3, verdictH4, verdictH5 } from "./pages.mjs";

// The scale of medicis.
const BOARDS = 14;
const CARDS = 30;        // a board's cards; one in six awaits the Director (type `gate`), the others do the work
const SESSIONS = 3;      // sessions started through the gateway, so that the page Sessions does not read nothing
const INTAKES = 30;      // the plan: ideas, a few of them in features
const FEATURES = 4;
const RELEASES = 2;
const BURSTS = 8;         // H3: the shell's reads asked all at once, this many times
const PASSES = Number(process.env.PAGES_PASSES ?? 5);
const SHELL_READS = ["/api/instance/upkeep", "/api/cards/counts", "/api/cards/awaiting", "/api/cards/stats", "/api/sessions?limit=1"];
const ids = Array.from({ length: BOARDS }, (_, i) => `tm${String(i).padStart(2, "0")}bd`);   // ids of the emitted form (ADR 0076), adopted below
const toml = (n, drain) => `[board]
name = "Le board ${n}"
[[states]]
id = "a"
label = "À faire"
[[states]]
id = "b"
label = "Attente"
when = { decision = "validation" }
[[states]]
id = "c"
label = "En cours"
[[states]]
id = "d"
label = "Fini"
end = "success"
${drain ? '[[columns]]\nid = "work"\nlabel = "Travail"\nstates = ["a", "b", "c"]\ndrain = true\n[[columns]]\nid = "done"\nlabel = "Fini"\nstates = ["d"]\n' : ""}[[types]]
id = "work"
states = ["a", "c", "d"]
[[types]]
id = "gate"
states = ["b", "c", "d"]
[[types.artifacts]]
id = "demo"
label = "La démo"
form = "file"
[[types.decisions]]
id = "validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }]
`;

/** The `total` of a `Server-Timing` header (ms), `null` when absent. */
const serverTotal = (h) => { const m = /total;dur=([\d.]+)/.exec(h ?? ""); return m ? Number(m[1]) : null; };
/** The word of a verdict: `null` is a hypothesis nothing was measured for. */
const verdict = (c) => (c === null ? "non mesurée" : c ? "confirmée" : "écartée");

/** The H4 of a page over its passes: confirmed (or not) when most of the passes that could be measured say so; `null` when none could. */
const passesH4 = (passes) => {
  const seen = passes.filter((p) => p.confirmed !== null);
  return { gap: median(seen.map((p) => p.gap)), confirmed: seen.length ? seen.filter((p) => p.confirmed).length > seen.length / 2 : null };
};
const settle = (ms) => new Promise((done) => setTimeout(done, ms));
const hydrated = (page) => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);

let instance, browser;
const stopAll = async () => { await browser?.close(); await instance?.stop(); };
onKilled(stopAll);

const started = new Date().toISOString();
instance = await throwaway({ core: process.env.E2E_CORE || undefined });
try {
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  ids.forEach((id, i) => writeFileSync(join(instance.instance, "boards", `${id}.toml`), toml(i + 1, i === 0)));
  if (instance.adopt("board", ...ids).status !== 0) throw new Error("the boards are not adopted");
  browser = await chromium.launch();
  const seed = await browser.newContext();
  await instance.signIn(seed);
  const call = async (method, path, body) => {
    const r = await seed.request.fetch(`${instance.url}/api${path}`, { method, headers: { "content-type": "application/json" }, data: body === undefined ? undefined : JSON.stringify(body) });
    if (!r.ok()) throw new Error(`${method} ${path}: ${r.status()} ${await r.text()}`);
    return r.json();
  };
  const seeding = Date.now();
  const cards = [];
  for (const board of ids) {
    for (let i = 0; i < CARDS; i++) {
      for (let tries = 0; ; tries++) {
        try { cards.push(await call("POST", "/cards", { board, title: `Carte ${i + 1}`, type: i % 6 === 0 ? "gate" : "work" })); break; }
        catch (e) { if (tries > 40) throw e; await settle(200); }   // the board is not read yet
      }
    }
  }
  for (let i = 0; i < INTAKES; i++) await call("POST", "/plan/ideas", { title: `Une idée ${i + 1}`, brief: "Pour y voir clair" });
  for (let i = 0; i < FEATURES; i++) await call("POST", "/plan/features", { title: `Une fonction ${i + 1}` });
  for (let i = 0; i < RELEASES; i++) await call("POST", "/plan/releases", { name: `v0.${i + 1}`, date: `2027-0${i + 1}-01` });
  let sessions = 0;
  for (let i = 0; i < SESSIONS; i++) {
    try { await call("POST", "/sessions", { name: `tm-${i}`, text: "mesure", start: { cwd: tmpdir() } }); sessions++; } catch (e) { console.log(`session ${i} not started: ${e.message.slice(0, 120)}`); }
  }
  console.log(`seeded ${cards.length} cards, ${INTAKES} ideas, ${sessions} sessions in ${Math.round((Date.now() - seeding) / 1000)} s`);
  await seed.close();

  const work = cards.find((c) => c.type === "work") ?? cards[0];
  const PAGES = {
    home: { path: "/", ready: "[data-test=home-total]", link: `a[href="/"]`, via: "board" },
    board: { path: `/boards/${ids[0]}`, ready: "[data-test=board-new-card], [data-test=board-card]", link: `a[href="/boards/${ids[0]}"]` },
    card: { path: `/cards/${work.id}`, ready: "[data-test=card-panel]", link: `a.cardtile__title >> nth=0`, via: "board" },
    sessions: { path: "/observability/sessions", ready: "[data-test=sessions], [data-test=show-archived]", link: `a[href="/observability/sessions"]` },
    plan: { path: "/plan", ready: "[data-test=plan-capture-open]", link: `a[href="/plan"]` },
  };
  const START = "home";   // the page navigations leave from, unless the page names its own (`via`: the Home itself leaves from a board; the card, from a board)

  /** A fresh context, signed in, that records the `/api` answers and the « Hydration » messages. */
  async function open() {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await instance.signIn(context);
    const page = await context.newPage();
    const api = [], hydration = [];
    page.on("response", async (r) => {
      const url = new URL(r.url());
      if (!url.pathname.startsWith("/api/")) return;
      const t = r.request().timing();
      const total = serverTotal(r.headers()["server-timing"]);
      await r.finished().catch(() => null);   // the end of the body, not the headers
      const end = Date.now();
      api.push({ url: url.pathname + url.search, status: r.status(), start: t.startTime, end, ms: end - t.startTime, total });
    });
    page.on("console", (m) => { if (/Hydration/i.test(m.text())) hydration.push(m.text()); });
    return { context, page, api, hydration };
  }

  /** Full reload: `goto` to the first element of the content, and the document's `responseStart`. */
  async function full(name, { cold = false } = {}) {
    const { context, page, api, hydration } = await open();
    try {
      const p = PAGES[name];
      if (!cold) { await page.goto(`${instance.url}/`); await hydrated(page); }   // a first page, so that the bundle is in the cache
      api.length = 0;
      const t0 = Date.now();
      await page.goto(`${instance.url}${p.path}`);
      await page.locator(p.ready).first().waitFor({ timeout: 60_000 });
      const content = Date.now() - t0;
      const responseStart = await page.evaluate(() => performance.getEntriesByType("navigation")[0].responseStart);
      await settle(1500);
      return { content, responseStart, api: [...api], hydration: hydration.length };
    } finally { await context.close(); }
  }

  /** Navigation: from the starting page, a click on the page's entry (the card by a board's tile) to the same element. */
  async function nav(name) {
    const { context, page, api, hydration } = await open();
    try {
      const p = PAGES[name];
      const from = p.via ?? START;
      await page.goto(`${instance.url}${PAGES[from].path}`);
      await hydrated(page);
      await page.locator(PAGES[from].ready).first().waitFor();
      await settle(1500);
      api.length = 0;
      const t0 = Date.now();
      await page.locator(p.link).first().evaluate((el) => el.click());   // untrusted: the console's own click, as `layout-shift` does
      await page.locator(p.ready).first().waitFor({ timeout: 60_000 });
      const content = Date.now() - t0;
      await settle(1500);
      const reads = api.map((a) => ({ start: a.start - t0, end: a.end - t0 }));   // from the click; the polls that came after the content are left out by the verdict
      return { content, reads, api: [...api], hydration: hydration.length };
    } finally { await context.close(); }
  }

  const report = { started, pages: {}, rows: [], hydration: {}, api: {} };
  const alone = {}, burst = {};
  const push = (m, k, v) => (m[k] ??= []).push(v);
  const record = (page, mode, runs) => { const s = summary(runs); report.rows.push({ page, mode, ...s }); };

  for (const name of Object.keys(PAGES)) {
    const series = { full: [], nav: [], cold: [], responseStart: [], h4: [] };
    await full(name); await nav(name);   // the warm-up, thrown away
    for (let i = 0; i < PASSES; i++) {
      const f = await full(name);
      series.full.push(f.content); series.responseStart.push(f.responseStart);
      for (const a of f.api) { if (a.total !== null && SHELL_READS.includes(a.url)) push(burst, a.url.slice(4), a.total); (report.api[`${name} ${a.url}`] ??= []).push({ ms: a.ms, total: a.total }); }
      report.hydration[name] = Math.max(report.hydration[name] ?? 0, f.hydration);
      const n = await nav(name);
      series.nav.push(n.content); series.h4.push(verdictH4({ content: n.content, reads: n.reads }));
      report.hydration[name] = Math.max(report.hydration[name], n.hydration);
    }
    series.cold.push((await full(name, { cold: true })).content);
    record(name, "full", series.full); record(name, "nav", series.nav); record(name, "cold", series.cold);
    report.pages[name] = { h4: passesH4(series.h4), h5: verdictH5({ cold: series.cold[0], warm: summary(series.full).median, content: summary(series.full).median, responseStart: summary(series.responseStart).median }) };
    console.log(`measured ${name}`);
  }

  // H3: each read of the shell, alone (five calls spaced out), against the burst of a reload (kept above).
  const lone = await open();
  try {
    await lone.page.goto(`${instance.url}/`); await hydrated(lone.page);
    for (const read of SHELL_READS) for (let i = 0; i < 5; i++) {
      const r = await lone.context.request.get(`${instance.url}${read}`);
      const total = serverTotal(r.headers()["server-timing"]);
      if (total !== null) push(alone, read.slice(4), total);
      await settle(300);
    }
  } finally { await lone.context.close(); }
  // The burst, on the server: the shell's reads all at once, as a reload's server render asks them (the browser does not see those), BURSTS times.
  const together = await open();
  try {
    await together.page.goto(`${instance.url}/`); await hydrated(together.page);
    for (let i = 0; i < BURSTS; i++) {
      const answers = await Promise.all(SHELL_READS.map((read) => together.context.request.get(`${instance.url}${read}`)));
      answers.forEach((r, k) => { const total = serverTotal(r.headers()["server-timing"]); if (total !== null) push(burst, SHELL_READS[k].slice(4), total); });
      await settle(300);
    }
  } finally { await together.context.close(); }
  report.contention = contention(alone, burst);
  report.h3 = verdictH3(report.contention);

  report.timing = instance.debussy("timing", "top", "--from", started, "--by", "route", "--json").stdout;
  const table = pagesTable(report.rows);
  const out = [
    `Temps jusqu'au contenu (ms, médiane / max sur ${PASSES} passes; cold: une passe), console à ${BOARDS} boards de ${CARDS} cartes`, table, "",
    "H3 contention (lecture seule → en rafale, médiane du Server-Timing total, ms)",
    ...report.contention.map((r) => `  ${r.read.padEnd(28)} ${r.alone} → ${r.burst}  x${r.ratio}`), `  verdict: ${verdict(report.h3.confirmed)}`, "",
    "H4 la page attend toutes ses lectures (navigation: contenu - fin de la lecture la plus lente, ms ; >= 0 : le contenu ne précède jamais la fin)",
    ...Object.entries(report.pages).map(([n, v]) => `  ${n.padEnd(9)} ${v.h4.gap ?? "-"}  ${verdict(v.h4.confirmed)}`), "",
    "H5 le bundle (rechargement à froid - à chaud ; contenu - responseStart, ms)",
    ...Object.entries(report.pages).map(([n, v]) => `  ${n.padEnd(9)} ${Math.round(v.h5.coldGap)} ; ${Math.round(v.h5.clientTime)}  ${verdict(v.h5.confirmed)}`), "",
    "Messages « Hydration » du navigateur (max par page)", ...Object.entries(report.hydration).map(([n, c]) => `  ${n.padEnd(9)} ${c}`), "",
    "debussy timing top --by route (le rendu serveur compris)", report.timing.trim(),
  ].join("\n");
  console.log("\n" + out);
  const file = join(process.env.TMPDIR || tmpdir(), "pages-timing.json");
  writeFileSync(file, JSON.stringify(report, null, 2));
  console.log(`\nwritten: ${file}`);
} finally {
  await stopAll();
}
