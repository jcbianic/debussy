// The words of a board's quality trend (ADR 0070): the brick measured every figure, this picks the series a person follows week after week
// and words their last value and their gap over the window. A figure no point gives is absent, never 0. Pure.
import type { Schemas } from "~/utils/gateway.gen";

export type BoardQuality = Schemas["QualityTrend"];

// The figures drawn, in the order read: the name the brick gives, what a person calls it and how it is written.
const SERIES = [
  { key: "lines.source", label: "Lignes de source", unit: "" },
  { key: "lines.test", label: "Lignes de test", unit: "" },
  { key: "coverage.total", label: "Couverture", unit: "%" },
  { key: "complexity.python", label: "Complexité Python (au-delà de 10)", unit: "" },
  { key: "complexity.console", label: "Complexité console (au-delà de 10)", unit: "" },
  { key: "debts.lists", label: "Dettes : entrées de liste", unit: "" },
  { key: "debts.escapes", label: "Dettes : échappatoires", unit: "" },
  { key: "concentration.source_top5", label: "Source : part du top 5 % des fichiers", unit: "share" },
] as const;

const MINUS = "−";
const NUMBER = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });
const grouped = (n: number) => NUMBER.format(n).replace(/[\u202f\u00a0]/g, " ").replace("\u2212", MINUS);

function worded(unit: string, n: number): string {
  if (unit === "%") return `${grouped(n)} %`;
  return unit === "share" ? `${Math.round(n * 100)} %` : grouped(n);
}

function gapped(unit: string, n: number): string {
  const sign = n > 0 ? "+" : n < 0 ? MINUS : "";
  const size = Math.abs(n);
  if (unit === "%") return `${sign}${grouped(size)} pt`;
  return `${sign}${unit === "share" ? `${Math.round(size * 100)} pt` : grouped(size)}`;
}

/** The series of the trend, each with its last value, its gap from the first point that has it to the last (« — »: one point alone) and a bar per point. */
export function boardQualitySeries(t: BoardQuality) {
  return SERIES.flatMap((s) => {
    const have = t.points.filter((p) => s.key in p.values);
    if (!have.length) return [];
    const values = have.map((p) => p.values[s.key] as number);
    const last = values[values.length - 1]!;
    const from = String(have[0]!.card);
    return [{
      key: s.key,
      label: s.label,
      last: worded(s.unit, last),
      gap: have.length > 1 ? gapped(s.unit, Math.round((last - values[0]!) * 100) / 100) : "—",
      from: `carte ${from}`,
      to: `carte ${have[have.length - 1]!.card}`,
      bars: have.map((p, i) => ({ key: p.card, label: `carte ${p.card}`, value: values[i]!, text: worded(s.unit, values[i]!) })),
    }];
  });
}

/** The first five hot spots with what weighs each (the cards that touched it × its lines), and the share of the weight they carry together. */
export function boardQualityHot(t: BoardQuality) {
  return {
    spots: t.hot.slice(0, 5).map((h) => ({ path: h.path, weight: `${h.cards} × ${grouped(h.lines)}` })),
    share: t.hot.length ? `${Math.round(t.hot_share * 100)} %` : "",
  };
}
