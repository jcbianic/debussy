// An agent's MCP connectors in the console, without Vue or Nuxt (ADR 0098): the brick's shapes, and how a state, a count of calls and the
// line to write in the agent's file are said. The state of each line is Agent's (`model.connectors`, one rule, lines sorted worst first):
// the console draws what it is given and judges nothing.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import { libraryFits, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";

export type AgentConnectors = Schemas["AgentConnectors"];
export type ConnectorLine = Schemas["ConnectorLine"];
export type ConnectorCatalogue = Schemas["ConnectorCatalogue"];
export type ConnectorEntry = Schemas["ConnectorEntry"];
export type ConnectorSeen = Schemas["ConnectorSeen"];
export type StrictPlan = Schemas["StrictPlan"];
export type ConnectorPage = Schemas["ConnectorPage"];
export type ConnectorUse = Schemas["ConnectorUse"];
export type ConnectorVariable = Schemas["ConnectorVariable"];
type SessionView = Schemas["SessionView"];

const STATES: Record<string, { tone: Tone; icon: string; label: MessageKey; many: MessageKey }> = {
  connected: { tone: "ok", icon: "i-lucide-circle-check", label: tk("agent.connector.state.connected"), many: tk("agent.connector.states.connected") },
  failed: { tone: "bad", icon: "i-lucide-circle-x", label: tk("agent.connector.state.failed"), many: tk("agent.connector.states.failed") },
  undefined: { tone: "warn", icon: "i-lucide-file-question", label: tk("agent.connector.state.undefined"), many: tk("agent.connector.states.undefined") },
  unknown: { tone: "neutral", icon: "i-lucide-circle-dashed", label: tk("agent.connector.state.unknown"), many: tk("agent.connector.states.unknown") },
  undeclared: { tone: "bad", icon: "i-lucide-triangle-alert", label: tk("agent.connector.state.undeclared"), many: tk("agent.connector.states.undeclared") },
  unread: { tone: "neutral", icon: "i-lucide-circle-minus", label: tk("agent.connector.state.unread"), many: tk("agent.connector.states.unread") },
};
const TALLY_ORDER = ["connected", "failed", "undefined", "unknown", "undeclared", "unread"];

/** A state as a pill: its icon and its word, and the tone the theme tints it with (never the colour alone). A state the console does not know is `unknown`. */
export const connectorState = (state: string, { label }: Tongue): { icon: string; label: string; tone: Tone } => {
  const s = STATES[state] ?? STATES.unknown!;
  return { icon: s.icon, label: label(s.label), tone: s.tone };
};

/** How many servers are in each state, the leaks as `undeclared`, in a fixed order; the word agrees with the number. */
export const connectorTally = (c: Pick<AgentConnectors, "lines" | "leaks">, tongue: Tongue) => {
  const counts = new Map<string, number>();
  for (const l of [...c.lines, ...c.leaks]) counts.set(l.state, (counts.get(l.state) ?? 0) + 1);
  return TALLY_ORDER.filter((state) => counts.has(state)).map((state) => {
    const n = counts.get(state)!;
    return { ...connectorState(state, tongue), state, n, label: tongue.label(n > 1 ? STATES[state]!.many : STATES[state]!.label) };
  });
};

/** What the tab counts: the servers its key names, « compte » when it names none (its sessions get the account's). */
export const connectorCount = (c: Pick<AgentConnectors, "declared">, { t }: Tongue): string => (c.declared == null ? t("agent.connector.account") : String(c.declared.length));

/** The calls of a server over the window, in marks and for a screen reader; a server whose calls are not read (Vibe) says nothing. */
export const connectorCalls = (l: Pick<ConnectorLine, "state" | "ok" | "ko">, { t }: Tongue): { text: string; label: string } =>
  l.state === "unread" ? { text: "—", label: t("agent.connector.callsUnread") } : { text: `${l.ok} ✓ · ${l.ko} ✕`, label: t("agent.connector.callsLabel", { ok: l.ok, ko: l.ko }) };

/** The session of a line's last run, as the Session layer's link wants it (by its id, shown by what a person reads). */
export const connectorSession = (l: Pick<ConnectorLine, "session" | "session_name">): SessionView =>
  ({ id: l.session, name: l.session_name, label: l.session_name, archived: false }) as SessionView;

/** A variable a server's definition names, as the line shows it: its name alone (the value never reaches the console), and « absente » when `.env.local` gives it none. */
export const connectorVariable = (v: ConnectorVariable, { t }: Tongue): { text: string; title: string; absent: boolean } =>
  v.present ? { text: v.name, title: "", absent: false } : { text: t("agent.connector.catalogue.variableAbsent", { name: v.name }), title: t("agent.connector.catalogue.absentTitle"), absent: true };

/** Where a connector the runs saw comes from, in a word: the domain says `claude.ai` or `account`. */
export const connectorSource = (source: string, { t }: Tongue): string => (source === "claude.ai" ? t("agent.connector.catalogue.sourceClaudeAi") : t("agent.connector.catalogue.sourceAccount"));

/** What the catalogue's head counts, as the brick counted it (`tally` worst first, `using`, `absent`): the states dressed as pills. */
export const connectorSummary = (c: Pick<ConnectorCatalogue, "tally" | "using" | "absent">, tongue: Tongue) => ({
  states: c.tally.map(({ state, n }) => ({ ...connectorState(state, tongue), state, n, label: tongue.label(n > 1 ? STATES[state]!.many : STATES[state]!.label) })),
  agents: c.using,
  absent: c.absent,
});

/** Whether a server shows under the term: its name, its variables, the agents that use it. No source: a server of `mcp.toml` is the instance's own. */
export const connectorMatch = (e: Pick<ConnectorEntry, "server" | "uses" | "variables">, filter: LibraryFilter): boolean =>
  libraryFits({ ...filter, source: "" }, "", e.server, ...e.variables.map((v) => v.name), ...e.uses.map((u) => u.agent_name));

/** Whether a connector the runs saw shows under the term: its name and its source. */
export const seenMatch = (s: Pick<ConnectorSeen, "server" | "source">, filter: LibraryFilter): boolean => libraryFits({ ...filter, source: "" }, "", s.server, s.source);

/** What the view holds, for its tab: the servers of the instance that answer the term, as one tally (they come from no source). */
export const connectorsTally = (c: Pick<ConnectorCatalogue, "entries">, q = ""): Tally => tallyBy(c.entries.filter((e) => connectorMatch(e, { source: "", q })), () => "");

/** The page of a server: the one address that knows it. */
export const connectorPath = (name: string) => `/library/connectors/${encodeURIComponent(name)}`;

/** An agent's mode, as a pill: `strict` (its key names it), `none` (`mcp = []`), `account` (it has no key and the account's gave it), else `unread` (Vibe). */
export const connectorMode = (mode: string, { t }: Tongue): { icon: string; label: string } =>
  mode === "strict" ? { icon: "i-lucide-shield", label: t("agent.connector.page.modeStrict") }
    : mode === "account" ? { icon: "i-lucide-cloud", label: t("agent.connector.page.modeAccount") }
      : mode === "none" ? { icon: "i-lucide-circle-slash", label: t("agent.connector.page.modeNone") }
      : { icon: "i-lucide-circle-minus", label: t("agent.connector.page.modeUnread") };

/** What an agent's key says: `strict` (it names servers), `none` (`mcp = []`), `account` (no key: its sessions get the account's), `unread` (its harness ignores it). */
export const keyMode = (c: Pick<AgentConnectors, "declared" | "unread">): "strict" | "none" | "account" | "unread" =>
  c.unread ? "unread" : c.declared == null ? "account" : c.declared.length ? "strict" : "none";

/** What passing to strict with `picked` kept would do, from the plan the brick drew: how many of the account's are kept, lost, and of those lost how many served
 *  in the window; the lost ones themselves, those called, the never called being only a count. */
export const strictCounts = (plan: Pick<StrictPlan, "account" | "loses" | "never_called">, picked: readonly string[]) => {
  const lost = plan.loses.filter((l) => !picked.includes(l.server));
  return { kept: picked.length, lost: lost.length + plan.never_called, used: lost.filter((l) => l.ok + l.ko > 0).length, lose: lost };
};

/** The servers `mcp.toml` defines that the key does not yet name, in the catalogue's order: what « Attacher » offers. */
export const attachable = (c: Pick<ConnectorCatalogue, "entries">, declared: readonly string[] | null): ConnectorEntry[] =>
  c.entries.filter((e) => e.defined && !(declared ?? []).includes(e.server));

/** An agent « Ajouter à un agent » offers: its id and name, whether its key names the server, its mode, and whether the act is out of reach (its harness ignores `mcp`). */
export interface ConnectorTarget { id: string; name: string; named: boolean; mode: "strict" | "none" | "account" | "unread"; unread: boolean }

/** The agents a server may be added to: those the instance's files declare, each ticked where its key names the server. An agent whose use of the server says
 *  `unread` is one whose harness ignores `mcp`: it is offered, disabled. */
export const connectorTargets = (listing: { agents: readonly { id: string; shown: string; declared_by: readonly string[]; mcp?: readonly string[] | null }[] } | null | undefined, entry: Pick<ConnectorEntry, "server" | "uses">): ConnectorTarget[] =>
  (listing?.agents ?? []).filter((a) => a.declared_by.includes("instance")).map((a) => {
    const unread = entry.uses.some((u) => u.agent === a.id && u.mode === "unread");
    const mode = unread ? "unread" : a.mcp == null ? "account" : a.mcp.length ? "strict" : "none";
    return { id: a.id, name: a.shown, named: !!a.mcp?.includes(entry.server), mode, unread };
  });
