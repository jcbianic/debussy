import type { Schemas } from "~/utils/gateway.gen";

export type AskHow = "" | "optional" | "required";
export type AskBody = Schemas["Ask"];
export type AskForm = { to: string; picks: Record<string, AskHow> };
export const emptyAsk = (): AskForm => ({ to: "", picks: {} });

export function askBody(form: AskForm): AskBody | null {
  const of = (how: AskHow) => Object.entries(form.picks).filter(([, h]) => h === how).map(([type]) => type);
  const required = of("required");
  const optional = of("optional");
  return required.length || optional.length ? { to: form.to, required, optional } : null;
}

export function askForm(body: AskBody): AskForm {
  return { to: body.to ?? "", picks: { ...Object.fromEntries((body.optional ?? []).map((t) => [t, "optional" as const])), ...Object.fromEntries((body.required ?? []).map((t) => [t, "required" as const])) } };
}

export const wishBody = (type: string): AskBody => ({ anytime: true, optional: [type] });

export function requireBody(demands: readonly { type: string; state: string; required: boolean }[], step: string, type: string): AskBody {
  const here = demands.filter((d) => d.state === step && d.type !== type);
  return { to: step, required: [...here.filter((d) => d.required).map((d) => d.type), type], optional: here.filter((d) => !d.required).map((d) => d.type) };
}
