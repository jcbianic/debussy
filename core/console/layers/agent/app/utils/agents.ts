// The Agent brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. An agent is a role held for an owner, played by sessions
// (ADR 0023): the console shows its current session through the Session brick's pages.
import type { Schemas } from "~/utils/gateway.gen";

export type AgentView = Schemas["AgentView"];
export type AgentListing = Schemas["AgentListing"];

/** The page of an agent's current session, or null while it has none (its first message will start one). */
export const agentSessionPath = (a: Pick<AgentView, "session" | "session_name">): string | null =>
  a.session ? `/sessions/${encodeURIComponent(a.session_name)}` : null;
