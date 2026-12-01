// A card's figures against their range, as the console words them (card 262). The brick counts (`CardDetail.signal`: out, of, unranged, n,
// need) and Cycle decides each figure (`out`); this only chooses the words, and compares nothing. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { cardMeasureModules, type CardMeasure, type CardMeasureModule } from "./cardMeasure.ts";

export type CardRangeSignal = Schemas["RangeSignal"];

/** What the head of the rail and of the tab say: `out` (an alert, with its icon and its word), the `head` (« 2 hors plage » or « Dans la plage »),
 * what it counts (`sub`: « sur 9 chiffres de la carte »; empty with no figure), the figures with no range yet (`unranged`: empty when none)
 * and what a screen reader hears (`aria`). */
export type CardRangeWords = { out: boolean; head: string; sub: string; unranged: string; aria: string };

export function cardRangeSignal(s: CardRangeSignal, { t }: Tongue): CardRangeWords {
  const out = s.out > 0;
  const head = out ? t("card.range.out", { n: s.out }) : t("card.range.within");
  const sub = s.of > 0 ? t("card.range.of", { n: s.of }) : "";
  const unranged = s.unranged > 0 ? t("card.range.unranged", { k: s.unranged, n: s.n, need: s.need }) : "";
  return { out, head, sub, unranged, aria: sub ? t("card.range.aria", { head, sub }) : head };
}

/** The readings the rail keeps of a measure: those the brick says are `out`, in the measure's order. The tab shows them all. */
export function cardRangeKept(m: CardMeasure | null, tongue: Tongue): CardMeasureModule[] {
  return m ? cardMeasureModules(m, tongue).filter((x) => x.out) : [];
}
