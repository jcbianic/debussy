// The usual range of a figure, on the console (ADR 0078, D12; ADR 0104, D1): the one module that scales a series around its band and words
// the range, for the board's trend and for an agent's costs. The range itself is the kernel's (`UsualRange`, the same view everywhere); the
// format of a number stays the caller's (`show`), because the units (%, share) are those of its board. Pure.
import type { Tongue } from "./format.ts";

const BAND_SHARE = 0.25;   // the band keeps this share of the height at least: the values farthest from it rest at the edge until it does

export type Band = { low: number | null; high: number | null };

/** The scale of a chart: the envelope of its values and its band, with a margin; while the band holds less than a quarter of it, the value farthest from the band is left out (the chart rests it at the edge). A flat domain is widened by one on each side. */
export function usualDomain(values: readonly number[], band: Band) {
  const edges = [band.low, band.high].filter((n): n is number => n !== null);
  const both = band.low !== null && band.high !== null && band.high > band.low;
  const away = (v: number) => (band.low !== null && v < band.low ? band.low - v : band.high !== null && v > band.high ? v - band.high : 0);
  const kept = [...values];
  const envelope = () => [Math.min(...kept, ...edges), Math.max(...kept, ...edges)] as const;
  while (both && kept.length > 1) {
    const [lo, hi] = envelope();
    if ((band.high! - band.low!) / (hi - lo) >= BAND_SHARE) break;
    const farthest = kept.reduce((a, b) => (away(b) > away(a) ? b : a));
    if (away(farthest) === 0) break;
    kept.splice(kept.indexOf(farthest), 1);
  }
  let [lo, hi] = envelope();
  if (hi === lo) { lo -= 1; hi += 1; }
  const margin = (hi - lo) * 0.05;
  return { min: lo - margin, max: hi + margin };
}

/** The bounds in words: « a – b », « ≥ a », « ≤ b », "" with neither. `show` writes a number; `bare` is true for the low of « a – b », which carries no unit. */
export function usualBounds(range: Band, show: (n: number, bare: boolean) => string, { t }: Tongue): string {
  const { low, high } = range;
  if (low !== null && high !== null) return t("shell.usual.between", { low: show(low, true), high: show(high, false) });
  if (low !== null) return t("shell.usual.atLeast", { n: show(low, false) });
  if (high !== null) return t("shell.usual.atMost", { n: show(high, false) });
  return "";
}

/** « usual range {bounds} (n {n}) », or the bounds alone when no value was counted. */
export function usualRangeWords(bounds: string, n: number, { t }: Tongue): string {
  return n > 0 ? t("shell.usual.range", { range: bounds, n }) : bounds;
}

/** « insufficient history (n/need) »: how many values there are and how many a range needs. */
export function usualInsufficient(n: number, need: number, { t }: Tongue): string {
  return t("shell.usual.insufficient", { n, need });
}
