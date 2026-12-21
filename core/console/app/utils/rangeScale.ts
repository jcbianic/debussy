
export type Range = { low: number | null; high: number | null };
export type Place = { pct: number };

const MIN_BAND = 2;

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
    return { pct: Math.min(100, Math.max(0, p)) };
  };
  if (!bounded) return { band: null, place };
  const start = low === null ? from : low;
  const end = high === null ? to : high;
  const left = Math.max(0, pct(start));
  const width = Math.max(MIN_BAND, Math.min(100, pct(end)) - left);
  return { band: { left: Math.min(left, 100 - width), width }, place };
}
