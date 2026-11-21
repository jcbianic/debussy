// The Agent brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts), and an agent's page: its address, its face's, its views and their commands (ADR 0031). An assignment is
// an agent given to an owner, played by sessions (ADR 0042): the console shows its current session through the Session brick's components.
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import { tk } from "../../../../app/utils/i18n.ts";
import { usd } from "../../../../app/utils/format.ts";

export type AssignmentView = Schemas["AssignmentView"];
export type AssignmentListing = Schemas["AssignmentListing"];
export type AgentListing = Schemas["AgentListing"];
export type AgentView = AgentListing["agents"][number];   // a view nested in the listing: the schema has no name of its own for it in the console's use
export type AgentDetail = Schemas["AgentDetail"];
export type AgentPost = Schemas["AgentPost"];
export type AgentCosts = Schemas["AgentCosts"];
export type AgentAssignment = AgentDetail["assignments"][number];
export type AgentVersion = AgentDetail["versions"][number];
export type AgentProposal = AgentDetail["proposals"][number];
export type AgentTalk = { conversation?: string; new?: boolean; document?: string };   // who a message is for: a conversation by its name, or a new one
export type Learning = Schemas["Learning"];
export type LearningAmong = NonNullable<Learning["among"]>;
export type PostComparison = Schemas["PostComparison"];
export type ComparedAgent = Schemas["ComparedAgent"];

/** An agent's page, by its id. */
export const agentPath = (id: string) => `/organisation/${encodeURIComponent(id)}`;

export type AgentTab = "assignments" | "delegations" | "versions" | "skills" | "documents" | "costs" | "comparison" | "instructions" | "learning";
const TABS: readonly AgentTab[] = ["assignments", "delegations", "versions", "skills", "documents", "costs", "comparison", "instructions", "learning"];
type AgentQuery = Record<string, string | (string | null)[] | null | undefined>;
const first = (v: AgentQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

/** The view the URL asks for; none, or an odd one, is its assignments. */
export const agentTab = (query: AgentQuery): AgentTab => TABS.find((t) => t === first(query.view)) ?? "assignments";

/** What goes into the URL: nothing for its assignments, so that an agent has a plain address. */
export const agentTabQuery = (tab: AgentTab): Record<string, string> => (tab === "assignments" ? {} : { view: tab });

/** The views of an agent's page, each list with its count. */
export const agentTabs = (
  assignments: number, versions: number, posts: number, proposals = 0, delegations = 0, skills = 0, documents = 0,
): { id: AgentTab; label: string; hint: string }[] => [
  { id: "assignments", label: `Affectations · ${assignments}`, hint: "chacune avec la version de l'agent dont elle est née" },
  { id: "delegations", label: `Délégations · ${delegations}`, hint: "celles que ses affectations ont données, celles qu'il a reçues" },
  { id: "versions", label: `Versions · ${versions}`, hint: "ce que l'agent était à la naissance de ses affectations" },
  { id: "skills", label: `Skills · ${skills}`, hint: "ceux installés sur l'agent, leur usage, et le catalogue des bibliothèques de l'instance" },
  { id: "documents", label: `Documents · ${documents}`, hint: "les documents que l'agent garde : les consulter, les éditer, l'interroger" },
  { id: "costs", label: "Coûts", hint: "ce que coûte une de ses sessions : moyenne, médiane, histogramme, évolution" },
  { id: "comparison", label: `Comparaison · ${posts}`, hint: "les agents de chacun de ses postes, comparés sur les affectations du poste" },
  { id: "instructions", label: "Instructions", hint: "ce qu'est l'agent, ajouté au prompt système de Claude Code" },
  { id: "learning", label: `Apprentissage · ${proposals}`, hint: "ce que ses relectures ont proposé, contre son fichier d'aujourd'hui" },
];

/** An agent page's commands (ADR 0031): a view each. The page declares them in its meta and gives them their acts (`agentActs`). */
export const AGENT_COMMANDS: PageCommands = { page: tk("agent.one"), list: [
  { id: "agent.assignments", label: tk("agent.commands.assignments"), icon: "i-lucide-briefcase", keys: ["a"] },
  { id: "agent.delegations", label: tk("agent.commands.delegations"), icon: "i-lucide-git-fork", keys: ["d"] },
  { id: "agent.versions", label: tk("agent.commands.versions"), icon: "i-lucide-history", keys: ["v"] },
  { id: "agent.skills", label: tk("agent.commands.skills"), icon: "i-lucide-puzzle", keys: ["k"] },
  { id: "agent.documents", label: tk("agent.commands.documents"), icon: "i-lucide-file-text", keys: ["m"] },
  { id: "agent.costs", label: tk("agent.commands.costs"), icon: "i-lucide-chart-column", keys: ["c"] },
  { id: "agent.window.7", label: tk("agent.commands.window7"), icon: "i-lucide-calendar-range", keys: ["w 7"] },
  { id: "agent.window.30", label: tk("agent.commands.window30"), icon: "i-lucide-calendar-range", keys: ["w 3"] },
  { id: "agent.window.90", label: tk("agent.commands.window90"), icon: "i-lucide-calendar-range", keys: ["w 9"] },
  { id: "agent.window.all", label: tk("agent.commands.windowAll"), icon: "i-lucide-calendar-range", keys: ["w a"] },
  { id: "agent.comparison", label: tk("agent.commands.comparison"), icon: "i-lucide-scale", keys: ["o"] },
  { id: "agent.instructions", label: tk("agent.commands.instructions"), icon: "i-lucide-scroll-text", keys: ["i"] },
  { id: "agent.learning", label: tk("agent.commands.learning"), icon: "i-lucide-graduation-cap", keys: ["p"] },
  { id: "agent.learn", label: tk("agent.commands.learn"), icon: "i-lucide-sparkles", keys: ["l"] },
] };

export const agentActs = (show: (t: AgentTab) => void, learn: () => void, window: (w: CostWindow) => void) => ({
  "agent.skills": () => show("skills"), "agent.documents": () => show("documents"), "agent.costs": () => show("costs"), "agent.window.7": () => window("7"), "agent.window.30": () => window("30"), "agent.window.90": () => window("90"),
  "agent.window.all": () => window("all"),
  "agent.assignments": () => show("assignments"), "agent.delegations": () => show("delegations"), "agent.versions": () => show("versions"), "agent.comparison": () => show("comparison"),
  "agent.instructions": () => show("instructions"), "agent.learning": () => show("learning"), "agent.learn": learn,
});

/** Which assignments a learning reads (ADR 0042, D8): what the Director chooses from, in the dialog. */
export const LEARNING_AMONG: { id: LearningAmong; label: string }[] = [
  { id: "version", label: "Depuis sa version" }, { id: "last", label: "Les dernières" }, { id: "all", label: "Toutes" },
];

/** The dialog's form before the Director touches it: the assignments born of its version now, five when it is the last ones. */
export const emptyLearning = (): Required<Learning> => ({ among: "version", last: 5 });

/** What the gateway is sent: the count only when it counts. */
export const toLearningRequest = (f: Required<Learning>): Learning => (f.among === "last" ? { among: "last", last: f.last } : { among: f.among });

const CHANGED: Record<string, string> = { instructions: "instructions", skills: "skills", allowed_tools: "outils permis", disallowed_tools: "outils interdits" };

/** Whether a proposal makes a new version, and what of the agent it changes; or the same version. */
export const agentProposalMakes = (p: Pick<AgentProposal, "version" | "changes">): string =>
  p.version ? `Nouvelle version : ${p.changes.map((c) => CHANGED[c] ?? c).join(", ")}` : "Même version : ni ses instructions ni ses permissions ne changent";

/** The Director's decision on a proposal, or that it waits for it. */
export const agentProposalDecision = (decision: string): { label: string; tone: "warn" | "ok" | "neutral" } =>
  decision === "accepted" ? { label: "acceptée", tone: "ok" } : decision === "refused" ? { label: "refusée", tone: "neutral" } : { label: "en attente du Directeur", tone: "warn" };

/** A row of a post's comparison: an agent, then each of its versions under it, the figures the brick tallied (ADR 0042, D9). */
export type ComparedRow = Omit<ComparedAgent, "versions" | "name"> & { key: string; label: string; version: number };

/** The rows of a post's comparison, in the brick's order: each agent (by its name, else its id), then its versions, newest first. */
export const comparedRows = (p: PostComparison): ComparedRow[] =>
  p.agents.flatMap(({ versions, name, ...a }) => [
    { ...a, key: a.agent, label: name || a.agent, version: 0 },
    ...versions.map((v) => ({ ...a, ...v, key: `${a.agent}-v${v.number}`, label: `v${v.number}`, version: v.number })),
  ]);

const OUTCOMES: Record<string, [string, string]> = { success: ["réussie", "réussies"], failure: ["échouée", "échouées"] };

/** How the finished assignments ended, in words: « 2 réussies · 1 échouée »; an outcome the console does not know, as the brick above says it. */
export const comparedOutcomes = (outcomes: Record<string, number>): string =>
  Object.entries(outcomes).map(([o, n]) => `${n} ${OUTCOMES[o]?.[n > 1 ? 1 : 0] ?? o}`).join(" · ") || "—";

/** The windows an agent's costs are read over, by the days they take: 30 is the brick's own, "all" starts at the first session. */
export type CostWindow = "7" | "30" | "90" | "all";
export const COST_WINDOWS: { id: CostWindow; label: string }[] = [
  { id: "7", label: "7 jours" }, { id: "30", label: "30 jours" }, { id: "90", label: "90 jours" }, { id: "all", label: "Tout" },
];

/** The window the URL asks for; none, or an odd one, is 30 days. */
export const costWindow = (query: AgentQuery): CostWindow => COST_WINDOWS.find((w) => w.id === first(query.window))?.id ?? "30";

/** What goes into the URL: nothing for 30 days. */
export const costWindowQuery = (w: CostWindow): Record<string, string> => (w === "30" ? {} : { window: w });

/** What the gateway is asked for a window ending today: nothing for 30 days (its own), the first day for 7 or 90, an empty one for all. */
export const toCostsQuery = (w: CostWindow, today: Date = new Date()): Record<string, string> => {
  if (w === "30") return {};
  if (w === "all") return { since: "" };
  return { since: new Date(today.getTime() - (Number(w) - 1) * 86_400_000).toISOString().slice(0, 10) };
};

/** The bars of the histogram of what a session costs: each from-to in dollars, with its number of sessions. */
export const costBars = (c: AgentCosts) =>
  c.sessions.histogram.map((b, i) => ({ key: i, label: `${usd(b.low)} à ${usd(b.high)}`, value: b.count, text: String(b.count) }));

/** The bars of the histogram of the runs it takes to solve a task: a bar for each number of runs, with its assignments. */
export const runBars = (c: AgentCosts) =>
  c.runs.histogram.map((b) => ({ key: b.runs, label: `${b.runs} run(s)`, value: b.count, text: String(b.count) }));

/** The bars of the series: a day each, the dollars its sessions cost. */
export const costDays = (c: AgentCosts) =>
  c.series.map((d) => ({ key: d.day, label: d.day, value: d.cost_usd, text: `${usd(d.cost_usd)} · ${d.sessions} session(s)` }));

/** Where a conversation of the agent is held, from its owner: « instance » for the Director's own (ADR 0050); for any other, the name the brick gives
 *  its owner (`AgentDetail.places`), the owner as the brick wrote it when it names none. */
export const agentPlace = (owner: string, places: Readonly<Record<string, string>>): string => (owner === "director" ? "instance" : (places[owner] ?? owner));
