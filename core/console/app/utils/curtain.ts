// The curtain drawn when the console cannot reach its server: a pixel-art moonlit lake, over the whole window. Pure and without
// auto-imports (nuxt.config.ts reads it, to draw the curtain before any script runs). The scene is the file
// assets/brand/clair-de-lune.svg.txt, written by scripts/curtain/ (a series of <svg>, whose classes and properties are the vocabulary
// assets/css/components/curtain.css colours, scales and moves: ADR 0114). `curtainHtml` makes the whole curtain in one string, and draws
// what a scene never carries: the dithering patterns (8 roles x 15 levels, a fixed Bayer matrix) and the word. Tested by `pnpm test`.

const ROLES = ["night", "haze", "ink", "shine", "moon", "accent", "star", "sea"];

// Bayer 8x8: level L (1..15) of 16 lights the cells whose threshold is under 4L.
const B8 = (() => { let m = [[0]]; for (let s = 0; s < 3; s++) { const n = m.length, r: number[][] = []; for (let y = 0; y < 2 * n; y++) { r.push([]); for (let x = 0; x < 2 * n; x++) r[y]!.push(m[y % n]![x % n]! * 4 + [[0, 2], [3, 1]][Math.floor(y / n)]![Math.floor(x / n)]!); } m = r; } return m; })();
const lit = (x: number, y: number, level: number) => B8[y & 7]![x & 7]! < level * 4;

// The pixel font of the word: 8 rows a glyph, a letter 2 to 5 cells wide, on the scene's own grid (the glyphs of « debussy » are the scene's own).
const GLYPH: Record<string, string[]> = {
  a: ["....", "....", ".##.", "...#", ".###", "#..#", ".###", "...."], b: ["#...", "#...", "###.", "#..#", "#..#", "#..#", "###.", "...."],
  c: ["....", "....", ".###", "#...", "#...", "#...", ".###", "...."], d: ["...#", "...#", ".###", "#..#", "#..#", "#..#", ".###", "...."],
  e: ["....", "....", ".##.", "#..#", "####", "#...", ".###", "...."], f: [".##", "#..", "###", "#..", "#..", "#..", "#..", "..."],
  g: ["....", "....", ".###", "#..#", "#..#", ".###", "...#", ".##."], h: ["#...", "#...", "###.", "#..#", "#..#", "#..#", "#..#", "...."],
  i: ["#", ".", "#", "#", "#", "#", "#", "."], j: ["..#", "...", "..#", "..#", "..#", "..#", "..#", "##."],
  k: ["#...", "#...", "#..#", "#.#.", "##..", "#.#.", "#..#", "...."], l: ["#.", "#.", "#.", "#.", "#.", "#.", ".#", ".."],
  m: [".....", ".....", "####.", "#.#.#", "#.#.#", "#.#.#", "#.#.#", "....."], n: ["....", "....", "###.", "#..#", "#..#", "#..#", "#..#", "...."],
  o: ["....", "....", ".##.", "#..#", "#..#", "#..#", ".##.", "...."], p: ["....", "....", "###.", "#..#", "#..#", "###.", "#...", "#..."],
  q: ["....", "....", ".###", "#..#", "#..#", ".###", "...#", "...#"], r: ["...", "...", "#.#", "##.", "#..", "#..", "#..", "..."],
  s: ["....", "....", ".###", "#...", ".##.", "...#", "###.", "...."], t: [".#.", ".#.", "###", ".#.", ".#.", ".#.", "..#", "..."],
  u: ["....", "....", "#..#", "#..#", "#..#", "#..#", ".###", "...."], v: [".....", ".....", "#...#", "#...#", ".#.#.", ".#.#.", "..#..", "....."],
  w: [".....", ".....", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#.", "....."], x: ["....", "....", "#..#", "#..#", ".##.", "#..#", "#..#", "...."],
  y: ["....", "....", "#..#", "#..#", "#..#", ".###", "...#", ".##."], z: ["....", "....", "####", "...#", ".##.", "#...", "####", "...."],
  "-": ["...", "...", "...", "...", "###", "...", "...", "..."], " ": ["..", "..", "..", "..", "..", "..", "..", ".."],
};

/** The runs of lit cells of one row, as `M<x> <y>.5h<n>` (a 1-pixel stroke on the row's middle). */
function runs(y: number, width: number, on: (x: number) => boolean): string {
  let d = "";
  for (let x = 0; x < width;) { if (!on(x)) { x++; continue; } let n = 1; while (x + n < width && on(x + n)) n++; d += `M${x} ${y}.5h${n}`; x += n; }
  return d;
}

const patterns = ROLES.flatMap((role) => Array.from({ length: 15 }, (_, i) => {
  const level = i + 1;
  let d = "";
  for (let y = 0; y < 8; y++) d += runs(y, 8, (x) => lit(x, y, level));
  return `<pattern id="curtain-d${role}-${level}" width="8" height="8" patternUnits="userSpaceOnUse"><path class="curtain__${role}" d="${d}"/></pattern>`;
})).join("");

/** The path and the width of a text on the glyphs `glyphs`, or `null` (more than 12 signs, or a sign the font lacks). Standalone: the cold-start script carries it. */
function drawWord(glyphs: Record<string, string[]>, text: string): { d: string; w: number } | null {
  const signs = [...String(text).toLowerCase()];
  if (!signs.length || signs.length > 12 || signs.some((c) => !Object.prototype.hasOwnProperty.call(glyphs, c))) return null;
  let x = 0, d = "";
  for (const c of signs) {
    const g = glyphs[c]!, w = g[0]!.length;
    g.forEach((row, y) => { let i = 0; while (i < w) { if (row[i] !== "#") { i++; continue; } let n = 1; while (i + n < w && row[i + n] === "#") n++; d += `M${x + i} ${y}.5h${n}`; i += n; } });
    x += w + 1;
  }
  return { d, w: x - 1 };
}
const wordSvg = (w: { d: string; w: number }) => `<svg class="curtain__word" viewBox="0 0 ${w.w} 8" style="--sk-ww:${w.w}" aria-hidden="true"><path d="${w.d}"/></svg>`;

/** A name in pixels (an `<svg class="curtain__word">` on the scene's grid, 12 signs at most: a-z, `-` and the space), or `null`: the text fallback. */
function pixelWord(name: string): string | null {
  const w = drawWord(GLYPH, name);
  return w && wordSvg(w);
}

const word = drawWord(GLYPH, "debussy")!.d;

const defs = `<svg class="curtain__defs" aria-hidden="true"><defs>${patterns}<symbol id="curtain-word" viewBox="0 0 34 8"><path d="${word}"/></symbol></defs></svg>`;

/** Clair de lune, Debussy, on Spotify: the track's page (the listening line's link), the embed (the door's player, card 320), the origin its
 *  messages come from, and the quaver, five by six pixels of the scene. If the track leaves the catalogue, this is the one place to change. */
export const CLAIR_DE_LUNE = {
  track: "https://open.spotify.com/track/06FOI8vMw8ch8oNmWssBsi",
  embed: "https://open.spotify.com/embed/track/06FOI8vMw8ch8oNmWssBsi?theme=0",
  origin: "https://open.spotify.com",
  note: "M2 0.5h2M2 1.5h1M4 1.5h1M2 2.5h1M1 3.5h2M0 4.5h3M0 5.5h2",
} as const;

/** The wide windows (card 320), where the door's music is beside the door, on its right. The scale of the scene grows with the window's height as
 *  well as its width, and so do the door and the player: the heights cap the width the player needs (its right edge keeps 16 px: held by a test). */
export const WIDE = "(min-width: 1180px) and (max-height: 1296px), (min-width: 1230px) and (max-height: 1728px), (min-width: 1300px) and (max-height: 2160px)";

/** Where the door's music has room, measured on the real scene: WIDE, beside the door; tall and narrow, above the moon; anywhere else the player is
 *  not mounted (no request to Spotify) and the door holds the listening line. */
export const ROOM = `${WIDE}, (max-width: 960px) and (min-height: 660px) and (max-height: 864px), (min-height: 900px)`;

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** What the cartouche says: `status` and `slow` in the reader's words; `name` (the instance, or none: the word « debussy ») and `by` (the mention, only with a name). */
export interface Words { status: string; slow: string; name?: string | null; by?: string | null; listen?: { label: string; where: string } }

/** The instance's name as the cartouche draws it: in pixels, else in text (aria-hidden: the status says it); none: the word « debussy ». */
export function nameHtml(name: string | null | undefined): string {
  if (!name) return '<svg class="curtain__word" viewBox="0 0 34 8" aria-hidden="true"><use href="#curtain-word"/></svg>';
  return pixelWord(name) ?? `<p class="curtain__name" aria-hidden="true">${escape(name)}</p>`;
}

/** The mention under the rule: « powered by Debussy vX » (the name too, for a window too low to draw the word). Only with a name. */
export function byHtml(name: string | null | undefined, by: string | null | undefined): string {
  if (!name || !by) return "";
  return `<p class="curtain__by"><span class="curtain__by-name">${escape(name)} · </span>${escape(by)}</p>`;
}

const listenLine = ({ label, where }: { label: string; where: string }) =>
  `<a class="curtain__listen" href="${CLAIR_DE_LUNE.track}" target="_blank" rel="noopener noreferrer" data-test="curtain-listen">` +
  `<svg class="curtain__note" viewBox="0 0 5 6" aria-hidden="true"><path d="${CLAIR_DE_LUNE.note}"/></svg>` +
  `<span>${escape(label)}</span><span class="curtain__hidden"> ${escape(where)}</span></a>`;

/** The whole curtain the defs (patterns and word), the scene (hidden from assistive technology) and the cartouche: the instance's name (else the word), the status
 *  (what is going on: a restart, a cold start), the slow line and the mention, all in the reader's words (`words`), then, when `listen` is given, the listening line (a link to Clair de lune, in a new tab; its label and its mention for a screen reader). Without `listen`, no line: the cold start's curtain stays as it was. */
export function curtainHtml(scene: string, words: Words): string {
  return [
    '<div class="curtain" data-test="curtain">',
    defs,
    `<div class="curtain__world" aria-hidden="true">${scene}</div>`,
    '<div class="curtain__cartouche">',
    nameHtml(words.name),
    `<p class="curtain__status" role="status">${escape(words.status)}</p>`,
    `<p class="curtain__slow">${escape(words.slow)}</p>`,
    byHtml(words.name, words.by),
    words.listen ? listenLine(words.listen) : "",
    "</div>",
    "</div>",
  ].join("");
}

/** The scene drawn by Vue takes over from the cold-start template's: its animations take the oldest `startTime` the template's had
 *  (none started: nothing changes), so that the moon does not start again. Pure: it is given the animations, it reads no global. */
export function carryAnimations(from: { startTime: number | null }[], to: { startTime: Animation["startTime"] }[]): void {
  const started = from.map((a) => a.startTime).filter((t): t is number => t !== null);
  if (!started.length) return;
  const oldest = Math.min(...started);
  for (const a of to) a.startTime = oldest;
}

/** Where the browser keeps the curtain (composables/useCurtain.ts) and where the cold-start script reads it. */
export const KEPT_KEY = "debussy-curtain-kept";

/** The scene, checked again line by line against the form of ADR 0114 (the core checked it before serving it; what the browser keeps is
 *  checked once more before it is drawn, so that a cache can never become a persistent XSS): the scene, or `null` (the lake).
 *  Standalone (no closure over the module): the cold-start script carries it, serialised with `toString()`. */
export function sceneOr(text: unknown): string | null {
  if (typeof text !== "string" || !text || text.length > 512 * 1024 || /[^\n -~]/.test(text)) return null;
  const role = "(?:night|haze|ink|shine|moon|accent|star|sea)";
  const path = `<path (?:class="curtain__${role}"|style="fill:url\\(#curtain-d${role}-(?:[1-9]|1[0-5])\\)") d="[Mmhvz0-9 .-]+"/>`;
  const mods = "(?:rise|fade|frame|rest|twinkle|drift|shoot|bob|life)";
  const layer = new RegExp(`<svg class="curtain__layer(?: curtain__layer--${mods}){0,3}" viewBox="\\d{1,4} \\d{1,4} \\d{1,4} \\d{1,4}" style="--sk-x:\\d{1,4};--sk-y:\\d{1,4};--sk-w:\\d{1,4};--sk-h:\\d{1,4}(?:;--sk-period:\\d{1,2}(?:\\.\\d{1,3})?s)?(?:;--sk-at:\\d{1,2}(?:\\.\\d{1,3})?s)?" aria-hidden="true">(?:${path})*</svg>`);
  const lines = text.split("\n").filter(Boolean);
  if (!lines.length || lines.length > 32) return null;
  for (const line of lines) { const m = layer.exec(line); if (!m || m[0] !== line) return null; }
  return lines.join("\n") + "\n";
}

/** The cold-start words, in each language: `status` takes `{name}`, `by` takes `{version}`. */
export type ColdWords = Record<"fr" | "en", { status: string; slow: string; by: string }>;

/** What the cold-start script does: puts the kept scene (if the browser has one and it is still wholly of the language) in the world, in place of
 *  the lake, and the kept name, the status and the mention (in the kept language, French by default) in the cartouche. Standalone, like `sceneOr`
 *  and `drawWord`, which it is handed. Everything it writes is text (`textContent`) or the path `drawWord` makes. Nothing it reads can throw out of it. */
function restoreKept(key: string, check: (text: unknown) => string | null, draw: typeof drawWord, glyphs: Record<string, string[]>, words: ColdWords): void {
  try {
    const kept = JSON.parse(localStorage.getItem(key) ?? "null");
    if (!kept || kept.v !== 1) return;
    const scene = check(kept.scene);
    const world = document.querySelector(".curtain__world");
    if (scene && world) world.innerHTML = scene;
    const text = (v: unknown) => (typeof v === "string" && v ? v : null);
    const name = text(kept.name), version = text(kept.version);
    const w = words[kept.language === "en" ? "en" : "fr"];
    const set = (selector: string, value: string) => { const el = document.querySelector(selector); if (el) el.textContent = value; };
    set(".curtain__status", w.status.replace("{name}", () => name ?? "Debussy"));
    set(".curtain__slow", w.slow);
    const cartouche = document.querySelector(".curtain__cartouche");
    if (!name || !cartouche) return;
    const drawn = draw(glyphs, name), old = cartouche.querySelector(".curtain__word");
    let head: Element;
    if (drawn) {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("class", "curtain__word"); svg.setAttribute("viewBox", `0 0 ${drawn.w} 8`); svg.setAttribute("style", `--sk-ww:${drawn.w}`); svg.setAttribute("aria-hidden", "true");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", drawn.d); svg.appendChild(path); head = svg;
    } else {
      head = document.createElement("p"); head.setAttribute("class", "curtain__name"); head.setAttribute("aria-hidden", "true"); head.textContent = name;
    }
    if (old) old.replaceWith(head); else cartouche.prepend(head);
    if (version) {
      const by = document.createElement("p"), who = document.createElement("span");
      by.setAttribute("class", "curtain__by"); who.setAttribute("class", "curtain__by-name"); who.textContent = name + " · ";
      by.appendChild(who); by.appendChild(document.createTextNode(w.by.replace("{version}", () => version.replace(/^v/i, "")))); cartouche.appendChild(by);
    }
  } catch { /* nothing kept, or none readable: the lake */ }
}

/** The cold-start template: the curtain and, after it, the script that draws the kept curtain in it before the first paint. `words` carries
 *  both languages: the curtain is drawn before any catalogue, in the language the browser kept. */
export function coldCurtain(lake: string, words: ColdWords): string {
  const json = (v: unknown) => JSON.stringify(v).replace(/</g, "\\u003c");
  return `${curtainHtml(lake, { status: words.fr.status.replace("{name}", "Debussy"), slow: words.fr.slow })}<script>(${restoreKept.toString()})(${json(KEPT_KEY)},${sceneOr.toString()},${drawWord.toString()},${json(GLYPH)},${json(words)})</script>`;
}
