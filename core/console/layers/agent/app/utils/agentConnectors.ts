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

/** The line to write in the agent's file to restrict it to `servers`. */
export const mcpLine = (servers: readonly string[]): string => `mcp = [${servers.map((s) => JSON.stringify(s)).join(", ")}]`;

/** The session of a line's last run, as the Session layer's link wants it (by its id, shown by what a person reads). */
export const connectorSession = (l: Pick<ConnectorLine, "session" | "session_name">): SessionView =>
  ({ id: l.session, name: l.session_name, label: l.session_name, archived: false }) as SessionView;

/** A variable a server's definition names, as the line shows it: its name alone (the value never reaches the console), and « absente » when `.env.local` gives it none. */
export const connectorVariable = (v: ConnectorVariable, { t }: Tongue): { text: string; title: string; absent: boolean } =>
  v.present ? { text: v.name, title: "", absent: false } : { text: t("agent.connector.catalogue.variableAbsent", { name: v.name }), title: t("agent.connector.catalogue.absentTitle"), absent: true };

/** Where a connector the runs saw comes from, in a word: the domain says `claude.ai` or `account`. */
export const connectorSource = (source: string, { t }: Tongue): string => (source === "claude.ai" ? t("agent.connector.catalogue.sourceClaudeAi") : t("agent.connector.catalogue.sourceAccount"));

/** What the catalogue's head counts: the servers per state in the tally's order, the agents that use one, and the variables absent. */
export const connectorSummary = (c: Pick<ConnectorCatalogue, "entries">, tongue: Tongue) => {
  const tally = connectorTally({ lines: c.entries.map((e) => ({ ...e, status: "" })), leaks: [] }, tongue);
  const agents = new Set(c.entries.flatMap((e) => e.uses.map((u) => u.agent)));
  const absent = c.entries.reduce((n, e) => n + e.variables.filter((v) => !v.present).length, 0);
  return { states: tally, agents: agents.size, absent };
};

/** Whether a server shows under the term: its name, its variables, the agents that use it. No source: a server of `mcp.toml` is the instance's own. */
export const connectorMatch = (e: Pick<ConnectorEntry, "server" | "uses" | "variables">, filter: LibraryFilter): boolean =>
  libraryFits({ ...filter, source: "" }, "", e.server, ...e.variables.map((v) => v.name), ...e.uses.map((u) => u.agent_name));

/** Whether a connector the runs saw shows under the term: its name and its source. */
export const seenMatch = (s: Pick<ConnectorSeen, "server" | "source">, filter: LibraryFilter): boolean => libraryFits({ ...filter, source: "" }, "", s.server, s.source);

/** What the view holds, for its tab: the servers of the instance that answer the term, as one tally (they come from no source). */
export const connectorsTally = (c: Pick<ConnectorCatalogue, "entries">, q = ""): Tally => tallyBy(c.entries.filter((e) => connectorMatch(e, { source: "", q })), () => "");

/** The page of a server: the one address that knows it. */
export const connectorPath = (name: string) => `/library/connectors/${encodeURIComponent(name)}`;

/** An agent's mode on a server, as a pill: `strict` (its key names it), `account` (it has no key and the account's gave it), else `unread` (Vibe). */
export const connectorMode = (mode: string, { t }: Tongue): { icon: string; label: string } =>
  mode === "strict" ? { icon: "i-lucide-shield", label: t("agent.connector.page.modeStrict") }
    : mode === "account" ? { icon: "i-lucide-cloud", label: t("agent.connector.page.modeAccount") }
      : { icon: "i-lucide-circle-minus", label: t("agent.connector.page.modeUnread") };
