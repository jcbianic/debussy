// The road's pure model in the console: how an horizon is named and where a dropped intake goes in its column. What the grid holds (which
// intake is in which column, in which order) is the plan's and is shown as it comes. Without Vue or Nuxt; tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { PlanView } from "./plan.ts";

const WORDS: Record<string, MessageKey> = { now: tk("plan.road.horizons.now"), next: tk("plan.road.horizons.next"), later: tk("plan.road.horizons.later"), live: tk("plan.road.horizons.live") };

/** An horizon as the reader's language names it: the three the plan starts with from the catalogue, any other by its key, none as « Sans horizon ». */
export const planHorizonWord = ({ label }: Tongue, key: string): string => (key === "" ? label(tk("plan.road.none")) : WORDS[key] ? label(WORDS[key]!) : key);

/** The intake the dragged one follows once placed in `horizon`: the one it is dropped on, else the last of the column (never itself); empty: the first place. */
export function planAfter(columns: PlanView["columns"], horizon: string, dragged: string, over = ""): string {
  if (over && over !== dragged) return over;
  const keys = (columns.find((c) => c.key === horizon)?.tiles ?? []).map((t) => t.intake.key).filter((k) => k !== dragged);
  return keys.at(-1) ?? "";
}
