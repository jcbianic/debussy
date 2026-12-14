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

/** The gateway's wish for one type (ADR 0044, D1 bis): no step, never required, with the Director's note, a line, to the handler. */
export const wishBody = (type: string, note: string): AskBody => ({ anytime: true, optional: [type], note });
