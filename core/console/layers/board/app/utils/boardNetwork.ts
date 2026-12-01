// The network of what a board delivered (ADR 0111), without Vue or Nuxt: where each delivered card sits, the hull of each theme, the links from a
// mother to her daughters and from an origin `card:<n>` to its card, and the mothers that are not delivered, drawn as ghosts. No link is invented: they
// are born only of `parent` and of `asked_from = card:<n>`. The seed is fixed, so the same data draw the same picture.
// Forces: a pull to the anchor of the node's theme (the anchors sit on an ellipse), a repulsion between nodes, a spring along each link, then a few
// passes that push apart what still overlaps. O(n²) per iteration: 320 iterations of 220 nodes are a few tens of milliseconds, computed once per read.
// Beyond about 500 cards a finer layout (a grid of cells for the repulsion) will be needed; that is not handled here. Tested by `pnpm test`.

export interface NetworkCard { id: number; theme: string; parent: number; asked_from: string }
export interface NetworkParent { id: number }
export interface NetworkTheme { theme: string }
export interface Point { x: number; y: number }
export interface NetworkNode extends Point { id: number; theme: string }
export interface NetworkGhost extends Point { id: number }
export interface NetworkLink { kind: "parent" | "origin"; from: number; to: number; x1: number; y1: number; x2: number; y2: number }
export interface NetworkHull { theme: string; count: number; points: Point[]; label: Point }
/** The release axis: the columns asked for, left to right (a release no drawn card is in has none), and each card's release. */
export interface ReleaseAxis { columns: string[]; of: Record<number, string> }
export interface NetworkColumn { release: string; x0: number; x1: number; x: number; count: number }
export interface Network {
  width: number; height: number; radius: number;
  nodes: NetworkNode[]; ghosts: NetworkGhost[]; links: NetworkLink[]; hulls: NetworkHull[]; anchors: Record<string, Point>;
  columns: NetworkColumn[];   // one per release with the axis, none without
}

const WIDTH = 1000;
const HEIGHT = 700;
const RADIUS = 5;
const ITERATIONS = 320;
const COLUMN = 90;   // the width of a release's column, and what each card adds (by the root of their number)
const ROW = 130;     // the height of a theme's band with the release axis
const PAD = 14;   // how far a hull stands from its outermost nodes

function random(seed: number): () => number {   // mulberry32
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The convex hull of some points (Andrew's monotone chain), counter-clockwise. */
function hull(points: Point[]): Point[] {
  const p = [...points].sort((a, b) => a.x - b.x || a.y - b.y);
  if (p.length < 3) return p;
  const cross = (o: Point, a: Point, b: Point) => (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
  const half = (list: Point[]) => {
    const out: Point[] = [];
    for (const q of list) {
      while (out.length >= 2 && cross(out[out.length - 2]!, out[out.length - 1]!, q) <= 0) out.pop();
      out.push(q);
    }
    out.pop();
    return out;
  };
  return [...half(p), ...half([...p].reverse())];
}

const originOf = (asked: string): number => {
  const m = /^card:(\d+)$/.exec(asked);
  return m ? Number(m[1]) : 0;
};

export function layoutNetwork(cards: NetworkCard[], parents: NetworkParent[], themes: NetworkTheme[], { seed = 1, axis }: { seed?: number; axis?: ReleaseAxis } = {}): Network {
  const rnd = random(seed);
  const names = themes.map((t) => t.theme).filter((t) => cards.some((c) => c.theme === t));
  const columns: NetworkColumn[] = [];
  if (axis) {   // the world is as wide as its columns and as high as its bands
    let x = 0;
    for (const release of axis.columns) {
      const count = cards.filter((c) => axis.of[c.id] === release).length;
      if (!count) continue;
      const w = COLUMN + Math.sqrt(count) * 28;
      columns.push({ release, x0: x, x1: x + w, x: x + w / 2, count });
      x += w;
    }
  }
  const W = axis ? Math.max(WIDTH / 2, columns.at(-1)?.x1 ?? 0) : WIDTH;
  const H = axis ? Math.max(HEIGHT / 2, names.length * ROW) : HEIGHT;
  const cx = W / 2, cy = H / 2;
  const anchors: Record<string, Point> = {};
  names.forEach((t, i) => {
    anchors[t] = axis ? { x: cx, y: ROW * (i + 0.5) } : names.length === 1 ? { x: cx, y: cy } : {
      x: cx + Math.cos((2 * Math.PI * i) / names.length - Math.PI / 2) * W * 0.32,
      y: cy + Math.sin((2 * Math.PI * i) / names.length - Math.PI / 2) * H * 0.32,
    };
  });
  const columnOf = new Map(columns.map((c) => [c.release, c]));
  /** Where a card is pulled: its theme's anchor, or with the axis the crossing of its release's column and its theme's band. */
  const anchorOf = (c: NetworkCard): Point => {
    const a = anchors[c.theme] ?? { x: cx, y: cy };
    const col = axis ? columnOf.get(axis.of[c.id] ?? "") : undefined;
    return col ? { x: col.x, y: a.y } : a;
  };

  const delivered = new Map(cards.map((c) => [c.id, c]));
  const known = new Set(parents.map((p) => p.id));
  type Sim = Point & { id: number; theme: string | null; vx: number; vy: number; fixed: boolean };
  const sims: Sim[] = cards.map((c) => {
    const a = anchorOf(c);
    const lone = cards.length === 1;
    return { id: c.id, theme: c.theme, x: lone ? cx : a.x + (rnd() - 0.5) * 60, y: lone ? cy : a.y + (rnd() - 0.5) * 60, vx: 0, vy: 0, fixed: lone };
  });
  const byId = new Map(sims.map((s) => [s.id, s]));
  const cardById = new Map(cards.map((c) => [c.id, c]));

  const ghostIds = [...new Set(cards.map((c) => c.parent).filter((p) => p && !delivered.has(p) && known.has(p)))];
  const ghostSims: Sim[] = ghostIds.map((id) => ({ id, theme: null, x: cx + (rnd() - 0.5) * 60, y: cy + (rnd() - 0.5) * 60, vx: 0, vy: 0, fixed: false }));
  const ghostById = new Map(ghostSims.map((s) => [s.id, s]));
  const find = (id: number) => byId.get(id) ?? ghostById.get(id);

  const edges: { kind: "parent" | "origin"; from: number; to: number }[] = [];
  for (const c of cards) {
    if (c.parent && find(c.parent)) edges.push({ kind: "parent", from: c.parent, to: c.id });
    const o = originOf(c.asked_from);
    if (o && byId.has(o)) edges.push({ kind: "origin", from: o, to: c.id });
  }

  const all = [...sims, ...ghostSims];
  for (let it = 0; it < ITERATIONS; it++) {
    const cooling = 1 - it / ITERATIONS;
    for (const s of all) {
      if (s.fixed) continue;
      let ax: number, ay: number, k: number;
      if (s.theme === null) {   // a ghost stays among its daughters
        const ds = edges.filter((e) => e.from === s.id).map((e) => byId.get(e.to)!);
        ax = ds.reduce((n, d) => n + d.x, 0) / (ds.length || 1) || cx;
        ay = ds.reduce((n, d) => n + d.y, 0) / (ds.length || 1) || cy;
        k = 0.05;
      } else {
        const a = anchorOf(cardById.get(s.id)!);
        ax = a.x; ay = a.y; k = axis ? 0.12 : 0.06;
      }
      s.vx += (ax - s.x) * k;
      s.vy += (ay - s.y) * k;
    }
    for (let i = 0; i < all.length; i++) {
      for (let j = i + 1; j < all.length; j++) {
        const a = all[i]!, b = all[j]!;
        let dx = a.x - b.x, dy = a.y - b.y;
        let d2 = dx * dx + dy * dy;
        if (d2 < 0.01) { dx = rnd() - 0.5; dy = rnd() - 0.5; d2 = dx * dx + dy * dy + 0.01; }
        if (d2 > 3600) continue;
        const f = 30 / d2;
        a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f;
      }
    }
    for (const e of edges) {
      const a = find(e.from)!, b = find(e.to)!;
      const dx = b.x - a.x, dy = b.y - a.y;
      a.vx += dx * 0.01; a.vy += dy * 0.01; b.vx -= dx * 0.01; b.vy -= dy * 0.01;
    }
    for (const s of all) {
      if (s.fixed) continue;
      s.x += s.vx * 0.5 * cooling; s.y += s.vy * 0.5 * cooling;
      s.vx *= 0.5; s.vy *= 0.5;
    }
  }
  const min = RADIUS * 2 + 0.5;   // what still overlaps is pushed apart
  for (let pass = 0; pass < 60; pass++) {
    let moved = false;
    for (let i = 0; i < all.length; i++) {
      for (let j = i + 1; j < all.length; j++) {
        const a = all[i]!, b = all[j]!;
        let dx = a.x - b.x, dy = a.y - b.y;
        let d = Math.hypot(dx, dy);
        if (d >= min) continue;
        if (d < 0.001) { dx = Math.cos(i + j); dy = Math.sin(i + j); d = 1; }
        const push = (min - d) / 2 + 0.01;
        const ux = dx / d, uy = dy / d;
        if (!a.fixed) { a.x += ux * push; a.y += uy * push; }
        if (!b.fixed) { b.x -= ux * push; b.y -= uy * push; }
        moved = true;
      }
    }
    if (!moved) break;
  }

  const nodes = sims.map(({ id, theme, x, y }) => ({ id, theme: theme!, x, y }));
  const ghosts = ghostSims.map(({ id, x, y }) => ({ id, x, y }));
  const links = edges.map((e) => {
    const a = find(e.from)!, b = find(e.to)!;
    return { ...e, x1: a.x, y1: a.y, x2: b.x, y2: b.y };
  });
  const hulls = names.map((theme) => {
    const mine = nodes.filter((n) => n.theme === theme);
    const around = mine.flatMap((n) => Array.from({ length: 8 }, (_, k) => ({ x: n.x + Math.cos((k * Math.PI) / 4) * PAD, y: n.y + Math.sin((k * Math.PI) / 4) * PAD })));
    const points = hull(around);
    return { theme, count: mine.length, points, label: { x: mine.reduce((s, n) => s + n.x, 0) / mine.length, y: Math.min(...points.map((p) => p.y)) - 6 } };
  });
  return { width: W, height: H, radius: RADIUS, nodes, ghosts, links, hulls, anchors, columns };
}
