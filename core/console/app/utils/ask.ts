// What the Director asks for a step of a card, as a form (ADR 0044): per type of artifact, none, optional or required, and the step it
// aims at ("": the next one). The brick judges it; this only turns what was picked into the gateway's demand. Shared by the pages that
// draw it (a new card, a decision, a demand of its own): BaseAsk is its presenter.
import type { Schemas } from "~/utils/gateway.gen";

export type AskHow = "" | "optional" | "required";
export type AskBody = Schemas["Ask"];
export type AskForm = { to: string; picks: Record<string, AskHow> };
export const emptyAsk = (): AskForm => ({ to: "", picks: {} });

/** The gateway's demand for what was picked, or null when nothing was (a demand names at least one type). */
export function askBody(form: AskForm): AskBody | null {
  const of = (how: AskHow) => Object.entries(form.picks).filter(([, h]) => h === how).map(([type]) => type);
  const required = of("required");
  const optional = of("optional");
  return required.length || optional.length ? { to: form.to, required, optional } : null;
}

/** The form a demand was made from (the inverse of `askBody`), to give back to the Director what he had picked. */
export function askForm(body: AskBody): AskForm {
  return { to: body.to ?? "", picks: { ...Object.fromEntries((body.optional ?? []).map((t) => [t, "optional" as const])), ...Object.fromEntries((body.required ?? []).map((t) => [t, "required" as const])) } };
}

/** The gateway's wish for one type (ADR 0044, D1 bis): no step, never required, no note (the console sends none; the CLI may). */
export const wishBody = (type: string): AskBody => ({ anytime: true, optional: [type] });

/** The demand that requires `type` before `step`: the step's present demand (its last one replaces the one before, ADR 0044 D1) with `type` moved to the required. The wishes and the other steps' demands are not part of it. */
export function requireBody(demands: readonly { type: string; state: string; required: boolean }[], step: string, type: string): AskBody {
  const here = demands.filter((d) => d.state === step && d.type !== type);
  return { to: step, required: [...here.filter((d) => d.required).map((d) => d.type), type], optional: here.filter((d) => !d.required).map((d) => d.type) };
}
