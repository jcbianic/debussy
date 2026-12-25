// What flies over a day's network (card 671): which balls leave at a minute, the wakes they leave, the Director's gesture and the
// links of a node. Pure: DaySky draws it.
import { SPARK_MS } from "../../../../app/utils/motion.ts";
import type { DayExchange, DayNet } from "./boardDay.ts";

/** A ball from `a` to `b`, leaving `delay` ms after the minute is shown; the one of its file that `lands` sends the waves and shows the wake. */
export interface Spark { a: string; b: string; hue: string; r: number; delay: number; dur: number; path: string[]; lands: boolean }
export interface Wake { a: string; b: string; hue: string; al: number; wait: boolean }
/** What has been shown: the minute, the lines already flown in it and the wakes that remain. */
export interface Sky { day: string; at: string; seen: Record<string, number>; wakes: Wake[] }

const MAX = 90;
const VERBS = ["judges", "answers", "says", "opens", "moves", "asks", "edits"];

const isDirector = (net: DayNet, id: string) => !!net.nodes.find((n) => n.id === id)?.director;

/** The legs of an exchange: the first in the colour of who it goes to (rose from a Director), the next in that of its destination. */
function legs(net: DayNet, e: DayExchange): [string, string, string][] {
  const group = (id: string) => net.nodes.find((n) => n.id === id)?.group ?? id;
  const hue = (id: string) => net.groups.find((g) => g.id === group(id))?.hue ?? "gone";
  return e.path.slice(1).map((b, s) => [e.path[s]!, b, s === 0 && isDirector(net, e.path[0]!) ? "human" : hue(b)]);
}

/** What the Director does at the minute `i`: one verb, the heaviest first. */
export function dayActing(net: DayNet, i: number): { id: string; act: string } | null {
  const mine = net.exchanges.filter((e) => e.i === i && isDirector(net, e.path[0]!));
  if (!mine.length) return null;
  return { id: mine[0]!.path[0]!, act: VERBS.find((v) => mine.some((e) => e.kind === v)) ?? "acts" };
}

export function dayFire(net: DayNet, i: number, before: Sky | null, o: { flying: number; narrow: boolean; calm: boolean; speed?: number }): { sky: Sky; sparks: Spark[] } {
  const last = before?.day === net.day ? before : null, at = net.minutes[i] ?? "", same = last?.at === at;
  const seen: Record<string, number> = same ? { ...last.seen } : {};
  const wakes = (last?.wakes ?? []).map((w) => ({ ...w, al: same ? w.al : w.al * 0.45, wait: same && w.wait })).filter((w) => w.al >= 0.06);
  const fresh = net.exchanges.filter((e) => e.i === i).flatMap((e) => {
    const key = `${e.path.join(">")}|${e.kind}`, n = e.n - (seen[key] ?? 0);
    seen[key] = e.n;
    return n > 0 ? [{ ...e, n }] : [];
  });
  const speed = o.speed ?? 1, dur = SPARK_MS / Math.sqrt(speed * 0.8);
  const span = (720 * (1 + Math.min(2, fresh.reduce((v, e) => v + e.n, 0) / 12))) / speed;
  const sparks: Spark[] = [], waited = new Set<Wake>();
  for (const [k, e] of fresh.entries()) {
    const start = (k / fresh.length) * Math.min(span * 0.75, 1400);
    const copies = Math.min(5, Math.ceil(Math.log2(e.n + 1)));
    for (const [s, [a, b, hue]] of legs(net, e).entries()) {
      let wake = wakes.find((w) => w.a === a && w.b === b);
      if (!wake) wakes.push((wake = { a, b, hue, al: 0.6, wait: false }));
      else Object.assign(wake, { hue, al: 0.6 });
      if (o.calm) continue;
      for (let c = 0; c < copies && o.flying + sparks.length < MAX; c++) {
        sparks.push({ a, b, hue, r: (o.narrow ? 2.4 : 3.1) + (e.kind === "pr" || e.kind === "delivers" ? 1.6 : 0), delay: start + s * dur * 0.92 + c * 75, dur, path: e.path, lands: c === 0 });
        if (c === 0 && !waited.has(wake)) { wake.wait = true; waited.add(wake); }
      }
    }
  }
  return { sky: { day: net.day, at, seen, wakes }, sparks };
}

/** The legs a node's selection keeps: those of the exchanges it took part in up to `i`; of an agent's, its own alone. */
export function dayLinks(net: DayNet, i: number, id: string): [string, string, string][] {
  const found = new Map<string, [string, string, string]>(), agent = id.startsWith("a:");
  for (const e of net.exchanges) {
    if (e.i > i) break;
    if (!e.path.includes(id)) continue;
    for (const l of legs(net, e)) if (!agent || l[0] === id || l[1] === id) found.set(`${l[0]}>${l[1]}`, l);
  }
  return [...found.values()];
}
