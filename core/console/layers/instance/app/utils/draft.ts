// The header's « Publier (N) »: which one state the draft shows, derived from what GET /instance/draft says. Without Vue or Nuxt.
import type { Waiting } from "./instance";

export type DraftState = "pending" | "asked" | "publishing" | "published" | "conflict" | "failed" | "align_refused";

/** How long a « published » is shown once the alignment kept it (ms): the console's own, the contract has no horizon. */
const PUBLISHED_STAYS = 8000;

/** A publication that leaves something to look at: invalid files, or a restart. */
export function alerts(o: { invalid: unknown[]; restart: unknown[] } | null | undefined): boolean {
  return !!o && (o.invalid.length > 0 || o.restart.length > 0);
}

/** The pill's state, null when it is not drawn: no draft kept, or nothing to say. The most pressing wins: in progress, asked, a refusal
 * that keeps its writes, a merge not aligned, what waits, then a publication just done. */
export function draftState(w: Waiting | null | undefined, now: number, seen = ""): DraftState | null {
  if (!w?.armed) return null;
  const o = w.outcome;
  if (o?.state === "publishing") return "publishing";
  if (w.asked) return "asked";
  if ((o?.state === "conflict" || o?.state === "failed") && w.count) return o.state;
  if (o?.state === "align_refused") return "align_refused";
  if (w.count) return "pending";
  if (o?.state === "published" && (now - Date.parse(o.at) < PUBLISHED_STAYS || (alerts(o) && o.at !== seen))) return "published";
  return null;
}

export type DraftForce = "act" | "watch" | "wait";

/** What the state asks of the Director: a gesture (act), an eye (watch), or nothing, the engine works (wait). */
export function draftForce(state: DraftState | null, w: Waiting | null | undefined): DraftForce | null {
  switch (state) {
    case "pending": case "failed": return "act";
    case "conflict": case "align_refused": return "watch";
    case "published": return alerts(w?.outcome) ? "watch" : "wait";
    case "asked": case "publishing": return "wait";
    default: return null;
  }
}
