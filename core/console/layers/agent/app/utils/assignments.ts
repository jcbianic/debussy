// The Agent brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts), and an agent's page: its address, its face's, its views and their commands (ADR 0031). An assignment is
// an agent given to an owner, played by sessions (ADR 0042): the console shows its current session through the Session brick's components.
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";

export type AssignmentView = Schemas["AssignmentView"];
export type AssignmentListing = Schemas["AssignmentListing"];
export type AgentListing = Schemas["AgentListing"];
export type AgentView = AgentListing["agents"][number];   // a view nested in the listing: the schema has no name of its own for it in the console's use
export type AgentDetail = Schemas["AgentDetail"];
export type AgentPost = Schemas["AgentPost"];
export type AgentAssignment = AgentDetail["assignments"][number];
export type AgentVersion = AgentDetail["versions"][number];

/** An agent's page, by its id. */
export const agentPath = (id: string) => `/organisation/${encodeURIComponent(id)}`;

/** Its face, as the gateway serves it from the instance's repository. */
export const agentFaceUrl = (id: string) => `/api/agents/${encodeURIComponent(id)}/face`;

export type AgentTab = "assignments" | "delegations" | "versions" | "instructions";
const TABS: readonly AgentTab[] = ["assignments", "delegations", "versions", "instructions"];
type AgentQuery = Record<string, string | (string | null)[] | null | undefined>;
const first = (v: AgentQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

/** The view the URL asks for; none, or an odd one, is its assignments. */
export const agentTab = (query: AgentQuery): AgentTab => TABS.find((t) => t === first(query.view)) ?? "assignments";

/** What goes into the URL: nothing for its assignments, so that an agent has a plain address. */
export const agentTabQuery = (tab: AgentTab): Record<string, string> => (tab === "assignments" ? {} : { view: tab });

/** The views of an agent's page, each list with its count. */
export const agentTabs = (assignments: number, versions: number, delegations: number): { id: AgentTab; label: string; hint: string }[] => [
  { id: "assignments", label: `Affectations · ${assignments}`, hint: "chacune avec la version de l'agent dont elle est née" },
  { id: "delegations", label: `Délégations · ${delegations}`, hint: "celles que ses affectations ont données, celles qu'il a reçues" },
  { id: "versions", label: `Versions · ${versions}`, hint: "ce que l'agent était à la naissance de ses affectations" },
  { id: "instructions", label: "Instructions", hint: "ce qu'est l'agent, ajouté au prompt système de Claude Code" },
];

/** An agent page's commands (ADR 0031): a view each. The page declares them in its meta and gives them their acts (`agentActs`). */
export const AGENT_COMMANDS: PageCommands = { page: "Agent", list: [
  { id: "agent.assignments", label: "Affectations", icon: "i-lucide-briefcase", keys: ["a"] },
  { id: "agent.delegations", label: "Délégations", icon: "i-lucide-git-fork", keys: ["d"] },
  { id: "agent.versions", label: "Versions", icon: "i-lucide-history", keys: ["v"] },
  { id: "agent.instructions", label: "Instructions", icon: "i-lucide-scroll-text", keys: ["i"] },
] };

export const agentActs = (show: (t: AgentTab) => void) => ({
  "agent.assignments": () => show("assignments"), "agent.delegations": () => show("delegations"), "agent.versions": () => show("versions"), "agent.instructions": () => show("instructions"),
});
