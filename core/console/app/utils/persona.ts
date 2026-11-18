// Who speaks in a conversation: the persona of the agent that owns the session, as the gateway reads it from the agent's file
// (GET /assignments/<owner>/persona). Where there is none (the Director's session, a sub-session), the agent is drawn generic.
import type { Schemas } from "~/utils/gateway.gen";
import { providerOf } from "./provider.ts";

export type Persona = Schemas["AgentPersona"];

/** An agent's face, as the gateway serves it from the instance's repository. */
export const agentFaceUrl = (id: string) => `/api/agents/${encodeURIComponent(id)}/face`;

/** What it is called: its persona's name, its provider's (« Claude ») while nobody is known. */
export const personaName = (p: Persona | null | undefined) => p?.name ?? providerOf().name;

/** The initial that stands in for a face it has none of. */
export const personaInitial = (p: Persona | null | undefined) => personaName(p).charAt(0).toUpperCase();

/** Who speaks, as a face draws it: a name, an image (a URL, null while there is none) and what it does. */
export interface Voice { name: string; face: string | null; function: string }

/** How the Director is shown in a conversation (GET /api/director/persona): their name, whether they have an image. */
export type DirectorSpeaker = Schemas["Persona"];

/** Nobody known: the provider of the model speaks, by its name and its logo (Claude while the model is not known). */
export const providerVoice = (model?: string | null): Voice => { const p = providerOf(model); return { name: p.name, face: p.logo, function: "" }; };

export const agentVoice = (p: Persona | null | undefined): Voice => p
  ? { name: personaName(p), face: p.has_face ? agentFaceUrl(p.id) : null, function: p.function ?? "" }
  : providerVoice();

/** The Director: their login's name (« Directeur » before they have one) and their image, when they have one. */
export const directorVoice = (d: DirectorSpeaker | null | undefined): Voice => ({ name: d?.name ?? "Directeur", face: d?.has_avatar ? "/api/director/avatar" : null, function: "" });

/** The engine (Debussy itself, an extension) has no persona: a generic one. */
export const ENGINE_VOICE: Voice = { name: "Moteur", face: null, function: "" };
