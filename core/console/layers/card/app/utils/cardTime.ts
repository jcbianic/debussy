// Without Vue or Nuxt. The total and each part, the jobs' too, are the brick's; the console adds nothing up.
import { tk } from "../../../../app/utils/i18n.ts";
import { lasting, type Tongue } from "../../../../app/utils/format.ts";
import type { CardTimelineView } from "./cardTimeline.ts";

export type CardLead = NonNullable<CardTimelineView["lead"]>;

const PARTS = [
  { part: "work", label: tk("card.time.work") },
  { part: "jobs", label: tk("card.time.jobs") },
  { part: "wait", label: tk("card.time.wait") },
  { part: "system", label: tk("card.time.system") },
] as const;

export function cardTimeSplit(lead: CardLead | null, tongue: Tongue): { total: string; aria: string; parts: { part: (typeof PARTS)[number]["part"]; label: string; seconds: number; value: string }[] } | null {
  if (!lead) return null;
  const seconds = { work: lead.work_s, jobs: lead.jobs_s, wait: lead.wait_s, system: lead.system_s };
  const parts = PARTS.map((p) => ({ part: p.part, label: tongue.label(p.label), seconds: seconds[p.part], value: lasting(seconds[p.part], tongue) })).filter((p) => p.seconds > 0);
  return { total: lasting(lead.total_s, tongue), aria: parts.map((p) => `${p.label} ${p.value}`).join(", "), parts };
}


export function cardTimeCounts(tl: CardTimelineView, { t }: Tongue): { label: string; value: string }[] {
  return [
    { label: t("card.metrics.runs"), value: String(tl.runs) },
    { label: t("card.metrics.sessions"), value: String(tl.sessions) },
    { label: t("card.metrics.interventions"), value: String(tl.interventions) },
  ];
}

/** The time is absent, never 0, and says its reason. */
export function cardTimeAbsent(why: "" | "failed", { t }: Tongue): string {
  return why === "failed" ? t("card.time.failed") : t("card.quality.absent");
}
