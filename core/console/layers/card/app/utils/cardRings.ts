// Each bubble that has rings (the delegations, and the one on top when it is the owner) gets its four rings once, outside the star, on a circle around it that cuts the star's circle at two invisible anchors, at equal angles strictly between the anchors. The place never depends on which bubble is chosen, so a ring does not jump on a click; the Artefacts ring avoids every shape a label can take.
// `cardRelationsLayout` is the only caller. Label boxes are estimated from geometry, never measured: every constant of that estimate is in `EST`, with a margin of at least 10 %.
import type { CardRingKind } from "./cardRelations.ts";

/** A glyph is `bold` px wide at 12.5px/650, `regular` at 11px, `mono` at 10.5px, `ring` at 12px/650; all include the 10 % margin. `chars` is what a thing that changes live gets reserved, so that nothing moves when it changes. */
export const EST = {
  bold: 7.3, regular: 6.2, mono: 6.9, ring: 7.6, line: 14, pad: 3,
  words: { artifacts: 9, mcp: 3, tools: 6, skills: 6 } as Record<CardRingKind, number>,   // the longest of the two languages
  count: 4,
  mark: 8,
  third: 30,
  summary: 28,
  badge: 12,          // « 12 sessions » (the pill is 6 px a character and 24 more)
  badgeLong: 26,
  second: 22,
};
export const textWidth = (chars: number, glyph: number) => chars * glyph;

export const trayColumn = (compact: boolean) => (compact ? { x: -285, w: 210 } : { x: -505, w: 240 });

export const RM = 16;
const GAP = 3;
const rad = (d: number) => (d * Math.PI) / 180, deg = (r: number) => (r * 180) / Math.PI;

export interface Box { x: number; y: number; w: number; h: number }
export type Obstacle = ({ t: "c"; x: number; y: number; r: number } | ({ t: "r" } & Box) | { t: "s"; x1: number; y1: number; x2: number; y2: number; w: number }) & { who?: string; label?: boolean };
export type Anchor = "start" | "middle" | "end";
export interface Placed { dx: number; dy: number; anchor: Anchor; box: Box }
export interface RingSubject {
  key: string; x: number; y: number; r: number;
  full: Box | null;
  short: Box | null;
}
export interface RingSpot { kind: CardRingKind; x: number; y: number; label: Placed }
export interface RingsPlaced {
  sets: Record<string, RingSpot[]>;
  inside: Record<string, { box: Box; anchor: Anchor } | null>;
  extent: Box | null;
}

const KINDS: CardRingKind[] = ["artifacts", "mcp", "tools", "skills"];
const EXTRAS = Array.from({ length: 31 }, (_, i) => 18 + 4 * i);   // the circle's radius is the bubble's + 18 … + 138
// the order of the rings along the arc: the centre's or its reverse, Artefacts keeping its place or slipping between two others, then any other (a preference, not a rule)
const perms = <T,>(a: T[]): T[][] => (a.length < 2 ? [a] : a.flatMap((x, i) => perms([...a.slice(0, i), ...a.slice(i + 1)]).map((p) => [x, ...p])));
const nice = (p: CardRingKind[]) => { const rest = KINDS.filter((k) => k !== "artifacts"), others = p.filter((k) => k !== "artifacts"); return others.join() === rest.join() || others.join() === rest.slice().reverse().join(); };
const ORDERS: CardRingKind[][] = [...perms(KINDS).filter(nice), ...perms(KINDS).filter((p) => !nice(p))];
const OPTS = [0, 22.5, -22.5, 45, -45, 67.5, -67.5, 90, -90, 112.5, -112.5, 135, -135, 157.5, -157.5, 180].flatMap((turn) => [{ turn, gap: 6 }, { turn, gap: 16 }]);

// `Math.hypot` is dear, and never under either side: a side too long says it alone.
const near = (dx: number, dy: number, reach: number) => dx < reach && dy < reach && Math.hypot(dx, dy) < reach;
const cc = (a: { x: number; y: number }, b: { x: number; y: number }, ra: number, rb: number) => near(Math.abs(a.x - b.x), Math.abs(a.y - b.y), ra + rb + GAP);
const cr = (c: { x: number; y: number }, r: Box, rc: number) => near(Math.max(r.x - c.x, 0, c.x - (r.x + r.w)), Math.max(r.y - c.y, 0, c.y - (r.y + r.h)), rc + GAP);
const rr = (a: Box, b: Box) => a.x < b.x + b.w + GAP && b.x < a.x + a.w + GAP && a.y < b.y + b.h + GAP && b.y < a.y + a.h + GAP;
/** Liang–Barsky. */
const rs = (r: Box, s: { x1: number; y1: number; x2: number; y2: number; w: number }) => {
  const e = s.w / 2 + 1, x0 = r.x - e, x1 = r.x + r.w + e, y0 = r.y - e, y1 = r.y + r.h + e, dx = s.x2 - s.x1, dy = s.y2 - s.y1;
  let t0 = 0, t1 = 1;
  for (const [p, q] of [[-dx, s.x1 - x0], [dx, x1 - s.x1], [-dy, s.y1 - y0], [dy, y1 - s.y1]] as const) {
    if (p === 0) { if (q < 0) return false; continue; }
    const t = q / p;
    if (p < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
  }
  return true;
};
const segDist = (p: { x: number; y: number }, s: { x1: number; y1: number; x2: number; y2: number }) => {
  const vx = s.x2 - s.x1, vy = s.y2 - s.y1, t = Math.max(0, Math.min(1, ((p.x - s.x1) * vx + (p.y - s.y1) * vy) / (vx * vx + vy * vy || 1)));
  return Math.hypot(p.x - (s.x1 + t * vx), p.y - (s.y1 + t * vy));
};

interface Spotted extends RingSpot { a: number }
const ringBox = (m: { x: number; y: number }): Box => ({ x: m.x - RM, y: m.y - RM, w: 2 * RM, h: 2 * RM });

/** How many things a ring touches; `soft` is a link crossed: it may cross one. A ring with no label yet (`label: null`) is judged on its disc alone. */
function clash(m: { x: number; y: number; label: Placed | null }, obstacles: Obstacle[], others: { x: number; y: number; label: Placed | null }[]) {
  const lab = m.label?.box;
  let hard = lab && cr(m, lab, RM) ? 1 : 0, soft = 0;
  for (const o of obstacles) {
    if (o.t === "c") { if (cc(m, o, RM, o.r) || (lab && cr(o, lab, o.r))) hard++; }
    else if (o.t === "r") { if (cr(m, o, RM) || (lab && rr(lab, o))) hard++; }
    else if (segDist(m, o) < RM + o.w / 2 + 1 || (lab && rs(lab, o))) soft++;
  }
  for (const b of others) {
    const box = b.label?.box;
    if (cc(m, b, RM, RM) || (lab && cr(b, lab, RM)) || (box && cr(m, box, RM)) || (lab && box && rr(lab, box))) hard++;
  }
  return { hard, soft };
}

const cost = (c: { hard: number; soft: number }) => c.hard * 1000 + c.soft * 100;

function labelAt(m: { x: number; y: number; a: number }, w: number, opt: number): Placed {
  const o = OPTS[opt]!, a = m.a + o.turn, gap = RM + o.gap, h = EST.line, c = Math.cos(rad(a)), s = Math.sin(rad(a)), px = m.x + gap * c, py = m.y + gap * s;
  if (c > 0.38) return { dx: px - m.x, dy: py + 4 - m.y, anchor: "start", box: { x: px, y: py - 8, w, h } };
  if (c < -0.38) return { dx: px - m.x, dy: py + 4 - m.y, anchor: "end", box: { x: px - w, y: py - 8, w, h } };
  return s < 0
    ? { dx: px - m.x, dy: py - 3 - m.y, anchor: "middle", box: { x: px - w / 2, y: py - h, w, h } }
    : { dx: px - m.x, dy: py + 11 - m.y, anchor: "middle", box: { x: px - w / 2, y: py, w, h } };
}
const ringWidth = (kind: CardRingKind, compact = false) => (compact ? textWidth(EST.count + 2, EST.ring) : textWidth(EST.words[kind] + EST.count, EST.ring));
// compact: the circle's radius is the bubble's + one of these, and two rings of a bubble are a chord of 38 px apart at least, found by 3° steps
const EXTRAS_COMPACT = [26, 34, 44, 56, 70, 86, 104], CHORD = 38, TURN = 3;

/** The first place, turning from the side opposite to the star's outside, that touches no disc, box or link; the least bad if none. */
function movedLabel(q: RingSubject, size: { w: number; h: number }, obstacles: Obstacle[], R: number): { box: Box; anchor: Anchor } {
  const theta = deg(Math.atan2(q.y, q.x)), lim = R - GAP;
  const place = (turn: number, dist: number) => {
    const u = rad(theta + 180 + turn), c = Math.cos(u), s = Math.sin(u), px = q.x + (q.r + dist) * c, py = q.y + (q.r + dist) * s;
    const box = { x: c < -0.3 ? px - size.w : c > 0.3 ? px : px - size.w / 2, y: s > 0.3 ? py : s < -0.3 ? py - size.h : py - size.h / 2, w: size.w, h: size.h };
    return { box, anchor: (c < -0.3 ? "end" : c > 0.3 ? "start" : "middle") as Anchor };
  };
  const bad = (b: Box) => {
    const inside = [[b.x, b.y], [b.x + b.w, b.y], [b.x, b.y + b.h], [b.x + b.w, b.y + b.h]].every(([x, y]) => Math.hypot(x!, y!) < lim);
    return obstacles.reduce((n, o) => n + (o.t === "c" ? (cr(o, b, o.r) ? 10 : 0) : o.t === "r" ? (rr(b, o) ? 10 : 0) : rs(b, o) ? 1 : 0), inside ? 0 : 100);
  };
  let best: { v: number; p: ReturnType<typeof place> } | null = null;
  for (const dist of [10, 22, 36]) for (const turn of [60, -60, 75, -75, 90, -90, 45, -45, 105, -105, 30, -30, 120, -120, 0]) {
    const p = place(turn, dist), v = bad(p.box);
    if (!best || v < best.v) best = { v, p };
    if (!v) return p;
  }
  return best!.p;
}

/** Each at the free angle nearest the axis (the star's outside); the arc may jump over what is in the way. Artefacts first, one notch and a half before the axis, then the others. Null when a ring finds no place on this circle. */
function nearAxis(q: RingSubject, d: number, theta: number, forArtifacts: Obstacle[], forInstruments: Obstacle[], placed: RingSpot[]): Spotted[] | null {
  const notch = deg(2 * Math.asin(Math.min(1, CHORD / 2 / d))), home = Math.hypot(q.x, q.y), got: Spotted[] = [];
  const at = (a: number) => ({ a, x: q.x + d * Math.cos(rad(a)), y: q.y + d * Math.sin(rad(a)) });
  const turns = Array.from({ length: 360 / TURN }, (_, i) => -180 + i * TURN);
  for (const kind of KINDS) {
    const aim = kind === "artifacts" ? theta - 1.5 * notch : theta, obs = kind === "artifacts" ? forArtifacts : forInstruments;
    const free = turns.map((t) => at(theta + t)).filter((m) => Math.hypot(m.x, m.y) > home + 1)
      .sort((a, b) => Math.abs(angleGap(a.a, aim)) - Math.abs(angleGap(b.a, aim)));
    const hit = free.find((m) => got.every((o) => Math.hypot(o.x - m.x, o.y - m.y) >= CHORD)
      && !placed.some((o) => cc(m, o, RM, RM)) && !clash({ ...m, label: null }, obs, []).hard);
    if (!hit) return null;
    got.push({ kind, ...hit, label: null as never });
  }
  return got;
}
const angleGap = (a: number, b: number) => ((((a - b) % 360) + 540) % 360) - 180;

export function placeRings(R: number, subjects: RingSubject[], sizes: Record<string, { w: number; h: number } | undefined>, fixed: Obstacle[], column: Box, compact = false): RingsPlaced {
  const wall: Obstacle[] = [...fixed, { t: "r", ...column }];
  const boxes = (pick: (s: RingSubject) => Box | null, except = ""): Obstacle[] => subjects.flatMap((s) => { const b = s.key === except ? null : pick(s); return b ? [{ t: "r" as const, ...b, who: s.key, label: true }] : []; });
  // a bubble's label moved inside: read from the scene with the other labels as they are when it is chosen
  const inside: RingsPlaced["inside"] = {};
  for (const s of subjects) {
    const size = sizes[s.key];
    inside[s.key] = size && !compact ? movedLabel(s, size, [...wall, ...boxes((o) => o.short, s.key)], R) : null;
  }
  const moved = (except = ""): Obstacle[] => subjects.flatMap((s) => { const b = inside[s.key]?.box; return b && s.key !== except ? [{ t: "r" as const, ...b, who: s.key, label: true }] : []; });
  // the Artefacts ring shows with nobody chosen as with somebody: it avoids every shape a label takes
  const forArtifacts = [...wall, ...boxes((s) => s.full), ...boxes((s) => s.short), ...moved()];
  const many = subjects.length > 6, extras = compact ? EXTRAS_COMPACT : many ? EXTRAS.filter((_, i) => i % 3 === 0) : EXTRAS;
  const byAngle = subjects.slice().sort((a, b) => Math.atan2(a.y, a.x) - Math.atan2(b.y, b.x));
  let pick: { unclean: number; sets: Record<string, RingSpot[]> } | null = null;
  for (const order of many ? [byAngle] : [byAngle, byAngle.slice().reverse()]) {
    const sets: Record<string, RingSpot[]> = {};
    const dirty = new Set<string>();
    // compact: any bubble may be the chosen one, so each set is placed again against the others' as they stand (a first sweep has only the earlier ones)
    for (const q of compact ? [...order, ...order, ...order] : order) {
      const placed = Object.entries(sets).filter(([k]) => k !== q.key).flatMap(([, v]) => v);

      // the chosen one's instruments: the others' labels are names, its own label is inside
      const forInstruments = [...wall, ...boxes((s) => s.short, q.key), ...moved().filter((o) => o.who === q.key), ...(compact ? boxes((s) => s.full).filter((o) => o.who === q.key) : [])];
      const theta = deg(Math.atan2(q.y, q.x));
      // Only the chosen bubble's instruments are ever drawn, with every Artefacts: an instrument avoids the Artefacts of the others, never their instruments
      const artifacts = placed.filter((m) => m.kind === "artifacts"), against = (kind: CardRingKind) => (kind === "artifacts" ? placed : artifacts);
      const discs: Record<string, ReturnType<typeof clash>> = {};   // a circle's four places are the same in every order: a disc is judged once at each, as the Artefacts' and as an instrument's
      let best: { v: number; clean: boolean; cand: RingSpot[] } | null = null;
      // From the nearest circle to the widest, each a little dearer (`extra / 100`): no place after a clean one beats it, and one whose discs alone cost as much as the best is dropped before its labels are tried.
      for (const extra of extras) for (const seq of best?.clean ? [] : compact ? [KINDS] : ORDERS) {
        const d = q.r + extra;
        let bare: Spotted[] | null;
        if (compact) bare = nearAxis(q, d, theta, forArtifacts, forInstruments, placed);
        else {
          const beta = deg(Math.acos(Math.max(-1, -d / (2 * R)))), step = (2 * beta) / (KINDS.length + 1), a0 = theta - beta;
          bare = seq.map((kind, i): Spotted => {
            const a = a0 + (i + 1) * step;
            return { kind, a, x: q.x + d * Math.cos(rad(a)), y: q.y + d * Math.sin(rad(a)), label: null as never };
          });
        }
        if (!bare) { if (!best) best = { v: 1e9, clean: false, cand: [] }; continue; }
        const rings = bare.map((m) => ({ ...m, obs: m.kind === "artifacts" ? forArtifacts : forInstruments }));
        const body = rings.map((m, i) => (discs[`${extra} ${i} ${m.kind === "artifacts"}`] ??= clash(m, m.obs, [...against(m.kind), ...rings.filter((x) => x !== m)])));
        let done: Spotted[] = [], v: number = body.reduce((n, c) => n + (c.hard ? cost(c) : 0), 0);
        if (best && v + extra / 100 >= best.v) continue;
        // Labels: when no ring touches anything by itself, the first way to give each one a place that touches nothing (a ring that takes a place another needs gives it back); else each takes its best one, and the group is counted dirty.
        if (!v) {
          let budget = 400;
          const dfs = (i: number, got: Spotted[]): Spotted[] | null => {
            if (i === rings.length) return got;
            const m = rings[i]!, others = [...against(m.kind), ...got, ...rings.slice(i + 1)];
            for (let opt = 0; opt < OPTS.length && budget > 0; opt++) {
              const t = { ...m, label: labelAt(m, ringWidth(m.kind, compact), opt) };
              budget--;
              if (cost(clash(t, m.obs, others))) continue;
              const rest = dfs(i + 1, [...got, t]);
              if (rest) return rest;
            }
            return null;
          };
          done = dfs(0, []) ?? [];
        }
        if (!done.length) {
          for (const [i, m] of rings.entries()) {
            const others = [...against(m.kind), ...done, ...rings.slice(i + 1)];
            let b = body[i]!.hard ? { v: 0, t: { ...m, label: labelAt(m, ringWidth(m.kind, compact), 0) } } : null;   // its cost is counted above
            for (let opt = 0; b?.v !== 0 && opt < OPTS.length; opt++) {
              const t = { ...m, label: labelAt(m, ringWidth(m.kind, compact), opt) }, sc = cost(clash(t, m.obs, others));
              if (!b || sc < b.v) b = { v: sc, t };
            }
            done.push(b!.t);
            v += b!.v;
          }
        }
        if (!best || v + extra / 100 < best.v) best = { v: v + extra / 100, clean: !v, cand: done };
        if (!v) break;
      }
      if (best!.clean) dirty.delete(q.key); else dirty.add(q.key);
      sets[q.key] = best!.cand.map(({ kind, x, y, label }) => ({ kind, x, y, label }));
    }
    const unclean = dirty.size;
    if (!pick || unclean < pick.unclean) pick = { unclean, sets };
    if (!unclean) break;
  }
  const sets = pick?.sets ?? {};
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const grow = (b: Box) => { x0 = Math.min(x0, b.x - 4); y0 = Math.min(y0, b.y - 4); x1 = Math.max(x1, b.x + b.w + 4); y1 = Math.max(y1, b.y + b.h + 4); };
  for (const m of Object.values(sets).flat()) { grow(ringBox(m)); grow(m.label.box); }
  for (const m of Object.values(inside)) if (m) grow(m.box);
  return { sets, inside, extent: Number.isFinite(x0) ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } : null };
}
