// The header's « Publier (N) »: which one state the draft shows, derived from what GET /instance/draft says. Without Vue or Nuxt.
import type { Waiting } from "./instance";

export type DraftState = "pending" | "asked" | "publishing" | "published" | "conflict" | "failed" | "align_refused";

/** How long a « published » is shown once the alignment kept it (ms): the console's own, the contract has no horizon. */
export const PUBLISHED_STAYS = 8000;

/** The pill's state, null when it is not drawn: no draft kept, or nothing to say. The most pressing wins: in progress, asked, a refusal
 * that keeps its writes, a merge not aligned, what waits, then a publication just done. */
export function draftState(w: Waiting | null | undefined, now: number): DraftState | null {
  if (!w?.armed) return null;
  const o = w.outcome;
  if (o?.state === "publishing") return "publishing";
  if (w.asked) return "asked";
  if ((o?.state === "conflict" || o?.state === "failed") && w.count) return o.state;
  if (o?.state === "align_refused") return "align_refused";
  if (w.count) return "pending";
  if (o?.state === "published" && now - Date.parse(o.at) < PUBLISHED_STAYS) return "published";
  return null;
}
