// The brick says the state (`over`, `out`, the range it holds); this words it and compares nothing.
import { lasting, usd, type Tongue } from "../../../../app/utils/format.ts";
import type { CardDetail } from "./cards.ts";
import type { ReadingState } from "./cardMeasure.ts";
import { rangeScale } from "../../../../app/utils/rangeScale.ts";

export type FigureReading = { key: string; label: string; icon?: string; reads?: string; figure: string; state: ReadingState; stateWord: string; out: boolean; outWord: string; bounds: string; aria: string; value: number | null; low: number | null; high: number | null };

export function cardFigureTargets(targets: readonly CardDetail["targets"][number][], tongue: Tongue): FigureReading[] {
  const { t } = tongue;
  return targets.map((g) => {
    const say = (n: number) => (g.measure === "cost" ? usd(n, tongue) : lasting(n, tongue));
    const name = g.measure === "cost" ? t("card.targets.cost") : g.measure === "lead" ? t("card.targets.lead") : t("card.targets.stay", { state: g.state_label || g.state });
    const bounds = `${t("card.measure.target")} ≤ ${say(g.target)}`;
    const outWord = g.over ? `${t("card.measure.out")}, +${say(g.delta)}` : "";
    const figure = say(g.value);
    return {
      key: `${g.measure}:${g.state}`, label: name, figure, state: g.over ? "out" : "in", stateWord: g.over ? "" : t("card.targets.within"), out: g.over, outWord, bounds,
      value: g.value, low: g.low, high: g.high,
      aria: g.over ? `${name} : ${figure} ; ${bounds}, ${outWord}` : `${name} : ${figure} ; ${bounds}, ${t("card.targets.within")}`,
    };
  });
}

/** `attention` only when one is out; `unranged` says the tracked figures with no range yet and the fewest values behind one. */
export function cardFigureSignal(s: CardDetail["signal"], { t }: Tongue): { text: string; attention: boolean; unranged: string } | null {
  if (!s.of) return null;
  return {
    text: t("card.figures.signal", { n: s.out, of: s.of }),
    attention: s.outside,
    unranged: s.unranged ? t("card.figures.unranged", { unranged: s.unranged, n: s.n, need: s.need }) : "",
  };
}

/** The number of the others, in their range or without one, is the brick's too (`CardDetail.signal.others`): nothing is counted here. */
export function cardFigureRail(readings: { cost: readonly FigureReading[]; time: readonly FigureReading[]; measure: readonly FigureReading[] }): { cost: FigureReading[]; time: FigureReading[]; measure: FigureReading[] } {
  const keep = (rs: readonly FigureReading[]) => rs.filter((r) => r.out);
  return { cost: keep(readings.cost), time: keep(readings.time), measure: keep(readings.measure) };
}

/** The state is the brick's: `out` draws a diamond, `short` a dashed track with neither band nor mark, `absent` and `plain` no track. No state is deduced here from a value and a bound; a value past the scale is held at its edge. */
export function readingTrack(r: FigureReading): { band: { left: number; width: number } | null; mark: { pct: number } | null; dashed: boolean; diamond: boolean } | null {
  if (r.state === "absent" || r.state === "plain") return null;
  if (r.state === "short") return { band: null, mark: null, dashed: true, diamond: false };
  const scale = rangeScale({ low: r.low, high: r.high }, r.value === null ? [] : [r.value]);
  return { band: scale.band, mark: r.value === null ? null : { pct: scale.place(r.value).pct }, dashed: false, diamond: r.state === "out" };
}
