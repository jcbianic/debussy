import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "./format.ts";
import { providerOf } from "./provider.ts";

export type Persona = Omit<Schemas["AgentPersona"], "title" | "description" | "department"> & Partial<Pick<Schemas["AgentPersona"], "title" | "description" | "department">>;

export const agentFaceUrl = (id: string) => `/api/agents/${encodeURIComponent(id)}/face`;

/** Whether a face loads, for a drawing that cannot ask its `<image>` (an SVG one exposes no `complete`, and an error before the page hydrates never reaches `@error`):
 *  `fail` is called when `url` does not load. Written once for the two cards drawn in SVG. */
export const probeFace = (url: string, fail: () => void) => { const img = new Image(); img.onerror = fail; img.src = url; };

export const personaName = (p: Persona | null | undefined, harness?: string) => p?.name ?? harnessVoice(harness).name;

export const initialOf = (name: string) => Array.from(name.trim())[0]?.toUpperCase() ?? "?";

export interface Voice { name: string; face: string | null }

export type DirectorSpeaker = Schemas["Persona"];

export const providerVoice = (model?: string | null): Voice => { const p = providerOf(model); return { name: p.name, face: p.logo }; };

const harnessVoice = (harness?: string | null): Voice => (harness === "vibe" ? { name: "Mistral Vibe", face: null } : providerVoice());

export const agentVoice = (p: Persona | null | undefined, harness?: string | null): Voice => p
  ? { name: p.name, face: p.has_face ? agentFaceUrl(p.id) : null }
  : harnessVoice(harness);

/** A Director's image, at the address of its version: another image has another, so a face drawn follows it, and the browser keeps each. */
export const directorFace = (d: DirectorSpeaker | null | undefined): string | null => (d?.avatar ? `/api/director/avatar?v=${d.avatar}` : null);

/** The voice of the reader, or of a Director nobody names: the console's word for them, in its language. */
export const directorVoice = (d: DirectorSpeaker | null | undefined, { t }: Pick<Tongue, "t">): Voice => ({ name: d?.name || t("shell.director.name"), face: directorFace(d) });

export const engineVoice = ({ t }: Pick<Tongue, "t">): Voice => ({ name: t("shell.engine.name"), face: null });

export const nameAndTitle = (a: { name: string; title?: string }, form: "tip" | "option", { t }: Pick<Tongue, "t">): string =>
  !a.title ? a.name : form === "tip" ? t("shell.persona.tip", { name: a.name, title: a.title }) : t("shell.persona.option", { name: a.name, title: a.title });
