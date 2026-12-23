import type { Tongue } from "../../../../app/utils/format.ts";
import type { Tone } from "~/utils/tone";
import type { InstanceRepository } from "./instance";

/** The tone of the pill: a commit to pull warns, a commit not pushed alone only informs; null: no gap, no pill. */
export const repositoryTone = (r: InstanceRepository): Tone | null => (r.gap === "behind" || r.gap === "both" ? "warn" : r.gap === "ahead" ? "neutral" : null);

export function repositoryAria(r: InstanceRepository, { t }: Tongue): string {
  const parts = [r.behind ? t("instance.repository.toPull", { n: r.behind }) : "", r.ahead ? t("instance.repository.notPushed", { n: r.ahead }) : ""].filter(Boolean);
  return t("instance.repository.aria", { parts: parts.join(", ") || t("instance.repository.upToDate") });
}

export function repositoryPosition(r: InstanceRepository, { t }: Tongue): string {
  const parts = [r.behind ? t("instance.repository.railBehind", { n: r.behind }) : "", r.ahead ? t("instance.repository.railAhead", { n: r.ahead }) : ""].filter(Boolean);
  return parts.length ? parts.join(" · ") : t("instance.repository.upToDate");
}
