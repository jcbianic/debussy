// An agent's MCP connectors in the console, without Vue or Nuxt (ADR 0098): the brick's shapes, and how a state, a count of calls and the
// line to write in the agent's file are said. The state of each line is Agent's (`model.connectors`, one rule, lines sorted worst first):
// the console draws what it is given and judges nothing.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { SessionView } from "../../../session/app/utils/sessions.ts";
import type { Tongue } from "../../../../app/utils/format.ts";

export type AgentConnectors = Schemas["AgentConnectors"];
export type ConnectorLine = Schemas["ConnectorLine"];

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
export const connectorState = (state: string, { t }: Tongue): { icon: string; label: string; tone: Tone } => {
  const s = STATES[state] ?? STATES.unknown!;
  return { icon: s.icon, label: t(s.label), tone: s.tone };
};

/** How many servers are in each state, the leaks as `undeclared`, in a fixed order; the word agrees with the number. */
export const connectorTally = (c: Pick<AgentConnectors, "lines" | "leaks">, { t }: Tongue) => {
  const counts = new Map<string, number>();
  for (const l of [...c.lines, ...c.leaks]) counts.set(l.state, (counts.get(l.state) ?? 0) + 1);
  return TALLY_ORDER.filter((state) => counts.has(state)).map((state) => {
    const n = counts.get(state)!;
    return { ...connectorState(state, { t } as Tongue), state, n, label: t(n > 1 ? STATES[state]!.many : STATES[state]!.label) };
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
