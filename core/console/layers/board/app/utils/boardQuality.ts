// The words of a board's quality trend (ADR 0072): the brick measured every figure, this picks the series a person follows week after week
// and words their last value and their gap over the window. A figure no point gives is absent, never 0. Pure.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type BoardQuality = Schemas["QualityTrend"];

// The figures drawn, in the order read: the name the brick gives, what a person calls it and how it is written.
const SERIES = [
  { key: "lines.source", label: tk("board.quality.series.linesSource"), unit: "" },
  { key: "lines.test", label: tk("board.quality.series.linesTest"), unit: "" },
  { key: "coverage.total", label: tk("board.quality.series.coverage"), unit: "%" },
  { key: "complexity.python", label: tk("board.quality.series.complexityPython"), unit: "" },
  { key: "complexity.console", label: tk("board.quality.series.complexityConsole"), unit: "" },
  { key: "debts.lists", label: tk("board.quality.series.debtsLists"), unit: "" },
  { key: "debts.escapes", label: tk("board.quality.series.debtsEscapes"), unit: "" },
  { key: "concentration.source_top5", label: tk("board.quality.series.concentration"), unit: "share" },
] as const satisfies readonly { key: string; label: MessageKey; unit: string }[];

// The label of each name the brick tracks; a name added there breaks the typecheck here.
const USUAL = {
  cost: tk("board.usual.name.cost"),
  lead: tk("board.usual.name.lead"),
  stay: tk("board.usual.name.stay"),
  lines: tk("board.usual.name.lines"),
  concentration: tk("board.usual.name.concentration"),
  hotspots: tk("board.usual.name.hotspots"),
  coverage: tk("board.usual.name.coverage"),
  tests: tk("board.usual.name.tests"),
  complexity: tk("board.usual.name.complexity"),
  debts: tk("board.usual.name.debts"),
  structure: tk("board.usual.name.structure"),
} as const satisfies Record<Schemas["UsualView"]["name"], MessageKey>;

const SIDES = { high: tk("board.usual.side.high"), low: tk("board.usual.side.low"), both: tk("board.usual.side.both") } as const satisfies Record<Schemas["UsualView"]["side"], MessageKey>;

const MINUS = "−";
const NUMBERS = { fr: new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }), en: new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 }) };
const grouped = (n: number, { language }: Tongue) => NUMBERS[language].format(n).replace(/[\u202f\u00a0]/g, " ").replace("\u2212", MINUS);

function worded(unit: string, n: number, tongue: Tongue): string {
  const { t } = tongue;
  if (unit === "%") return t("board.percent", { n: grouped(n, tongue) });
  return unit === "share" ? t("board.percent", { n: Math.round(n * 100) }) : grouped(n, tongue);
}

function gapped(unit: string, n: number, tongue: Tongue): string {
  const { t } = tongue;
  const sign = n > 0 ? "+" : n < 0 ? MINUS : "";
  const size = Math.abs(n);
  if (unit === "%") return `${sign}${t("board.quality.points", { n: grouped(size, tongue) })}`;
  return `${sign}${unit === "share" ? t("board.quality.points", { n: Math.round(size * 100) }) : grouped(size, tongue)}`;
}

const BAND_SHARE = 0.25;   // the band keeps this share of the height at least: the values farthest from it rest at the edge until it does

type Band = { low: number | null; high: number | null };

/** The scale of a chart: the envelope of its values and its band, with a margin; while the band holds less than a quarter of it, the value farthest from the band is left out (the chart rests it at the edge). A flat domain is widened by one on each side. */
function scaled(values: readonly number[], band: Band) {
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

/** What a figure is drawn from: its label, its unit and its points oldest first (`counted` false: hollow, of another suite), and the band it carries, if any. */
type Drawn = { key: string; label: string; unit: string; suite: string; points: { card: number; at: string; value: number; counted: boolean }[]; band: Band | null; note: string; range: string };

function chart(d: Drawn, tongue: Tongue) {
  const { t } = tongue;
  const shown = (v: number) => worded(d.unit, v, tongue);
  const edge = d.band ?? { low: null, high: null };
  const { min, max } = scaled(d.points.map((p) => p.value), edge);
  const band = d.band && (d.band.low !== null || d.band.high !== null) ? { low: d.band.low ?? min, high: d.band.high ?? max } : null;
  const values = d.points.map((p) => p.value);
  const last = values[values.length - 1]!;
  const mark = (p: Drawn["points"][number]) => (p.counted ? t("board.quality.point", { card: p.card, value: shown(p.value) }) : t("board.quality.pointUncounted", { card: p.card, value: shown(p.value) }));
  return {
    key: d.key,
    label: d.label,
    last: shown(last),
    gap: values.length > 1 ? gapped(d.unit, Math.round((last - values[0]!) * 100) / 100, tongue) : "—",
    suite: d.suite,
    range: d.range,
    note: d.note,
    unit: d.unit === "%" ? "%" : "",
    from: `#${d.points[0]!.card}`,
    to: `#${d.points[d.points.length - 1]!.card}`,
    start: d.points[0]!.at,
    end: d.points[d.points.length - 1]!.at,
    min,
    max,
    grid: [0, 1, 2, 3, 4].map((i) => min + ((max - min) * i) / 4),
    band,
    series: [{ key: d.key, label: d.label, pieces: [d.points.map((p) => ({ t: Date.parse(p.at), v: p.value, id: p.card, label: mark(p), hollow: !p.counted }))] }],
    rows: d.points.map((p) => ({ card: String(p.card), value: shown(p.value), status: p.counted ? "" : t("board.quality.notCounted") })),
  };
}

/** A chart per series the board follows: each level of the repository, then each tracked figure that has a trend and a point, with its band (the usual range, or the fixed target) or its note « insufficient history (n/8) », its scale, its points and the rows of its table. A board with no measure draws none. */
export function boardQualityCharts(trend: BoardQuality, tongue: Tongue) {
  const { t } = tongue;
  const levels = SERIES.flatMap((s) => {
    const points = trend.points.filter((p) => s.key in p.values).map((p) => ({ card: p.card, at: p.at, value: p.values[s.key] as number, counted: true }));
    return points.length ? [chart({ key: s.key, label: tongue.label(s.label), unit: s.unit, suite: "", points, band: null, note: "", range: "" }, tongue)] : [];
  });
  const figures = trend.usual.flatMap((u) => {
    if (!u.range || !u.points.length) return [];
    const unit = u.name === "coverage" ? "%" : "";
    const n = (v: number) => worded(unit, v, tongue);
    const { low, high, n: seen } = u.range;
    const enough = low !== null || high !== null;
    const both = low !== null && high !== null;
    const words = both ? t("board.usual.between", { low: grouped(low, tongue), high: n(high) }) : low !== null ? t("board.usual.atLeast", { n: n(low) }) : high !== null ? t("board.usual.atMost", { n: n(high) }) : "";
    return [chart({
      key: u.name,
      label: tongue.label(USUAL[u.name]),
      unit,
      suite: u.suite === "fast" ? t("board.quality.suiteFast") : u.suite === "full" ? t("board.quality.suiteFull") : "",
      points: u.points,
      band: enough ? { low, high } : null,
      note: enough ? "" : t("board.quality.insufficient", { n: seen, need: trend.range_min }),
      range: !enough ? "" : seen > 0 ? t("board.quality.range", { range: words, n: seen }) : words,
    }, tongue)];
  });
  return [...levels, ...figures];
}

/** The first five hot spots with what weighs each (the cards that touched it × its lines), and the share of the weight they carry together. */
export function boardQualityHot(trend: BoardQuality, tongue: Tongue) {
  const { t } = tongue;
  return {
    spots: trend.hot.slice(0, 5).map((h) => ({ path: h.path, weight: `${h.cards} × ${grouped(h.lines, tongue)}` })),
    share: trend.hot.length ? t("board.percent", { n: Math.round(trend.hot_share * 100) }) : "",
  };
}

/** The figures the board tracks, each with its label, the side that worries and its targets (« ≥ 80 % », « 80 – 95 % »; "" with none). Only the coverage is a percent. */
export function boardQualityUsual(trend: BoardQuality, tongue: Tongue) {
  const { t } = tongue;
  return trend.usual.map((u) => {
    const unit = u.name === "coverage" ? "%" : "";
    const n = (v: number) => worded(unit, v, tongue);
    const targets =
      u.low !== null && u.high !== null ? t("board.usual.between", { low: grouped(u.low, tongue), high: n(u.high) })
      : u.low !== null ? t("board.usual.atLeast", { n: n(u.low) })
      : u.high !== null ? t("board.usual.atMost", { n: n(u.high) })
      : "";
    return { key: u.name, label: tongue.label(USUAL[u.name]), side: tongue.label(SIDES[u.side]), targets };
  });
}
