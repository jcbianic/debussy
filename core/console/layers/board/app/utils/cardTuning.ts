import type { Schemas } from "~/utils/gateway.gen";

export type Tuned = Schemas["Tuned"];
export type TuningRequest = Schemas["Tuning-Input"];
type Field = "model" | "effort";
type Picked = { model: string; effort: string };
export interface TuningDraft { harness: string; by: Record<string, Picked> }
export const emptyTuning = (): TuningDraft => ({ harness: "", by: {} });

const NONE: Picked = { model: "", effort: "" };
const harnessId = (tuned: Tuned, d: TuningDraft) => d.harness || tuned.harness;
const picked = (tuned: Tuned, d: TuningDraft): Picked => d.by[harnessId(tuned, d)] ?? NONE;

export type TuningShown = ReturnType<typeof tuningShown>;

export const locked = (tuned: Tuned, d: TuningDraft) => tuned.harnesses.find((h) => h.harness === harnessId(tuned, d))?.models === false;

/** What the card would run with, each value with where it comes from (`chosen`, else Agent's word: `agent`, `instance` or `harness`). */
export function tuningShown(tuned: Tuned, d: TuningDraft) {
  const own = picked(tuned, d);
  const count = chosenCount(tuned, d);
  return {
    harness: harnessId(tuned, d), model: own.model || tuned.model, effort: own.effort || tuned.effort, count,
    locked: locked(tuned, d), from: tuned.agent_file ? ("agent" as const) : ("instance" as const),
    origin: {
      harness: d.harness ? "chosen" : tuned.harness_from, model: own.model ? "chosen" : tuned.model_from, effort: own.effort ? "chosen" : tuned.effort_from,
    },
  };
}

const chosenCount = (tuned: Tuned, d: TuningDraft) => (d.harness ? 1 : 0) + (locked(tuned, d) ? 0 : (picked(tuned, d).model ? 1 : 0) + (picked(tuned, d).effort ? 1 : 0));

export function pickValue(d: TuningDraft, tuned: Tuned, field: Field, value: string): TuningDraft {
  const id = harnessId(tuned, d);
  return { ...d, by: { ...d.by, [id]: { ...picked(tuned, d), [field]: value } } };
}

export const pickHarness = (d: TuningDraft, tuned: Tuned, id: string): TuningDraft => ({ ...d, harness: id === tuned.harness ? "" : id });

/** What is asked: only what was chosen, nothing for a locked harness's model and effort; `undefined` when nothing was. */
export function tuningRequest(tuned: Tuned, d: TuningDraft): TuningRequest | undefined {
  const own = locked(tuned, d) ? NONE : picked(tuned, d);
  const request = { ...(d.harness ? { harness: d.harness } : {}), ...(own.model ? { model: own.model } : {}), ...(own.effort ? { effort: own.effort } : {}) };
  return Object.keys(request).length ? request : undefined;
}
