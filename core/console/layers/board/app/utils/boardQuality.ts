// The words of a board's quality trend (ADR 0070): the brick measured every figure, this picks the series a person follows week after week
// and words their last value and their gap over the window. A figure no point gives is absent, never 0. Pure.
import type { Schemas } from "~/utils/gateway.gen";
import { FRENCH, type Tongue } from "../../../../app/utils/format.ts";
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

/** The series of the trend, each with its last value, its gap from the first point that has it to the last (« — »: one point alone) and a bar per point. */
export function boardQualitySeries(trend: BoardQuality, tongue: Tongue = FRENCH) {
  const { t } = tongue;
  return SERIES.flatMap((s) => {
    const have = trend.points.filter((p) => s.key in p.values);
    if (!have.length) return [];
    const values = have.map((p) => p.values[s.key] as number);
    const last = values[values.length - 1]!;
    const from = String(have[0]!.card);
    return [{
      key: s.key,
      label: tongue.label(s.label),
      last: worded(s.unit, last, tongue),
      gap: have.length > 1 ? gapped(s.unit, Math.round((last - values[0]!) * 100) / 100, tongue) : "—",
      from: t("board.quality.card", { n: from }),
      to: t("board.quality.card", { n: have[have.length - 1]!.card }),
      bars: have.map((p, i) => ({ key: p.card, label: t("board.quality.card", { n: p.card }), value: values[i]!, text: worded(s.unit, values[i]!, tongue) })),
    }];
  });
}

/** The first five hot spots with what weighs each (the cards that touched it × its lines), and the share of the weight they carry together. */
export function boardQualityHot(trend: BoardQuality, tongue: Tongue = FRENCH) {
  const { t } = tongue;
  return {
    spots: trend.hot.slice(0, 5).map((h) => ({ path: h.path, weight: `${h.cards} × ${grouped(h.lines, tongue)}` })),
    share: trend.hot.length ? t("board.percent", { n: Math.round(trend.hot_share * 100) }) : "",
  };
}
