// The curtain's world primitives: a 480×432 world of logical pixels, drawn once and written as stacked SVG layers. Solid runs are
// 1-unit strokes, dithered fields rectangles filled with 8×8 Bayer patterns (one pattern per role and level). The drawing knows
// colour roles by class name (`curtain__night`…) and nothing of the colours: curtain.css gives them.

export const W = 480, H = 432;
export const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
export const hyp = Math.hypot;
export const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export function rng(seed) { return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
export function noise1(seed, period) { const r = rng(seed), v = Array.from({ length: 1024 }, () => r()); return (x) => { x /= period; const i = Math.floor(x), f = x - i, t = f * f * (3 - 2 * f), a = v[((i % 1024) + 1024) % 1024], b = v[(((i + 1) % 1024) + 1024) % 1024]; return a + (b - a) * t; }; }
export function fbm1(seed, period, oct = 3) { const ns = Array.from({ length: oct }, (_, k) => noise1(seed + k * 31, period / 2 ** k)); return (x) => { let s = 0, a = 1, t = 0; for (const n of ns) { s += n(x) * a; t += a; a /= 2; } return s / t; }; }
export function noise2(seed, period) {
  const r = rng(seed), v = Array.from({ length: 64 * 64 }, () => r());
  const at = (i, j) => v[(((j % 64) + 64) % 64) * 64 + (((i % 64) + 64) % 64)];
  return (x, y) => { x /= period; y /= period; const i = Math.floor(x), j = Math.floor(y), fx = x - i, fy = y - j, sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy); const a = at(i, j) + (at(i + 1, j) - at(i, j)) * sx, b = at(i, j + 1) + (at(i + 1, j + 1) - at(i, j + 1)) * sx; return a + (b - a) * sy; };
}

// Bayer 8×8: level L (1..15) of 16 lights the cells whose threshold is under 4L.
const B8 = (() => { let m = [[0]]; for (let s = 0; s < 3; s++) { const n = m.length, r = []; for (let y = 0; y < 2 * n; y++) { r.push([]); for (let x = 0; x < 2 * n; x++) r[y].push(m[y % n][x % n] * 4 + [[0, 2], [3, 1]][(y / n) | 0][(x / n) | 0]); } m = r; } return m; })();
export const lit = (x, y, L) => B8[y & 7][x & 7] < L * 4;

export class Layer {
  constructor(w = W, h = H) { this.w = w; this.h = h; this.p = new Uint16Array(w * h); }
  i(x, y) { x = Math.round(x); y = Math.round(y); return x < 0 || y < 0 || x >= this.w || y >= this.h ? -1 : y * this.w + x; }
  set(x, y, c) { const i = this.i(x, y); if (i >= 0) this.p[i] = c; }
  get(x, y) { const i = this.i(x, y); return i < 0 ? 0 : this.p[i]; }
  /** A dithered pixel: colour c at density t (0..1), quantized to 16 levels; full density is solid. */
  dset(x, y, c, t) { const L = Math.round(clamp(t) * 16); if (L <= 0) return; this.set(x, y, L >= 16 ? c : c * 32 + L); }
  setW(x, y, c) { const m = ((Math.round(x) % W) + W) % W; this.set(m, y, c); this.set(m + W, y, c); }
  dsetW(x, y, c, t) { const L = Math.round(clamp(t) * 16); if (L <= 0) return; this.setW(x, y, L >= 16 ? c : c * 32 + L); }
  hline(x0, x1, y, c) { for (let x = Math.round(x0); x <= Math.round(x1); x++) this.set(x, y, c); }
  rect(x, y, w, h, c) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) this.set(i, j, c); }
  disc(cx, cy, r, c) { for (let y = Math.floor(cy - r); y <= cy + r; y++) for (let x = Math.floor(cx - r); x <= cx + r; x++) if ((x - cx) ** 2 + (y - cy) ** 2 <= r * r) this.set(x, y, c); }
  line(x0, y0, x1, y1, c) { x0 = Math.round(x0); y0 = Math.round(y0); x1 = Math.round(x1); y1 = Math.round(y1); const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1; let e = dx + dy; for (;;) { this.set(x0, y0, c); if (x0 === x1 && y0 === y1) break; const e2 = 2 * e; if (e2 >= dy) { e += dy; x0 += sx; } if (e2 <= dx) { e += dx; y0 += sy; } } }
  poly(pts, c) { const ys = pts.map((p) => p[1]); for (let y = Math.floor(Math.min(...ys)); y <= Math.ceil(Math.max(...ys)); y++) { const xs = []; for (let i = 0; i < pts.length; i++) { const [ax, ay] = pts[i], [bx, by] = pts[(i + 1) % pts.length]; if ((ay <= y + 0.5 && by > y + 0.5) || (by <= y + 0.5 && ay > y + 0.5)) xs.push(ax + ((y + 0.5 - ay) / (by - ay)) * (bx - ax)); } xs.sort((a, b) => a - b); for (let k = 0; k + 1 < xs.length; k += 2) for (let x = Math.ceil(xs[k] - 0.5); x <= Math.floor(xs[k + 1] - 0.5); x++) this.set(x, y, c); } }
  each(f) { for (let y = 0; y < this.h; y++) for (let x = 0; x < this.w; x++) { const c = f(x, y, this.p[y * this.w + x]); if (c !== undefined) this.p[y * this.w + x] = c; } }
  bbox() { let x0 = this.w, y0 = this.h, x1 = -1, y1 = -1; for (let y = 0; y < this.h; y++) for (let x = 0; x < this.w; x++) if (this.p[y * this.w + x]) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } return x1 < 0 ? null : [x0, y0, x1, y1]; }
}

/** Rim light: silhouette pixels whose neighbour toward the light is open take the rim colour. */
export function rim(l, sil, rimC, lx, ly) {
  const hits = [];
  l.each((x, y, c) => { if (c !== sil) return; const sx = Math.sign(lx - x), sy = Math.sign(ly - y); const thick = (sx && l.get(x - sx, y)) || (sy && l.get(x, y - sy)); if (!thick) return; if ((sx && !l.get(x + sx, y)) || (sy && !l.get(x, y + sy))) hits.push([x, y]); });
  hits.forEach(([x, y]) => l.set(x, y, rimC));
}

/** The roles a pixel's colour number stands for (1..8); the stylesheet decides what each looks like. */
export const ROLE = ["", "night", "haze", "ink", "shine", "moon", "accent", "star", "sea"];
const usedPatterns = new Set();
/** The inner SVG of a layer: solid colours as strokes, each dithered (colour, level) as merged rectangles filled with its pattern. */
export function enc(l) {
  const solids = {}, dith = {};
  for (let y = 0; y < l.h; y++) {
    let x = 0;
    while (x < l.w) {
      const v = l.p[y * l.w + x]; if (!v) { x++; continue; }
      let n = 1; while (x + n < l.w && l.p[y * l.w + x + n] === v) n++;
      if (v < 32) { const o = solids[v]; if (!o) solids[v] = { d: `M${x} ${y}.5h${n}`, x: x + n, y }; else { o.d += `m${x - o.x} ${y - o.y}h${n}`; o.x = x + n; o.y = y; } }
      else (dith[v] ??= []).push([x, x + n, y]);
      x += n;
    }
  }
  let out = Object.keys(solids).map((c) => `<path class="curtain__${ROLE[c]}" d="${solids[c].d.replace(/ -/g, "-")}"/>`).join("");
  for (const v of Object.keys(dith)) {
    const c = (v / 32) | 0, L = v % 32; usedPatterns.add(`${c}-${L}`);
    // merge identical runs of consecutive rows into rectangles
    const rects = [], active = new Map();
    const byRow = new Map(); for (const r of dith[v]) (byRow.get(r[2]) ?? byRow.set(r[2], []).get(r[2])).push(r);
    let prev = -2;
    for (const y of [...byRow.keys()].sort((a, b) => a - b)) {
      if (y !== prev + 1) { for (const r of active.values()) rects.push(r); active.clear(); }
      const now = new Map();
      for (const [x0, x1] of byRow.get(y)) { const k = `${x0},${x1}`; const r = active.get(k); if (r) { r.h++; now.set(k, r); active.delete(k); } else now.set(k, { x: x0, y, w: x1 - x0, h: 1 }); }
      for (const r of active.values()) rects.push(r);
      active.clear(); for (const [k, r] of now) active.set(k, r);
      prev = y;
    }
    for (const r of active.values()) rects.push(r);
    rects.sort((a, b) => a.y - b.y || a.x - b.x);
    let d = "", px = 0, py = 0;
    rects.forEach((r, i) => { d += (i ? `m${r.x - px} ${r.y - py}` : `M${r.x} ${r.y}`) + `h${r.w}v${r.h}h-${r.w}z`; px = r.x; py = r.y; });
    out += `<path style="fill:url(#curtain-d${ROLE[c]}-${L})" d="${d.replace(/ -/g, "-")}"/>`;
  }
  return out;
}

/** One positioned <svg> for one or several layers (drawn in order), cropped to their union bbox, on one line: the position in whole
 *  pixels of the world, as properties. `mods` are the layer's modifiers (`back`, `twinkle`…), `extra` more properties. */
export function svgOf(mods, layers, extra = "") {
  let bb = null;
  for (const l of layers) { const b = l.bbox(); if (!b) continue; bb = bb ? [Math.min(bb[0], b[0]), Math.min(bb[1], b[1]), Math.max(bb[2], b[2]), Math.max(bb[3], b[3])] : b; }
  if (!bb) return "";
  const [x0, y0, x1, y1] = bb, w = x1 - x0 + 1, h = y1 - y0 + 1;
  const cls = ["curtain__layer", ...mods.split(" ").map((m) => `curtain__layer--${m}`)].join(" ");
  return `<svg class="${cls}" viewBox="${x0} ${y0} ${w} ${h}" style="--sk-x:${x0};--sk-y:${y0};--sk-w:${w};--sk-h:${h}${extra}" aria-hidden="true">${layers.map(enc).join("")}</svg>`;
}

/** The patterns the layers used so far, and « debussy » (4×8 glyphs on the scene's own grid) as a symbol the cartouche draws. */
export function defs() {
  let s = "";
  for (const key of [...usedPatterns].sort()) {
    const [c, L] = key.split("-").map(Number); let d = "";
    for (let y = 0; y < 8; y++) { let x = 0; while (x < 8) { if (!lit(x, y, L)) { x++; continue; } let n = 1; while (x + n < 8 && lit(x + n, y, L)) n++; d += `M${x} ${y}.5h${n}`; x += n; } }
    s += `<pattern id="curtain-d${ROLE[c]}-${L}" width="8" height="8" patternUnits="userSpaceOnUse"><path class="curtain__${ROLE[c]}" d="${d}"/></pattern>`;
  }
  return `<svg class="curtain__defs" aria-hidden="true"><defs>${s}<symbol id="curtain-word" viewBox="0 0 34 8"><path d="${word()}"/></symbol></defs></svg>`;
}

const GLYPH = { d: ["...#", "...#", ".###", "#..#", "#..#", "#..#", ".###", "...."], e: ["....", "....", ".##.", "#..#", "####", "#...", ".###", "...."], b: ["#...", "#...", "###.", "#..#", "#..#", "#..#", "###.", "...."], u: ["....", "....", "#..#", "#..#", "#..#", "#..#", ".###", "...."], s: ["....", "....", ".###", "#...", ".##.", "...#", "###.", "...."], y: ["....", "....", "#..#", "#..#", "#..#", ".###", "...#", ".##."] };
function word() {
  let d = "";
  [..."debussy"].forEach((ch, i) => GLYPH[ch].forEach((row, y) => { let x = 0; while (x < 4) { if (row[x] !== "#") { x++; continue; } let n = 1; while (x + n < 4 && row[x + n] === "#") n++; d += `M${i * 5 + x} ${y}.5h${n}`; x += n; } }));
  return d;
}

/** Forget the patterns used: a scene starts from none. */
export const reset = () => usedPatterns.clear();
