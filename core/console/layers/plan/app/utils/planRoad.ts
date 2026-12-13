// The road's pure model in the console: how an horizon is named and where a dropped intake goes in its column. What the grid holds (which
// intake is in which column, in which order) is the plan's and is shown as it comes. Without Vue or Nuxt; tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { PlanTab } from "./planAddress.ts";
import { planTileKey, type PlanView } from "./plan.ts";

const WORDS: Record<string, MessageKey> = { now: tk("plan.road.horizons.now"), next: tk("plan.road.horizons.next"), later: tk("plan.road.horizons.later"), live: tk("plan.road.horizons.live") };

/** An horizon as the reader's language names it: the three the plan starts with from the catalogue, any other by its key, none as « Sans horizon ». */
export const planHorizonWord = ({ label }: Tongue, key: string): string => (key === "" ? label(tk("plan.road.none")) : WORDS[key] ? label(WORDS[key]!) : key);

/** A column as the reader's language names it: on the axis of releases the release by its name (its key when the plan sent none), « Sans release » for
 * what has none, the live column by its word; on the axis of horizons, the horizon. */
export function planColumnWord(tongue: Tongue, columns: string, key: string, releases: readonly { key: string; name: string }[] = []): string {
  if (columns !== "release" || key === "live") return planHorizonWord(tongue, key);
  return key === "" ? tongue.label(tk("plan.road.noRelease")) : releases.find((r) => r.key === key)?.name ?? key;
}

/** What the dragged tile follows once placed in `horizon`: the tile it is dropped on when it is of its own kind (an intake follows intakes, a feature
 * features: the plan keeps the two orders apart), else the last of its kind in the column, never itself; empty: the first place. */
export function planAfter(columns: PlanView["columns"], horizon: string, dragged: string, over = ""): string {
  const kind = dragged.split(":")[0];
  if (over && over !== dragged && over.startsWith(`${kind}:`)) return over;
  const keys = (columns.find((c) => c.key === horizon)?.tiles ?? []).map(planTileKey).filter((k) => k !== dragged && k.startsWith(`${kind}:`));
  return keys.at(-1) ?? "";
}

/** The room the page asks of `AppPage` (`needs`): the triage its list and a readable focus panel (720 px); the road 150 px a column (the
 * `minmax` of `.plan-grid` in plan.css) plus its border and a margin for rounding. Beyond it the rail folds into its gutter. */
export const planNeeds = (tab: PlanTab, columns: number): number => (tab === "tri" ? 720 : columns * 150 + 10);
