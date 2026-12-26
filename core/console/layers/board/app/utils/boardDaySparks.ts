// What flies over a day's network and what stays on it (card 671): which balls leave at a minute, the beams and wakes at rest, the
// Director's gesture and the links of a node. Pure, and what stays at a minute depends on the lines up to it alone. DaySky draws it.
import { SPARK_MS } from "../../../../app/utils/motion.ts";
import type { DayExchange, DayNet } from "./boardDay.ts";

/** A ball from `a` to `b`, leaving `delay` ms after the minute is shown; the one of its file that `lands` sends the waves, and its wake waits for it. */
export interface Spark { a: string; b: string; hue: string; r: number; delay: number; dur: number; path: string[]; lands: boolean }
/** A line that stays on the sky: a beam, as wide as its volume, or a wake. */
export interface Link { a: string; b: string; hue: string; alpha: number; width: number }
/** What has flown: the minute shown and the lines already flown in it. */
export interface Sky { day: string; at: string; seen: Record<string, number> }

const MAX = 90;
const VERBS = ["judges", "answers", "says", "opens", "moves", "asks", "edits"];

const isDirector = (net: DayNet, id: string) => !!net.nodes.find((n) => n.id === id)?.director;

/** The legs of an exchange: the first in the colour of who it goes to (rose from a Director), the next in that of its destination; a
 *  skill in its own, on its way to the agent. */
function legs(net: DayNet, e: DayExchange): [string, string, string][] {
  const group = (id: string) => net.nodes.find((n) => n.id === id)?.group ?? id;
  const hue = (id: string) => net.groups.find((g) => g.id === group(id))?.hue ?? "gone";
  return e.path.slice(1).map((b, s) => [e.path[s]!, b, s === 0 && isDirector(net, e.path[0]!) ? "human" : hue(e.kind === "skill" ? e.path[s]! : b)]);
}

/** The wakes at the minute `i`: what it and the two active minutes before left, paler the older. */
export function dayWakes(net: DayNet, i: number): Link[] {
  const found = new Map<string, Link>();
  for (const e of net.exchanges) {
    if (e.i > i) break;
    if (i - e.i > 2) continue;
    for (const [a, b, hue] of legs(net, e)) found.set(`${a}>${b}`, { a, b, hue, alpha: 0.6 * 0.45 ** (i - e.i), width: 1.5 });
  }
  return [...found.values()];
}

/** The beams at rest: one from each agent to each board it wrote on up to the minute `i`, wider with the lines. */
export function dayBeams(net: DayNet, i: number): Link[] {
  const nodes = new Map(net.nodes.map((n) => [n.id, n])), hues = new Map(net.groups.map((g) => [g.id, g.hue]));
  const found = new Map<string, Link & { n: number }>();
  for (const e of net.exchanges) {
    if (e.i > i) break;
    const [a = "", to = ""] = e.path, b = to.startsWith("b:") ? to : nodes.get(to)?.group ?? "";
    if (!a.startsWith("a:") || !b.startsWith("b:")) continue;
    const beam = found.get(`${a}>${b}`) ?? { a, b, hue: nodes.get(a)?.director ? "human" : hues.get(b) ?? "gone", alpha: 0.34, width: 0, n: 0 };
    beam.n += e.n;
    beam.width = Math.min(9, 0.8 + Math.sqrt(beam.n) * 0.4);
    found.set(`${a}>${b}`, beam);
  }
  return [...found.values()];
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
  const fresh = net.exchanges.filter((e) => e.i === i).flatMap((e) => {
    const key = `${e.path.join(">")}|${e.kind}`, n = e.n - (seen[key] ?? 0);
    seen[key] = e.n;
    return n > 0 ? [{ ...e, n }] : [];
  });
  const speed = o.speed ?? 1, dur = SPARK_MS / Math.sqrt(speed * 0.8);
  const span = (720 * (1 + Math.min(2, fresh.reduce((v, e) => v + e.n, 0) / 12))) / speed;
  const sparks: Spark[] = [];
  for (const [k, e] of fresh.entries()) {
    const start = (k / fresh.length) * Math.min(span * 0.75, 1400);
    const copies = Math.min(5, Math.ceil(Math.log2(e.n + 1)));
    for (const [s, [a, b, hue]] of legs(net, e).entries()) {
      for (let c = 0; !o.calm && c < copies && o.flying + sparks.length < MAX; c++) {
        sparks.push({ a, b, hue, r: (o.narrow ? 2.4 : 3.1) + (e.kind === "pr" || e.kind === "delivers" ? 1.6 : 0), delay: start + s * dur * 0.92 + c * 75, dur, path: e.path, lands: c === 0 });
      }
    }
  }
  return { sky: { day: net.day, at, seen }, sparks };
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
