// Who speaks in a conversation: the persona of the agent that owns the session, as the gateway reads it from the agent's file
// (GET /assignments/<owner>/persona). Where there is none (the Director's session, a sub-session), the agent is drawn generic.
import type { Schemas } from "~/utils/gateway.gen";

export type Persona = Schemas["AgentPersona"];

/** An agent's face, as the gateway serves it from the instance's repository. */
export const agentFaceUrl = (id: string) => `/api/agents/${encodeURIComponent(id)}/face`;

/** What it is called: its persona's name, « Agent » while nobody is known. */
export const personaName = (p: Persona | null | undefined) => p?.name ?? "Agent";

/** The initial that stands in for a face it has none of. */
export const personaInitial = (p: Persona | null | undefined) => personaName(p).charAt(0).toUpperCase();
