// The scene of the curtain: « Clair de lune », a 480×432 world drawn from fixed seeds, one <svg> per line, in the vocabulary of ADR 0114 (a still layer has no modifier). The roles of colour are those of
// grid.mjs (1 night, 2 haze, 3 ink, 4 shine, 5 moon, 6 accent, 7 star, 8 sea). Interface: `curtainScene()`.
import { W, H, Layer, rim, svgOf, clamp, hyp, sstep, rng, fbm1, noise2 } from "./grid.mjs";


const HY = 300, MX = 262, MY = 200, MR = 24;

// colour roles: 1 night, 2 haze, 3 ink (silhouettes), 4 reflection, 5 moon, 6 accent, 7 bright star (an alias: the moon's colour at night, the reflection's on paper)
let layers = [];
const put = (mods, ls, extra) => layers.push(svgOf(mods, Array.isArray(ls) ? ls : [ls], extra));
const sec = (n) => `${+n.toFixed(3)}s`;
/** A flip-book: one layer per image, each shown for one slot of the period by the shared keyframe `curtain-frame`; slots left over are empty. */
function frames(images, slot, rest = -1, slots = images.length, mods = "") {
  const period = slots * slot;
  images.forEach((l, f) => put(`frame${f === rest ? " rest" : ""}${mods}`, l, `;--sk-period:${sec(period)};--sk-at:${sec(f * slot)}`));
}

/** The whole drawing: the layers from the back to the front, one <svg> per line. */
export function curtainScene() {
  layers = [];
  const R = rng(1890);

  /* ── sky: night to haze, the halo, the milky way ── */
  const sky = new Layer(), mw = noise2(7, 18), mw2 = noise2(9, 6);
  const mwDist = (x, y) => { const ax = 0, ay = 236, bx = 480, by = 40, l = hyp(bx - ax, by - ay); return Math.abs((by - ay) * x - (bx - ax) * y + bx * ay - by * ax) / l; };
  sky.each((x, y) => {
    if (y >= HY) return;
    const vs = sstep(150, HY - 2, y) ** 1.1;
    const d = hyp(x - MX, y - MY);
    const vh = Math.max(clamp(1 - (d - MR) / 46) ** 1.8 * 0.85, clamp(1 - (d - MR - 1) / 7) * 0.95);
    const vm = 0.46 * Math.exp(-((mwDist(x, y) / 30) ** 2)) * (0.45 + 0.75 * mw(x, y) * mw2(x + 50, y)) * (1 - sstep(236, 286, y)) * (0.55 + 0.45 * sstep(120, 200, y));
    const v = Math.max(vs, vh, vm); sky.dset(x, y, 2, Math.round(v * 16) < 3 ? 0 : v);
  });

  const stars = new Layer(), pts = [];
  for (let i = 0; i < 9000 && pts.length < 420; i++) {
    const x = (R() * W) | 0, y = (R() * 270) | 0;
    const inMw = Math.exp(-((mwDist(x, y) / 26) ** 2));
    if (R() > (1 - y / 290) ** 1.4 * (0.35 + 0.65 * inMw) + 0.04) continue;
    if (hyp(x - MX, y - MY) < MR + 26 || pts.some(([a, b]) => Math.abs(a - x) < 2 && Math.abs(b - y) < 2)) continue;
    pts.push([x, y]);
    const r = R(), deep = y < 210;
    if (deep && r < 0.55) { if (!sky.get(x, y)) stars.set(x, y, 2); } else stars.set(x, y, r < 0.93 ? 4 : 7);
  }
  // a few large stars, four-pointed, in the band every window shows (y 140 to 280; a 16:9 window sees y 134 to 404)
  [[58, 164], [150, 148], [356, 150], [430, 214], [98, 232], [196, 188], [404, 170], [30, 60], [318, 40]].forEach(([x, y], i) => {
    stars.set(x, y, 7); [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([dx, dy]) => { stars.set(x + dx, y + dy, 4); if (i % 2 === 0) stars.set(x + 2 * dx, y + 2 * dy, 2); });
  });
  

  // twinkles: one layer per star, the flash, shown twice in eight beats; the weak pixel stays in the back layer
  const flashes = [[22, 196, 3.1], [184, 158, 4.3, 6], [372, 186, 5.7], [118, 176, 3.7], [452, 244, 4.9], [330, 150, 6.1], [70, 262, 4.7]].map(([x, y, p, core]) => {
    const a = new Layer();
    a.set(x, y, core ?? 7); [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([dx, dy]) => { a.set(x + dx, y + dy, 4); a.set(x + 2 * dx, y + 2 * dy, 2); });
    stars.set(x, y, 4);
    return [a, p];
  });
  put("", [sky, stars]);
  flashes.forEach(([a, p]) => put("twinkle life", a, `;--sk-period:${sec(p)}`));

  /* ── the moon: the ashen disc, the crescent, a one-pixel terminator ── */
  const mA = new Layer(), mB = new Layer();
  const SX = MX - MR * 0.46, SY = MY - MR * 0.24, SR = MR * 0.98;
  for (let y = MY - MR - 1; y <= MY + MR + 1; y++) for (let x = MX - MR - 1; x <= MX + MR + 1; x++) {
    const d = hyp(x - MX, y - MY); if (d > MR) continue;
    const ds = hyp(x - SX, y - SY);
    if (ds < SR) { mA.set(x, y, 1); mB.dset(x, y, 2, 0.5); continue; }
    mA.set(x, y, 5);
  }
  // horns: a moon pixel with fewer than two lit neighbours is a jaggy; it goes back to the ashen disc
  for (let pass = 0; pass < 2; pass++) mA.each((x, y, c) => { if (c !== 5) return; const n = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([dx, dy]) => mA.get(x + dx, y + dy) === 5).length; if (n < 2) { if (hyp(x - SX, y - SY) < SR + 1.5) { mB.dset(x, y, 2, 0.5); return 1; } return 0; } });
  // terminator: the lit pixels touching the ashen disc take the sea, one pixel thick
  mA.each((x, y, c) => {
    if (c !== 5) return;
    const edge = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) => mA.get(x + dx, y + dy) === 1);
    if (edge) mB.set(x, y, 8);
  });
  put("rise", [mA, mB]);

  /* ── thin clouds, drifting a pixel every 1.5 s, veiling the moon in passing ── */
  const clouds = new Layer(W * 2, H), cn = noise2(77, 5), cf = fbm1(78, 22, 3);
  // stratus: tapered lenses, a few broken into pieces, never solid: the core at 9/16, the rims thinner, the sky shows through
  [[20, 122, 150, 4], [210, 176, 190, 5], [330, 206, 120, 3], [80, 232, 200, 4], [400, 150, 90, 3], [150, 258, 140, 2]].forEach(([x0, y0, len, th]) => {
    for (let i = 0; i <= len; i++) {
      const u = i / len, s = Math.sin(Math.PI * u) ** 0.6, gap = cf(x0 * 3 + i);
      if (gap < 0.36) continue;
      const tk = th * s * clamp((gap - 0.36) / 0.12);
      for (let dy = -Math.ceil(tk) - 1; dy <= Math.ceil(tk * 0.5) + 1; dy++) {
        const prof = dy < 0 ? -dy / (tk + 0.5) : dy / (tk * 0.5 + 0.5);
        const t = clamp(1 - prof) * (0.7 + 0.3 * cn(x0 + i, y0 + dy));
        clouds.dsetW(x0 + i, y0 + dy, 2, Math.round(t * 0.7 * 16) < 3 ? 0 : Math.min(0.62, t * 0.7));
      }
    }
  });
  put("drift", clouds);

  /* ── a shooting star, rare, right of the moon ── */
  const sh = new Layer();
  for (let i = 0; i < 30; i++) { const x = 330 + 2 * i, y = 152 - i; if (i < 3) sh.set(x, y, 6); else if (i < 9) sh.set(x, y, i % 2 ? 6 : 4); else if (i < 18) sh.set(x, y, 4); else if (i % 2 === 0) sh.set(x, y, 2); if (i > 0 && i < 12) sh.set(x + 1, y, i < 5 ? 6 : 4); }
  put("shoot life", sh);

  /* ── land: far mountains in mist (a third plane, seen through the gap),  the hill with its woods and cypresses, a house with a lit window, poplars ── */
  const mtn = new Layer(), mist = new Layer(), land = new Layer();
  const mfb = fbm1(3, 60, 4);
  const mtnTop = (x) => HY - (8 + 44 * Math.max(0, mfb(x) - 0.25) * 1.5 * Math.exp(-(((x - 290) / 120) ** 2)) + 10 * mfb(x * 2.3));
  for (let x = 0; x < W; x++) { const t = Math.round(mtnTop(x)); for (let y = t; y < HY; y++) { mtn.set(x, y, 1); mist.dset(x, y, 2, 0.12 + 0.7 * sstep(t + 3, HY - 1, y)); } }
  const hfb = fbm1(11, 18, 3);
  const hill = (x) => Math.max(0, 46 * Math.exp(-(((x - 62) / 64) ** 2)) + 24 * Math.exp(-(((x - 196) / 40) ** 2)) - 3 + 3 * hfb(x));
  for (let x = 0; x < W; x++) { const h = Math.round(hill(x)); for (let y = HY - h; y < HY; y++) land.set(x, y, 3); }
  // woods on the crest
  for (let x = 4; x < 236; x += 2 + R() * 4) { const h = hill(x); if (h < 4) continue; land.disc(x, HY - h, 1.5 + R() * 2.2, 3); }
  // cypresses
  [[150, 30], [157, 24], [172, 34], [224, 20]].forEach(([cx, hh]) => { const base = HY - hill(cx) + 2; for (let k = 0; k < hh; k++) { const t = k / hh, hw = 2.6 * Math.sin(Math.PI * Math.min(1, 0.12 + t * 1.05)) ** 0.8; land.hline(cx - hw, cx + hw, base - k, 3); } land.set(cx, base - hh - 1, 3); });
  // the house at the foot of the hill: one window lit
  land.rect(206, HY - 13, 14, 13, 3); land.poly([[203, HY - 13], [223, HY - 13], [213, HY - 22]], 3); land.rect(217, HY - 22, 2, 5, 3);
  land.rect(210, HY - 9, 2, 3, 6); land.rect(213, HY - 9, 2, 3, 6);
  // right bank, poplars and round trees
  const bfb = fbm1(19, 9, 2);
  for (let x = 300; x < W; x++) { const h = Math.round(3 + 2 * bfb(x) + (x > 300 && x < 310 ? (x - 300) * 0.3 - 3 : 0)); for (let y = HY - Math.max(1, h); y < HY; y++) land.set(x, y, 3); }
  const pfb = fbm1(23, 3, 2);
  [[334, 30, 3.4], [342, 40, 4.2], [350, 34, 3.6], [361, 44, 4.6], [371, 28, 3.2], [404, 38, 4], [414, 46, 4.8], [425, 32, 3.6], [458, 40, 4.2]].forEach(([cx, hh, w], j) => {
    for (let k = 0; k < hh; k++) { const t = k / hh, hw = w * Math.sin(Math.PI * Math.min(1, 0.1 + t * 1.02)) ** 0.7 * (0.85 + 0.3 * pfb(k * 3 + j * 50)); land.hline(cx - hw, cx + hw, HY - 4 - k, 3); }
    land.rect(cx, HY - 5, 1, 2, 3);
  });
  [[386, 14, 7], [440, 12, 6], [318, 9, 5]].forEach(([cx, r, h]) => { land.disc(cx, HY - 4 - h, r * 0.7, 3); land.disc(cx - r * 0.5, HY - 3 - h * 0.7, r * 0.5, 3); land.disc(cx + r * 0.5, HY - 3 - h * 0.6, r * 0.55, 3); });

  /* ── the lake: the shore's glow, long streaks, everything mirrored and broken ── */
  const lake = new Layer();
  for (let x = 0; x < W; x++) if ((x * 13) % 7 < 3 || Math.abs(x - MX) < 14) lake.set(x, HY, 2);   // the shore's glow, broken: no rule across the window
  const lr = rng(61);
  for (let y = HY + 1; y < H; y++) {
    const d = y - HY, dens = 0.9 * (1 - d / 150) ** 1.7 + 0.05;
    for (let x = (lr() * 6) | 0; x < W;) { const len = 3 + ((lr() * (6 + 24 * (1 - d / 140))) | 0); if (lr() < dens) lake.hline(x, x + len - 1, y, 2); x += len + 2 + ((lr() * (5 + d * 0.15)) | 0); }
  }
  // mirrored mountains (night colour over the glow), hill, trees, poplars, house
  const mirror = (src, colour, depth, gapEvery, wob) => {
    for (let x = 0; x < W; x++) for (let y = HY - 1; y > HY - 70; y--) {
      const c = src.get(x, y); if (c !== colour) continue;
      const r = HY - y; if (r > depth(x)) continue;
      const ry = HY + Math.round(r * 0.92);
      if (colour === 6 && r % 2) continue;
      lake.set(x + Math.round(Math.sin(ry * 1.7 + x * 0.02) * Math.min(2.5, r / wob)), ry, colour);
    }
  };
  mirror(land, 3, () => 52, 4, 14);
  mirror(land, 6, () => 20, 2, 99);
  const sr = rng(62);
  for (let y = HY + 2; y < HY + 50; y++) for (let x = (sr() * 9) | 0; x < 330;) { const len = 2 + ((sr() * 14) | 0); if (lake.get(x, y) === 3 && sr() < 0.32) for (let i = 0; i < len; i++) if (lake.get(x + i, y) === 3) lake.set(x + i, y, 2); x += len + 3 + ((sr() * 10) | 0); }
  put("", [mtn, mist, land, lake]);

  /* ── the moon's path on the water, four frames, with glitter ── */
  const base = [], pr = rng(400);
  for (let y = HY + 2; y < H; y++) {
    const d = y - HY, hw = 3 + d * 0.27;
    if (pr() < 0.33) continue;
    const n = 1 + (pr() < 0.55 ? 1 : 0) + (d > 60 && pr() < 0.4 ? 1 : 0);
    for (let k = 0; k < n; k++) base.push({ y, len: Math.max(1, Math.round(1 + pr() * hw * 0.85)), cx: MX + (pr() - 0.5) * hw * 1.7, c: d < 26 || pr() < 0.4 ? 5 : 4, ph: (pr() * 4) | 0, glint: pr() < 0.25 ? MX + (pr() - 0.5) * hw * 3.2 : null });
  }
  const paths = [0, 1, 2, 3].map((f) => {
    const l = new Layer();
    for (const s of base) {
      // one streak, one walk round a rectangle: the right end out, the left end in, the right end back, the left end out: one end, one pixel, per image
      const k = (f + s.ph) % 4, L = Math.round(s.cx - s.len / 2), R = Math.max(L + 1, Math.round(s.cx + s.len / 2));
      l.hline(L + [0, 0, 1, 1][k], R + [0, 1, 1, 0][k], s.y, s.c);
      // a glint never touches its streak, so that the streak stays one run whichever image it is in
      if (s.glint !== null && k < 2 && (s.glint < L - 2 || s.glint > R + 3)) l.set(s.glint, s.y, 4);
    }
    return l;
  });
  frames(paths, 0.7, 0, paths.length, " fade");

  /* ── the fisherman's boat, rocking, his line catching the moon, a lantern at the bow; in the left third, clear of the cartouche and the door ── */
  const boat = new Layer(), B0 = 332, BX = 128;
  boat.hline(BX, BX + 28, B0, 3); boat.hline(BX + 1, BX + 27, B0 + 1, 3); boat.hline(BX + 3, BX + 25, B0 + 2, 3); boat.hline(BX + 6, BX + 21, B0 + 3, 3);
  boat.set(BX - 1, B0 - 1, 3); boat.set(BX - 2, B0 - 2, 3); boat.set(BX + 29, B0 - 1, 3);
  boat.rect(BX + 13, B0 - 7, 4, 7, 3); boat.rect(BX + 12, B0 - 3, 6, 3, 3); boat.disc(BX + 14.5, B0 - 9, 1.6, 3);
  boat.hline(BX + 10, BX + 19, B0 - 10, 3); boat.hline(BX + 12, BX + 17, B0 - 11, 3); boat.hline(BX + 14, BX + 15, B0 - 12, 3);
  rim(boat, 3, 4, MX, MY);
  boat.line(BX + 17, B0 - 6, BX + 42, B0 - 24, 3);
  for (let y = B0 - 23; y <= B0 + 1; y += 1) if (y % 2 === 0) boat.set(BX + 43, y, 4);
  for (let k = 0; k < 6; k++) { const y = B0 + 5 + k; if (k % 2) continue; boat.hline(BX + 3 + k + ((k / 2) % 2), BX + 25 - k, y, 3); }
  boat.hline(BX + 12, BX + 17, B0 + 12, 3);
  for (let x = BX - 8; x < BX + 38; x++) if ((x * 7) % 5 < 2) boat.set(x, B0 + 4, 2);
  boat.set(BX + 2, B0 - 4, 6); boat.set(BX + 2, B0 - 3, 6); boat.set(BX + 2, B0 + 6, 6); boat.set(BX + 2, B0 + 8, 6);
  put("bob life", boat);
  // rings where the line meets the water
  const rings = [3, 6].map((r) => { const l = new Layer(); for (let a = 0; a < 6.3; a += 0.25) l.set(BX + 43 + Math.cos(a) * r, B0 + 2 + Math.sin(a) * r * 0.35, r > 4 ? 2 : 4); return l; });
  frames(rings, 0.6, -1, 4, " life");

  /* ── the front: a bank with reeds and cattails, a heron in the shallows, grasses on the right ── */
  const front = new Layer();
  for (let x = 0; x < 120; x++) { const h = Math.round(10 * Math.exp(-(((x) / 70) ** 2)) + 2 * Math.sin(x * 0.2)); for (let y = H - Math.max(0, h); y < H; y++) front.set(x, y, 3); }
  const reed = (x0, h, lean, head, leaf) => {
    let tx = x0, ty = H - 2;
    for (let k = 0; k < h; k++) { const nx = x0 + lean * (k / h) ** 2 * h * 0.3, ny = H - 3 - k; front.line(tx, ty, nx, ny, 3); tx = nx; ty = ny; }
    if (head) { front.rect(Math.round(tx) - 1, Math.round(ty) + 2, 3, 11, 3); for (let k = 0; k < 4; k++) front.set(tx, ty + 1 - k, 3); }
    if (leaf) { const dir = leaf > 0 ? 1 : -1; let px = null, py = null; for (let k = 0; k < Math.abs(leaf); k++) { const t = k / Math.abs(leaf), nx = x0 + dir * k * 0.8 + lean * 2, ny = H - 10 - h * 0.35 - Math.sin(t * Math.PI * 0.9) * h * 0.35 + t * t * 18; if (px !== null) front.line(px, py, nx, ny, 3); px = nx; py = ny; } }
  };
  [[8, 120, 0.25, 1, 0], [14, 96, -0.15, 0, 40], [19, 132, 0.5, 1, 0], [26, 78, 0.9, 0, 0], [5, 88, -0.3, 0, -26], [33, 104, 1.1, 1, 34], [40, 60, 1.6, 0, 0], [46, 70, 1.2, 0, 30], [12, 64, 0.6, 1, 0], [52, 44, 2, 0, 0], [24, 112, 0.2, 0, 50], [60, 36, 1.4, 0, 0]].forEach((a) => reed(...a));
  // a heron, its back lit by the moon, in the shallows every window shows
  const heron = new Layer();
  const hx = 92, hy = 364;
  heron.line(hx, hy, hx - 1, hy + 18, 3); heron.line(hx + 3, hy, hx + 4, hy + 18, 3);
  heron.poly([[hx - 6, hy - 2], [hx + 9, hy - 6], [hx + 12, hy - 2], [hx + 4, hy + 2], [hx - 4, hy + 1]], 3);
  heron.line(hx - 6, hy - 2, hx - 12, hy + 2, 3);
  [[10, -7], [11, -8], [11, -9], [10, -10], [9, -11], [9, -12], [10, -13], [11, -14], [12, -15], [13, -15], [14, -15]].forEach(([dx, dy]) => heron.set(hx + dx, hy + dy, 3));
  heron.rect(hx + 12, hy - 16, 3, 2, 3); heron.line(hx + 15, hy - 15, hx + 22, hy - 13, 3);
  rim(heron, 3, 4, MX, MY);
  for (let x = hx - 8; x < hx + 12; x += 2) front.set(x, hy + 19, 2);
  for (let i = 0; i < 14; i++) { const x0 = 446 + R() * 34, h = 10 + R() * 24, lean = -(0.4 + R()); let px = x0, py = H - 1; for (let k = 0; k < h; k++) { const nx = x0 + lean * (k / h) ** 2 * h * 0.4, ny = H - 1 - k; front.line(px, py, nx, ny, 3); px = nx; py = ny; } }
  const edge = new Layer();
  front.each((x, y, c) => { if (c !== 3 || y > H - 8) return; const sx = x < MX ? 1 : -1; if (!front.get(x + sx, y) && !heron.get(x + sx, y)) edge.set(x + sx, y, front.get(x, y - 1) && front.get(x - sx, y) ? 4 : 2); });
  // fireflies along the reeds and the right bank: a pixel of the window's colour, flashing, behind the front, which stays the last line
  [[40, 318, 2.3], [62, 296, 3.7], [18, 344, 2.9], [416, 306, 3.3], [448, 318, 4.1]].forEach(([x, y, p]) => { const f = new Layer(); f.set(x, y, 6); put("twinkle life", f, `;--sk-period:${sec(p)}`); });
  put("life", heron);   // before the front, which stays the last line
  put("", [front, edge]);
  return `${layers.join("\n")}\n`;
}
