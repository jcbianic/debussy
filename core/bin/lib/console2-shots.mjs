#!/usr/bin/env node
// console2-shots — the screenshots of the console v2 (core/console2/) for the `capture-console` and `video-console` proofs
// (core/etc/proofs.json): the before/after pairs the card's Screens tab shows (core/console2/gateway/guildery_gateway/detail.py,
// visual_of and its _SHOT: bridge/review/improve-<id>-<screen>[-mobile]-avant|apres.<ext>).
//
//   node bin/lib/console2-shots.mjs --screens <id,id> --side avant|apres --card <id> [--out DIR] [--widths 390x844,1440x900]
//        [--core URL] [--port N] [--video] [--task ID] [--release ID] [--session ID] [--root DIR] [--ref REF] [--built DIR]
//        [--keep] [--bare] [--dry-run] [--json]
//   node bin/lib/console2-shots.mjs --help        the options and the screens
//
// What it does: copies core/console2/ of the tree it is given (--root, default the tree this script sits in: run it from the card's
// worktree), the files git sees, uncommitted ones included, into a temporary folder — or, with --ref REF, core/console2/ as it is
// in that commit of --root's repository (git archive: « avant » is `--ref main` from the card's worktree, no second worktree); `pnpm install --frozen-lockfile` and `pnpm build` there (the tree is never written: no node_modules, no
// .nuxt, no .output); serves the build with node on 127.0.0.1 and a free port; opens each screen at each width in Chromium
// (Playwright), light theme, French, and writes improve-<card>-<screen>[-mobile]-<side>.png into --out. A width under 768 px is
// the mobile one (suffix -mobile, DPR 3, touch), the other the desktop one (no suffix); one width per device, since the names only
// know those two. --video records one path through the screens at the desktop width: improve-<card>-parcours.webm.
// --bare drops the improve-<card>- prefix (and --card): the names `bin/guildery card <id> proof FILE` wants, since it adds it.
// It never writes into bridge/review (refused): the prover copies or deposits the files, as before.
//
// Why a production build rather than `nuxt dev`: it is what bin/console2 serves (same Nitro server, same assets), it renders the
// first page at once (dev compiles on demand and shows its own loading page), has no Vite overlay or HMR socket to wait out, and
// leaves the tree untouched. It costs about a minute (install from pnpm's store, then the build); --built DIR serves a build
// already made (DIR/server/index.mjs; --keep prints the folder of this run's build so the other side can reuse it — only for the
// same tree).
//
// Data: without --core the console runs on its simulated data (core/console2/server/gateway/mock-gateway.ts, app/data/*): enough to
// prove a layout, a component or a text, NOT a rule that depends on real data (a count, a filter on the real board). With
// --core http://127.0.0.1:<port> it talks to a gateway already running (bin/gateway, e.g. on a throwaway home); the screens
// that take an id (carte, release, session) then need it given (--task, --release, --session). A console that sends you to
// /login is reported, never photographed: CONSOLE2_SESSION=<the guildery_console2 cookie> gives it a session.
//
// Playwright: none in the repository, nothing installed. Searched, in order: PLAYWRIGHT_CORE (a playwright-core or playwright
// package folder), each NODE_PATH folder, the product stack's playwright-core (PRODUCT_DIR/frontend and runtime/stacks/*'s
// WORKTREE, as bin/lib/video.mjs's playwright(stack)), the global node_modules. The browser: PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
// else /opt/pw-browsers/chromium, else Playwright's own under PLAYWRIGHT_BROWSERS_PATH (guildery.conf's). Nothing found: an
// error that says what to do, exit 1, never a fake success.
//
// Exit: 0 every file written; 1 a failure (build, server, browser, a screen in error or at /login); 2 bad arguments.
// The server and the browser are stopped on every exit, SIGINT and SIGTERM included.
import { execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const CODE = (() => {   // the home: up to guildery.conf (this file may sit in core/)
  let d = path.dirname(fileURLToPath(import.meta.url));
  while (!fs.existsSync(path.join(d, "guildery.conf")) && path.dirname(d) !== d) d = path.dirname(d);
  return d;
})();
const log = (...a) => console.error("console2-shots:", ...a);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// The ids a route takes, and the simulated value each has (app/data/mock.ts, app/data/releases.ts).
export const PARAMS = {
  task: { flag: "--task", mock: "si-0141", what: "l'id d'une carte" },
  release: { flag: "--release", mock: "r2", what: "l'id d'une release" },
  session: { flag: "--session", mock: "s-8841", what: "l'id d'une session" },
};

// id → the route, the page of core/console2/app/pages it is, a label. Each screen is ready once Vue has mounted and `ready` (default
// the layout's #main) is visible. An id is a name _SHOT reads back: [a-z0-9-], never ending in -mobile, -desktop, -avant, -apres.
export const SCREENS = {
  accueil: { route: "/", page: "index.vue", label: "Accueil" },
  board: { route: "/board/production", page: "board/[kind].vue", label: "Board de production" },
  "board-self": { route: "/board/self", page: "board/[kind].vue", label: "Board de la Guildery (self)" },
  carte: { route: "/board/tasks/{task}", page: "board/tasks/[id].vue", label: "Détail d'une carte (--task)" },
  releases: { route: "/releases", page: "releases/index.vue", label: "Releases" },
  release: { route: "/releases/{release}", page: "releases/[id]/index.vue", label: "Une release, sa première porte en attente (--release)" },
  controle: { route: "/control", page: "control/index.vue", label: "Panneau de contrôle, temps réel" },
  couts: { route: "/control/couts", page: "control/couts.vue", label: "Coûts & modèles" },
  echecs: { route: "/control/echecs", page: "control/echecs.vue", label: "Échecs" },
  supervision: { route: "/control/supervision", page: "control/supervision.vue", label: "Supervision" },
  incidents: { route: "/control/incidents", page: "control/incidents.vue", label: "Incidents" },
  conversations: { route: "/conversations", page: "conversations/index.vue", label: "Conversations" },
  reglages: { route: "/instance", page: "instance/index.vue", label: "Instance, réglages généraux" },
  machine: { route: "/instance/machine", page: "instance/machine.vue", label: "Machine (ressources)" },
  quota: { route: "/instance/quota", page: "instance/quota.vue", label: "Quota" },
  interrupteurs: { route: "/instance/switches", page: "instance/switches.vue", label: "Interrupteurs" },
  session: { route: "/sessions/{session}", page: "sessions/[id].vue", label: "Une session (--session)" },
};
const READY = "#main";
const MOBILE_MAX = 768;
const DEFAULT_WIDTHS = "390x844,1440x900";
const ID = /^[a-z0-9][a-z0-9._-]*$/;

class Usage extends Error {}

const screenList = () => Object.entries(SCREENS).map(([id, s]) => `  ${id.padEnd(15)} ${s.route.padEnd(22)} ${s.label}`).join("\n");

export function parseWidths(spec) {
  if (!spec) throw new Usage("--widths : au moins une largeur, LxH (ex. 390x844,1440x900)");
  const seen = {};
  return spec.split(",").map((w) => {
    const m = /^(\d{3,4})x(\d{3,4})$/.exec(w.trim());
    if (!m) throw new Usage(`--widths : « ${w} » n'est pas LxH (ex. 390x844)`);
    const width = +m[1], height = +m[2];
    const device = width < MOBILE_MAX ? "mobile" : "desktop";
    if (seen[device]) throw new Usage(`--widths : deux largeurs ${device} (${seen[device]}, ${w}) donneraient le même nom de fichier ; une par appareil (mobile < ${MOBILE_MAX} px, desktop au-delà)`);
    seen[device] = w;
    return { width, height, device, dsf: device === "mobile" ? 3 : 1, isMobile: device === "mobile" };
  });
}

export function parseArgs(argv) {
  const o = { screens: [], side: "", card: "", out: "", widths: null, core: "", port: 0, video: false, dryRun: false, json: false,
    params: {}, root: "", ref: "", built: "", keep: false, bare: false, help: false };
  const flags = { "--video": "video", "--dry-run": "dryRun", "--json": "json", "--keep": "keep", "--bare": "bare", "--help": "help", "-h": "help" };
  const values = ["--screens", "--side", "--card", "--out", "--widths", "--core", "--port", "--root", "--ref", "--built", ...Object.values(PARAMS).map((p) => p.flag)];
  let widths = DEFAULT_WIDTHS;
  for (let i = 0; i < argv.length; i++) {
    let a = argv[i], v;
    const eq = a.indexOf("=");
    if (a.startsWith("--") && eq > 0) [a, v] = [a.slice(0, eq), a.slice(eq + 1)];
    if (flags[a]) { o[flags[a]] = true; continue; }
    if (!values.includes(a)) throw new Usage(`option inconnue : ${a} (--help)`);
    if (v === undefined) {
      if (i + 1 >= argv.length) throw new Usage(`${a} attend une valeur`);
      v = argv[++i];
    }
    const param = Object.entries(PARAMS).find(([, p]) => p.flag === a);
    if (param) {
      if (!ID.test(v)) throw new Usage(`${a} : « ${v} » n'est pas un id ([a-z0-9._-])`);
      o.params[param[0]] = v;
    } else if (a === "--screens") o.screens = v.split(",").map((s) => s.trim()).filter(Boolean);
    else if (a === "--widths") widths = v;
    else if (a === "--port") {
      if (!/^\d+$/.test(v) || +v < 1 || +v > 65535) throw new Usage(`--port : « ${v} » n'est pas un port`);
      o.port = +v;
    } else o[a.slice(2)] = v;
  }
  if (o.help) return o;
  if (!o.screens.length) throw new Usage(`--screens : au moins un écran, parmi :\n${screenList()}`);
  const unknown = o.screens.filter((s) => !SCREENS[s]);
  if (unknown.length) throw new Usage(`écran inconnu : ${unknown.join(", ")}. Les écrans valides :\n${screenList()}`);
  if (o.side !== "avant" && o.side !== "apres") throw new Usage("--side : avant (un worktree de main) ou apres (le worktree de la carte)");
  if (!o.bare && !o.card) throw new Usage("--card : l'id de la carte (les noms sont improve-<card>-…), ou --bare");
  if (o.card && !ID.test(o.card)) throw new Usage(`--card : « ${o.card} » n'est pas un id de carte ([a-z0-9._-])`);
  if (o.core && !/^https?:\/\/(127\.0\.0\.1|localhost|\[::1\])(:\d+)?\/?$/.test(o.core)) throw new Usage(`--core : la console ne parle qu'à une passerelle locale, http://127.0.0.1:<port> (pas ${o.core})`);
  if (o.ref && !/^[A-Za-z0-9_][A-Za-z0-9._/~^-]*$/.test(o.ref)) throw new Usage(`--ref : « ${o.ref} » n'est pas une révision git (main, un hash)`);
  if (o.ref && o.built) throw new Usage("--ref et --built : l'un ou l'autre (--built sert un build déjà fait)");
  o.widths = parseWidths(widths);
  return o;
}

export function routeOf(screen, params) {
  const s = SCREENS[screen];
  if (!s) throw new Usage(`écran inconnu : ${screen}`);
  return s.route.replace(/\{(\w+)\}/g, (_, k) => encodeURIComponent(params[k] ?? PARAMS[k].mock));
}

export function shotName({ card, screen, device, side, bare = false }) {
  return `${bare ? "" : `improve-${card}-`}${screen}${device === "mobile" ? "-mobile" : ""}-${side}.png`;
}

export function videoName({ card, bare = false }) {
  return `${bare ? "" : `improve-${card}-`}parcours.webm`;
}

const inside = (p, dir) => p === dir || p.startsWith(dir + path.sep);

// What a run would do: the files, their routes, the video, the mode. Refuses an out folder in a bridge/review.
export function plan(o, env = process.env) {
  const root = path.resolve(o.root || CODE);
  const out = path.resolve(o.out || path.join(os.tmpdir(), "console2-shots", `${o.bare ? "bare" : o.card}-${o.side}`));
  for (const home of [root, CODE, env.GUILDERY_HOME].filter(Boolean)) {
    const review = path.join(path.resolve(home), "bridge/review");
    if (inside(out, review)) throw new Usage(`--out ${out} : jamais dans bridge/review (${review}) ; écris ailleurs, le prover copie ou dépose`);
  }
  if (o.core) {
    for (const s of o.screens) {
      for (const [, k] of SCREENS[s].route.matchAll(/\{(\w+)\}/g)) {
        if (!o.params[k]) throw new Usage(`l'écran ${s} sur un vrai cœur : ${PARAMS[k].flag} <${PARAMS[k].what}> (la valeur simulée ${PARAMS[k].mock} n'y existe pas)`);
      }
    }
  }
  const shots = [];
  for (const screen of o.screens) {
    for (const width of o.widths) {
      const name = shotName({ card: o.card, screen, device: width.device, side: o.side, bare: o.bare });
      shots.push({ screen, route: routeOf(screen, o.params), width, name, file: path.join(out, name) });
    }
  }
  const vw = o.widths.find((w) => w.device === "desktop") || o.widths[0];
  const video = o.video ? { name: videoName(o), file: path.join(out, videoName(o)), width: vw, routes: o.screens.map((s) => routeOf(s, o.params)) } : null;
  return { root, out, mode: o.core ? `cœur ${o.core.replace(/\/$/, "")}` : "simulé", server: o.built ? `build existant ${path.resolve(o.built)}` : `build de ${o.ref ? `core/console2/ de ${o.ref} (${root})` : `${root}/console2`} dans un dossier temporaire`, shots, video };
}

// Where playwright comes from, and the browser. Pure: the file system and the module resolution are given.
export function findPlaywright({ env, exists, resolveFrom, stackDirs = [], globalRoots = [] }) {
  const tried = [];
  let executablePath;
  if (env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
    if (!exists(env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH)) throw new Error(`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=${env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH} : ce fichier n'existe pas`);
    executablePath = env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  } else if (exists("/opt/pw-browsers/chromium")) executablePath = "/opt/pw-browsers/chromium";
  const found = (module, from) => ({ module, from, executablePath, browsersPath: env.PLAYWRIGHT_BROWSERS_PATH || undefined, tried });
  if (env.PLAYWRIGHT_CORE) {
    if (!exists(env.PLAYWRIGHT_CORE)) throw new Error(`PLAYWRIGHT_CORE=${env.PLAYWRIGHT_CORE} : ce dossier n'existe pas (un dossier playwright-core ou playwright)`);
    return found(env.PLAYWRIGHT_CORE, "PLAYWRIGHT_CORE");
  }
  for (const d of (env.NODE_PATH || "").split(path.delimiter).filter(Boolean)) {
    for (const n of ["playwright-core", "playwright"]) {
      const p = path.join(d, n);
      tried.push(p);
      if (exists(p)) return found(p, "NODE_PATH");
    }
  }
  for (const d of stackDirs) {
    tried.push(`${d} (playwright-core de la pile produit)`);
    const p = resolveFrom(d, "playwright-core");
    if (p) return found(p, "pile produit");
  }
  for (const g of globalRoots) {
    for (const n of ["playwright-core", "playwright"]) {
      const p = path.join(g, n);
      tried.push(p);
      if (exists(p)) return found(p, "global");
    }
  }
  throw new Error("aucun playwright-core trouvé. Cherché :\n" + tried.map((t) => `  ${t}`).join("\n") +
    "\nQue faire (hors du dépôt, rien n'y est ajouté) : PLAYWRIGHT_CORE=/chemin/vers/node_modules/playwright-core, ou un NODE_PATH qui le contient," +
    " ou `npm i -g playwright-core` puis `npx playwright-core install chromium` (ou PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=<un Chromium>).");
}

// ------------------------------------------------------------------ the real run (server, browser)

function conf(root) {
  const names = ["GUILDERY_HOME", "PRODUCT_DIR", "PLAYWRIGHT_BROWSERS_PATH"];
  try {
    const out = execFileSync("bash", ["-c", `. "$1/guildery.conf" >/dev/null 2>&1; ` + names.map((n) => `printf '%s\\0' "$${n}"`).join("; "), "_", root],
      { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], timeout: 10000 }).split("\0");
    return Object.fromEntries(names.map((n, i) => [n, process.env[n] || out[i] || ""]));
  } catch {
    return Object.fromEntries(names.map((n) => [n, process.env[n] || ""]));
  }
}

function realSearch(root) {
  const c = conf(root);
  if (!process.env.PLAYWRIGHT_BROWSERS_PATH && c.PLAYWRIGHT_BROWSERS_PATH && fs.existsSync(c.PLAYWRIGHT_BROWSERS_PATH)) process.env.PLAYWRIGHT_BROWSERS_PATH = c.PLAYWRIGHT_BROWSERS_PATH;
  const stackDirs = [];
  if (c.PRODUCT_DIR) stackDirs.push(path.join(c.PRODUCT_DIR, "frontend"));
  for (const home of [...new Set([c.GUILDERY_HOME, root].filter(Boolean))]) {
    let slugs = [];
    try { slugs = fs.readdirSync(path.join(home, "runtime/stacks")); } catch { /* no stack */ }
    for (const s of slugs) {
      try {
        const m = /^\s*(?:export\s+)?WORKTREE=["']?([^"'\n]+)/m.exec(fs.readFileSync(path.join(home, "runtime/stacks", s, "env"), "utf8"));
        if (m) stackDirs.push(path.join(m[1], "frontend"));
      } catch { /* no env */ }
    }
  }
  const globalRoots = [path.resolve(path.dirname(process.execPath), "../lib/node_modules")];
  try { globalRoots.push(execFileSync("npm", ["root", "-g"], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], timeout: 15000 }).trim()); } catch { /* no npm */ }
  const resolveFrom = (dir, name) => {
    try { return path.dirname(createRequire(path.join(dir, "package.json")).resolve(`${name}/package.json`)); } catch { return null; }
  };
  return findPlaywright({ env: process.env, exists: fs.existsSync, resolveFrom, stackDirs: [...new Set(stackDirs)], globalRoots: [...new Set(globalRoots.filter(Boolean))] });
}

// Run once, whoever asks first (the signal handler or main's finally); the server's process group is also killed at exit, last resort.
const cleanups = [];
const groups = new Set();
let cleaning;
function cleanup() {
  return (cleaning ??= (async () => {
    while (cleanups.length) {
      try { await cleanups.pop()(); } catch (e) { log("nettoyage :", e.message); }
    }
  })());
}
process.on("exit", () => { for (const g of groups) { try { process.kill(-g, "SIGKILL"); } catch { /* gone */ } } });

function run(cmd, args, { cwd, env, logFile }) {
  return new Promise((resolve, reject) => {
    const fd = fs.openSync(logFile, "a");
    const p = spawn(cmd, args, { cwd, env, stdio: ["ignore", fd, fd] });
    p.on("error", (e) => { fs.closeSync(fd); reject(e); });
    p.on("exit", (code, sig) => { fs.closeSync(fd); code === 0 ? resolve() : reject(new Error(`${cmd} ${args.join(" ")} : ${sig ? `tué (${sig})` : `code ${code}`}`)); });
  });
}

const tail = (file, n = 30) => { try { return fs.readFileSync(file, "utf8").trimEnd().split("\n").slice(-n).join("\n"); } catch { return ""; } };

function cleanEnv(extra = {}) {
  const env = { ...process.env, ...extra };
  for (const k of ["CONSOLE_CORE_URL", "NUXT_CORE_URL", "CONSOLE_BUILD_DIR", "CONSOLE_OUTPUT_DIR", "NITRO_SSL_CERT", "NITRO_SSL_KEY", "GUILDERY_HOME", "GUILDERY_STATE_HOME"]) {
    if (!(k in extra)) delete env[k];
  }
  return env;
}

function copyTree(root, work) {
  const files = execFileSync("git", ["-C", root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "core/console2"], { maxBuffer: 64 << 20 })
    .toString().split("\0").filter(Boolean);
  if (!files.includes("core/console2/package.json")) throw new Error(`${root} n'a pas de core/console2/package.json suivi par git`);
  for (const f of files) {
    const src = path.join(root, f);
    if (!fs.existsSync(src)) continue;   // supprimé dans l'arbre, pas encore dans l'index
    fs.mkdirSync(path.dirname(path.join(work, f)), { recursive: true });
    fs.cpSync(src, path.join(work, f), { verbatimSymlinks: true });
  }
}

// core/console2/ of one commit, never the working tree: git archive into the temporary folder.
function copyRef(root, ref, work) {
  try {
    execFileSync("bash", ["-c", 'set -o pipefail; git -C "$1" archive --format=tar "$2" -- core/console2 | tar -C "$3" -xf -', "_", root, ref, work],
      { stdio: ["ignore", "ignore", "pipe"], maxBuffer: 64 << 20 });
  } catch (e) {
    throw new Error(`git archive ${ref} -- core/console2 dans ${root} : ${String(e.stderr || e.message).trim().split("\n")[0]}`);
  }
  if (!fs.existsSync(path.join(work, "core/console2/package.json"))) throw new Error(`${ref} n'a pas de core/console2/package.json`);
}

async function build(root, ref, work) {
  ref ? copyRef(root, ref, work) : copyTree(root, work);
  const cwd = path.join(work, "core/console2"), logFile = path.join(work, "build.log"), output = path.join(work, "output");
  const env = cleanEnv({ CI: "true" });
  try {
    log(`pnpm install --frozen-lockfile (${cwd})`);
    await run("pnpm", ["install", "--frozen-lockfile", "--prefer-offline"], { cwd, env, logFile });
    log("pnpm build (une minute environ)");
    await run("pnpm", ["build"], { cwd, env: { ...env, CONSOLE_OUTPUT_DIR: output, CONSOLE_BUILD_ID: "shots" }, logFile });
  } catch (e) {
    if (e.code === "ENOENT") throw new Error("pnpm introuvable dans le PATH (corepack enable, ou npm i -g pnpm)");
    throw new Error(`${e.message}\n--- ${logFile}\n${tail(logFile)}`);
  }
  const index = path.join(output, "server/index.mjs");
  if (!fs.existsSync(index)) throw new Error(`pas de ${index} après le build\n${tail(logFile)}`);
  return output;
}

const freePort = () => new Promise((resolve, reject) => {
  const s = net.createServer();
  s.on("error", reject);
  s.listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => resolve(port)); });
});

async function serve(output, { port, core, logFile }) {
  const index = path.join(output, "server/index.mjs");
  if (!fs.existsSync(index)) throw new Error(`pas de serveur ${index} (--built : le dossier .output d'un build de la console)`);
  const env = cleanEnv({ NITRO_HOST: "127.0.0.1", NITRO_PORT: String(port), ...(core ? { NUXT_CORE_URL: core.replace(/\/$/, "") } : {}) });
  const fd = fs.openSync(logFile, "a");
  const p = spawn(process.execPath, [index], { env, stdio: ["ignore", fd, fd], detached: true });
  fs.closeSync(fd);
  let exited = null;
  groups.add(p.pid);
  p.on("exit", (code, sig) => { exited = sig || code; groups.delete(p.pid); });
  cleanups.push(async () => {
    if (exited !== null) return;
    try { process.kill(-p.pid, "SIGTERM"); } catch { return; }
    for (let i = 0; i < 50 && exited === null; i++) await sleep(100);
    if (exited === null) { try { process.kill(-p.pid, "SIGKILL"); } catch { /* gone */ } }
  });
  const base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) {
    if (exited !== null) throw new Error(`le serveur de la console s'est arrêté (${exited})\n${tail(logFile)}`);
    try { await fetch(base + "/", { redirect: "manual", signal: AbortSignal.timeout(2000) }); return base; } catch { await sleep(200); }
  }
  throw new Error(`la console ne répond pas sur ${base} après 60 s\n${tail(logFile)}`);
}

async function visit(page, base, route, screen) {
  try {
    await load(page, base, route, screen);
  } catch (e) {
    throw e.message.startsWith(`${screen} :`) ? e : new Error(`${screen} : ${route} : ${e.message.split("\n")[0]}`);
  }
}

async function load(page, base, route, screen) {
  const resp = await page.goto(base + route, { waitUntil: "load", timeout: 60000 });
  if (new URL(page.url()).pathname === "/login") throw new Error(`${screen} : la console demande le login (${route} → /login). CONSOLE2_SESSION=<cookie guildery_console2> pour lui donner une session`);
  if (resp && resp.status() >= 400) throw new Error(`${screen} : ${route} répond HTTP ${resp.status()}`);
  // Vue mounted (or hydrated) the app: its container holds it.
  await page.waitForFunction(() => !!document.querySelector("#__nuxt")?.__vue_app__, null, { timeout: 30000 });
  const err = await page.$("main.err[role=alert]");
  if (err) throw new Error(`${screen} : ${route} affiche la page d'erreur de la console (${(await err.innerText()).replace(/\s+/g, " ").slice(0, 200)})`);
  await page.waitForSelector(SCREENS[screen].ready || READY, { state: "visible", timeout: 30000 });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForLoadState("networkidle", { timeout: 3000 }).catch(() => { /* the stream stays open */ });
  await sleep(800);   // the transitions of Nuxt UI
}

function contextOptions(w) {
  return { viewport: { width: w.width, height: w.height }, deviceScaleFactor: w.dsf, isMobile: w.isMobile, hasTouch: w.isMobile,
    locale: "fr-FR", timezoneId: "Europe/Paris", colorScheme: "light", reducedMotion: "reduce" };
}

async function newContext(browser, base, w, extra = {}) {
  const ctx = await browser.newContext({ ...contextOptions(w), ...extra });
  await ctx.addInitScript(() => { try { localStorage.setItem("nuxt-color-mode", "light"); } catch { /* none */ } });
  if (process.env.CONSOLE2_SESSION) await ctx.addCookies([{ name: "guildery_console2", value: process.env.CONSOLE2_SESSION, url: base }]);
  return ctx;
}

async function capture(o, p) {
  const pw = realSearch(p.root);
  log(`playwright : ${pw.module} (${pw.from})${pw.executablePath ? `, Chromium ${pw.executablePath}` : `, Chromium de Playwright (PLAYWRIGHT_BROWSERS_PATH=${process.env.PLAYWRIGHT_BROWSERS_PATH || "défaut"})`}`);
  const { chromium } = createRequire(import.meta.url)(pw.module);
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "console2-shots-"));
  cleanups.push(async () => { o.keep ? log(`gardé : ${work}`) : fs.rmSync(work, { recursive: true, force: true }); });
  const output = o.built ? path.resolve(o.built) : await build(p.root, o.ref, work);
  const base = await serve(output, { port: o.port || await freePort(), core: o.core, logFile: path.join(work, "server.log") });
  log(`console servie sur ${base} (${p.mode})`);
  let browser;
  try {
    // Playwright's own signal handlers would exit(130) before ours stops the server: ours close the browser.
    browser = await chromium.launch({ headless: true, handleSIGINT: false, handleSIGTERM: false, handleSIGHUP: false, ...(pw.executablePath ? { executablePath: pw.executablePath } : {}) });
  } catch (e) {
    throw new Error(`Chromium ne démarre pas : ${e.message.split("\n")[0]}. PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=<un Chromium>, ou \`npx playwright-core install chromium\` pour la version de ${pw.module}`);
  }
  cleanups.push(() => browser.close());
  fs.mkdirSync(p.out, { recursive: true });
  const written = [];
  for (const w of o.widths) {
    const ctx = await newContext(browser, base, w);
    const page = await ctx.newPage();
    for (const s of p.shots.filter((x) => x.width === w)) {
      await visit(page, base, s.route, s.screen);
      await page.screenshot({ path: s.file, fullPage: true });
      written.push({ file: s.file, bytes: fs.statSync(s.file).size, screen: s.screen, device: w.device });
      log(`${s.name} (${s.route}, ${w.width}x${w.height})`);
    }
    await ctx.close();
  }
  if (p.video) {
    const dir = path.join(work, "video");
    const w = p.video.width;
    const ctx = await newContext(browser, base, w, { recordVideo: { dir, size: { width: w.width, height: w.height } } });
    const page = await ctx.newPage();
    for (const [i, route] of p.video.routes.entries()) {
      await visit(page, base, route, o.screens[i]);
      await page.mouse.wheel(0, 600);
      await sleep(1500);
    }
    const v = page.video();
    await ctx.close();
    fs.copyFileSync(await v.path(), p.video.file);
    written.push({ file: p.video.file, bytes: fs.statSync(p.video.file).size, screen: "parcours", device: w.device });
    log(`${p.video.name} (${p.video.routes.join(" → ")})`);
  }
  return written;
}

function help() {
  return `console2-shots : les captures de la console v2 pour les preuves capture-console et video-console.

  node bin/lib/console2-shots.mjs --screens <id,id> --side avant|apres --card <id> [--out DIR]
       [--widths ${DEFAULT_WIDTHS}] [--core http://127.0.0.1:PORT] [--port N] [--video]
       [--task ID] [--release ID] [--session ID] [--root DIR] [--ref REF] [--built DIR] [--keep] [--bare] [--dry-run] [--json]

Écrit improve-<card>-<écran>[-mobile]-<avant|apres>.png dans --out (défaut ${path.join(os.tmpdir(), "console2-shots", "<card>-<side>")}),
jamais dans bridge/review. Mobile : une largeur < ${MOBILE_MAX} px (suffixe -mobile) ; bureau : sans suffixe. Thème clair, fr.
--video : improve-<card>-parcours.webm, le parcours des écrans à la largeur bureau.
--bare : sans le préfixe improve-<card>- (pour bin/guildery card <id> proof FICHIER, qui l'ajoute).
--root : l'arbre dont la console est construite (défaut : celui du script), fichiers non commités compris.
--ref REF : core/console2/ de ce commit du dépôt de --root (git archive), pas l'arbre : « avant » = --ref main.
--built DIR : un build déjà fait (DIR/server/index.mjs).
--core : une passerelle déjà lancée (bin/gateway) ; sinon données simulées : assez pour prouver une mise en page,
         pas une règle qui dépend des vraies données.
--dry-run : ce qu'il ferait et les noms, sans serveur ni navigateur (--json : en JSON).

Les écrans (id, route, page de core/console2/app/pages) :
${screenList()}
`;
}

async function main(argv) {
  let o, p;
  try {
    o = parseArgs(argv);
    if (o.help) { process.stdout.write(help()); return 0; }
    p = plan(o);
  } catch (e) {
    if (e instanceof Usage) { console.error(`console2-shots: ${e.message}`); return 2; }
    throw e;
  }
  if (o.dryRun) {
    if (o.json) process.stdout.write(JSON.stringify(p, null, 1) + "\n");
    else {
      process.stdout.write(`mode : ${p.mode}\nserveur : ${p.server}\nsortie : ${p.out}\n`);
      for (const s of p.shots) process.stdout.write(`  ${s.name}  ${s.route}  ${s.width.width}x${s.width.height}\n`);
      if (p.video) process.stdout.write(`  ${p.video.name}  ${p.video.routes.join(" → ")}  ${p.video.width.width}x${p.video.width.height}\n`);
    }
    return 0;
  }
  const stop = (sig, code) => process.once(sig, async () => { log(`${sig} : arrêt`); await cleanup(); process.exit(code); });
  stop("SIGINT", 130);
  stop("SIGTERM", 143);
  try {
    const written = await capture(o, p);
    if (o.json) process.stdout.write(JSON.stringify({ ...p, written }, null, 1) + "\n");
    else for (const w of written) process.stdout.write(`${w.file}\t${w.bytes}\n`);
    if (p.mode === "simulé") log("données simulées : la mise en page est prouvée, pas une règle qui dépend des vraies données");
    return 0;
  } catch (e) {
    log(e.message);
    return 1;
  } finally {
    await cleanup();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  main(process.argv.slice(2)).then((code) => process.exit(code), (e) => { log(e.stack || e.message); process.exit(1); });
}
