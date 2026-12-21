// The threads of the Formatted view sit in the sheet's right margin (CSS decides when: `position: absolute`, from 940 px of sheet) and follow the reading; this is the arithmetic, `trackCardMarginNotes` reads and writes the DOM. The threads that fit neither the band nor the docked edges are hidden.
import { cardUnitAt, type CardUnit } from "./cardText.ts";

/** Level with its block (`wants`), or under the note before it (`heights`) and the gap, whichever is lower. */
export function cardMarginStack(wants: readonly number[], heights: readonly number[], gap: number): number[] {
  const tops: number[] = [];
  wants.forEach((want, i) => tops.push(i ? Math.max(want, tops[i - 1]! + heights[i - 1]! + gap) : want));
  return tops;
}

export type MarginFil = { key: number; at: number; last: number; line: number; end: number };

export function cardMarginFils(units: readonly CardUnit[], byUnit: ReadonlyMap<number, readonly { line: number; end_line?: number | null }[]>): MarginFil[] {
  const out: MarginFil[] = [];
  for (const [key, notes] of byUnit) {
    if (!notes.length) continue;
    const line = Math.min(...notes.map((n) => n.line));
    const end = Math.max(...notes.map((n) => n.end_line || n.line));
    out.push({ key, at: units[cardUnitAt(units, line)]?.from ?? key, last: units[cardUnitAt(units, end)]?.from ?? key, line, end });
  }
  return out.sort((a, b) => a.line - b.line || a.key - b.key);
}

/** `keep` for one that is no thread (the field), never docked. */
export type MarginItem = { top: number; bottom: number; height: number; keep?: boolean };
export type MarginSlot = { top: number; dock?: "up" | "down"; hidden: boolean; rank: number };
export type MarginRules = { bar: number; row: number; gap: number; max: number; current?: number };

export function cardMarginCurrent(ats: readonly number[], line: number): number {
  let k = -1;
  ats.forEach((at, i) => { if (at <= line) k = i; });
  return k;
}

/** A passage wholly above the band is docked ↑ (the `max` nearest shown, the others hidden), one wholly below is docked ↓ likewise; those on the band are level with their passage, never above the head of the band and pushed under the one before. A thread that does not fit above the ↓ lines goes down with them, and so do those after it. */
export function cardMarginLayout(items: readonly MarginItem[], band: { top: number; bottom: number }, rules: MarginRules): MarginSlot[] {
  const { bar, row, gap, max } = rules;
  const cur = rules.current ?? -1;
  const head = band.top + (bar ? bar + gap : 0);
  const slots: MarginSlot[] = [];
  let n = 0;
  items.forEach((it) => slots.push({ top: it.top, hidden: false, rank: it.keep ? 0 : ++n }));
  const ups: number[] = [], coming: number[] = [], seen: number[] = [];
  items.forEach((it, i) => {
    if (it.keep || i === cur) seen.push(i);
    else if (it.bottom <= band.top) ups.push(i);
    else if (it.top >= band.bottom) coming.push(i);
    else seen.push(i);
  });
  const early = seen.filter((i) => !items[i]!.keep && i < cur);   // those on the band before the current: they go up when it has no room
  for (let lead = 0; lead <= early.length; lead++) {
    const gone = early.slice(0, lead);
    const here = seen.filter((i) => !gone.includes(i));
    const above = [...ups, ...gone];
    const shownUps = above.slice(-max);
    above.forEach((i) => { slots[i]!.dock = "up"; slots[i]!.hidden = !shownUps.includes(i); });
    shownUps.forEach((i, j) => { slots[i]!.top = head + j * (row + gap); });
    const start = shownUps.length ? head + shownUps.length * (row + gap) : head;
    const floor = here.includes(cur) ? here.indexOf(cur) + 1 : 0;
    let placed = false;
    for (let cut = here.length; cut >= floor; cut--) {
      const fall = here.slice(cut).filter((i) => !items[i]!.keep);
      const downs = [...fall, ...coming];
      const shown = downs.slice(0, max);
      const base = band.bottom - shown.length * row - Math.max(0, shown.length - 1) * gap;
      const limit = shown.length ? base - gap : band.bottom;
      let at = start, fits = true;
      const tops = new Map<number, number>();
      here.forEach((i, k) => {
        const it = items[i]!;
        if (k >= cut && !it.keep) return;
        const top = Math.max(it.top, at);
        tops.set(i, top);
        at = top + it.height + gap;
        if (k < cut && !it.keep && top + it.height > limit) fits = false;
      });
      if (!fits && cut > floor) continue;
      if (!fits && lead < early.length) break;   // not even the current fits: one more goes up
      tops.forEach((top, i) => { slots[i]!.top = top; });
      downs.forEach((i) => { slots[i]!.dock = "down"; slots[i]!.hidden = !shown.includes(i); });
      shown.forEach((i, j) => { slots[i]!.top = base + j * (row + gap); });
      placed = true;
      break;
    }
    if (placed) break;
  }
  return slots;
}
