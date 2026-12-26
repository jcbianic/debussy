// Where each node of a day's network stands at a minute, and which names are written (card 671). Pure: a place depends on the lines up
// to that minute and on the box, never on how the reader came there.
import type { DayNet, DayNode } from "./boardDay.ts";

export interface DayBox { width: number; height: number }
export interface DayPoint { x: number; y: number }
/** `pos`: the nodes, the groups (their centre) and `*`, Debussy. `groups`: the radius and the number of nodes of each. `k`: the scale that fits. */
export interface DayPlace { k: number; narrow: boolean; pos: Record<string, DayPoint>; groups: Record<string, { R: number; n: number }> }

const NARROW = 520;
const GOLDEN = Math.PI * (3 - Math.sqrt(5));
const STEP = { c: 17.5, f: 18, r: 27, s: 15, m: 24 };

/** The groups around the centre: boards and tools alternate, each in its slot, so that a birth slips in without swapping the others. */
export function dayGroups(net: DayNet): string[] {
  const [b0, b1, b2, b3, ...rest] = net.groups.filter((g) => g.type === "b").map((g) => g.id);
  return [b0, "r", b2, "f", b1, "m", b3, "s", ...rest].filter((id): id is string => !!id);
}

const layouts = new WeakMap<DayNet, Map<string, DayPlace>>();

export function placeAt(net: DayNet, i: number, box: DayBox): DayPlace {
  const here = net.nodes.filter((n) => n.born <= i), born = net.groups.filter((g) => g.born <= i);
  let memo = layouts.get(net);
  if (!memo) layouts.set(net, (memo = new Map()));
  const key = `${here.length}|${born.length}|${box.width}|${box.height}`;   // the same nodes born, the same drawing
  let place = memo.get(key);
  if (!place) memo.set(key, (place = layout(net, here, new Set(born.map((g) => g.id)), box)));
  return place;
}

function layout(net: DayNet, here: DayNode[], born: ReadonlySet<string>, { width: W, height: H }: DayBox): DayPlace {
  const narrow = W < NARROW, base = narrow ? 0.62 : 1;
  const cx = W / 2, cy = H / 2 + (narrow ? 0 : 4);
  const members = new Map<string, DayNode[]>();
  for (const n of here) members.set(n.group, [...(members.get(n.group) ?? []), n]);
  const agents = members.get("a") ?? [], na = agents.length;
  const need = (na * (narrow ? 31 : 54)) / (2 * Math.PI);
  const ax = Math.max(narrow ? 40 : 66, need), ay = Math.max(narrow ? 44 : 58, need * (narrow ? 1 : 1.1));
  const pad = narrow ? 13 : 27, top = narrow ? 20 : 24, gap = narrow ? 11 : 12, turn0 = narrow ? -Math.PI / 2 : 0;
  const rim = Array.from({ length: 24 }, (_, q) => [(ax + pad) * Math.cos((q * Math.PI) / 12), (ay + pad) * Math.sin((q * Math.PI) / 12)] as const);
  const ids = dayGroups(net).filter((id) => born.has(id));
  const type = (id: string): keyof typeof STEP => (id.startsWith("b:") ? "c" : (id as "f" | "r" | "s" | "m"));
  const step = (id: string, k: number) => STEP[type(id)] * (narrow && id === "r" ? 1.5 : 1) * base * k;
  const open = 0.62 + 0.38 * Math.min(1, here.length / 60);   // the network breathes in the morning and fills later

  // the largest step that holds in the frame
  let best: { circles: { id: string; R: number; x: number; y: number }[]; bad: number; k: number } | undefined;
  for (let k = 1.62; k >= 0.5; k -= 0.04) {
    const circles = ids.map((id) => {
      const n = members.get(id)?.length ?? 0;
      return { id, x: 0, y: 0, R: step(id, k) * Math.sqrt(Math.max(1, n)) * (n > 1 ? 0.93 : 0.55) + (narrow ? 6 : 11) };
    });
    const sum = circles.reduce((v, c) => v + c.R * 2 + gap, 0);
    let s = circles[0] ? -circles[0].R - gap / 2 : 0;
    for (const c of circles) {
      const t = ((s + c.R + gap / 2) / sum) * 2 * Math.PI + turn0;
      s += c.R * 2 + gap;
      c.x = Math.cos(t) * Math.max(ax + pad + c.R, (W / 2 - c.R - 8) * open);
      c.y = Math.sin(t) * Math.max(ay + pad + c.R, (H / 2 - c.R - top) * open);
    }
    let bad = 0;
    for (let pass = 0; pass < 100; pass++) {
      bad = 0;
      for (const [a, p] of circles.entries()) {
        for (const q of circles.slice(a + 1)) {
          const dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 1, over = p.R + q.R + gap - d;
          if (over > 0) { bad = Math.max(bad, over); const m = over / 2 / d; p.x -= dx * m; p.y -= dy * m; q.x += dx * m; q.y += dy * m; }
        }
        let over = 0, ex = 0, ey = 0;
        for (const [x, y] of rim) {
          const dx = p.x - x, dy = p.y - y, d = Math.hypot(dx, dy) || 1, v = Math.hypot(p.x, p.y) < Math.hypot(x, y) ? p.R + d : p.R - d;
          if (v > over) { over = v; ex = dx / d; ey = dy / d; }
        }
        if (over > 0) { bad = Math.max(bad, over); const d = Math.hypot(p.x, p.y) || 1; p.x += ((ex + p.x / d) / 2) * over; p.y += ((ey + p.y / d) / 2) * over; }
        const lx = W / 2 - p.R - 5, ly = H / 2 - p.R - top;
        const kx = Math.max(-lx, Math.min(lx, p.x)), ky = Math.max(-ly, Math.min(ly, p.y));
        bad = Math.max(bad, Math.abs(kx - p.x) + Math.abs(ky - p.y));
        p.x = kx; p.y = ky;
      }
      if (bad < 0.5 || (pass > 30 && bad > 15)) break;
    }
    if (!best || bad < best.bad) best = { circles, bad, k };
    if (bad < 3) break;
  }

  const { circles, k } = best!;
  const pos: DayPlace["pos"] = { "*": { x: cx, y: cy } }, groups: DayPlace["groups"] = {};
  for (const c of circles) {
    const list = members.get(c.id) ?? [];
    pos[c.id] = { x: cx + c.x, y: cy + c.y };
    groups[c.id] = { R: c.R, n: list.length };
    for (const n of list) {
      const r = list.length === 1 ? 0 : step(c.id, k) * Math.sqrt(n.rank + 0.5) * 0.93, t = n.rank * GOLDEN + 0.6;
      pos[n.id] = { x: cx + c.x + r * Math.cos(t), y: cy + c.y + r * Math.sin(t) };
    }
  }
  if (na) {
    // each agent is turned towards its groups, on the lines up to the last birth; the ring then turns as a whole to near them
    const last = Math.max(...here.map((n) => n.born)), towards = new Map<string, [number, number]>();
    for (const e of net.exchanges) {
      if (e.i > last) break;
      const [who = "", to = ""] = e.kind === "skill" ? [e.path[1], e.path[0]] : e.path, group = pos[net.nodes.find((n) => n.id === to)?.group ?? to];
      if (who === "*" || !group) continue;
      const v = towards.get(who) ?? [0, 0], d = Math.hypot(group.x - cx, group.y - cy) || 1;
      towards.set(who, [v[0] + ((group.x - cx) / d) * Math.sqrt(e.n), v[1] + ((group.y - cy) / d) * Math.sqrt(e.n)]);
    }
    const turn = (n: DayNode) => { const v = towards.get(n.id); return v ? Math.atan2(v[1], v[0]) : 0; };
    const ring = [...agents].sort((a, b) => turn(a) - turn(b) || (a.id < b.id ? -1 : 1));
    let sx = 0, sy = 0;
    for (const [j, n] of ring.entries()) { const t = turn(n) - (j * 2 * Math.PI) / na; sx += Math.cos(t); sy += Math.sin(t); }
    const off = Math.atan2(sy, sx);
    for (const [j, n] of ring.entries()) { const t = off + (j * 2 * Math.PI) / na; pos[n.id] = { x: cx + ax * Math.cos(t), y: cy + ay * Math.sin(t) }; }
  }
  return { k, narrow, pos, groups };
}

const SPRING = 1 / 125;

/** One frame of a damped spring that does not overshoot: from `x` at speed `v` towards `target`, `dt` ms on. */
export function springStep(x: number, v: number, target: number, dt: number): [number, number] {
  const d = x - target, z = Math.exp(-SPRING * dt), t = (v + SPRING * d) * dt;
  return [target + (d + t) * z, (v - SPRING * t) * z];
}

/** The radius of an agent's face, and of Debussy's disc. */
export const faceRadius = (narrow: boolean) => (narrow ? 11.5 : 16);
export const coreRadius = (narrow: boolean) => (narrow ? 19 : 26);

/** How large a dot is drawn (a radius of 5 at 1): by the lines it took part in. */
export function dotScale(type: DayNode["type"], n: number, { k, narrow }: Pick<DayPlace, "k" | "narrow">): number {
  const q = Math.min(2.1, 0.72 + Math.sqrt(n || 1) * (type === "c" ? 0.11 : 0.085));
  return q * (narrow ? 0.72 : Math.max(0.86, Math.min(1, k)));
}

type Box4 = [number, number, number, number];

/** The names that find a free place, as offsets from their node or group, the most useful first: groups, repositories, agents, cards.
 *  Four places are tried (below, above, right, left); none on a dot or on another name. `measure` gives the width of a text.
 *  `on` (the node looked at) and `act` (the Director's pill, `w` wide) come first and are always written; then `near` alone is named, if few. */
export function labelsAt(net: DayNet, place: DayPlace, frame: { count: Record<string, number>; lit: ReadonlySet<string> }, { width: W, height: H }: DayBox, measure: (text: string, px: number) => number, at: { on?: string | null; near?: ReadonlySet<string>; act?: { id: string; w: number } | null } = {}): Record<string, DayPoint> {
  const { pos, narrow } = place, { lit, count } = frame;
  const nodes = net.nodes.filter((n) => pos[n.id]);
  const { on: looked, near, act } = at;
  const radius = (n: DayNode) => (n.type === "a" ? faceRadius(narrow) * (act?.id === n.id ? 1.75 : lit.has(n.id) ? 1.12 : 1) : 5 * dotScale(n.type, count[n.id] ?? 1, place) + 0.5);
  const disks = [{ id: "*", type: "a", r: coreRadius(narrow), ...pos["*"]! }, ...nodes.map((n) => ({ id: n.id, type: n.type as string, r: radius(n), ...pos[n.id]! }))];
  const busy = nodes.filter((n) => n.type === "c" && lit.has(n.id)).length;
  const priority = (n: DayNode) => {
    const on = lit.has(n.id);
    if (n.id === looked) return 0;
    if (n.id === act?.id) return 1;
    if (looked) return near?.has(n.id) && near.size < 16 ? 3 : null;
    if (n.type === "a") return on ? 3 : narrow ? null : 5;
    if (n.type === "r") return 4;
    if (n.type === "c") return on && (!narrow || busy <= 8) ? 3.5 : narrow ? null : 7;
    return on ? 4.5 : null;
  };
  const wanted = [
    ...net.groups.filter((g) => place.groups[g.id]).map((g) => ({ id: g.id, p: 2, rank: 0, h: 13, w: measure(g.name, 12.5) + 5 + measure(String(place.groups[g.id]!.n), 12.5), r: place.groups[g.id]!.R, group: true })),
    ...nodes.flatMap((n) => {
      const p = priority(n), px = n.type === "a" ? (narrow ? 11 : 11.5) : 11;
      const say = n.id === act?.id;
      return p === null ? [] : [{ id: n.id, p, rank: n.rank, h: say ? 18 : px, w: say ? act!.w : measure(dayName(n), px), r: radius(n), group: false }];
    }),
  ].sort((a, b) => a.p - b.p || a.rank - b.rank);
  const taken: Box4[] = [], names: Record<string, DayPoint> = {};
  for (const q of wanted) {
    const c = pos[q.id]!;
    let tries: [number, number][];
    if (q.group) {
      const up = c.y <= H / 2 ? -1 : 1, y = q.r + (narrow ? 5 : 8) + q.h / 2 - 6;
      tries = [up, -up].flatMap((v) => [0, -0.45, 0.45, -0.8, 0.8].map((s): [number, number] => [s * q.r, v * y * Math.sqrt(1 - s * s * 0.55)]));
      tries.push([0, up * (y + 9)], [0, -up * (y + 9)]);
    } else {
      const y = q.r + 3 + q.h / 2, z = q.r + 4 + q.w / 2;
      tries = q.p === 7 ? [[0, y]] : [[0, y], [0, -y], [z, 0], [-z, 0]];
      if (q.id === act?.id) for (const m of [1, 1.25]) for (const a of [0.5, -0.5, 0.8, -0.8]) tries.push([z * Math.abs(a) * m, y * a * 1.25 * m], [-z * Math.abs(a) * m, y * a * 1.25 * m]);
    }
    let best: { bad: number; x: number; y: number; box: Box4 } | undefined;
    for (const [dx, dy] of tries) {
      const X = Math.max(q.w / 2 + 4, Math.min(W - q.w / 2 - 4, c.x + dx)), Y = Math.max(q.h / 2 + 3, Math.min(H - q.h / 2 - 3, c.y + dy));
      const box: Box4 = [X - q.w / 2 - 2, X + q.w / 2 + 2, Y - q.h / 2 - 1, Y + q.h / 2 + 1];
      let bad = 0;
      for (const o of taken) if (box[0] < o[1] && box[1] > o[0] && box[2] < o[3] && box[3] > o[2]) bad += 20;
      for (const o of disks) {
        const ex = Math.max(box[0] - o.x, 0, o.x - box[1]), ey = Math.max(box[2] - o.y, 0, o.y - box[3]);
        if (ex * ex + ey * ey < o.r * o.r) bad += o.id === q.id ? (Math.abs(X - c.x - dx) + Math.abs(Y - c.y - dy) > 1 ? 1 : 0) : o.type === "a" ? 3 : 1;
      }
      if (!best || bad < best.bad) best = { bad, x: X - c.x, y: Y - c.y, box };
      if (!bad) break;
    }
    if (!(q.p <= 1 || (q.group ? best!.bad < 20 : best!.bad === 0))) continue;
    taken.push(best!.box);
    names[q.id] = { x: best!.x, y: best!.y };
  }
  return names;
}

/** The word written beside a node: an agent by the last word of its name, a skill without its plugin. */
export const dayName = (n: Pick<DayNode, "type" | "name">) => (n.type === "a" ? n.name.split(" ").at(-1)! : n.type === "s" ? n.name.split(":").at(-1)! : n.name);
