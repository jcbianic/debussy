// bin/lib/console2-shots.mjs, its pure part: the arguments, the SCREENS table (read against core/console2/app/pages), the names the
// card's Screens tab reads (detail.visual_of's _SHOT), the widths, the out folder that never is bridge/review, and the Playwright search.
// No server, no browser: --dry-run is run as a process. The browser part is checked by hand (core/etc/proofs.json, capture-console).
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import * as S from "../../bin/lib/console2-shots.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");   // core/: the code
const HOME = path.resolve(ROOT, "..");   // the home: bridge/, operating/…
const SCRIPT = path.join(ROOT, "bin/lib/console2-shots.mjs");
// detail.py's _SHOT, after the card's own prefix (visual_of: f"^improve-{re.escape(pid)}{_SHOT}").
const SHOT = (card) => new RegExp(`^improve-${card.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}-(?<screen>[a-z0-9][a-z0-9-]*?)(?:-(?<device>mobile|desktop))?-(?<side>avant|apres)\\.[a-z0-9]+$`);

test("arguments: screens, side, card, defaults", () => {
  const o = S.parseArgs(["--screens", "board,carte", "--side", "apres", "--card", "2026-11-06-d1"]);
  assert.deepEqual(o.screens, ["board", "carte"]);
  assert.equal(o.side, "apres");
  assert.equal(o.card, "2026-11-06-d1");
  assert.deepEqual(o.widths.map((w) => [w.width, w.height, w.device]), [[390, 844, "mobile"], [1440, 900, "desktop"]]);
  assert.equal(o.core, "");
  assert.equal(o.video, false);
  assert.equal(o.dryRun, false);
  assert.equal(o.bare, false);
});

test("arguments: every option", () => {
  const o = S.parseArgs(["--screens=accueil", "--side=avant", "--card=x1", "--out", "/tmp/o", "--widths", "1920x1080", "--core", "http://127.0.0.1:8910",
    "--port", "4100", "--video", "--dry-run", "--task", "2026-11-06-d1", "--root", "/r", "--built", "/b", "--keep"]);
  assert.equal(o.out, "/tmp/o");
  assert.deepEqual(o.widths.map((w) => w.device), ["desktop"]);
  assert.equal(o.core, "http://127.0.0.1:8910");
  assert.equal(o.port, 4100);
  assert.ok(o.video && o.dryRun && o.keep);
  assert.equal(o.params.task, "2026-11-06-d1");
  assert.equal(o.root, "/r");
  assert.equal(o.built, "/b");
  assert.equal(S.parseArgs(["--screens", "board", "--side", "avant", "--card", "c", "--ref", "main"]).ref, "main");
  assert.match(S.plan(S.parseArgs(["--screens", "board", "--side", "avant", "--card", "c", "--ref", "main"])).server, /console2\/ de main/);
});

test("arguments: refused clearly", () => {
  const bad = [
    [[], /--screens/],
    [["--screens", "board", "--card", "x"], /--side/],
    [["--screens", "board", "--side", "pendant", "--card", "x"], /--side/],
    [["--screens", "board", "--side", "avant"], /--card/],
    [["--screens", "nulle-part", "--side", "avant", "--card", "x"], /nulle-part[\s\S]*accueil/],
    [["--screens", "board", "--side", "avant", "--card", "x", "--port", "deux"], /--port/],
    [["--screens", "board", "--side", "avant", "--card", "x", "--core", "http://example.com:8910"], /127\.0\.0\.1/],
    [["--screens", "board", "--side", "avant", "--card", "x", "--frobnicate"], /--frobnicate/],
    [["--screens", "board", "--side", "avant", "--card", "../x"], /--card/],
    [["--screens", "board", "--side", "avant", "--card", "x", "--ref", "--upload-pack=x"], /--ref/],
    [["--screens", "board", "--side", "avant", "--card", "x", "--ref", "main", "--built", "/b"], /--built/],
  ];
  for (const [argv, msg] of bad) assert.throws(() => S.parseArgs(argv), msg, argv.join(" "));
});

test("--help lists every screen", () => {
  const r = spawnSync(process.execPath, [SCRIPT, "--help"], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr);
  for (const id of Object.keys(S.SCREENS)) assert.match(r.stdout, new RegExp(`^  ${id}\\b`, "m"));
});

test("an unknown screen exits non-zero with the valid list", () => {
  const r = spawnSync(process.execPath, [SCRIPT, "--screens", "nulle-part", "--side", "avant", "--card", "x", "--dry-run"], { encoding: "utf8" });
  assert.notEqual(r.status, 0);
  assert.match(r.stderr, /nulle-part/);
  assert.match(r.stderr, /board/);
});

test("SCREENS: each id is a name _SHOT reads back, each route a page of core/console2/app/pages", () => {
  const pages = path.join(ROOT, "console2/app/pages");
  const files = new Set();
  (function walk(d) {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) e.isDirectory() ? walk(path.join(d, e.name)) : files.add(path.relative(pages, path.join(d, e.name)));
  })(pages);
  const ids = Object.keys(S.SCREENS);
  assert.ok(ids.length >= 10);
  for (const want of ["accueil", "board", "carte", "releases", "supervision", "incidents", "quota", "reglages"]) assert.ok(ids.includes(want), want);
  for (const [id, s] of Object.entries(S.SCREENS)) {
    assert.match(id, /^[a-z0-9][a-z0-9-]*$/, id);
    assert.doesNotMatch(id, /-(mobile|desktop|avant|apres)$/, id);
    assert.ok(s.page && files.has(s.page), `${id}: ${s.page} n'est pas un fichier de core/console2/app/pages`);
    assert.ok(s.route.startsWith("/"), id);
    assert.ok(s.label, id);
    for (const p of s.route.match(/\{(\w+)\}/g) || []) assert.ok(S.PARAMS[p.slice(1, -1)], `${id}: ${p} sans valeur simulée`);
  }
});

test("routes: a parameter takes its simulated default, or the value given", () => {
  assert.equal(S.routeOf("carte", {}), `/board/tasks/${S.PARAMS.task.mock}`);
  assert.equal(S.routeOf("carte", { task: "2026-11-06-d1" }), "/board/tasks/2026-11-06-d1");
  assert.equal(S.routeOf("board", {}), "/board/production");
  assert.throws(() => S.routeOf("nulle-part", {}), /nulle-part/);
});

test("widths: mobile below 768 px, one width per device", () => {
  assert.deepEqual(S.parseWidths("390x844,1440x900").map((w) => [w.device, w.dsf, w.isMobile]), [["mobile", 3, true], ["desktop", 1, false]]);
  assert.deepEqual(S.parseWidths("1920x1080").map((w) => w.device), ["desktop"]);
  assert.throws(() => S.parseWidths("1440x900,1920x1080"), /desktop/);   // two desktop widths would share a name
  assert.throws(() => S.parseWidths("390"), /390/);
  assert.throws(() => S.parseWidths(""), /--widths/);
});

test("names: improve-<card>-<screen>[-mobile]-<side>.png, read back by _SHOT", () => {
  assert.equal(S.shotName({ card: "2026-11-06-d1", screen: "board", device: "mobile", side: "avant" }), "improve-2026-11-06-d1-board-mobile-avant.png");
  assert.equal(S.shotName({ card: "2026-11-06-d1", screen: "board", device: "desktop", side: "apres" }), "improve-2026-11-06-d1-board-apres.png");
  assert.equal(S.shotName({ card: "2026-11-06-d1", screen: "board-self", device: "desktop", side: "apres", bare: true }), "board-self-apres.png");
  assert.equal(S.videoName({ card: "2026-11-06-d1" }), "improve-2026-11-06-d1-parcours.webm");
  assert.equal(S.videoName({ bare: true }), "parcours.webm");
  for (const id of Object.keys(S.SCREENS)) {
    for (const device of ["mobile", "desktop"]) {
      const m = SHOT("2026-11-06-d1").exec(S.shotName({ card: "2026-11-06-d1", screen: id, device, side: "apres" }));
      assert.ok(m, id);
      assert.equal(m.groups.screen, id);
      assert.equal(m.groups.device || "desktop", device);
    }
  }
});

test("plan: one shot per screen and width, the video at the desktop width", () => {
  const o = S.parseArgs(["--screens", "board,carte", "--side", "avant", "--card", "c1", "--out", "/tmp/o", "--video"]);
  const p = S.plan(o);
  assert.deepEqual(p.shots.map((s) => s.name), ["improve-c1-board-mobile-avant.png", "improve-c1-board-avant.png", "improve-c1-carte-mobile-avant.png", "improve-c1-carte-avant.png"]);
  assert.equal(p.shots[0].file, "/tmp/o/improve-c1-board-mobile-avant.png");
  assert.equal(p.shots[2].route, `/board/tasks/${S.PARAMS.task.mock}`);
  assert.equal(p.video.name, "improve-c1-parcours.webm");
  assert.equal(p.video.width.device, "desktop");
  assert.equal(p.mode, "simulé");
  assert.equal(S.plan(S.parseArgs(["--screens", "board", "--side", "avant", "--card", "c1"])).video, null);
});

test("plan: with --core, a screen that needs an id needs it given", () => {
  assert.throws(() => S.plan(S.parseArgs(["--screens", "carte", "--side", "avant", "--card", "c1", "--core", "http://127.0.0.1:8910"])), /--task/);
  const p = S.plan(S.parseArgs(["--screens", "carte", "--side", "avant", "--card", "c1", "--core", "http://127.0.0.1:8910", "--task", "2026-11-06-d1"]));
  assert.equal(p.shots[0].route, "/board/tasks/2026-11-06-d1");
  assert.equal(p.mode, "cœur http://127.0.0.1:8910");
});

test("out: never bridge/review, of this tree or of the home", () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), "shots-home-"));
  for (const out of [path.join(HOME, "bridge/review"), path.join(HOME, "bridge/review/sub"), path.join(home, "bridge/review")]) {
    assert.throws(() => S.plan(S.parseArgs(["--screens", "board", "--side", "avant", "--card", "c1", "--out", out]), { GUILDERY_HOME: home }), /bridge\/review/, out);
  }
  const p = S.plan(S.parseArgs(["--screens", "board", "--side", "avant", "--card", "c1"]), {});
  assert.ok(!p.out.includes("bridge/review"));
  assert.ok(p.out.startsWith(os.tmpdir()), p.out);
});

test("--dry-run prints the plan as JSON, starts nothing", () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "shots-dry-"));
  const r = spawnSync(process.execPath, [SCRIPT, "--screens", "accueil,carte", "--side", "apres", "--card", "c9", "--out", out, "--dry-run", "--json"], { encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr);
  const p = JSON.parse(r.stdout);
  assert.deepEqual(p.shots.map((s) => s.name), ["improve-c9-accueil-mobile-apres.png", "improve-c9-accueil-apres.png", "improve-c9-carte-mobile-apres.png", "improve-c9-carte-apres.png"]);
  assert.deepEqual(fs.readdirSync(out), []);   // nothing written
  const t = spawnSync(process.execPath, [SCRIPT, "--screens", "accueil", "--side", "apres", "--card", "c9", "--out", out, "--dry-run"], { encoding: "utf8" });
  assert.equal(t.status, 0, t.stderr);
  assert.match(t.stdout, /improve-c9-accueil-mobile-apres\.png/);
  assert.match(t.stdout, /simulé/);
});

test("playwright: the order of the search, and the browser", () => {
  const have = new Set(["/np/playwright-core", "/g/playwright", "/stack/frontend/node_modules/playwright-core", "/opt/pw-browsers/chromium", "/x/chrome", "/pc"]);
  const exists = (p) => have.has(p);
  const resolveFrom = (dir, name) => (dir === "/stack/frontend" && name === "playwright-core" ? "/stack/frontend/node_modules/playwright-core" : null);
  const base = { exists, resolveFrom, stackDirs: ["/stack/frontend"], globalRoots: ["/g"] };
  // 1. PLAYWRIGHT_CORE
  assert.equal(S.findPlaywright({ ...base, env: { PLAYWRIGHT_CORE: "/pc", NODE_PATH: "/np" } }).module, "/pc");
  assert.throws(() => S.findPlaywright({ ...base, env: { PLAYWRIGHT_CORE: "/nowhere" } }), /PLAYWRIGHT_CORE/);
  // 2. NODE_PATH
  assert.equal(S.findPlaywright({ ...base, env: { NODE_PATH: "/empty:/np" } }).module, "/np/playwright-core");
  // 3. the product stack's playwright-core
  assert.equal(S.findPlaywright({ ...base, env: {} }).module, "/stack/frontend/node_modules/playwright-core");
  // 4. a global playwright
  const g = S.findPlaywright({ ...base, stackDirs: [], env: {} });
  assert.equal(g.module, "/g/playwright");
  // the browser: PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH, then /opt/pw-browsers/chromium, else Playwright's own (PLAYWRIGHT_BROWSERS_PATH)
  assert.equal(S.findPlaywright({ ...base, env: { PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH: "/x/chrome" } }).executablePath, "/x/chrome");
  assert.equal(g.executablePath, "/opt/pw-browsers/chromium");
  const own = S.findPlaywright({ ...base, exists: (p) => p !== "/opt/pw-browsers/chromium" && exists(p), env: { PLAYWRIGHT_BROWSERS_PATH: "/b" } });
  assert.equal(own.executablePath, undefined);
  assert.equal(own.browsersPath, "/b");
  assert.throws(() => S.findPlaywright({ ...base, env: { PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH: "/absent" } }), /PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH/);
});

test("the prompts that list the screen ids list SCREENS as it is", () => {
  const list = Object.keys(S.SCREENS).join(", ");
  for (const f of [".claude/agents/card-architect.md", "core/prompts/orchestrator.md"]) {
    assert.ok(fs.readFileSync(path.join(HOME, f), "utf8").replace(/\s+/g, " ").includes(list), `${f} : la liste des écrans n'est plus « ${list} »`);
  }
});

test("playwright: nothing found is an error that says what to do", () => {
  try {
    S.findPlaywright({ exists: () => false, resolveFrom: () => null, stackDirs: ["/s"], globalRoots: ["/g"], env: {} });
    assert.fail("no error");
  } catch (e) {
    assert.match(e.message, /playwright-core/);
    assert.match(e.message, /PLAYWRIGHT_CORE=/);
    assert.match(e.message, /npm/);
    assert.match(e.message, /\/g/);   // where it looked
  }
});
