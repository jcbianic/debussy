// The figures of a card, as its Metrics tab draws them (card 263): one reading, one shape, whether the figure is a measure, a cost, a time or
// a stay. The brick says the state (`over`, `out`, the range it holds); this words it and compares nothing. Tested by `pnpm test`.
import { lasting, usd, type Tongue } from "../../../../app/utils/format.ts";
import type { CardDetail } from "./cards.ts";
import type { ReadingState } from "./cardMeasure.ts";

/** A figure with a value and, when it has one, the range or the target the brick read it against. */
export type FigureReading = { key: string; label: string; icon?: string; reads?: string; figure: string; state: ReadingState; stateWord: string; out: boolean; outWord: string; bounds: string; aria: string };

/** The targets a board sets a card (ADR 0078) as readings, a bound set by hand: « cible ≤ $2.00 ». `over` is the brick's word. */
export function cardFigureTargets(targets: readonly CardDetail["targets"][number][], tongue: Tongue): FigureReading[] {
  const { t } = tongue;
  return targets.map((g) => {
    const say = (n: number) => (g.measure === "cost" ? usd(n) : lasting(n, tongue));
    const name = g.measure === "cost" ? t("card.targets.cost") : g.measure === "lead" ? t("card.targets.lead") : t("card.targets.stay", { state: g.state_label || g.state });
    const bounds = `${t("card.measure.target")} ≤ ${say(g.target)}`;
    const outWord = g.over ? `${t("card.measure.out")}, +${say(g.delta)}` : "";
    const figure = say(g.value);
    return {
      key: `${g.measure}:${g.state}`, label: name, figure, state: g.over ? "out" : "in", stateWord: g.over ? "" : t("card.targets.within"), out: g.over, outWord, bounds,
      aria: g.over ? `${name} : ${figure} ; ${bounds}, ${outWord}` : `${name} : ${figure} ; ${bounds}, ${t("card.targets.within")}`,
    };
  });
}

/** The signal at the head of the card's figures: the brick's count (`CardDetail.signal`), worded. `attention` only when one is out; `unranged`
 * says the tracked figures with no range yet and the fewest values behind one. None when the board tracks no figure of this card. */
export function cardFigureSignal(s: CardDetail["signal"], { t }: Tongue): { text: string; attention: boolean; unranged: string } | null {
  if (!s.of) return null;
  return {
    text: t("card.figures.signal", { n: s.out, of: s.of }),
    attention: s.out > 0,
    unranged: s.unranged ? t("card.figures.unranged", { unranged: s.unranged, n: s.n, need: s.need }) : "",
  };
}

/** What the rail keeps of the figures (card 263, T5b): of every reading only the ones the brick says are out, and `others` the number of readings left
 * undrawn, in their range or without one: a list's length, not a rule. A section with nothing out says its summary value instead. */
export function cardFigureRail(readings: { cost: readonly FigureReading[]; time: readonly FigureReading[]; measure: readonly FigureReading[] }): { cost: FigureReading[]; time: FigureReading[]; measure: FigureReading[]; others: number } {
  const keep = (rs: readonly FigureReading[]) => rs.filter((r) => r.out);
  const kept = { cost: keep(readings.cost), time: keep(readings.time), measure: keep(readings.measure) };
  const all = readings.cost.length + readings.time.length + readings.measure.length;
  return { ...kept, others: all - kept.cost.length - kept.time.length - kept.measure.length };
}
