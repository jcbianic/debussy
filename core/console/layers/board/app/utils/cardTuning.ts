// The tuning of a card at its creation (ADR 0115): the harness, the model and the effort its handler works with, chosen in the form of a
// card whose type offers it. Pure: what the closed fold says, where each value comes from, whether a harness locks the model and the effort,
// and the request to send. The draft is kept per harness, so that what was chosen for Claude comes back after a pass through Vibe.
import type { Schemas } from "~/utils/gateway.gen";

export type Tuned = Schemas["Tuned"];
export type TuningRequest = { harness?: string; model?: string; effort?: string };
type Field = "model" | "effort";
type Picked = { model: string; effort: string };
/** `harness`: the one chosen, "" for the agent's own (the default); `by`: the model and the effort chosen for each harness. */
export interface TuningDraft { harness: string; by: Record<string, Picked> }
export const emptyTuning = (): TuningDraft => ({ harness: "", by: {} });

const NONE: Picked = { model: "", effort: "" };
const harnessId = (tuned: Tuned, d: TuningDraft) => d.harness || tuned.harness;
const picked = (tuned: Tuned, d: TuningDraft): Picked => d.by[harnessId(tuned, d)] ?? NONE;

export type TuningShown = ReturnType<typeof tuningShown>;

/** The harness retained takes no model and no effort: its sessions keep its own (Vibe's). */
export const locked = (tuned: Tuned, d: TuningDraft) => tuned.harnesses.find((h) => h.harness === harnessId(tuned, d))?.models === false;

/** What the card would run with, each value with where it comes from (`chosen`, else Agent's word: `agent`, `instance` or `harness`). */
export function tuningShown(tuned: Tuned, d: TuningDraft) {
  const own = picked(tuned, d);
  const count = chosenCount(tuned, d);
  return {
    harness: harnessId(tuned, d), model: own.model || tuned.model, effort: own.effort || tuned.effort, count,
    locked: locked(tuned, d), from: tuned.harness_from === "agent" ? ("agent" as const) : ("instance" as const),
    origin: {
      harness: d.harness ? "chosen" : tuned.harness_from, model: own.model ? "chosen" : tuned.model_from, effort: own.effort ? "chosen" : tuned.effort_from,
    },
  };
}

/** How many of the three the Director chose; a locked harness counts for itself alone. */
export const chosenCount = (tuned: Tuned, d: TuningDraft) => (d.harness ? 1 : 0) + (locked(tuned, d) ? 0 : (picked(tuned, d).model ? 1 : 0) + (picked(tuned, d).effort ? 1 : 0));

export function pickValue(d: TuningDraft, tuned: Tuned, field: Field, value: string): TuningDraft {
  const id = harnessId(tuned, d);
  return { ...d, by: { ...d.by, [id]: { ...picked(tuned, d), [field]: value } } };
}

/** The agent's own harness is the default, not a choice. */
export const pickHarness = (d: TuningDraft, tuned: Tuned, id: string): TuningDraft => ({ ...d, harness: id === tuned.harness ? "" : id });

/** What is asked: only what was chosen, nothing for a locked harness's model and effort; `undefined` when nothing was. */
export function tuningRequest(tuned: Tuned, d: TuningDraft): TuningRequest | undefined {
  const own = locked(tuned, d) ? NONE : picked(tuned, d);
  const request = { ...(d.harness ? { harness: d.harness } : {}), ...(own.model ? { model: own.model } : {}), ...(own.effort ? { effort: own.effort } : {}) };
  return Object.keys(request).length ? request : undefined;
}
