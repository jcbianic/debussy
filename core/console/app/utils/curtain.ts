// The curtain drawn when the console cannot reach its server: the moon rises over a lake, then the lake's reflection sways. Pure and
// without auto-imports (nuxt.config.ts reads it, to draw the curtain before any script runs). The drawing is the file
// assets/brand/clair-de-lune.100.txt: a series of images, each starting with a line `@name`, then its rows (the same origin for all);
// one image per colour class, which assets/css/components/curtain.css colours and moves. `curtainHtml` makes the whole curtain in one
// string. Tested by `pnpm test`.

export type Art = Map<string, string[]>;

export const RISE_S = 2.5;   // the moon's rise: a soft ease-out, from a moon already part risen
export const SWAY_S = 19;   // the reflection's turn: 8 images, one every 2.4 s, then again

/** The images of a drawing, by name. */
export function curtainArt(text: string): Art {
  const art: Art = new Map();
  let rows: string[] | undefined;
  for (const line of (text.endsWith("\n") ? text.slice(0, -1) : text).split("\n")) {
    if (line.startsWith("@")) art.set(line.slice(1), (rows = []));
    else rows?.push(line);
  }
  return art;
}

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const seconds = (s: number) => `${Number(s.toFixed(3))}s`;
// The rise eases out (curtain.css: cubic-bezier(0.33, 1, 0.68, 1), a cubic ease-out): `y = 1 - (1 - x)^3`, whose inverse tells when it has reached y.
const easedAt = (y: number) => (y <= 0 ? 0 : (1 - (1 - Math.min(y, 1)) ** (1 / 3)) * RISE_S);
// The moon starts with this share of its height over the horizon.
const START_SHOWN = 0.35;

/** A row of the veil: each run of characters in a span, which the CSS gives an opaque ground, so that the clouds hide the moon. */
const veil = (row: string) => escape(row).replace(/[^ ]+/g, (run) => `<span>${run}</span>`);

function pre(art: Art, name: string, style = "") {
  const rows = art.get(name) ?? [];
  const kind = name.split(".")[0];
  return `<pre class="curtain__art curtain__art--${kind}" data-image="${name}"${style ? ` style="${style}"` : ""}>${rows.map((r) => (kind === "veil" ? veil(r) : escape(r))).join("\n")}</pre>`;
}

/** The moon's extent in its image: the first row it draws on, how many rows it covers. */
function moonRows(art: Art) {
  const rows = art.get("moon") ?? [];
  const top = Math.max(0, rows.findIndex((r) => r.trim()));
  const last = rows.length - 1 - [...rows].reverse().findIndex((r) => r.trim());
  return { rows: rows.length, top, height: Math.max(1, last - top + 1) };
}

/** Where the moon starts, below its place (a share of the sky's height, to climb back): already part risen, START_SHOWN of it over the horizon. */
function moonFrom(art: Art) {
  const { rows, top, height } = moonRows(art);
  return rows ? ((rows - top - START_SHOWN * height) / rows) * 100 : 100;
}

/** The share of the moon's climb done at the start, as the reflection counts it (the moon over the horizon, of the moon up). */
function moonStart(art: Art) {
  const { rows, top, height } = moonRows(art);
  return rows > top ? (START_SHOWN * height) / (rows - top) : 0;
}

/** The whole curtain: the scene (hidden from assistive technology), the word, the status (what is going on: a restart, a cold start) and the
 *  slow line, both in the reader's words (`words`). */
export function curtainHtml(art: Art, words: { status: string; slow: string }): string {
  const sky = art.get("stars")?.length ?? 0, lake = art.get("horizon")?.length ?? 0;
  const cols = Math.max(0, ...[...art.values()].flat().map((r) => r.length));
  const p0 = moonStart(art);
  const rise = (n: number) => (n ? easedAt(((n - 0.5) / 8 - p0) / (1 - p0)) : 0);   // when the moon has climbed to n eighths of its height
  const images = (family: string, n: number, style: (k: number) => string) => Array.from({ length: n }, (_, k) => pre(art, `${family}.${k}`, style(k))).join("");
  return [
    '<div class="curtain" data-test="curtain">',
    `<div class="curtain__scene" aria-hidden="true" style="--sk-cols:${cols};--sk-rows:${sky + lake}">`,
    `<div class="curtain__sky" style="--sk-sky:${sky}">`,
    pre(art, "stars"),
    `<div class="curtain__moon" style="--sk-from:${Number(moonFrom(art).toFixed(2))}%">${pre(art, "moon")}${pre(art, "earth")}</div>`,
    pre(art, "veil"),
    "</div>",
    `<div class="curtain__lake" style="--sk-lake:${lake}">`,
    pre(art, "horizon"),
    pre(art, "water"),
    images("rise", 9, (n) => `--sk-at:${seconds(rise(n))};--sk-len:${seconds(RISE_S - rise(n))}`),
    images("sway", 8, (k) => `--sk-at:${seconds(RISE_S + (k * SWAY_S) / 8)}`),
    "</div>",
    "</div>",
    '<p class="curtain__word">debussy</p>',
    `<p class="curtain__status" role="status">${escape(words.status)}</p>`,
    `<p class="curtain__slow">${escape(words.slow)}</p>`,
    "</div>",
  ].join("");
}
