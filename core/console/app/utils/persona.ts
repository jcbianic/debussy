// Who speaks in a conversation: the persona of the agent that owns the session, as the gateway reads it from the agent's file
// (GET /assignments/<owner>/persona). Where there is none (the Director's session, a sub-session), the agent is drawn generic.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "./format.ts";
import { providerOf } from "./provider.ts";

/** Who an agent is, as the gateway reads it; its role and the description of it are optional here: a face is drawn from an id and a name alone. */
export type Persona = Omit<Schemas["AgentPersona"], "title" | "description" | "department"> & Partial<Pick<Schemas["AgentPersona"], "title" | "description" | "department">>;

/** An agent's face, as the gateway serves it from the instance's repository. */
export const agentFaceUrl = (id: string) => `/api/agents/${encodeURIComponent(id)}/face`;

/** Whether a face loads, for a drawing that cannot ask its `<image>` (an SVG one exposes no `complete`, and an error before the page hydrates never reaches `@error`):
 *  `fail` is called when `url` does not load. Written once for the two cards drawn in SVG. */
export const probeFace = (url: string, fail: () => void) => { const img = new Image(); img.onerror = fail; img.src = url; };

/** What it is called: its persona's name, its provider's (« Claude ») while nobody is known. */
export const personaName = (p: Persona | null | undefined, harness?: string) => p?.name ?? harnessVoice(harness).name;

/** The initial that stands in for a face it has none of: the first letter of the name (a whole character, « É » for « Élodie »), « ? » for an empty name. The one rule. */
export const initialOf = (name: string) => Array.from(name.trim())[0]?.toUpperCase() ?? "?";

/** Who speaks, as a face draws it: a name, an image (a URL, null while there is none) . */
export interface Voice { name: string; face: string | null }

/** How the Director is shown in a conversation (GET /api/director/persona): their name, whether they have an image. */
export type DirectorSpeaker = Schemas["Persona"];

/** Nobody known: the provider of the model speaks, by its name and its logo (Claude while the model is not known). */
export const providerVoice = (model?: string | null): Voice => { const p = providerOf(model); return { name: p.name, face: p.logo }; };

/** Nobody known, on a session: its harness speaks. Claude Code is Claude (its logo); Mistral Vibe has no image (its initial, no network resource). */
const harnessVoice = (harness?: string | null): Voice => (harness === "vibe" ? { name: "Mistral Vibe", face: null } : providerVoice());

export const agentVoice = (p: Persona | null | undefined, harness?: string | null): Voice => p
  ? { name: p.name, face: p.has_face ? agentFaceUrl(p.id) : null }
  : harnessVoice(harness);

/** The Director: their login's name (« Directeur » before they have one) and their image, when they have one. */
export const directorVoice = (d: DirectorSpeaker | null | undefined): Voice => ({ name: d?.name ?? "Directeur", face: d?.has_avatar ? "/api/director/avatar" : null });

/** The engine (Debussy itself, an extension) has no persona: a generic one. */
export const ENGINE_VOICE: Voice = { name: "Moteur", face: null };

/** What an agent is called where a person reads it: its name, then its title (`tip`: « Clara Schumann, Product Owner », for a tooltip or an accessible name; `option`:
 * « Clara Schumann — Product Owner », for a list's option). Without a title, the name alone: no comma, no dash. */
export const nameAndTitle = (a: { name: string; title?: string }, form: "tip" | "option", { t }: Pick<Tongue, "t">): string =>
  !a.title ? a.name : form === "tip" ? t("shell.persona.tip", { name: a.name, title: a.title }) : t("shell.persona.option", { name: a.name, title: a.title });
