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
