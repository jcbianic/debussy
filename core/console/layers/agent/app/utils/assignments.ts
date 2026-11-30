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
export type PersonaView = Schemas["PersonaView"];
export type AgentEdit = Schemas["AgentEdit"];   // what an edit changes: a field left out is not touched
export type AgentEdited = Schemas["AgentEdited"];
export type AgentDetail = Schemas["AgentDetail"];
export type AgentPost = Schemas["AgentPost"];
export type AgentCosts = Schemas["AgentCosts"];
export type AgentAssignment = Schemas["AgentAssignment"];
export type AgentAssignments = Schemas["AgentAssignments"];
export type Among = "given" | "received";   // the two lists of the Delegations tab
export type AgentVersion = AgentDetail["versions"][number];
export type AgentTalk = { conversation?: string; new?: boolean; document?: string };   // who a message is for: a conversation by its name, or a new one
export type Learning = Schemas["Learning"];
export type LearningAmong = NonNullable<Learning["among"]>;

/** The agents' page (the former Organisation page): with `agentPath`, the only place that knows its address. */
export const organisationPath = () => "/agents";

/** An agent's page, by its id. */
export const agentPath = (id: string) => `${organisationPath()}/${encodeURIComponent(id)}`;

export type AgentTab = "assignments" | "delegations" | "versions" | "skills" | "connectors" | "documents" | "costs" | "instructions";
const TABS: readonly AgentTab[] = ["assignments", "delegations", "versions", "skills", "connectors", "documents", "costs", "instructions"];
type AgentQuery = Record<string, string | (string | null)[] | null | undefined>;
const first = (v: AgentQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

/** The view the URL asks for; none, or an odd one, is its assignments. */
export const agentTab = (query: AgentQuery): AgentTab => TABS.find((t) => t === first(query.view)) ?? "assignments";

/** The version open in its Versions view (`?version=`): a whole number from 1; anywhere else, or odd, none (the list). */
export const agentVersion = (query: AgentQuery): number | null => {
  const n = /^[1-9]\d*$/.test(first(query.version) ?? "") ? Number(first(query.version)) : null;
  return agentTab(query) === "versions" ? n : null;
};

/** Two texts line by line (the longest common run kept): each line `same`, `del` (only before) or `add` (only after), a line removed before the one that replaces it. */
export const lineDiff = (before: string, after: string): { kind: "same" | "del" | "add"; text: string }[] => {
  const a = before ? before.split("\n") : [], b = after ? after.split("\n") : [];
  const lcs = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) lcs[i]![j] = a[i] === b[j] ? lcs[i + 1]![j + 1]! + 1 : Math.max(lcs[i + 1]![j]!, lcs[i]![j + 1]!);
  const out: { kind: "same" | "del" | "add"; text: string }[] = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push({ kind: "same", text: a[i++]! }); j++; }
    else if (i < a.length && (j === b.length || lcs[i + 1]![j]! >= lcs[i]![j + 1]!)) out.push({ kind: "del", text: a[i++]! });
    else out.push({ kind: "add", text: b[j++]! });
  }
  return out;
};

/** What a list of permissions gains and loses from a version to the next (unwritten reads as none). */
export const listChange = (before: string[] | null | undefined, after: string[] | null | undefined): { added: string[]; removed: string[] } => {
  const [x, y] = [before ?? [], after ?? []];
  return { added: y.filter((n) => !x.includes(n)), removed: x.filter((n) => !y.includes(n)) };
};

/** What goes into the URL: nothing for its assignments, so that an agent has a plain address. */
export const agentTabQuery = (tab: AgentTab): Record<string, string> => (tab === "assignments" ? {} : { view: tab });

/** The views of an agent's page, each list with its count, said in the reader's language. `connectors`: what its tab counts, and how many of its
 *  connectors are to settle, which marks the tab (`alert`, the words a screen reader gets). */
export const agentTabs = (
  assignments: number, versions: number, delegations = 0, skills = 0, documents = 0, connectors: { count: string; problems: number } = { count: "0", problems: 0 }, { t }: Tongue,
): { id: AgentTab; label: string; hint: string; alert?: string }[] => [
  { id: "assignments", label: t("agent.tab.assignments", { n: assignments }), hint: t("agent.tabHint.assignments") },
  { id: "delegations", label: t("agent.tab.delegations", { n: delegations }), hint: t("agent.tabHint.delegations") },
  { id: "versions", label: t("agent.tab.versions", { n: versions }), hint: t("agent.tabHint.versions") },
  { id: "skills", label: t("agent.tab.skills", { n: skills }), hint: t("agent.tabHint.skills") },
  { id: "connectors", label: t("agent.tab.connectors", { n: connectors.count }), hint: t("agent.tabHint.connectors"), ...(connectors.problems ? { alert: t("agent.tab.toSettle", { n: connectors.problems }) } : {}) },
  { id: "documents", label: t("agent.tab.documents", { n: documents }), hint: t("agent.tabHint.documents") },
  { id: "costs", label: t("agent.tab.costs"), hint: t("agent.tabHint.costs") },
  { id: "instructions", label: t("agent.tab.instructions"), hint: t("agent.tabHint.instructions") },
];

/** An agent page's commands (ADR 0031): a view each. The page declares them in its meta and gives them their acts (`agentActs`). */
export const AGENT_COMMANDS: PageCommands = { page: tk("agent.one"), list: [
  { id: "agent.assignments", label: tk("agent.commands.assignments"), icon: "i-lucide-briefcase", keys: ["a"] },
  { id: "agent.delegations", label: tk("agent.commands.delegations"), icon: "i-lucide-git-fork", keys: ["d"] },
  { id: "agent.versions", label: tk("agent.commands.versions"), icon: "i-lucide-history", keys: ["v"] },
  { id: "agent.skills", label: tk("agent.commands.skills"), icon: "i-lucide-puzzle", keys: ["k"] },
  { id: "agent.connectors", label: tk("agent.commands.connectors"), icon: "i-lucide-plug", keys: ["n"] },
  { id: "agent.documents", label: tk("agent.commands.documents"), icon: "i-lucide-file-text", keys: ["m"] },
  { id: "agent.costs", label: tk("agent.commands.costs"), icon: "i-lucide-chart-column", keys: ["c"] },
  { id: "agent.window.7", label: tk("agent.commands.window7"), icon: "i-lucide-calendar-range", keys: ["w 7"] },
  { id: "agent.window.30", label: tk("agent.commands.window30"), icon: "i-lucide-calendar-range", keys: ["w 3"] },
  { id: "agent.window.90", label: tk("agent.commands.window90"), icon: "i-lucide-calendar-range", keys: ["w 9"] },
  { id: "agent.window.all", label: tk("agent.commands.windowAll"), icon: "i-lucide-calendar-range", keys: ["w a"] },
  { id: "agent.instructions", label: tk("agent.commands.instructions"), icon: "i-lucide-scroll-text", keys: ["i"] },
  { id: "agent.edit", label: tk("agent.commands.edit"), icon: "i-lucide-pencil", keys: ["e"] },
  { id: "agent.learn", label: tk("agent.commands.learn"), icon: "i-lucide-sparkles", keys: ["l"] },
] };

export const agentActs = (show: (t: AgentTab) => void, learn: () => void, window: (w: CostWindow) => void, edit: () => void = () => {}) => ({
  "agent.skills": () => show("skills"), "agent.connectors": () => show("connectors"), "agent.documents": () => show("documents"), "agent.costs": () => show("costs"), "agent.window.7": () => window("7"), "agent.window.30": () => window("30"), "agent.window.90": () => window("90"),
  "agent.window.all": () => window("all"),
  "agent.assignments": () => show("assignments"), "agent.delegations": () => show("delegations"), "agent.versions": () => show("versions"),
  "agent.instructions": () => show("instructions"), "agent.learn": learn, "agent.edit": edit,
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
