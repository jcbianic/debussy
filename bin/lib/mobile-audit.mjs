#!/usr/bin/env node
// mobile-audit — the console screen by screen at phone widths (proposal 2026-10-04-d2), and the
// width each screen uses on a computer (proposal 2026-10-06-d31).
//
//   node bin/lib/mobile-audit.mjs [--widths 390x844,360x780] [--engines chromium,webkit] [--days 7]
//                                 [--release X.Y.Z] [--screens id,id] [--rerecord] [--scratch DIR] [--port N] [--no-trace]
// --screens: only these (ids of SCREENS below: after a card, the screen it touched).
// On a computer: --widths 1440x900,1920x1080 (a width ≥ DESK_MIN is measured as a desktop, not a phone).
//
// A study, never a write: it audits a SNAPSHOT of the live home, served by a
// throwaway console that can reach nothing of the live Guildery.
//
// 1. Snapshot (<scratch>/home, rebuilt each run, <scratch> = $GUILDERY_CACHE/mobile-audit-home
//    on FastData): a clone of this checkout's repo (its working tree overlaid: a worktree's
//    uncommitted change is audited), then the state the console renders copied from the
//    live home (the main checkout): bridge/ (not its console code), operating/ (never
//    REMOTE_ON, PAUSE, NO_BUILD: skipped by name, not even stat'ed), departments/, memory/,
//    norms/, runtime/'s cards, mailboxes and small state files; no transcripts, no logs but
//    tick.log's tail, no stack data, no TLS, no login (a dummy one). A directory over
//    200 MB is skipped. The live home's absolute paths in runtime/verify/results are
//    rewritten to the snapshot's.
// 2. Isolation: bin/observe, bin/guildery, bin/voice stubbed in the snapshot, the quota cache
//    never refetched (USAGE_TTL_S), a PATH whose gh, omp, claude, systemctl and curl are
//    fakes (<scratch>/fakebin): gh answers from <scratch>/gh-fixture (recorded once with the
//    real gh, the first run or --rerecord; every later call is a replay, a write is
//    refused); claude and omp answer only their account status (`claude auth status`,
//    `omp usage`: Réglages › Connexions) with a demo account, never a real one; the others
//    do nothing. The product checkout is a shared clone
//    (<scratch>/inklyne) whose origin leads nowhere. The console binds 127.0.0.1 (no login)
//    on a free port, runs under strace (unless --no-trace) and the trace is searched for
//    the live home's path afterwards.
// 3. Audit, GET only: every non-GET request is aborted (and counted), the page's UX log is
//    off (localStorage uxOff). Each screen of NAV, a release's steps, an archive, the
//    Boîte's sheet (a release line), the Tableau's drawer, the État panel, the brand's menu and the login page, per engine
//    (chromium; webkit when installed in <scratch>/browsers) and width: a full-page capture
//    (<scratch>/home/runtime/mobile-audit/<stamp>/, git-ignored, cut at 16000 px) and
//      - overflow: page width with html/body's overflow-x:hidden neutralised, and the
//        outermost elements past the viewport's edge (not clipped by a scroller);
//      - targets: controls whose box is under 44 px on a side (Apple HIG), of which under
//        24 px (WCAG 2.5.8); links inside a sentence apart (WCAG's inline exception);
//      - small text: text under 12 px;
//      - nested scrolls: a vertical scroller inside a page or a scroller that scrolls too;
//      - first content: where the screen's useful content starts on the first screenful;
//      - truncation (ellipsis, clamped lines) and inner horizontal scrollers, reported, not counted;
//      - width (≥ DESK_MIN px, a page, not an overlay): main's content width, the right edge of
//        what main paints (its chrome aside: the sub-band, the banners), the share left empty
//        (« vide % », flagged over EMPTY_MAX) and its mechanism: the outermost elements whose
//        computed max-width binds them under main's width (sig + value, the widest first). A
//        screen showing only its empty state (.empty) is « non mesurable », not counted.
//    Total per screen = overflowing elements + targets < 44 px (inline links aside) + small-text
//    elements + nested scrolls: what a correction must bring to 0. Each count also has its
//    distinct « mechanisms » (one CSS rule repeated: tag.class + size).
// 4. Usage: the snapshot's UX log (bin/lib/ux.py's memory/log/ux) over --days, per screen and
//    device; the ranking is mobile usage × severity (USAGE_* and W_* below).
// Output: audit.json and summary.txt next to the captures; the summary is printed.
import { spawn, spawnSync, execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const W_OVERFLOW = 5, W_NESTED = 3, W_TARGET24 = 2, W_TARGET44 = 1, W_TEXT = 1;   // severity, per mechanism
const USAGE_DESKTOP = 0.1;   // a desktop minute counts a tenth of a mobile one (demand the phone doesn't meet)
const USAGE_FLOOR = 0.1;     // an unused screen still ranks by its severity
const SHOT_MAX = 8000;       // CSS px: a longer page is captured to this height (×2 device pixels, under the 16384 px texture limit)
const DESK_MIN = 1000;       // CSS px: from this viewport width, a computer (no touch, not mobile) and the width measure
const EMPTY_MAX = 15;        // %: a desktop screen leaving more of main empty is flagged
const SIZE_MAX = 200 * 1024 * 1024;
const NEVER = new Set(["REMOTE_ON", "PAUSE", "NO_BUILD"]);   // operating/: never read, copied or stat'ed

// ------------------------------------------------------------------ setup
const args = process.argv.slice(2);
const opt = (name, dflt) => { const i = args.indexOf("--" + name); return i < 0 ? dflt : args[i + 1]; };
const flag = name => args.includes("--" + name);
const CODE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const sh = (cmd, a, o = {}) => execFileSync(cmd, a, { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"], ...o });
const conf = names => {
  const out = sh("bash", ["-c", `. "${CODE}/guildery.conf"; ` + names.map(n => `printf '%s\\0' "$${n}"`).join("; ")]).split("\0");
  return Object.fromEntries(names.map((n, i) => [n, out[i] || ""]));
};
const C = conf(["GUILDERY_CACHE", "INKLYNE_DIR"]);
const LIVE = sh("git", ["-C", CODE, "worktree", "list", "--porcelain"]).split("\n")[0].replace(/^worktree /, "");
const SCRATCH = path.resolve(opt("scratch", path.join(C.GUILDERY_CACHE || path.join(os.homedir(), ".cache/guildery"), "mobile-audit-home")));
const HOME = path.join(SCRATCH, "home"), FIX = path.join(SCRATCH, "gh-fixture"), FAKEBIN = path.join(SCRATCH, "fakebin");
const BROWSERS = path.join(SCRATCH, "browsers"), TMP = path.join(SCRATCH, "tmp");
const inside = (a, b) => { const r = path.relative(b, a); return !r.startsWith("..") && !path.isAbsolute(r); };
if (inside(SCRATCH, LIVE) || inside(LIVE, SCRATCH) || SCRATCH.startsWith("/tmp")) {
  console.error(`mobile-audit: scratch ${SCRATCH} must sit outside the live home ${LIVE} and /tmp`);
  process.exit(2);
}
for (const d of [SCRATCH, FIX, FAKEBIN, BROWSERS, TMP]) fs.mkdirSync(d, { recursive: true });
process.env.TMPDIR = TMP;
const log = (...a) => console.error("mobile-audit:", ...a);

// Playwright: the first playwright-core on disk whose chromium is installed (no download).
function findPlaywright() {
  const homes = [process.env.PLAYWRIGHT_BROWSERS_PATH, BROWSERS, path.join(os.homedir(), ".cache/ms-playwright")].filter(Boolean);
  const inkl = process.env.INKLYNE_DIR && fs.existsSync(path.join(process.env.INKLYNE_DIR, "frontend")) ? process.env.INKLYNE_DIR : C.INKLYNE_DIR;
  const cands = [opt("playwright"), path.join(inkl, "frontend/node_modules/playwright-core")];
  try {
    for (const w of fs.readdirSync(path.join(inkl, ".claude/worktrees")))
      cands.push(path.join(inkl, ".claude/worktrees", w, "frontend/node_modules/playwright-core"));
  } catch { /* no worktrees */ }
  for (const c of cands.filter(Boolean)) {
    let b;
    try { b = JSON.parse(fs.readFileSync(path.join(c, "browsers.json"), "utf8")).browsers; } catch { continue; }
    const rev = n => (b.find(x => x.name === n) || {}).revision;
    const shell = `chromium_headless_shell-${rev("chromium-headless-shell")}`;
    const from = homes.find(h => fs.existsSync(path.join(h, shell)));
    if (!from) continue;
    // The engines are linked into <scratch>/browsers, the one PLAYWRIGHT_BROWSERS_PATH (webkit installs there).
    for (const n of fs.readdirSync(from))
      if (!n.startsWith(".") && !fs.existsSync(path.join(BROWSERS, n))) fs.symlinkSync(path.join(from, n), path.join(BROWSERS, n));
    return { dir: c, webkit: `webkit-${rev("webkit")}`, version: JSON.parse(fs.readFileSync(path.join(c, "package.json"), "utf8")).version };
  }
  throw new Error("no playwright-core with an installed chromium (inklyne's frontend/node_modules, its worktrees, --playwright DIR)");
}

// ------------------------------------------------------------------ 1. snapshot
function dirSize(p) {
  let n = 0;
  for (const e of fs.readdirSync(p, { withFileTypes: true })) {
    const q = path.join(p, e.name);
    if (e.isDirectory()) n += dirSize(q);
    else if (e.isFile()) n += fs.lstatSync(q).size;
  }
  return n;
}
const skipped = [];
function copyTree(src, dst, keep = () => true, rel = "") {
  fs.mkdirSync(dst, { recursive: true });
  for (const e of fs.readdirSync(src, { withFileTypes: true })) {   // d_type: a skipped name is never stat'ed
    const r = rel ? `${rel}/${e.name}` : e.name;
    if (!keep(r, e)) continue;
    const s = path.join(src, e.name), d = path.join(dst, e.name);
    if (e.isDirectory()) {
      if (dirSize(s) > SIZE_MAX) { skipped.push(`${path.relative(LIVE, s)} (> 200 MB)`); continue; }
      copyTree(s, d, keep, r);
    } else if (e.isFile()) {
      fs.copyFileSync(s, d);
      const st = fs.statSync(s);
      fs.utimesSync(d, st.atime, st.mtime);
    }
  }
}
function snapshot() {
  const marker = path.join(HOME, ".mobile-audit-scratch");
  if (fs.existsSync(HOME) && !fs.existsSync(marker)) throw new Error(`${HOME} exists but is not a mobile-audit snapshot: not touched`);
  const keepShots = path.join(SCRATCH, "shots.keep");
  if (fs.existsSync(path.join(HOME, "runtime/mobile-audit"))) fs.renameSync(path.join(HOME, "runtime/mobile-audit"), keepShots);
  fs.rmSync(HOME, { recursive: true, force: true });
  sh("git", ["clone", "-q", "--no-hardlinks", CODE, HOME]);
  sh("git", ["-C", HOME, "remote", "set-url", "origin", "/nonexistent/guildery"]);
  fs.writeFileSync(marker, "a mobile-audit snapshot (bin/lib/mobile-audit.mjs), rebuilt each run\n");
  // This checkout's working tree over its commit: an uncommitted change is what gets audited.
  for (const f of sh("git", ["-C", CODE, "ls-files", "-z"]).split("\0").filter(Boolean))
    if (fs.existsSync(path.join(CODE, f)) && fs.lstatSync(path.join(CODE, f)).isFile()) fs.copyFileSync(path.join(CODE, f), path.join(HOME, f));
  const top = d => { const s = path.join(LIVE, d); if (dirSize(s) > SIZE_MAX) { skipped.push(`${d} (> 200 MB)`); return false; } return true; };
  if (top("bridge")) copyTree(path.join(LIVE, "bridge"), path.join(HOME, "bridge"), r => r !== "console");
  copyTree(path.join(LIVE, "operating"), path.join(HOME, "operating"), r => !NEVER.has(r));
  for (const d of ["departments", "memory", "norms"]) if (top(d)) copyTree(path.join(LIVE, d), path.join(HOME, d));
  const R = path.join(LIVE, "runtime"), RH = path.join(HOME, "runtime");
  for (const d of ["mailboxes", "drive", "queue", "verify", "issues", "reviews", "briefs", "tell", "pr-size", "worktrees"])
    if (fs.existsSync(path.join(R, d))) copyTree(path.join(R, d), path.join(RH, d), (r, e) => e.isDirectory() || !r.endsWith(".lock"));
  copyTree(path.join(R, "sessions"), path.join(RH, "sessions"), (r, e) => e.isFile() && r.endsWith(".json"));   // the cards, no transcript
  for (const f of ["usage.json", "signals.json", "observe.json", "remote.json", "governor.pending"])
    if (fs.existsSync(path.join(R, f))) fs.copyFileSync(path.join(R, f), path.join(RH, f));
  for (const e of fs.existsSync(path.join(R, "stacks")) ? fs.readdirSync(path.join(R, "stacks"), { withFileTypes: true }) : [])
    if (e.isDirectory()) for (const f of ["env", "status.json", "deployed"]) {
      const s = path.join(R, "stacks", e.name, f);
      if (fs.existsSync(s)) { fs.mkdirSync(path.join(RH, "stacks", e.name), { recursive: true }); fs.copyFileSync(s, path.join(RH, "stacks", e.name, f)); }
    }
  fs.mkdirSync(path.join(RH, "logs"), { recursive: true });
  const tick = path.join(R, "logs/tick.log");
  fs.writeFileSync(path.join(RH, "logs/tick.log"), fs.existsSync(tick) ? fs.readFileSync(tick, "utf8").split("\n").slice(-200).join("\n") : "");
  // Absolute paths into the live home the console would open: the snapshot's instead.
  const vr = path.join(RH, "verify/results");
  for (const f of fs.existsSync(vr) ? fs.readdirSync(vr) : []) {
    const p = path.join(vr, f), t = fs.readFileSync(p, "utf8");
    if (t.includes(LIVE + "/")) fs.writeFileSync(p, t.split(LIVE + "/").join(HOME + "/"));
  }
  // A login exists (the login page renders as on the phone), never the real one.
  const hex = n => [...crypto.getRandomValues(new Uint8Array(n))].map(b => b.toString(16).padStart(2, "0")).join("");
  fs.writeFileSync(path.join(RH, "console.auth"), JSON.stringify({ user: "audit", salt: hex(16), hash: hex(32), secret: hex(32) }), { mode: 0o600 });
  for (const [n, body] of [["observe", "exit 0"], ["guildery", "echo stub >&2; exit 1"], ["voice", "echo stub >&2; exit 1"]])
    fs.writeFileSync(path.join(HOME, "bin", n), `#!/usr/bin/env bash\n# mobile-audit snapshot stub\n${body}\n`, { mode: 0o755 });
  const cf = path.join(HOME, "guildery.conf");
  fs.writeFileSync(cf, fs.readFileSync(cf, "utf8").replace(/^USAGE_TTL_S=.*$/m, 'USAGE_TTL_S="999999999"   # mobile-audit snapshot: the quota cache is never refetched'));
  if (fs.existsSync(keepShots)) fs.renameSync(keepShots, path.join(RH, "mobile-audit"));
  // The product checkout: a shared clone (reads the real objects, writes only here), its origin unreachable.
  const SI = path.join(SCRATCH, "inklyne");
  if (!fs.existsSync(SI)) sh("git", ["clone", "-q", "--shared", "--no-checkout", C.INKLYNE_DIR, SI]);
  sh("git", ["-C", SI, "remote", "set-url", "origin", C.INKLYNE_DIR]);
  sh("git", ["-C", SI, "fetch", "-q", "--prune", "origin", "+refs/remotes/origin/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*"]);
  sh("git", ["-C", SI, "remote", "set-url", "origin", "/nonexistent/inklyne"]);
}

// ------------------------------------------------------------------ 2. isolation
const FAKE_GH = `#!/usr/bin/env python3
# mobile-audit's gh: answers from the fixture (sha1 of the args), never the network, but in
# record mode (the first run, --rerecord), where a missing answer is asked to /usr/bin/gh once.
import hashlib, json, os, subprocess, sys, time
D = os.environ["AUDIT_GH_FIXTURE"]
mode = open(os.path.join(D, "MODE")).read().strip() if os.path.exists(os.path.join(D, "MODE")) else "replay"
a = sys.argv[1:]
key = hashlib.sha1("\\0".join(a).encode()).hexdigest()[:16]
f = os.path.join(D, key + ".json")
def log(what):
    with open(os.path.join(D, "calls.log"), "a") as l:
        l.write(json.dumps({"at": time.time(), "mode": mode, "what": what, "key": key, "args": [x[:120] for x in a]}) + "\\n")
if any(x in ("-X", "--method", "merge", "create", "edit", "close", "comment", "delete") for x in a):
    log("refused-write"); sys.stderr.write("fake gh: write refused\\n"); sys.exit(1)
if os.path.exists(f):
    log("replay"); sys.stdout.write(open(f).read()); sys.exit(0)
if mode == "record":
    out = subprocess.run(["/usr/bin/gh", *a], capture_output=True, text=True)
    if out.returncode == 0:
        open(f, "w").write(out.stdout)
    log(f"recorded rc={out.returncode}")
    sys.stdout.write(out.stdout); sys.stderr.write(out.stderr); sys.exit(out.returncode)
log("miss"); sys.stderr.write("fake gh: not in the fixture\\n"); sys.exit(1)
`;
// Réglages › Connexions' reads, answered with demo accounts (no real one shows in a capture); anything else refused.
const FAKE_CLAUDE = `[ "$1 $2 $3" = "auth status --json" ] && { echo '{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","email":"demo@example.org","subscriptionType":"max"}'; exit 0; }
echo "fake claude" >&2; exit 1`;
const FAKE_OMP = `if [ "$1" = usage ]; then
  r=$(( ($(date +%s) + 3 * 86400) * 1000 )) f=$(( ($(date +%s) + 2 * 3600) * 1000 ))
  acct() { printf '{"provider":"anthropic","metadata":{"email":"%s"},"limits":[{"window":{"id":"5h","resetsAt":%s},"scope":{},"amount":{"usedFraction":%s}},{"window":{"id":"7d","resetsAt":%s},"scope":{},"amount":{"usedFraction":%s}}]}' "$1" "$f" "$2" "$r" "$3"; }
  echo "{\\"reports\\":[$(acct 'de*@e*' 0.02 0.75),$(acct 'au*@e*' 0.31 0.15)]}"; exit 0
fi
echo "fake omp: no model call" >&2; exit 1`;
function fakebin() {
  fs.writeFileSync(path.join(FAKEBIN, "gh"), FAKE_GH, { mode: 0o755 });
  for (const [n, body] of [["omp", FAKE_OMP], ["claude", FAKE_CLAUDE],
    ["systemctl", 'echo "$(date -Is) systemctl $*" >> "$AUDIT_GH_FIXTURE/systemctl.log"; exit 0'], ["curl", 'echo "fake curl: no network" >&2; exit 7']])
    fs.writeFileSync(path.join(FAKEBIN, n), `#!/usr/bin/env bash\n${body}\n`, { mode: 0o755 });
}
const freePort = () => new Promise(res => { const s = net.createServer(); s.listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => res(p)); }); });
const get = (url, local) => new Promise((res, rej) => {
  const r = http.get(url, { localAddress: local, timeout: 60000 }, x => { let b = ""; x.setEncoding("utf8"); x.on("data", c => b += c); x.on("end", () => res({ status: x.statusCode, body: b })); });
  r.on("error", rej); r.on("timeout", () => r.destroy(new Error("timeout")));
});
async function serve(port, record, trace) {
  const env = { HOME: os.homedir(), USER: os.userInfo().username, LANG: "C.UTF-8", PATH: `${FAKEBIN}:/usr/local/bin:/usr/bin:/bin`,
    GUILDERY_HOME: HOME, GUILDERY_CACHE: path.join(SCRATCH, "cache"), INKLYNE_DIR: path.join(SCRATCH, "inklyne"),
    CONSOLE_BIND: "127.0.0.1", CONSOLE_PORT: String(port), AUDIT_GH_FIXTURE: FIX, TMPDIR: TMP, GIT_CEILING_DIRECTORIES: SCRATCH,
    GH_CONFIG_DIR: record ? path.join(os.homedir(), ".config/gh") : path.join(SCRATCH, "no-gh-config") };
  fs.writeFileSync(path.join(FIX, "MODE"), record ? "record\n" : "replay\n");
  const cmd = [process.env.PYTHON || "python3", path.join(HOME, "bin/console")];
  const full = trace ? ["strace", "-f", "-qq", "--kill-on-exit", "-s", "300", "-o", trace, "-e",
    "trace=openat,creat,unlink,unlinkat,rename,renameat,renameat2,mkdir,mkdirat,execve,truncate,utimensat,link,linkat,symlink,symlinkat", ...cmd] : cmd;
  const p = spawn(full[0], full.slice(1), { cwd: SCRATCH, env, stdio: ["ignore", "ignore", "pipe"] });
  let err = ""; p.stderr.on("data", c => { err = (err + c).slice(-4000); });
  const base = `http://127.0.0.1:${port}`, t0 = Date.now();
  while (Date.now() - t0 < 180000) {   // up, and GitHub read (replayed) once
    if (p.exitCode !== null) throw new Error("console exited: " + err);
    try { const r = await get(base + "/api/state"); if (r.status === 200 && JSON.parse(r.body).gh_at) break; } catch { /* not yet */ }
    await new Promise(r => setTimeout(r, 1500));
  }
  if (record) fs.writeFileSync(path.join(FIX, "MODE"), "replay\n");
  return { p, base };
}

// ------------------------------------------------------------------ 4. usage (the snapshot's UX log)
function usage(days) {
  const fmt = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" });
  const evs = [];
  for (let i = 0; i < days; i++) {
    const f = path.join(HOME, "memory/log/ux", fmt.format(new Date(Date.now() - i * 86400000)) + ".jsonl");
    if (!fs.existsSync(f)) continue;
    for (const l of fs.readFileSync(f, "utf8").split("\n")) { try { if (l) evs.push(JSON.parse(l)); } catch { /* torn line */ } }
  }
  return evs.sort((a, b) => String(a.ts).localeCompare(String(b.ts)));
}
const NAV_LABELS = /^(Releases|En cours|Archives|Décisions|Démos|Usine|Orchestre|Chantiers|Concerts|Labo|Répétitions|Auto-amélioration|Tableau|Activité|Journal|Analytics|Départements|Pupitres|Conversation)\b/;
function usageOf(evs, u) {
  const out = {};
  for (const dev of ["mobile", "desktop"]) {
    const mine = evs.filter(e => e.dev === dev);
    if (u.tab) {
      const ms = mine.filter(e => e.k === "view" && e.tab === u.tab).map(e => e.ms || 0).sort((a, b) => a - b);
      out[dev] = { views: ms.length, min: +(ms.reduce((a, b) => a + b, 0) / 60000).toFixed(1), median_s: ms.length ? +(ms[ms.length >> 1] / 1000).toFixed(1) : 0 };
    } else if (u.open) {
      out[dev] = { opens: mine.filter(e => e.k === "open" && e.tab === u.open).length };
    } else if (u.click) {
      out[dev] = { clicks: mine.filter(e => e.k === "click" && e.area === "en-tête" && u.click(e.label || "")).length };
    } else out[dev] = null;
  }
  return out;
}

// ------------------------------------------------------------------ 3. the screens
const vOf = c => c.release, aOf = c => c.archive;
const SCREENS = [
  { id: "inbox", label: "Boîte › À traiter", hash: () => "inbox", ux: { tab: "inbox" }, focus: ".inbox" },
  { id: "inbox-sheet", label: "Boîte › une ligne de release en feuille", hash: () => "inbox", ux: { open: "inbox" }, focus: ".drawer .db", scope: ".drawer",
    action: async p => { const a = p.locator(`.inbox details[data-open^="inbox-rel-"] li a[onclick*="openStep"]`).first();
      await a.evaluate(el => { el.closest("details").open = true; }); await a.click(); await p.waitForSelector(".drawer"); } },
  { id: "releases", label: "Releases › En cours", hash: () => "releases", ux: { tab: "releases" }, focus: ".rellist .release" },
  { id: "release", label: "Release N (sa carte)", hash: c => `releases/${vOf(c)}`, ux: { tab: "releases/N" }, focus: c => `#rel-${css(vOf(c))}` },
  ...[["scope", "Cadrage"], ["grill", "Grill"], ["build", "Construction"], ["review", "Revue"], ["straight", "Mise au carré"], ["ship", "Livraison"]].map(([k, l]) => (
    { id: `release-${k}`, label: `Release N › ${l}`, hash: c => `releases/${vOf(c)}/${k}`, ux: { tab: `releases/N/${k}` }, focus: c => `#rel-${css(vOf(c))} .steppanel` })),
  { id: "archives", label: "Releases › Archives", hash: () => "releases/archives", ux: { tab: "releases/archives" }, focus: ".rellist .archive" },
  { id: "archive", label: "Une archive", hash: c => `releases/archives/${aOf(c)}`, ux: { tab: "releases/archives/N" }, focus: c => `#arch-${css(aOf(c))} .arch-body`, needs: "archive" },
  { id: "decisions", label: "Décisions", hash: () => "decisions", ux: { tab: "decisions" }, focus: "main .dec" },
  { id: "demos", label: "Démos", hash: () => "demos", ux: { tab: "demos" } },
  { id: "factory", label: "Releases › Orchestre", hash: () => "factory", ux: { tab: "factory" } },
  { id: "lab", label: "Releases › Répétitions", hash: () => "lab", ux: { tab: "lab" } },
  { id: "board", label: "Auto-amélioration › Tableau", hash: () => "self/board", ux: { tab: "self/board" }, focus: ".kanban .card" },
  { id: "drawer", label: "Tableau › tiroir d'une carte", hash: () => "self/board", ux: { open: "self/board" }, focus: ".drawer .db", scope: ".drawer",
    action: async p => { await p.locator(".kanban .card.clickable .t:visible").first().click(); await p.waitForSelector(".drawer"); } },
  { id: "activity", label: "Auto-amélioration › Activité", hash: () => "self/activity", ux: { tab: "self/activity" } },
  { id: "journal", label: "Auto-amélioration › Journal", hash: () => "self/journal", ux: { tab: "self/journal" } },
  { id: "usage", label: "Auto-amélioration › Analytics", hash: () => "self/usage", ux: { tab: "self/usage" } },
  { id: "departments", label: "Pupitres", hash: () => "departments", ux: { tab: "departments" }, focus: ".depts .dept" },
  { id: "departments-work", label: "Pupitres › Travaux", hash: () => "departments/work", ux: { tab: "departments/work" } },
  { id: "interactions", label: "Pupitres › Interactions", hash: () => "interactions", ux: { tab: "interactions" }, focus: ".dg" },
  { id: "dept", label: "Une page département (tech)", hash: () => "dept/tech", ux: { tab: "dept/tech" }, focus: ".deptpage" },
  { id: "topic-grill", label: "Grill thématique", hash: c => c.topic, ux: { tab: c => c.topic.replace(/\d[\d.]*/g, "N") }, needs: "topic" },
  { id: "committees", label: "Comités", hash: () => "committees", ux: { tab: "committees" } },
  { id: "chat", label: "Boîte › Maestro", hash: () => "chat", ux: { tab: "chat" }, focus: ".chat .msg:last-of-type" },
  { id: "settings", label: "Réglages › Marche", hash: () => "settings", ux: { tab: "settings" } },
  ...[["budget", "Budget"], ["factory", "Concerts"], ["routines", "Routines"], ["models", "Modèles"], ["remote", "Accès distant"], ["usage", "Usage"],
    ["machine", "Machine"], ["skin", "Apparence"], ["browser", "Ce navigateur"], ["install", "Installation"]].map(([k, l]) => (
    { id: `settings-${k}`, label: `Réglages › ${l}`, hash: () => `settings/${k}`, ux: { tab: `settings/${k}` } })),
  { id: "connections", label: "Réglages › Connexions", hash: () => "settings/connections", ux: { tab: "settings/connections" }, focus: ".setpane" },
  { id: "state", label: "Panneau État", hash: () => "releases", ux: { click: l => l !== "Menu de navigation" && !NAV_LABELS.test(l) }, focus: ".statepanel", scope: ".statepanel",
    action: async p => { await p.locator("button.summary").click(); await p.waitForSelector(".statepanel"); } },
  { id: "menu", label: "Menu de la marque", hash: () => "releases", ux: { click: l => l === "Menu de navigation" }, focus: "#navmenu", scope: "#navmenu",
    action: async p => { await p.locator("button.brand").click(); await p.waitForSelector("#navmenu"); } },
  { id: "login", label: "Page de connexion", login: true, ux: {}, focus: "form" },
];
const css = s => String(s).replace(/[^\w-]/g, c => "\\" + c);

// Runs in the page: every measure of one screen at rest.
// An overlay (scope) is measured alone, not the page behind it.
function measure({ focus: focusSel, scope, deskMin }) {
  const root = (scope && document.querySelector(scope)) || document.body;
  const vw = innerWidth, vh = innerHeight, de = document.documentElement;
  const sig = el => el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + [...el.classList].slice(0, 2).map(c => "." + c).join("");
  const txt = el => (el.getAttribute("aria-label") || el.textContent || el.title || el.value || "").replace(/\s+/g, " ").trim().slice(0, 50);
  const shown = el => { if (!el.getClientRects().length) return false; const s = getComputedStyle(el); return s.visibility !== "hidden" && +s.opacity > 0; };
  const all = [root, ...root.querySelectorAll("*")].filter(el => el !== document.body && !["SCRIPT", "STYLE", "TEMPLATE"].includes(el.tagName));
  const group = (items, key) => { const m = new Map(); for (const it of items) { const k = key(it); const g = m.get(k) || { ...it, n: 0 }; g.n++; m.set(k, g); } return [...m.values()].sort((a, b) => b.n - a.n); };
  const scrolls = (el, axis) => { const s = getComputedStyle(el), o = axis === "x" ? s.overflowX : s.overflowY; return (o === "auto" || o === "scroll") && (axis === "x" ? el.scrollWidth > el.clientWidth + 1 : el.scrollHeight > el.clientHeight + 1); };
  // Overflow, html/body's overflow-x:hidden neutralised: what that rule hides.
  const st = document.createElement("style"); st.textContent = "html,body{overflow-x:visible!important}"; document.head.append(st);
  const docW = Math.max(de.scrollWidth, document.body.scrollWidth);
  const clippedX = el => { for (let a = el.parentElement; a && a !== document.body && a !== de; a = a.parentElement) if (getComputedStyle(a).overflowX !== "visible") return true; return false; };
  const past = all.filter(el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && (r.right > vw + 1 || r.left < -1) && shown(el) && !clippedX(el); });
  const pastSet = new Set(past);
  const overflow = past.filter(el => { for (let a = el.parentElement; a; a = a.parentElement) if (pastSet.has(a)) return false; return true; })
    .map(el => { const r = el.getBoundingClientRect(); return { sig: sig(el), text: txt(el), left: Math.round(r.left), right: Math.round(r.right) }; });
  st.remove();
  // Tap targets.
  const CTRL = "a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=tab],[role=switch],[onclick],label[for]";
  const seen = new Set(), targets = [];
  for (const el of root.querySelectorAll(CTRL)) {
    if (!shown(el)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    const k = [r.left, r.top, r.width, r.height].map(Math.round).join(","); if (seen.has(k)) continue; seen.add(k);
    if (Math.min(r.width, r.height) >= 44) continue;
    const p = el.parentElement, inline = el.tagName === "A" && getComputedStyle(el).display === "inline" && p &&
      [...p.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1);
    targets.push({ sig: sig(el), text: txt(el), w: Math.round(r.width), h: Math.round(r.height), inline, under24: Math.min(r.width, r.height) < 24 });
  }
  // Text under 12 px.
  const small = [], walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), done = new Set();
  for (let n; (n = walk.nextNode());) {
    const el = n.parentElement; if (!el || done.has(el) || !n.textContent.trim() || ["SCRIPT", "STYLE"].includes(el.tagName)) continue;
    done.add(el);
    const px = parseFloat(getComputedStyle(el).fontSize);
    if (px < 12 && shown(el)) small.push({ sig: sig(el), px, text: txt(el) });
  }
  // Scrollers: nested vertical ones (inside a page that scrolls or another scroller), horizontal ones.
  const pageScrolls = de.scrollHeight > vh + 1 && getComputedStyle(de).overflowY !== "hidden" && getComputedStyle(document.body).overflowY !== "hidden";
  const vs = all.filter(el => scrolls(el, "y") && shown(el));
  const nested = vs.filter(el => { if (pageScrolls) return true; for (let a = el.parentElement; a; a = a.parentElement) if (vs.includes(a)) return true; return false; })
    .map(el => ({ sig: sig(el), sh: el.scrollHeight, ch: el.clientHeight }));
  const hscroll = all.filter(el => scrolls(el, "x") && shown(el)).map(el => ({ sig: sig(el), sw: el.scrollWidth, cw: el.clientWidth }));
  // Truncation: an ellipsis or clamped lines that hide text.
  const trunc = all.filter(el => { const s = getComputedStyle(el); if (!el.textContent.trim() || !shown(el)) return false;
    return (s.textOverflow === "ellipsis" && el.scrollWidth > el.clientWidth + 1) || (s.webkitLineClamp && s.webkitLineClamp !== "none" && el.scrollHeight > el.clientHeight + 1); })
    .map(el => ({ sig: sig(el), text: txt(el) }));
  // First content, as he sees it at rest (after the page's own scroll), and the sticky chrome.
  const main = document.querySelector("main");
  let focus = focusSel ? document.querySelector(focusSel) : null;
  if (!focus && main) focus = [...main.querySelectorAll(":scope > *")].find(el => !el.matches("nav.steps,.reltools,.chatbar") && el.getBoundingClientRect().height > 0) || null;
  const hd = document.querySelector("header");
  // Width, on a computer and for a page: what main paints (its chrome aside: the sub-band, the banners),
  // its right edge against main's content box, and the outermost max-widths that bind it.
  let width = null;
  if (vw >= deskMin && !scope && main) {
    const ms = getComputedStyle(main), mr = main.getBoundingClientRect();
    const left = mr.left + parseFloat(ms.borderLeftWidth) + parseFloat(ms.paddingLeft);
    const cw = main.clientWidth - parseFloat(ms.paddingLeft) - parseFloat(ms.paddingRight), right = left + cw;
    const chrome = [...main.children].filter(el => el.matches("nav.steps,.banner"));
    const fixedIn = el => { for (let a = el; a && a !== main; a = a.parentElement) if (getComputedStyle(a).position === "fixed") return true; return false; };
    const kept = el => !chrome.some(c => c.contains(el)) && !fixedIn(el);
    const alpha = c => { if (c === "transparent" || /^rgba\(.*,\s*0\)$/.test(c)) return 0; const m = c.match(/\/\s*([\d.]+)(%?)\s*\)$/); return m ? parseFloat(m[1]) / (m[2] ? 100 : 1) : 1; };
    const painted = (el, s) => /^(IMG|svg|CANVAS|VIDEO|IFRAME|INPUT|SELECT|TEXTAREA|BUTTON|PROGRESS|METER)$/.test(el.tagName)
      || alpha(s.backgroundColor) > 0 || s.backgroundImage !== "none" || s.boxShadow !== "none"
      || ["Top", "Right", "Bottom", "Left"].some(d => parseFloat(s[`border${d}Width`]) > 0 && s[`border${d}Style`] !== "none" && alpha(s[`border${d}Color`]) > 0);
    const content = [...main.querySelectorAll("*")].filter(el => !["SCRIPT", "STYLE", "TEMPLATE"].includes(el.tagName) && kept(el) && shown(el));
    let edge = left, real = false;
    for (const el of content) {
      if (!painted(el, getComputedStyle(el))) continue;
      const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
      edge = Math.max(edge, r.right); real ||= !el.closest(".empty");
    }
    const rg = document.createRange(), tw = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    for (let n; (n = tw.nextNode());) {
      const el = n.parentElement; if (!n.textContent.trim() || !el || !kept(el) || !shown(el)) continue;
      rg.selectNodeContents(n);
      for (const r of rg.getClientRects()) if (r.width > 0) { edge = Math.max(edge, r.right); real ||= !el.closest(".empty"); }
    }
    const used = Math.min(edge, right) - left;
    const bound = content.filter(el => { const mw = getComputedStyle(el).maxWidth; return mw.endsWith("px") && parseFloat(mw) < cw - 1 && el.getBoundingClientRect().width >= parseFloat(mw) - 1; });
    const bset = new Set(bound);
    const outer = bound.filter(el => { for (let a = el.parentElement; a && a !== main; a = a.parentElement) if (bset.has(a)) return false; return true; })
      .map(el => ({ sig: sig(el), max: Math.round(parseFloat(getComputedStyle(el).maxWidth)), w: Math.round(el.getBoundingClientRect().width) }));
    width = { main: Math.round(cw), edge: Math.round(edge - left), empty: real ? Math.round(100 * (1 - used / cw)) : null, unmeasurable: real ? null : "état vide",
      mech: group(outer, o => o.sig + "|" + o.max).sort((a, b) => b.w - a.w).slice(0, 5) };
  }
  return {
    vw, vh, docW, pageH: de.scrollHeight, scrollY: Math.round(scrollY), headerH: hd ? Math.round(hd.getBoundingClientRect().height) : 0,
    first: focus ? { sig: sig(focus), top: Math.round(focus.getBoundingClientRect().top), found: !!(focusSel && document.querySelector(focusSel)) } : null,
    overflow, targets: group(targets, t => t.sig + "|" + t.w + "x" + t.h), targetsN: targets.length,
    targetsBlock: targets.filter(t => !t.inline).length, targets24: targets.filter(t => !t.inline && t.under24).length, inlineLinks: targets.filter(t => t.inline).length,
    small: group(small, s => s.sig + "|" + s.px), smallN: small.length, nested, hscroll, trunc: group(trunc, t => t.sig), truncN: trunc.length, fill: width,
  };
}

function score(m) {
  const mech = l => new Set(l.map(x => x.sig)).size;
  const t = m.targets.filter(x => !x.inline);
  const mT24 = new Set(t.filter(x => x.under24).map(x => x.sig)).size, mT44 = new Set(t.filter(x => !x.under24).map(x => x.sig)).size;
  const mech_ = { overflow: mech(m.overflow), nested: mech(m.nested), targets24: mT24, targets44: mT44, text: new Set(m.small.map(x => x.sig + x.px)).size };
  return { total: m.overflow.length + m.targetsBlock + m.smallN + m.nested.length, mechanisms: mech_,
    severity: W_OVERFLOW * mech_.overflow + W_NESTED * mech_.nested + W_TARGET24 * mech_.targets24 + W_TARGET44 * mech_.targets44 + W_TEXT * mech_.text };
}

async function audit(base, pw, engines, widths, outDir, ctxv) {
  const results = [], blocked = [];
  const login = (await get(base + "/", "127.0.0.2")).body;   // a peer that isn't 127.0.0.1: the login page, as a phone gets it
  for (const eng of engines) {
    const browser = await pw[eng].launch();
    for (const [w, h] of widths) {
      // A fresh context per screen: nothing one screen stores (a release's step tab) changes the next.
      const newCtx = async () => {
        const desk = w >= DESK_MIN;   // a computer: no touch, not mobile
        const o = { viewport: { width: w, height: h }, deviceScaleFactor: desk ? 1 : 2, hasTouch: !desk, locale: "fr-FR", timezoneId: "Europe/Paris" };
        let c;
        if (desk) c = await browser.newContext(o);
        else try { c = await browser.newContext({ ...o, isMobile: true }); } catch { c = await browser.newContext(o); }
        await c.addInitScript(() => { try { localStorage.setItem("uxOff", "true"); } catch { /* no storage */ } });
        await c.route("**/*", r => {
          const q = r.request();
          if (q.url().endsWith("/__audit_login")) return r.fulfill({ status: 200, contentType: "text/html; charset=utf-8", body: login });
          if (q.method() === "GET" || q.method() === "HEAD") return r.continue();
          blocked.push(`${q.method()} ${q.url()}`); return r.abort();
        });
        return c;
      };
      for (const s of SCREENS.filter(x => !ONLY || ONLY.includes(x.id))) {
        const row = { id: s.id, label: s.label, engine: eng, width: w, height: h };
        if (s.needs && !ctxv[s.needs]) { results.push({ ...row, skipped: `no ${s.needs} in the state` }); continue; }
        const ctx = await newCtx(), page = await ctx.newPage();
        const errors = []; page.on("pageerror", e => errors.push(String(e.message || e).slice(0, 200)));
        try {
          if (s.login) await page.goto(base + "/__audit_login");
          else {
            row.hash = s.hash(ctxv);
            await page.goto(`${base}/#${row.hash}`);
            await page.waitForFunction(() => typeof S !== "undefined" && S && document.querySelector("main").childElementCount > 0, null, { timeout: 60000 });
          }
          await page.waitForTimeout(1500);   // the page's own scroll (setTimeout), Analytics' fetch
          if (s.action) { await s.action(page); await page.waitForTimeout(800); }
          const focus = typeof s.focus === "function" ? s.focus(ctxv) : s.focus;
          const m = await page.evaluate(measure, { focus: focus || null, scope: s.scope || null, deskMin: DESK_MIN });
          const file = `${s.id}-${eng}-${w}.png`;
          const full = !s.action;   // an overlay: what the screen shows; a page: all of it, cut at SHOT_MAX
          await page.screenshot({ path: path.join(outDir, file), fullPage: full, ...(full && m.pageH > SHOT_MAX ? { clip: { x: 0, y: 0, width: w, height: SHOT_MAX } } : {}) });
          results.push({ ...row, ...m, ...score(m), shot: file, shotCut: full && m.pageH > SHOT_MAX, errors });
        } catch (e) {
          results.push({ ...row, failed: String(e.message || e).split("\n")[0].slice(0, 300), errors });
        } finally { await ctx.close(); }
      }
    }
    await browser.close();
  }
  return { results, blocked };
}

// ------------------------------------------------------------------ main
const days = +opt("days", 7);
const ONLY = opt("screens") ? opt("screens").split(",") : null;
const widths = opt("widths", "390x844,360x780").split(",").map(x => x.split("x").map(Number));
const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
const pwInfo = findPlaywright();
process.env.PLAYWRIGHT_BROWSERS_PATH = BROWSERS;
const pw = createRequire(path.join(pwInfo.dir, "index.js"))(pwInfo.dir);
const wantEngines = opt("engines", "chromium,webkit").split(",");
const webkitOk = fs.existsSync(path.join(BROWSERS, pwInfo.webkit));
const engines = wantEngines.filter(e => e !== "webkit" || webkitOk);
if (wantEngines.includes("webkit") && !webkitOk)
  log(`webkit (${pwInfo.webkit}) not installed: chromium only. To add it (~110 MB, on FastData): PLAYWRIGHT_BROWSERS_PATH=${BROWSERS} node ${pwInfo.dir}/cli.js install webkit`);

log(`snapshot of ${LIVE} → ${HOME}`);
snapshot();
fakebin();
const evs = usage(days);
const record = flag("rerecord") || !fs.readdirSync(FIX).some(f => /^[0-9a-f]{16}\.json$/.test(f));
if (record && flag("rerecord")) for (const f of fs.readdirSync(FIX)) if (/^[0-9a-f]{16}\.json$/.test(f)) fs.rmSync(path.join(FIX, f));
const outDir = path.join(HOME, "runtime/mobile-audit", stamp);
fs.mkdirSync(outDir, { recursive: true });
const trace = flag("no-trace") || spawnSync("strace", ["-V"]).status !== 0 ? null : path.join(outDir, "console.strace");
const port = +opt("port", 0) || await freePort();
const callsFrom = fs.existsSync(path.join(FIX, "calls.log")) ? fs.readFileSync(path.join(FIX, "calls.log"), "utf8").split("\n").length - 1 : 0;
log(`console of the snapshot on 127.0.0.1:${port}${record ? " (recording the gh fixture once)" : ""}${trace ? ", traced" : ""}`);
const { p: consoleProc, base } = await serve(port, record, trace);
let out;
try {
  const st = JSON.parse((await get(base + "/api/state")).body);
  const rels = st.releases || [];
  const rel = opt("release") || (rels.slice().sort((a, b) => (b.issues.length + b.prs.length) - (a.issues.length + a.prs.length))[0] || {}).version;
  const tg = (st.topic_grills || [])[0];
  const ctxv = { release: rel, archive: ((st.archives || [])[0] || {}).version, topic: tg && `dept/${tg.owner}/grill/topic-${tg.slug}` };
  log(`release ${ctxv.release}, archive ${ctxv.archive || "none"}, topic grill ${ctxv.topic || "none"}; engines ${engines.join(", ")}`);
  out = await audit(base, pw, engines, widths, outDir, ctxv);
  out.ctx = ctxv;
} finally {
  consoleProc.kill("SIGTERM");   // strace --kill-on-exit takes the console with it
  await new Promise(r => setTimeout(r, 1500));
  if (consoleProc.exitCode === null) consoleProc.kill("SIGKILL");
  spawnSync("pkill", ["-KILL", "-f", `^${process.env.PYTHON || "python3"} ${HOME}/bin/console$`]);
}

// Proofs of isolation: gh calls of this run, systemctl asked for, the trace searched for the live home.
const calls = fs.readFileSync(path.join(FIX, "calls.log"), "utf8").split("\n").slice(callsFrom).filter(Boolean).map(l => JSON.parse(l));
const callCount = calls.reduce((m, c) => (m[c.what.split(" ")[0]] = (m[c.what.split(" ")[0]] || 0) + 1, m), {});
const sysctl = fs.existsSync(path.join(FIX, "systemctl.log")) ? fs.readFileSync(path.join(FIX, "systemctl.log"), "utf8").trim().split("\n").filter(Boolean).length : 0;
let traceHits = null;
if (trace && fs.existsSync(trace)) {
  const hits = fs.readFileSync(trace, "utf8").split("\n").filter(l => l.includes(`"${LIVE}/`) || l.includes(`"${LIVE}"`));
  traceHits = { lines: hits.length, writes: hits.filter(l => /O_WRONLY|O_RDWR|O_CREAT|unlink|rename|mkdir|truncate|utimensat|link\(/.test(l)).length, sample: hits.slice(0, 5) };
}

// Usage × severity, per screen (its worst width/engine).
const byScreen = {};
for (const r of out.results.filter(r => !r.skipped && !r.failed)) {
  const b = byScreen[r.id] ||= { id: r.id, label: r.label, worst: r };
  if (r.severity > b.worst.severity || (r.severity === b.worst.severity && r.total > b.worst.total)) b.worst = r;
}
const ranking = Object.values(byScreen).map(b => {
  const s = SCREENS.find(x => x.id === b.id), ux = s.ux || {};
  const u = usageOf(evs, typeof ux.tab === "function" ? { tab: ux.tab(out.ctx) } : ux);
  const mob = u.mobile ? (u.mobile.min ?? 0) + (u.mobile.opens ?? 0) * 0.5 + (u.mobile.clicks ?? 0) * 0.25 : 0;
  const desk = u.desktop ? (u.desktop.min ?? 0) + (u.desktop.opens ?? 0) * 0.5 + (u.desktop.clicks ?? 0) * 0.25 : 0;
  const weight = Math.max(USAGE_FLOOR, mob + USAGE_DESKTOP * desk);
  return { id: b.id, label: b.label, usage: u, weight: +weight.toFixed(2), severity: b.worst.severity, total: b.worst.total,
    at: `${b.worst.engine} ${b.worst.width}`, score: +(weight * b.worst.severity).toFixed(1) };
}).sort((a, b) => b.score - a.score);

const report = { at: new Date().toISOString(), live: LIVE, snapshot: HOME, code: CODE, playwright: pwInfo.version, engines, widths, days,
  ux_events: evs.length, ux_window: evs.length ? [evs[0].ts, evs[evs.length - 1].ts] : null, ...out, ranking,
  isolation: { gh_calls: callCount, systemctl: sysctl, blocked_requests: out.blocked.length, trace: traceHits, skipped_dirs: skipped } };
fs.writeFileSync(path.join(outDir, "audit.json"), JSON.stringify(report, null, 1));

const pad = (s, n) => String(s).padEnd(n).slice(0, n);
const lines = [`mobile-audit ${report.at} · ${engines.join("+")} · ${widths.map(w => w.join("×")).join(", ")} · release ${out.ctx.release} · UX ${days} j (${evs.length} événements)`, "",
  pad("écran", 34) + pad("moteur", 9) + pad("px", 5) + pad("total", 6) + pad("débord", 7) + pad("cibles<44", 10) + pad("dont<24", 8) + pad("txt<12", 7) + pad("scroll", 7) + pad("1er", 6) + pad("haut", 7) + pad("tronq", 6) + "vide %"];
const vide = r => !r.fill ? "-" : r.fill.unmeasurable ? "n/m" : r.fill.empty + (r.fill.empty > EMPTY_MAX ? " !" : "");
const mechOf = r => r.fill.mech.length ? r.fill.mech.map(m => `${m.sig} max-width:${m.max}px${m.n > 1 ? ` ×${m.n}` : ""}`).join(", ") : "aucune max-width sous main";
for (const r of out.results) {
  if (r.skipped || r.failed) { lines.push(pad(r.label, 34) + pad(r.engine, 9) + pad(r.width, 5) + (r.skipped ? `— ${r.skipped}` : `ÉCHEC ${r.failed}`)); continue; }
  lines.push(pad(r.label, 34) + pad(r.engine, 9) + pad(r.width, 5) + pad(r.total, 6) + pad(r.overflow.length, 7) + pad(r.targetsBlock, 10) + pad(r.targets24, 8)
    + pad(r.smallN, 7) + pad(r.nested.length, 7) + pad(r.first ? r.first.top : "-", 6) + pad(r.pageH, 7) + pad(r.truncN, 6) + vide(r));
}
const wide = out.results.filter(r => r.fill);
if (wide.length) {
  lines.push("", `largeur (≥ ${DESK_MIN} px) : part de main laissée vide, signalée au-delà de ${EMPTY_MAX} % (!) ; mécanisme : les max-width qui bornent le contenu, la plus large d'abord :`);
  for (const r of wide) lines.push(`${pad(r.label, 34)} ${pad(r.width, 5)} ${pad(vide(r), 5)} main ${pad(r.fill.main, 5)} bord ${pad(r.fill.edge, 5)} ${r.fill.unmeasurable || mechOf(r)}`);
}
lines.push("", "classement (usage mobile × gravité) :");
ranking.forEach((r, i) => lines.push(`${String(i + 1).padStart(2)}. ${pad(r.label, 34)} score ${pad(r.score, 7)} usage ${pad(r.weight, 6)} gravité ${pad(r.severity, 4)} total ${r.total} (${r.at})`));
lines.push("", `isolation : gh ${JSON.stringify(callCount)} · systemctl ${sysctl} · requêtes non-GET bloquées ${out.blocked.length} · trace ${traceHits ? `${traceHits.lines} accès au home vivant, ${traceHits.writes} en écriture` : "absente"}`,
  `captures et audit.json : ${outDir}`);
fs.writeFileSync(path.join(outDir, "summary.txt"), lines.join("\n") + "\n");
console.log(lines.join("\n"));
