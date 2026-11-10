// The Agent brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts). An agent is a role held for an owner, played by sessions (ADR 0028): the console shows its current session
// through the Session brick's components.
import type { Schemas } from "~/utils/gateway.gen";

export type AssignmentView = Schemas["AssignmentView"];
export type AssignmentListing = Schemas["AssignmentListing"];
export type AgentListing = Schemas["AgentListing"];
export type AgentView = AgentListing["agents"][number];   // a view nested in the listing: the schema has no name of its own for it in the console's use
