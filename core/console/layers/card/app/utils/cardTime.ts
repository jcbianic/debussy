// A card's time, without Vue or Nuxt: its delay in four parts (the brick's `lead`, from birth to success) and the figures its
// timeline still gives. The total and each part, the jobs' too, are the brick's; the console adds nothing up. Tested by `pnpm test`.
import { tk } from "../../../../app/utils/i18n.ts";
import { lasting, type Tongue } from "../../../../app/utils/format.ts";
import type { CardTimelineView } from "./cardTimeline.ts";

/** The delay as the brick tells it (`Timeline.lead`): its five parts, and the total they add up to. */
export type CardLead = NonNullable<CardTimelineView["lead"]>;

const PARTS = [
  { part: "work", label: tk("card.time.work") },
  { part: "jobs", label: tk("card.time.jobs") },
  { part: "wait", label: tk("card.time.wait") },
  { part: "system", label: tk("card.time.system") },
] as const;

/** The delay in four parts, in the order they are drawn: the work, the jobs (their execution and their queue), the Director's wait,
 * the system; a part at zero is left out. `total` is the brick's, `aria` names each part. None when the card has no delay (it failed): `cardTimeAbsent` says why. */
export function cardTimeSplit(lead: CardLead | null, tongue: Tongue): { total: string; aria: string; parts: { part: (typeof PARTS)[number]["part"]; label: string; seconds: number; value: string }[] } | null {
  if (!lead) return null;
  const seconds = { work: lead.work_s, jobs: lead.jobs_s, wait: lead.wait_s, system: lead.system_s };
  const parts = PARTS.map((p) => ({ part: p.part, label: tongue.label(p.label), seconds: seconds[p.part], value: lasting(seconds[p.part], tongue) })).filter((p) => p.seconds > 0);
  return { total: lasting(lead.total_s, tongue), aria: parts.map((p) => `${p.label} ${p.value}`).join(", "), parts };
}


/** The counts the timeline still gives beside the delay: its runs, its sessions and the Director's interventions, as the brick tells them. */
export function cardTimeCounts(tl: CardTimelineView, { t }: Tongue): { label: string; value: string }[] {
  return [
    { label: t("card.metrics.runs"), value: String(tl.runs) },
    { label: t("card.metrics.sessions"), value: String(tl.sessions) },
    { label: t("card.metrics.interventions"), value: String(tl.interventions) },
  ];
}

/** Why a card has no delay, as the brick says it (`Timeline.lead_why`): the time is absent, never 0, and says its reason. */
export function cardTimeAbsent(why: "" | "failed", { t }: Tongue): string {
  return why === "failed" ? t("card.time.failed") : t("card.quality.absent");
}
