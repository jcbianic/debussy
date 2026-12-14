// What a window sees of the 480x432 world: the console's own placement rule (assets/css/components/curtain.css), in numbers.
export const WINDOWS = { desktop: [1440, 900], fhd: [1920, 1080], laptop: [1366, 768], small: [1280, 720], hd864: [1536, 864], qhd: [2560, 1440], ultrawide: [3440, 1440], xga: [1024, 768], tall: [900, 1100], tablet: [820, 1180], phone: [390, 844] };
const up = (v, m) => Math.ceil(v / m) * m, clamp = (lo, v, hi) => Math.max(lo, Math.min(v, hi));
/** The scale (screen pixels per world pixel) and the rectangle of the world a window shows. */
export function seen([vw, vh]) {
  const sw = Math.max(up(vw, 480), up((vh * 480) / 432, 480), 960), px = sw / 480;
  const left = Math.round(clamp(vw - sw, vw / 2 - 240 * px, 0)), top = Math.round(clamp(vh - (sw * 432) / 480, 0.45 * vh - 255 * px, 0));
  return { px, x0: -left / px, x1: (-left + vw) / px, y0: -top / px, y1: (-top + vh) / px };
}
/** Where the waiting cartouche lands, in world pixels (about: its width follows its text). `rows`: its height in world rows, `cols` its width. */
export function cartouche([vw, vh], { rows = 39, cols = 116 } = {}) {
  const s = seen([vw, vh]), bottom = Math.max(0.07 * vh, 10 * s.px) / s.px, cx = (s.x0 + s.x1) / 2;
  return { x0: cx - cols / 2, x1: cx + cols / 2, y0: s.y1 - bottom - rows, y1: s.y1 - bottom };
}
if (import.meta.url === `file://${process.argv[1]}`) for (const [name, size] of Object.entries(WINDOWS)) { const s = seen(size), c = cartouche(size); console.log(name.padEnd(10), size.join("x").padEnd(10), `x${s.px}`, `sees x ${s.x0.toFixed(0)}..${s.x1.toFixed(0)}  y ${s.y0.toFixed(0)}..${s.y1.toFixed(0)}`, ` cartouche x ${c.x0.toFixed(0)}..${c.x1.toFixed(0)} y ${c.y0.toFixed(0)}..${c.y1.toFixed(0)}`); }
