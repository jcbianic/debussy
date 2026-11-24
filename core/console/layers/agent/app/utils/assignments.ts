// The Agent brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts), and an agent's page: its address, its face's, its views and their commands (ADR 0031). An assignment is
// an agent given to an owner, played by sessions (ADR 0042): the console shows its current session through the Session brick's components.
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { usd, type Tongue } from "../../../../app/utils/format.ts";

export type AssignmentView = Schemas["AssignmentView"];
export type AssignmentListing = Schemas["AssignmentListing"];
export type AgentListing = Schemas["AgentListing"];
export type AgentView = AgentListing["agents"][number];   // a view nested in the listing: the schema has no name of its own for it in the console's use
export type AgentDetail = Schemas["AgentDetail"];
export type AgentPost = Schemas["AgentPost"];
export type AgentCosts = Schemas["AgentCosts"];
export type AgentAssignment = Schemas["AgentAssignment"];
export type AgentAssignments = Schemas["AgentAssignments"];
export const MISSIONS_PAGE = 50;   // the missions read at once, « Voir plus » reads the next
export const DELEGATIONS_PAGE = 50;   // the delegations of each list read at once, « Voir plus » reads the next
export type Among = "given" | "received";   // the two lists of the Delegations tab
export type AgentVersion = AgentDetail["versions"][number];
export type AgentProposal = AgentDetail["proposals"][number];
export type AgentTalk = { conversation?: string; new?: boolean; document?: string };   // who a message is for: a conversation by its name, or a new one
export type Learning = Schemas["Learning"];
export type LearningAmong = NonNullable<Learning["among"]>;
export type PostComparison = Schemas["PostComparison"];
export type AgentComparisons = Schemas["AgentComparisons"];
export type ComparedAgent = Schemas["ComparedAgent"];

/** The agents' page (the former Organisation page): with `agentPath`, the only place that knows its address. */
export const organisationPath = () => "/agents";

/** An agent's page, by its id. */
export const agentPath = (id: string) => `${organisationPath()}/${encodeURIComponent(id)}`;

export type AgentTab = "assignments" | "delegations" | "versions" | "skills" | "documents" | "costs" | "comparison" | "instructions" | "learning";
const TABS: readonly AgentTab[] = ["assignments", "delegations", "versions", "skills", "documents", "costs", "comparison", "instructions", "learning"];
type AgentQuery = Record<string, string | (string | null)[] | null | undefined>;
const first = (v: AgentQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

/** The view the URL asks for; none, or an odd one, is its assignments. */
export const agentTab = (query: AgentQuery): AgentTab => TABS.find((t) => t === first(query.view)) ?? "assignments";

/** What goes into the URL: nothing for its assignments, so that an agent has a plain address. */
export const agentTabQuery = (tab: AgentTab): Record<string, string> => (tab === "assignments" ? {} : { view: tab });

/** The views of an agent's page, each list with its count, said in the reader's language. */
export const agentTabs = (
  assignments: number, versions: number, posts: number, proposals = 0, delegations = 0, skills = 0, documents = 0, { t }: Tongue,
): { id: AgentTab; label: string; hint: string }[] => [
  { id: "assignments", label: t("agent.tab.assignments", { n: assignments }), hint: t("agent.tabHint.assignments") },
  { id: "delegations", label: t("agent.tab.delegations", { n: delegations }), hint: t("agent.tabHint.delegations") },
  { id: "versions", label: t("agent.tab.versions", { n: versions }), hint: t("agent.tabHint.versions") },
  { id: "skills", label: t("agent.tab.skills", { n: skills }), hint: t("agent.tabHint.skills") },
  { id: "documents", label: t("agent.tab.documents", { n: documents }), hint: t("agent.tabHint.documents") },
  { id: "costs", label: t("agent.tab.costs"), hint: t("agent.tabHint.costs") },
  { id: "comparison", label: t("agent.tab.comparison", { n: posts }), hint: t("agent.tabHint.comparison") },
  { id: "instructions", label: t("agent.tab.instructions"), hint: t("agent.tabHint.instructions") },
  { id: "learning", label: t("agent.tab.learning", { n: proposals }), hint: t("agent.tabHint.learning") },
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
export const LEARNING_AMONG: { id: LearningAmong; label: MessageKey }[] = [
  { id: "version", label: tk("agent.among.version") }, { id: "last", label: tk("agent.among.last") }, { id: "all", label: tk("agent.among.all") },
];

/** The dialog's choices, said in the reader's language. */
export const learningAmong = ({ label }: Tongue): { id: LearningAmong; label: string }[] => LEARNING_AMONG.map((a) => ({ id: a.id, label: label(a.label) }));

/** The dialog's form before the Director touches it: the assignments born of its version now, five when it is the last ones. */
export const emptyLearning = (): Required<Learning> => ({ among: "version", last: 5 });

/** What the gateway is sent: the count only when it counts. */
export const toLearningRequest = (f: Required<Learning>): Learning => (f.among === "last" ? { among: "last", last: f.last } : { among: f.among });

const CHANGED: Record<string, MessageKey> = {
  instructions: tk("agent.changed.instructions"), skills: tk("agent.changed.skills"), allowed_tools: tk("agent.changed.allowed_tools"), disallowed_tools: tk("agent.changed.disallowed_tools"),
};

/** Whether a proposal makes a new version, and what of the agent it changes; or the same version. */
export const agentProposalMakes = (p: Pick<AgentProposal, "version" | "changes">, { t, label }: Tongue): string =>
  p.version ? t("agent.proposal.newVersion", { changes: p.changes.map((c) => (CHANGED[c] ? label(CHANGED[c]) : c)).join(", ") }) : t("agent.proposal.sameVersion");

/** The Director's decision on a proposal, or that it waits for it. */
export const agentProposalDecision = (decision: string, { t }: Tongue): { label: string; tone: "warn" | "ok" | "neutral" } =>
  decision === "accepted" ? { label: t("agent.proposal.accepted"), tone: "ok" } : decision === "refused" ? { label: t("agent.proposal.refused"), tone: "neutral" } : { label: t("agent.proposal.waiting"), tone: "warn" };

/** A row of a post's comparison: an agent, then each of its versions under it, the figures the brick tallied (ADR 0042, D9). */
export type ComparedRow = Omit<ComparedAgent, "versions" | "name"> & { key: string; label: string; version: number };

/** The rows of a post's comparison, in the brick's order: each agent (by its name, else its id), then its versions, newest first. */
export const comparedRows = (p: PostComparison): ComparedRow[] =>
  p.agents.flatMap(({ versions, name, ...a }) => [
    { ...a, key: a.agent, label: name || a.agent, version: 0 },
    ...versions.map((v) => ({ ...a, ...v, key: `${a.agent}-v${v.number}`, label: `v${v.number}`, version: v.number })),
  ]);

const OUTCOMES: Record<string, MessageKey> = { success: tk("agent.outcome.success"), failure: tk("agent.outcome.failure") };

/** How the finished assignments ended, in words: « 2 réussies · 1 échouée »; an outcome the console does not know, as the brick above says it. */
export const comparedOutcomes = (outcomes: Record<string, number>, { label }: Tongue): string =>
  Object.entries(outcomes).map(([o, n]) => (OUTCOMES[o] ? label(OUTCOMES[o], { n }) : label(tk("agent.outcome.other"), { n, outcome: o }))).join(" · ") || "—";

/** The windows an agent's costs are read over, by the days they take: 30 is the brick's own, "all" starts at the first session. */
export type CostWindow = "7" | "30" | "90" | "all";
export const COST_WINDOWS: { id: CostWindow; label: MessageKey }[] = [
  { id: "7", label: tk("agent.windows.d7") }, { id: "30", label: tk("agent.windows.d30") }, { id: "90", label: tk("agent.windows.d90") }, { id: "all", label: tk("agent.windows.all") },
];

/** The windows to choose from, said in the reader's language. */
export const costWindows = ({ label }: Tongue): { id: CostWindow; label: string }[] => COST_WINDOWS.map((w) => ({ id: w.id, label: label(w.label) }));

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
export const costBars = (c: AgentCosts, { t }: Tongue) =>
  c.sessions.histogram.map((b, i) => ({ key: i, label: t("agent.cost.range", { low: usd(b.low), high: usd(b.high) }), value: b.count, text: String(b.count) }));

/** The bars of the histogram of the runs it takes to solve a task: a bar for each number of runs, with its assignments. */
export const runBars = (c: AgentCosts, { t }: Tongue) =>
  c.runs.histogram.map((b) => ({ key: b.runs, label: t("agent.cost.runs", { n: b.runs }), value: b.count, text: String(b.count) }));

/** The bars of the series: a day each, the dollars its sessions cost. */
export const costDays = (c: AgentCosts, { t }: Tongue) =>
  c.series.map((d) => ({ key: d.day, label: d.day, value: d.cost_usd, text: `${usd(d.cost_usd)} · ${t("agent.cost.session", { n: d.sessions })}` }));

/** Where a conversation of the agent is held, from its owner: « instance » for the Director's own (ADR 0050); for any other, the name the brick gives
 *  its owner (`AgentDetail.places`), the owner as the brick wrote it when it names none. */
export const agentPlace = (owner: string, places: Readonly<Record<string, string>>, { t }: Tongue): string => (owner === "director" ? t("agent.place.instance") : (places[owner] ?? owner));
