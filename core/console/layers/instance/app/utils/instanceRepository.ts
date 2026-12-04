// The instance's repository as the console says it (GET /instance/repository): the header's pill, its popover and the rail's block.
// The gap itself (`gap`) is the domain's, written once; here only the tone it wears and the words. Without Vue or Nuxt.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { Tone } from "~/utils/tone";
import type { InstanceRepository } from "./instance";

/** The tone of the pill: a commit to pull warns, a commit not pushed alone only informs; null: no gap, no pill. */
export const repositoryTone = (r: InstanceRepository): Tone | null => (r.gap === "behind" || r.gap === "both" ? "warn" : r.gap === "ahead" ? "neutral" : null);

/** The aria label of the pill: « Dépôt de l'instance : 3 commits à tirer, 1 non poussé ». */
export function repositoryAria(r: InstanceRepository, { t }: Tongue): string {
  const parts = [r.behind ? t("instance.repository.toPull", { n: r.behind }) : "", r.ahead ? t("instance.repository.notPushed", { n: r.ahead }) : ""].filter(Boolean);
  return t("instance.repository.aria", { parts: parts.join(", ") });
}

/** The rail's position: « À jour », or « ↓3 à tirer · ↑1 non poussé ». */
export function repositoryPosition(r: InstanceRepository, { t }: Tongue): string {
  const parts = [r.behind ? t("instance.repository.railBehind", { n: r.behind }) : "", r.ahead ? t("instance.repository.railAhead", { n: r.ahead }) : ""].filter(Boolean);
  return parts.length ? parts.join(" · ") : t("instance.repository.upToDate");
}
