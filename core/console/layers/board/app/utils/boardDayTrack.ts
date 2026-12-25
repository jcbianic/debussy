// The timeline of a day's replay (card 671): one bar an active minute, its marks and the reader's hours. Pure.
import { isDayCall, type DayNet } from "./boardDay.ts";

export interface DayBar { x: number; h: number; of: number; pr: boolean; director: boolean }

const height = (n: number) => (n ? 3 + Math.min(1, Math.sqrt(n / 71)) * 29 : 0);

/** `hour` writes an instant as the reader's `HH:MM`; `of` is the share of the node `selected`. */
export function dayTrack(net: DayNet, width: number, hour: (at: string) => string, selected: string | null) {
  const last = net.minutes.length - 1;
  const x = (i: number) => (last > 0 ? (i / last) * (width - 2) + 1 : width / 2);
  const directors = new Set(net.nodes.filter((n) => n.director).map((n) => n.id));
  const all = net.minutes.map(() => ({ n: 0, of: 0, pr: false, director: false }));
  for (const e of net.exchanges) {
    const m = all[e.i]!;
    const call = isDayCall(e);   // calls are no lines: a bar keeps to the journal
    if (!call) m.n += e.n;
    if (selected && e.path.includes(selected) && (!call || /^[sm]:/.test(selected))) m.of += e.n;
    m.pr ||= e.kind === "pr";
    m.director ||= directors.has(e.path[0]!);
  }
  const bars: DayBar[] = all.map((m, i) => ({ x: x(i), h: height(m.n), of: height(m.of), pr: m.pr, director: m.director }));
  const hours: { x: number; h: number }[] = [];
  let before = "";
  for (const [i, minute] of net.minutes.entries()) {
    const h = hour(`${net.day}T${minute}:00Z`).slice(0, 2);
    if (h === before) continue;
    before = h;
    if (x(i) - (hours.at(-1)?.x ?? -99) > 30 && x(i) < width - 24) hours.push({ x: x(i), h: Number(h) });
  }
  return { bars, hours, x, width: Math.max(1, Math.min(6, width / net.minutes.length - 0.6)) };
}
