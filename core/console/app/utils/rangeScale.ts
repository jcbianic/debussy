// The geometry of a value on its range, shared by whoever draws one (a card's reading track, a type's cloud of points, a board's trend): where a
// value sits in %, how wide the band is, and whether a value was pinned to the scale's edge. Geometry alone: whether a value is in range, and on
// which side it is out, come from the brick, never from this file.

export type Range = { low: number | null; high: number | null };
export type Place = { pct: number; pinned: boolean };

/** Least width of a band, in %: a range with no width (a MAD of 0) is still seen. */
const MIN_BAND = 2;

/** The scale of a `range` over the `values` drawn on it. With bounds, the scale is the band and one band's width on each side (a bound alone, a fixed
 * target, starts at 0), and a value beyond is pinned to the edge. Without, it runs from the lowest value to the highest. */
export function rangeScale(range: Range, values: readonly number[]) {
  const { low, high } = range;
  const bounded = low !== null || high !== null;
  let from: number;
  let to: number;
  if (bounded) {
    const a = low ?? 0;
    const b = high ?? low!;
    const span = Math.abs(b - a) || Math.abs(b) * 0.1 || 1;
    from = low === null ? 0 : a - span;
    to = b + span;
  } else {
    from = values.length ? Math.min(...values) : 0;
    to = values.length ? Math.max(...values) : 0;
  }
  const pct = (v: number) => (to === from ? 50 : ((v - from) / (to - from)) * 100);
  const place = (v: number): Place => {
    const p = pct(v);
    return p < 0 ? { pct: 0, pinned: true } : p > 100 ? { pct: 100, pinned: true } : { pct: p, pinned: false };
  };
  if (!bounded) return { band: null, place };
  const start = low === null ? from : low;
  const end = high === null ? to : high;
  const left = Math.max(0, pct(start));
  const width = Math.max(MIN_BAND, Math.min(100, pct(end)) - left);
  return { band: { left: Math.min(left, 100 - width), width }, place };
}
