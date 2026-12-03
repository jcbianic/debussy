// The curtain drawn when the console cannot reach its server: a pixel-art moonlit lake, over the whole window. Pure and without
// auto-imports (nuxt.config.ts reads it, to draw the curtain before any script runs). The scene is the file
// assets/brand/clair-de-lune.svg.txt, written by scripts/curtain/ (a series of <svg>, whose classes and properties are the vocabulary
// assets/css/components/curtain.css colours, scales and moves: ADR 0114). `curtainHtml` makes the whole curtain in one string, and draws
// what a scene never carries: the dithering patterns (8 roles x 15 levels, a fixed Bayer matrix) and the word. Tested by `pnpm test`.

const ROLES = ["night", "haze", "ink", "shine", "moon", "accent", "star", "sea"];

// Bayer 8x8: level L (1..15) of 16 lights the cells whose threshold is under 4L.
const B8 = (() => { let m = [[0]]; for (let s = 0; s < 3; s++) { const n = m.length, r: number[][] = []; for (let y = 0; y < 2 * n; y++) { r.push([]); for (let x = 0; x < 2 * n; x++) r[y]!.push(m[y % n]![x % n]! * 4 + [[0, 2], [3, 1]][Math.floor(y / n)]![Math.floor(x / n)]!); } m = r; } return m; })();
const lit = (x: number, y: number, level: number) => B8[y & 7]![x & 7]! < level * 4;

// « debussy »: 4x8 glyphs on the scene's own grid.
const GLYPH: Record<string, string[]> = { d: ["...#", "...#", ".###", "#..#", "#..#", "#..#", ".###", "...."], e: ["....", "....", ".##.", "#..#", "####", "#...", ".###", "...."], b: ["#...", "#...", "###.", "#..#", "#..#", "#..#", "###.", "...."], u: ["....", "....", "#..#", "#..#", "#..#", "#..#", ".###", "...."], s: ["....", "....", ".###", "#...", ".##.", "...#", "###.", "...."], y: ["....", "....", "#..#", "#..#", "#..#", ".###", "...#", ".##."] };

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

const word = [..."debussy"].map((ch, i) => GLYPH[ch]!.map((row, y) => runs(y, 4, (x) => row[x] === "#").replace(/M(\d+)/g, (_, x) => `M${i * 5 + Number(x)}`)).join("")).join("");

const defs = `<svg class="curtain__defs" aria-hidden="true"><defs>${patterns}<symbol id="curtain-word" viewBox="0 0 34 8"><path d="${word}"/></symbol></defs></svg>`;

const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** The whole curtain: the defs (patterns and word), the scene (hidden from assistive technology) and the cartouche: the word, drawn on the scene's own grid, the status
 *  (what is going on: a restart, a cold start) and the slow line, both in the reader's words (`words`). */
export function curtainHtml(scene: string, words: { status: string; slow: string }): string {
  return [
    '<div class="curtain" data-test="curtain">',
    defs,
    `<div class="curtain__world" aria-hidden="true">${scene}</div>`,
    '<div class="curtain__cartouche">',
    '<svg class="curtain__word" viewBox="0 0 34 8" aria-hidden="true"><use href="#curtain-word"/></svg>',
    `<p class="curtain__status" role="status">${escape(words.status)}</p>`,
    `<p class="curtain__slow">${escape(words.slow)}</p>`,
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
