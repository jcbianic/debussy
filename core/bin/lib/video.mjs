#!/usr/bin/env node
// video — the shared tooling of the Guildery's video sessions (core/prompts/video.md,
// proposal 2026-10-04-d23): log a demo account in per context, record a journey with step
// marks and no dead time, assemble the tracks by layout with burned-in French captions,
// check the result. A session's own script imports it:
//
//   import * as V from "<GUILDERY_HOME>/bin/lib/video.mjs";
//   const stack = V.stack("1-4-0");                  // a live stack, or the dir of your own pair's env
//   const { chromium, devices } = V.playwright(stack); // the stack's own playwright-core
//   const browser = await chromium.launch();
//   const c = V.context("mobile-fr-dark");
//   const acc = await V.demoAccount(stack, c, { tag: "1-4-0", name: "Démo 1.4.0" });
//   await acc.api("POST", "/projects", { name: "Mon journal", type: "journal" });   // seed through the API
//   const { page, url } = await V.demoPage({ browser, devices, stack, ctx: c, account: acc });
//   const rec = new V.Rec(`${scratch}/frames-${c.id}`);
//   await page.goto(url("/app/projects"), { waitUntil: "networkidle" });
//   await rec.start(page, c.viewport);
//   await rec.run("projets", () => rec.wait(() => page.getByText("Mon journal").first().waitFor()));
//   await rec.stop(`${scratch}/track-${c.id}.mp4`);   // + track-….marks.json beside it
//   const steps = V.scenario("bridge/review/<name>.scenario.md");
//   const res = await V.assemble({ layout: "mosaic", tiles, steps, out, work: `${scratch}/assemble` });
//   V.check(out, { timeline: res.timeline, frames: `${scratch}/check` });   // then look at every frame
//
// CLI:
//   node bin/lib/video.mjs assemble <spec.json>   assemble()'s argument as JSON (paths relative to
//                                                 the spec), then check() with frames in <work>/check
//   node bin/lib/video.mjs check <video> [--timeline T.json] [--frames DIR] [--expect WxH] [--max S]
//   node bin/lib/video.mjs selftest [--dir DIR]   synthetic clips through every layout and the check
//
// Layouts (tile = one recording, scaled to fit and centred on dark grey; a caption band below):
//   solo      1 tile  1920×1000            canvas 1920×1160
//   side      2 tiles 1280×800, AVANT|APRÈS canvas 2560×928
//   mosaic    4 tiles 1920×1000, 2×2        canvas 3840×2160 (the release demo)
//   vertical  1 tile  1080×1920, 9:16       caption box in the phone-safe zone (promo); with
//                                           tile [1920, 1080] the same overlay in 16:9 (YouTube)
// `tile: [w, h]` overrides a layout's tile size; the band, labels and caption scale with it.
// Each step is held to its slowest tile; a tile missing a step holds its last frame, marked.
// ffmpeg is the static 7.0.2 under $GUILDERY_CACHE/ffmpeg (libx264, xstack, libass; no drawtext).
import { execFileSync, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const CODE = (() => {   // the home: up to guildery.conf (this file may sit in core/)
  let d = path.dirname(fileURLToPath(import.meta.url));
  while (!fs.existsSync(path.join(d, "guildery.conf")) && path.dirname(d) !== d) d = path.dirname(d);
  return d;
})();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const log = (...a) => console.error("video:", ...a);

// guildery.conf's values, unless the environment already has them (a session's does).
const CONF = (() => {
  const names = ["GUILDERY_HOME", "GUILDERY_CACHE", "PLAYWRIGHT_BROWSERS_PATH", "DEMO_EMAIL_DOMAIN"];
  if (names.every(n => process.env[n])) return Object.fromEntries(names.map(n => [n, process.env[n]]));
  const out = execFileSync("bash", ["-c", `. "${CODE}/guildery.conf"; ` + names.map(n => `printf '%s\\0' "$${n}"`).join("; ")],
    { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).split("\0");
  return Object.fromEntries(names.map((n, i) => [n, process.env[n] || out[i] || ""]));
})();
export const HOME = CONF.GUILDERY_HOME;
export const FF = path.join(CONF.GUILDERY_CACHE, "ffmpeg/ffmpeg");
export const FFPROBE = path.join(CONF.GUILDERY_CACHE, "ffmpeg/ffprobe");
const FONTS = "/usr/share/fonts/truetype/dejavu";
const STAMP = new Date().toISOString().replace(/\D/g, "").slice(0, 14);

function needFF() {
  if (fs.existsSync(FF) && fs.existsSync(FFPROBE)) return;
  throw new Error(`no ffmpeg at ${FF}. Install the static build there: mkdir -p ${path.dirname(FF)} && curl -fsSL `
    + `https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz | tar -xJ -C ${path.dirname(FF)} `
    + `--strip-components=1 --wildcards '*/ffmpeg' '*/ffprobe' (not on PATH; Playwright's own ffmpeg is VP8-only)`);
}
const ff = (args, cwd) => execFileSync(FF, ["-v", "error", "-y", ...args], { cwd, stdio: ["ignore", "ignore", "pipe"] });
const probe = file => JSON.parse(execFileSync(FFPROBE, ["-v", "error", "-show_entries",
  "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt:format=duration", "-of", "json", file], { encoding: "utf8" }));
const duration = file => +probe(file).format.duration;

// ------------------------------------------------------------------ stack, browser, demo account

const parseEnv = txt => Object.fromEntries(txt.split("\n").filter(l => /^\s*(export\s+)?\w+=/.test(l)).map(l => {
  const s = l.replace(/^\s*export\s+/, ""), i = s.indexOf("=");
  return [s.slice(0, i).trim(), s.slice(i + 1).trim().replace(/^(["'])(.*)\1$/, "$2")];
}));

// A live stack (runtime/stacks/<slug>/: env, status.json, deployed) or the dir of your own
// backend+frontend pair laid out the same way (env with FE_PORT, DEBUG_SECRET, WORKTREE; deployed
// = the commit it runs). Never restarts or redeploys anything: a stack not `up` is reported.
export function stack(slugOrDir) {
  const dir = slugOrDir.includes("/") ? path.resolve(slugOrDir) : path.join(HOME, "runtime/stacks", slugOrDir);
  const env = parseEnv(fs.readFileSync(path.join(dir, "env"), "utf8"));
  let st = {};
  try { st = JSON.parse(fs.readFileSync(path.join(dir, "status.json"), "utf8")); } catch { /* own pair: no status */ }
  let deployed = "";
  try { deployed = fs.readFileSync(path.join(dir, "deployed"), "utf8").trim(); } catch { /* never deployed */ }
  if (!env.FE_PORT) throw new Error(`${dir}/env has no FE_PORT`);
  const base = `http://localhost:${env.FE_PORT}`;
  const s = { slug: path.basename(dir), dir, env, status: st.status || "", detail: st.detail || "", deployed, base,
    api: base + "/api/v1", worktree: env.WORKTREE || "" };
  if (s.status && s.status !== "up") log(`stack ${s.slug} is « ${s.status} » (${s.detail}): say so in the note, don't restart it`);
  return s;
}

// The playwright-core of a stack's worktree (or of a worktree path): the version its Chromium in
// PLAYWRIGHT_BROWSERS_PATH (guildery.conf) matches. Read only.
export function playwright(stackOrWorktree) {
  const wt = typeof stackOrWorktree === "string" ? stackOrWorktree : stackOrWorktree.worktree;
  if (!process.env.PLAYWRIGHT_BROWSERS_PATH && CONF.PLAYWRIGHT_BROWSERS_PATH) process.env.PLAYWRIGHT_BROWSERS_PATH = CONF.PLAYWRIGHT_BROWSERS_PATH;
  return createRequire(path.join(wt, "frontend/package.json"))("playwright-core");
}

// A filming context: "desktop|mobile-fr|en-light|dark". Desktop 1920×1000; mobile the iPhone 13
// (390×844, DPR 3; its frames come at 390×844). `over.viewport`/`over.dsf` for another size
// (the vertical promo: mobile at 540×960).
export function context(id, over = {}) {
  const m = /^(desktop|mobile)-(fr|en)-(light|dark)$/.exec(id);
  if (!m) throw new Error(`context « ${id} »: desktop|mobile-fr|en-light|dark`);
  const [, device, lang, theme] = m;
  return { id, device, lang, theme, locale: lang === "fr" ? "fr-FR" : "en-US",
    viewport: over.viewport || (device === "mobile" ? { width: 390, height: 844 } : { width: 1920, height: 1000 }),
    dsf: over.dsf ?? (device === "mobile" ? 3 : 1),
    label: `${device === "mobile" ? "Mobile" : "Bureau"} · ${lang.toUpperCase()} · ${theme === "dark" ? "sombre" : "clair"}` };
}
// The release mosaic's four contexts, in tile order (each pair of values once).
export const RELEASE_CONTEXTS = ["desktop-fr-light", "desktop-en-dark", "mobile-fr-dark", "mobile-en-light"];

// A fresh demo account on the stack (POST /debug/test-login, X-Debug-Secret from its env, never
// printed): demo-<tag>-<context>-<stamp>@<DEMO_EMAIL_DOMAIN>. `api(method, path, body)` calls the
// stack's API as that account (seeding). The tokens are not enumerable: logging it shows no secret.
export async function demoAccount(st, c, { tag = st.slug, name = "Démo" } = {}) {
  if (!st.env.DEBUG_SECRET) throw new Error(`${st.dir}/env has no DEBUG_SECRET`);
  const email = `demo-${String(tag).toLowerCase().replace(/[^a-z0-9]+/g, "-")}-${c.id}-${STAMP}@${CONF.DEMO_EMAIL_DOMAIN || "demo.example"}`;
  const r = await fetch(st.api + "/debug/test-login", { method: "POST",
    headers: { "content-type": "application/json", "X-Debug-Secret": st.env.DEBUG_SECRET },
    body: JSON.stringify({ email, name, language: c.lang }) });
  if (!r.ok) throw new Error(`test-login on ${st.slug}: HTTP ${r.status} ${(await r.text()).slice(0, 200)}`);
  const tok = await r.json();
  const acc = { email, name, lang: c.lang };
  Object.defineProperty(acc, "accessToken", { value: tok.accessToken });
  Object.defineProperty(acc, "refreshToken", { value: tok.refreshToken });
  acc.api = async (method, p, body) => {
    const res = await fetch(st.api + p, { method, headers: { Authorization: "Bearer " + tok.accessToken,
      ...(body === undefined ? {} : { "content-type": "application/json" }) }, body: body === undefined ? undefined : JSON.stringify(body) });
    const txt = await res.text();
    if (!res.ok) throw new Error(`${method} ${p}: HTTP ${res.status} ${txt.slice(0, 200)}`);
    try { return JSON.parse(txt); } catch { return txt; }
  };
  return acc;
}

// A browser context logged in as the account: auth cookies, language, theme (cookie and
// localStorage), locale, colour scheme, Europe/Paris. `url("/app/x")` = French at /app/x,
// English at /en/app/x.
export async function demoPage({ browser, devices, stack: st, ctx: c, account }) {
  const context = await browser.newContext({ ...(c.device === "mobile" ? devices["iPhone 13"] : {}),
    viewport: c.viewport, deviceScaleFactor: c.dsf, locale: c.locale, colorScheme: c.theme, timezoneId: "Europe/Paris" });
  const ck = (name, value, httpOnly = false) => ({ name, value, url: st.base, httpOnly, secure: false, sameSite: "Lax" });
  await context.addCookies([ck("inkAccessToken", account.accessToken, true), ck("inkRefreshToken", account.refreshToken, true),
    ck("inkSession", "1"), ck("csrfToken", randomBytes(12).toString("hex")), ck("i18n_redirected", c.lang), ck("nuxt-color-mode", c.theme)]);
  await context.addInitScript(t => localStorage.setItem("nuxt-color-mode", t), c.theme);
  const page = await context.newPage();
  return { context, page, url: p => st.base + (c.lang === "en" ? "/en" : "") + p };
}

// ------------------------------------------------------------------ recorder

// Screencast frames → one track whose clock skips dead time. Wrap every wait for a load or a
// server reply in rec.wait(fn) (or pause()/resume(), nestable); rec.run(id, fn, hold) marks a
// step, plays it, holds its result `hold` ms; a step that throws is cut out of the track's
// marks and listed in `missed`. stop(track) encodes track.mp4 (30 fps, CRF 12) and writes
// track.marks.json: { marks: { id: { start, end } } in track seconds, missed: [{ id, error }] }.
// A frame is stamped on arrival (Playwright's carry no timestamp) and written to disk in a
// queue off the onFrame callback: a synchronous write there blocks Node's event loop, so the
// frames behind it are stamped late, all at once, and the track stutters (2026-10-04-d24).
// stop() awaits the queue.
export class Rec {
  constructor(dir) {
    fs.mkdirSync(dir, { recursive: true });
    for (const f of fs.readdirSync(dir)) if (/^\d{6}\.jpg$|^list\.ffconcat$/.test(f)) fs.rmSync(path.join(dir, f));
    Object.assign(this, { dir, frames: [], marks: [], missed: [], depth: 0, pausedAt: 0, held: null, off: 0, writes: Promise.resolve(), writeError: null });
  }
  now() { return (Date.now() - this.t0 - this.off) / 1000; }
  put(d) {
    const nm = String(this.frames.length).padStart(6, "0") + ".jpg", file = path.join(this.dir, nm);
    this.frames.push({ nm, t: this.now() });
    this.writes = this.writes.then(() => fs.promises.writeFile(file, d)).catch(e => { this.writeError ||= e; });
  }
  async start(page, size, quality = 90) {   // size = the viewport: without it the frames shrink
    this.page = page; this.t0 = Date.now();
    await page.screencast.start({ quality, size, onFrame: f => { if (this.depth) this.held = f.data; else this.put(f.data); } });
  }
  step(id) {
    if (this.marks.some(m => m.id === id)) throw new Error(`Rec: step « ${id} » marked twice`);
    return this.marks.push({ id, t: this.now() }) - 1;
  }
  pause() { if (this.depth++ === 0) { this.pausedAt = Date.now(); this.held = null; } }
  resume() {
    if (!this.depth || --this.depth) return;
    this.off += Date.now() - this.pausedAt;
    if (this.held) this.put(this.held);
    this.held = null;
  }
  async wait(fn) { this.pause(); try { return await fn(); } finally { this.resume(); } }
  async run(id, fn, hold = 2000) {
    const k = this.step(id);
    try { await fn(); await sleep(hold); return true; } catch (e) {
      while (this.depth) this.resume();
      this.marks[k].id = null;   // its segment is dropped; the next step starts at its own mark
      this.missed.push({ id, error: String(e).split("\n")[0] });
      log(`step « ${id} » missed: ${String(e).split("\n")[0]}`);
      return false;
    }
  }
  async stop(track) {
    needFF();
    while (this.depth) this.resume();
    await sleep(400);
    const end = this.now();
    await this.page.screencast.stop();
    await this.writes;
    if (this.writeError) throw new Error(`Rec: frame write failed: ${this.writeError.message}`);
    const fr = this.frames;
    if (!fr.length) throw new Error("Rec: no frame received (screencast started on a visible page?)");
    const t0 = fr[0].t, L = ["ffconcat version 1.0"];
    fr.forEach((f, i) => L.push(`file '${f.nm}'`, `duration ${Math.max((fr[i + 1]?.t ?? end) - f.t, 0.001).toFixed(4)}`));
    L.push(`file '${fr.at(-1).nm}'`);
    fs.writeFileSync(path.join(this.dir, "list.ffconcat"), L.join("\n") + "\n");
    ff(["-f", "concat", "-safe", "0", "-i", path.join(this.dir, "list.ffconcat"),
      "-vf", "fps=30,pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p", "-c:v", "libx264", "-crf", "12", "-preset", "fast", path.resolve(track)]);
    const marks = {};
    this.marks.forEach((m, k) => {
      if (m.id !== null) marks[m.id] = { start: Math.max(0, m.t - t0), end: (this.marks[k + 1]?.t ?? end) - t0 };
    });
    const res = { track: path.resolve(track), marks, missed: this.missed, duration: end - t0 };
    fs.writeFileSync(marksPath(track), JSON.stringify({ marks, missed: this.missed }, null, 1) + "\n");
    return res;
  }
}
const marksPath = track => track.replace(/\.mp4$/, "") + ".marks.json";

// ------------------------------------------------------------------ scenario

// The steps of a <name>.scenario.md: its table whose header has « id » and « sous-titre »
// (n° | id | sous-titre | résultat attendu). → [{ n, id, caption, expected }] in order.
export function scenario(file) {
  const rows = fs.readFileSync(file, "utf8").split("\n");
  const cells = l => l.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map(c => c.trim().replace(/\\\|/g, "|"));
  const norm = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z]/g, "");
  const h = rows.findIndex(l => l.trim().startsWith("|") && cells(l).map(norm).includes("id") && cells(l).map(norm).includes("soustitre"));
  if (h < 0) throw new Error(`${file}: no step table (header with « id » and « sous-titre »)`);
  const head = cells(rows[h]).map(norm), col = n => head.indexOf(n);
  const iExp = head.findIndex(c => c.startsWith("resultat") || c.startsWith("attendu"));
  const steps = [];
  for (const l of rows.slice(h + 2)) {
    if (!l.trim().startsWith("|")) break;
    const c = cells(l);
    const s = { n: steps.length + 1, id: c[col("id")] || "", caption: c[col("soustitre")] || "", expected: iExp < 0 ? "" : c[iExp] || "" };
    if (!s.id || !s.caption) throw new Error(`${file}: step ${s.n} needs an id and a sous-titre`);
    if (steps.some(x => x.id === s.id)) throw new Error(`${file}: step id « ${s.id} » twice`);
    steps.push(s);
  }
  if (!steps.length) throw new Error(`${file}: the step table is empty`);
  return steps;
}

// ------------------------------------------------------------------ montage

const LAYOUTS = {
  solo: { n: 1, cols: 1, rows: 1, tile: [1920, 1000] },
  side: { n: 2, cols: 2, rows: 1, tile: [1280, 800] },
  mosaic: { n: 4, cols: 2, rows: 2, tile: [1920, 1000] },
  vertical: { n: 1, cols: 1, rows: 1, tile: [1080, 1920], vertical: true },
};
const even = x => 2 * Math.round(x / 2);

function geometry(name, tile) {
  const L = LAYOUTS[name];
  if (!L) throw new Error(`layout « ${name} »: ${Object.keys(LAYOUTS).join(", ")}`);
  const [tw, th] = (tile || L.tile).map(even);
  const pos = Array.from({ length: L.n }, (_, i) => [(i % L.cols) * tw, Math.floor(i / L.cols) * th]);
  if (L.vertical) {   // captions inside the frame, clear of the networks' top bar, side buttons and bottom text
    const s = Math.min(tw, th), portrait = th > tw;
    return { ...L, tw, th, W: tw, H: th, pos, band: 0, label: Math.round(s * 0.037), caption: Math.round(s * 0.052),
      labelAt: [tw / 2, Math.round(th * (portrait ? 0.09 : 0.05))], capAt: [tw / 2, Math.round(th * (portrait ? 0.72 : 0.86))],
      margin: Math.round(s * 0.11), maxChars: portrait ? 70 : 90 };
  }
  const band = even(th * 0.16), W = L.cols * tw, H = L.rows * th + band;
  return { ...L, tw, th, W, H, pos, band, label: Math.round(th * 0.044), caption: Math.round(th * 0.064),
    capAt: [W / 2, L.rows * th + band / 2], margin: 40, maxChars: L.cols === 1 ? 90 : 100 };
}

const assText = s => String(s).replace(/\\/g, "/").replace(/\{/g, "(").replace(/\}/g, ")").replace(/\r?\n/g, "\\N");

function ass(g, labels, missing, caption) {
  const v = g.vertical;
  const style = (name, size, bold, border, outline, back, align) =>
    `Style: ${name},DejaVu Sans,${size},&H00FFFFFF,&H00FFFFFF,&H00000000,${back},${bold ? -1 : 0},0,0,0,100,100,0,0,${border},${outline},0,${align},${g.margin},${g.margin},0,1`;
  const ev = (st, pos, text, an = "") => `Dialogue: 0,0:00:00.00,9:00:00.00,${st},,0,0,0,,{${an}\\pos(${pos[0]},${pos[1]})}${assText(text)}`;
  const lines = ["[Script Info]", "ScriptType: v4.00+", `PlayResX: ${g.W}`, `PlayResY: ${g.H}`, "WrapStyle: 0", "",
    "[V4+ Styles]",
    "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
    style("Lab", g.label, true, 3, Math.round(g.label / 7), "&H50000000", 7),
    v ? style("Cap", g.caption, true, 3, Math.round(g.caption / 3), "&H60000000", 5) : style("Cap", g.caption, false, 1, 0, "&H00000000", 5),
    "", "[Events]", "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"];
  labels.forEach((lab, i) => {
    if (lab) lines.push(v ? ev("Lab", g.labelAt, lab, "\\an8") : ev("Lab", [g.pos[i][0] + 20, g.pos[i][1] + 20], lab));
    if (missing[i]) lines.push(ev("Lab", [g.pos[i][0] + g.tw / 2, g.pos[i][1] + g.th / 2], "Étape absente dans ce contexte", "\\an5"));
  });
  if (caption) lines.push(ev("Cap", g.capAt, caption));
  return lines.join("\n") + "\n";
}

// spec: { layout, tiles: [{ track, marks?, label? }], steps: [{ id, caption }] | scenario: file,
//         out, work?, tile?: [w, h], crf? (20), preset? (slow) }
// tiles[].marks: an object { id: { start, end } }, a .marks.json path, or none (track.marks.json).
// → { out, duration, timeline: [{ n, id, caption, start, end }], skipped: [id] } (+ <work>/timeline.json)
export async function assemble(spec) {
  needFF();
  const g = geometry(spec.layout, spec.tile);
  const steps = spec.steps || scenario(spec.scenario);
  const tiles = (spec.tiles || []).map(t => {
    const track = path.resolve(t.track);
    let marks = t.marks ?? marksPath(track);
    if (typeof marks === "string") { const j = JSON.parse(fs.readFileSync(marks, "utf8")); marks = j.marks || j; }
    return { track, marks, label: t.label || "", length: duration(track) };
  });
  if (tiles.length !== g.n) throw new Error(`layout ${spec.layout} takes ${g.n} tile(s), got ${tiles.length}`);
  if (!spec.out) throw new Error("assemble: no out");
  const out = path.resolve(spec.out);
  const work = path.resolve(spec.work || path.join(path.dirname(tiles[0].track), "assemble-" + path.basename(out, ".mp4")));
  fs.mkdirSync(work, { recursive: true });
  for (const f of fs.readdirSync(work)) if (/^(seg|step)-\d+\.(mp4|ass)$/.test(f)) fs.rmSync(path.join(work, f));
  const fonts = fs.existsSync(FONTS) ? `:fontsdir=${FONTS}` : "";
  const last = tiles.map(() => 0), timeline = [], skipped = [], segs = [];
  let at = 0;
  for (const s of steps) {
    if ([...String(s.caption)].length > g.maxChars) log(`caption of « ${s.id} » over ${g.maxChars} characters: it wraps`);
    const have = tiles.map(t => t.marks[s.id]);
    if (!have.some(Boolean)) { log(`step « ${s.id} » in no tile: left out`); skipped.push(s.id); continue; }
    const D = Math.max(0.2, ...have.filter(Boolean).map(m => m.end - m.start));
    const args = [], fc = [];
    tiles.forEach((t, i) => {
      const m = have[i];
      if (m) { args.push("-ss", m.start.toFixed(3), "-to", Math.min(m.end, t.length).toFixed(3), "-i", t.track); last[i] = m.end; }
      else args.push("-ss", Math.max(0, Math.min(last[i], t.length) - 0.1).toFixed(3), "-t", "0.1", "-i", t.track);
      fc.push(`[${i}:v]fps=30,setpts=PTS-STARTPTS,scale=${g.tw}:${g.th}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,`
        + `pad=${g.tw}:${g.th}:(ow-iw)/2:(oh-ih)/2:color=0x202020,tpad=stop_mode=clone:stop_duration=${D.toFixed(3)},`
        + `trim=duration=${D.toFixed(3)},setpts=PTS-STARTPTS[v${i}]`);
    });
    const k = String(segs.length).padStart(2, "0");
    fs.writeFileSync(path.join(work, `step-${k}.ass`), ass(g, tiles.map(t => t.label), have.map(m => !m), s.caption));
    const grid = g.n === 1 ? "[v0]null" : g.n === 2 ? "[v0][v1]hstack=inputs=2" : "[v0][v1][v2][v3]xstack=inputs=4:layout=" + g.pos.map(p => p.join("_")).join("|");
    fc.push(`${grid},pad=${g.W}:${g.H}:0:0:color=black,subtitles=step-${k}.ass${fonts},format=yuv420p[out]`);
    ff([...args, "-filter_complex", fc.join(";"), "-map", "[out]", "-an", "-r", "30", "-c:v", "libx264",
      "-preset", spec.preset || "slow", "-crf", String(spec.crf ?? 20), "-pix_fmt", "yuv420p", `seg-${k}.mp4`], work);
    const len = duration(path.join(work, `seg-${k}.mp4`));
    timeline.push({ n: s.n ?? timeline.length + 1, id: s.id, caption: s.caption, start: +at.toFixed(3), end: +(at + len).toFixed(3) });
    at += len;
    segs.push(`file 'seg-${k}.mp4'`);
  }
  if (!segs.length) throw new Error("assemble: no step found in any tile");
  fs.writeFileSync(path.join(work, "segs.txt"), segs.join("\n") + "\n");
  fs.mkdirSync(path.dirname(out), { recursive: true });
  ff(["-f", "concat", "-safe", "0", "-i", "segs.txt", "-c", "copy", "-movflags", "+faststart", out], work);
  const res = { out, duration: +at.toFixed(3), timeline, skipped, layout: spec.layout, size: [g.W, g.H], work };
  fs.writeFileSync(path.join(work, "timeline.json"), JSON.stringify(res, null, 1) + "\n");
  return res;
}

// ------------------------------------------------------------------ check

function moovFirst(file) {   // +faststart: the index before the data, so a phone starts playing at once
  const fd = fs.openSync(file, "r"), size = fs.fstatSync(fd).size, b = Buffer.alloc(16);
  try {
    for (let pos = 0; pos + 8 <= size;) {
      fs.readSync(fd, b, 0, 16, pos);
      const type = b.toString("latin1", 4, 8);
      if (type === "moov") return true;
      if (type === "mdat") return false;
      let len = b.readUInt32BE(0);
      if (len === 1) len = Number(b.readBigUInt64BE(8));
      if (len < 8) break;
      pos += len;
    }
  } finally { fs.closeSync(fd); }
  return false;
}

// h264, yuv420p, 30 fps, +faststart, decodes without an error, duration = the timeline's
// (± 0.15 s), optional size and max length; one frame per step (its middle) into `frames`,
// to look at before delivering. → { …, motion_fps, frames: [paths], problems: [] }
// motion_fps: distinct images per second while something moves. The container is always 30 fps
// (fps=30 duplicates frames), so the stutter is only seen this way: the decode drops each frame
// that does not differ from the last distinct one (mpdecimate, default thresholds), and the gaps of up to
// MOTION_GAP frames between two distinct ones are motion (longer = a still screen). MOTION_GAP
// is 10, not 15: a text caret blinks every 500 ms and shows as lone 12–16-frame gaps, which
// pulled pr-1983's take from 15 to 10 i/s; raising mpdecimate's thresholds instead also drops
// real in-between frames. Under MOTION_MIN: « saccadé ».
const MOTION_VF = "mpdecimate", MOTION_GAP = 10, MOTION_MIN = 20;
export function check(video, { timeline, frames, expect = {} } = {}) {
  needFF();
  const p = probe(video), v = (p.streams || []).find(s => s.codec_type === "video") || {};
  const [num, den] = String(v.r_frame_rate || "0/1").split("/").map(Number);
  const r = { video: path.resolve(video), codec: v.codec_name, width: v.width, height: v.height, fps: +(num / den).toFixed(3),
    pix_fmt: v.pix_fmt, duration: +(+p.format.duration).toFixed(3), faststart: moovFirst(video), motion_fps: null, frames: [], problems: [] };
  const no = m => r.problems.push(m);
  if (r.codec !== "h264") no(`codec ${r.codec}, not h264`);
  if (r.pix_fmt !== "yuv420p") no(`pixel format ${r.pix_fmt}, not yuv420p`);
  if (Math.abs(r.fps - 30) > 0.01) no(`${r.fps} fps, not 30`);
  if (!r.faststart) no("no +faststart (moov after mdat)");
  if (expect.width && (r.width !== expect.width || r.height !== expect.height)) no(`${r.width}×${r.height}, not ${expect.width}×${expect.height}`);
  if (expect.maxDuration && r.duration > expect.maxDuration) no(`${r.duration} s, over ${expect.maxDuration} s`);
  // One decode for both: its errors (lines tagged [error] and worse) and the distinct frames' times.
  const dec = spawnSync(FF, ["-hide_banner", "-nostats", "-v", "level+info", "-i", video, "-an", "-vf", `${MOTION_VF},showinfo`, "-f", "null", "-"],
    { encoding: "utf8", maxBuffer: 1 << 28 });
  const errs = (dec.stderr || "").split("\n").filter(l => /\[(error|fatal|panic)\]/.test(l));
  if (dec.status !== 0 || errs.length) no(`decode: ${(errs[0] || "exit " + dec.status).trim()}`);
  const rate = r.fps || 30, kept = [...(dec.stderr || "").matchAll(/ pts_time:\s*([\d.]+)/g)].map(m => Math.round(+m[1] * rate));
  const gaps = kept.slice(1).map((n, i) => n - kept[i]).filter(g => g > 0 && g <= MOTION_GAP);
  if (gaps.length) {
    r.motion_fps = +(gaps.length * rate / gaps.reduce((a, b) => a + b, 0)).toFixed(1);
    if (r.motion_fps < MOTION_MIN) no(`saccadé : ${r.motion_fps} i/s en mouvement`);
  }
  const tl = typeof timeline === "string" ? JSON.parse(fs.readFileSync(timeline, "utf8")).timeline : timeline;
  if (tl?.length) {
    const want = tl.at(-1).end;
    if (Math.abs(want - r.duration) > 0.15) no(`duration ${r.duration} s, the timeline says ${want} s`);
    if (frames) {
      fs.mkdirSync(frames, { recursive: true });
      for (const s of tl) {
        const f = path.join(frames, `step-${String(s.n).padStart(2, "0")}-${s.id.replace(/[^\w.-]+/g, "_")}.jpg`);
        ff(["-ss", ((s.start + s.end) / 2).toFixed(3), "-i", video, "-frames:v", "1", "-vf", "scale='min(1920,iw)':-2", "-q:v", "3", f]);
        r.frames.push(f);
      }
    }
  }
  return r;
}

// ------------------------------------------------------------------ selftest (synthetic clips only)

async function selftest(dir) {
  needFF();
  dir = path.resolve(dir || path.join(CONF.GUILDERY_CACHE, "video-selftest"));
  if (dir.startsWith("/tmp")) throw new Error("selftest: not under /tmp (/ is full)");
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  const clip = (name, w, h, secs, marks) => {
    const track = path.join(dir, name + ".mp4");
    ff(["-f", "lavfi", "-i", `testsrc2=size=${w}x${h}:rate=30:duration=${secs}`, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-pix_fmt", "yuv420p", track]);
    fs.writeFileSync(marksPath(track), JSON.stringify({ marks, missed: [] }));
    return track;
  };
  const A = { a: { start: 0, end: 2 }, b: { start: 2, end: 4.5 }, c: { start: 4.5, end: 6 } };
  const slow = { a: { start: 0, end: 1.5 }, b: { start: 1.5, end: 5 }, c: { start: 5, end: 6 } };
  const noB = { a: { start: 0, end: 2.4 }, c: { start: 2.4, end: 6 } };
  fs.writeFileSync(path.join(dir, "t.scenario.md"), ["# Selftest", "", "## Étapes", "",
    "| n° | id | sous-titre | résultat attendu |", "|---|---|---|---|",
    "| 1 | a | Attendu : la liste « Mes projets » s'affiche, accents é è à ç (#1941) | la liste |",
    "| 2 | b | Attendu : accolades {x} et barre \\| et antislash \\ restent lisibles, une phrase longue qui doit passer à la ligne proprement (#2050) | le refus |",
    "| 3 | c | Attendu : fin | fin |", "", "Suite du texte."].join("\n"));
  const steps = scenario(path.join(dir, "t.scenario.md"));
  if (steps.length !== 3 || steps[1].caption.includes("\\|") || !steps[1].caption.includes("|")) throw new Error("selftest: scenario parse " + JSON.stringify(steps));
  const cases = [
    { layout: "solo", tiles: [{ track: clip("solo", 1920, 1000, 6, A), label: "Bureau · FR · clair" }], want: [1920, 1160], dur: 6 },
    { layout: "side", tiles: [{ track: clip("before", 1280, 800, 6, A), label: "AVANT · abc1234" }, { track: clip("after", 1280, 800, 6, slow), label: "APRÈS · def5678" }], want: [2560, 928], dur: 2 + 3.5 + 1.5 },
    { layout: "mosaic", tiles: [
      { track: clip("d-fr-light", 1920, 1000, 6, A), label: "Bureau · FR · clair" }, { track: clip("d-en-dark", 1920, 1000, 6, slow), label: "Bureau · EN · sombre" },
      { track: clip("m-fr-dark", 390, 844, 6, noB), label: "Mobile · FR · sombre" }, { track: clip("m-en-light", 390, 844, 6, A), label: "Mobile · EN · clair" }],
      want: [3840, 2160], dur: 2.4 + 3.5 + 3.6 },
    { layout: "vertical", tiles: [{ track: clip("vertical", 540, 960, 6, A), label: "Product · Journal" }], want: [1080, 1920], dur: 6 },
    { layout: "vertical", name: "wide", tile: [1920, 1080], tiles: [{ track: clip("wide", 1920, 1000, 6, A), label: "Product" }], want: [1920, 1080], dur: 6 },
  ];
  let ok = true;
  for (const c of cases) {
    c.name ||= c.layout;
    const res = await assemble({ layout: c.layout, tile: c.tile, tiles: c.tiles, steps, out: path.join(dir, `out-${c.name}.mp4`), work: path.join(dir, "work-" + c.name), preset: "veryfast" });
    const r = check(res.out, { timeline: res.timeline, frames: path.join(dir, "frames-" + c.name), expect: { width: c.want[0], height: c.want[1] } });
    if (Math.abs(r.duration - c.dur) > 0.15) r.problems.push(`duration ${r.duration} s, expected ${c.dur} s (each step held to its slowest tile)`);
    if (r.frames.length !== steps.length) r.problems.push(`${r.frames.length} frames for ${steps.length} steps`);
    ok &&= !r.problems.length;
    console.log(`${r.problems.length ? "FAIL" : "ok  "} ${c.name.padEnd(8)} ${r.width}×${r.height} ${r.duration} s ${r.codec} ${r.fps} fps faststart=${r.faststart} motion=${r.motion_fps} i/s`
      + (r.problems.length ? ` — ${r.problems.join("; ")}` : ""));
  }
  console.log(`selftest ${ok ? "passed" : "FAILED"}: clips, outputs and one frame per step under ${dir}`);
  return ok;
}

// ------------------------------------------------------------------ CLI

const isMain = process.argv[1] && pathToFileURL(fs.realpathSync(process.argv[1])).href === import.meta.url;
if (isMain) {
  const [cmd, arg, ...rest] = process.argv.slice(2);
  const opt = n => { const i = rest.indexOf("--" + n); return i < 0 ? undefined : rest[i + 1]; };
  try {
    if (cmd === "assemble" && arg) {
      const specPath = path.resolve(arg), base = path.dirname(specPath), rel = p => p && path.resolve(base, p);
      const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));
      spec.tiles = spec.tiles.map(t => ({ ...t, track: rel(t.track), marks: typeof t.marks === "string" ? rel(t.marks) : t.marks }));
      Object.assign(spec, { scenario: rel(spec.scenario), out: rel(spec.out), work: rel(spec.work) });
      const res = await assemble(spec);
      const r = check(res.out, { timeline: res.timeline, frames: path.join(res.work, "check"), expect: { width: res.size[0], height: res.size[1], maxDuration: spec.maxDuration } });
      console.log(JSON.stringify({ ...res, check: r }, null, 1));
      process.exit(r.problems.length ? 1 : 0);
    } else if (cmd === "check" && arg) {
      const [w, h] = (opt("expect") || "").split("x").map(Number);
      const r = check(arg, { timeline: opt("timeline"), frames: opt("frames"), expect: { width: w || undefined, height: h || undefined, maxDuration: +opt("max") || undefined } });
      console.log(JSON.stringify(r, null, 1));
      process.exit(r.problems.length ? 1 : 0);
    } else if (cmd === "selftest") {
      process.exit(await selftest(arg === "--dir" ? rest[0] : undefined) ? 0 : 1);
    } else {
      console.error("usage: video.mjs assemble <spec.json> | check <video> [--timeline T.json] [--frames DIR] [--expect WxH] [--max S] | selftest [--dir DIR]");
      process.exit(2);
    }
  } catch (e) {
    log(e.message);
    process.exit(1);
  }
}
