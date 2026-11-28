// A session's conversation, without Vue or Nuxt: from the gateway's two reads (Detail, light and read again and again; Trace, what the
// runs said and did, read again while a run goes) to the runs the conversation shows. A run carries what was asked of it (the messages
// it read), its steps (what it said on the way and the tools it called, in order) and its answer; the messages not read yet wait apart.
// Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import { isDirectorKey } from "../../../../app/utils/role.ts";
import { agentVoice, directorVoice, ENGINE_VOICE, type DirectorSpeaker, type Persona, type Voice } from "../../../../app/utils/persona.ts";
import { isRunning, statusTone, type Detail, type InForceView, type MessageView, type RunStatus, type RunView, type ToolView, type Trace, type TraceStep } from "./sessions.ts";

export interface ChatRun {
  n: number; id: string; status: RunStatus; live: boolean; failed: boolean; start: string; end: string | null; cost: number | null;
  models: RunView["models"]; debussy: string; applied: boolean | null; turns: number | null; asked: MessageView[]; steps: TraceStep[]; result: string;
}
/** Who the senders of a conversation are: the Director, and the persona read for each session that wrote (by its id; null when its owner is no agent). */
export interface Who { director: DirectorSpeaker | null; agents: Record<string, Persona | null> }
export interface Chat {
  runs: ChatRun[]; queue: MessageView[]; last: ChatRun | null; persona?: Persona | null; who?: Who; harness?: string;
  /** What waits will be read by a run to come: messages are queued and no run is live. */
  waiting: boolean;
  /** The text in force for the session, the one it was born with (never the last text given), and when the session was born. */
  inForce?: InForceView; started?: string;
}

/** A message's sender as it is drawn: its voice, the side it speaks from (the Director's, to the right; the others', to the left), its bubble. */
export interface Speaker { voice: Voice; side: "left" | "right"; bubble: "out" | "other" }

/** The senders that are a session (its key is its id: neither `director`, nor an engine's `engine:…`, nor any other `<kind>:<ref>`). */
export const isSessionSender = (sender: string) => !isDirectorKey(sender) && sender !== "external" && !sender.includes(":");

/** Who says a message, from its sender's key: the Director, the engine, a session (its owner's persona, or its name while it has none). */
export function senderSpeaker(m: Pick<MessageView, "sender" | "sender_name">, who?: Who): Speaker {
  if (isDirectorKey(m.sender)) return { voice: directorVoice(who?.director), side: "right", bubble: "out" };
  if (m.sender.startsWith("engine:")) return { voice: ENGINE_VOICE, side: "left", bubble: "other" };
  const persona = who?.agents[m.sender] ?? null;
  return { voice: persona ? agentVoice(persona) : { name: m.sender_name, face: null }, side: "left", bubble: "other" };
}

/** « github · create_pull_request »: a tool's name as a person reads it, a connector's tool under its connector. */
export const toolName = (name: string) => (/^mcp__[^_]/.test(name) ? name.slice(5).split("__").join(" · ") : name);

/** The counts of a run's steps, each a message with a plural: said by `label()`. */
const COUNTED = { notes: tk("session.work.notes"), tools: tk("session.work.tools"), failures: tk("session.work.failures") } as const;

/** What a run did on the way: counted (« 2 remarques · 7 outils · 1 échec »), its tools summed up, the last thing it said. */
export function runWork(steps: readonly TraceStep[], { label }: Tongue): { count: string; tools: string; latest: string } {
  const counted = (n: number, key: keyof typeof COUNTED) => (n ? label(COUNTED[key], { n }) : "");
  const tools = steps.flatMap((s) => (s.tool ? [s.tool] : []));
  const says = steps.flatMap((s) => (s.tool ? [] : [s.say]));
  const count = [counted(says.length, "notes"), counted(tools.length, "tools"), counted(tools.filter((x) => !x.ok).length, "failures")];
  return { count: count.filter(Boolean).join(" · "), tools: toolSummary(tools.map((t) => ({ ...t, name: toolName(t.name) }))), latest: says[says.length - 1] ?? "" };
}

/** « Read ×3, Edit, Bash »: a series of tools summed up by name, in order of first appearance. */
export function toolSummary(tools: readonly ToolView[]): string {
  const counts = new Map<string, number>();
  for (const t of tools) counts.set(t.name, (counts.get(t.name) ?? 0) + 1);
  return [...counts].map(([name, n]) => (n > 1 ? `${name} ×${n}` : name)).join(", ");
}

/** What a run returned: its result, or, if it was stopped without a result, the stop and its reason. */
function outcome(r: RunView, { t }: Tongue): string {
  if (r.result || r.status !== "stopped") return r.result;
  return r.stop_reason ? t("session.outcome.stoppedFor", { reason: r.stop_reason }) : t("session.outcome.stopped");
}

/** The conversation: a run per run of the ledger (the messages it read, its steps taken from the trace when it is there, its answer;
 * failed or lost, it failed), the queue apart; `persona`: the agent that speaks in it, none when no agent owns the session; `who`: the senders. */
export function buildChat(d: Detail, trace: Trace | null = null, persona: Persona | null = null, who: Who | undefined, tongue: Tongue): Chat {
  const traced = new Map((trace?.runs ?? []).map((r) => [r.id, r]));
  const runs = d.runs.map((r): ChatRun => ({
    n: r.n, id: r.id, status: r.status, live: isRunning(r.status), failed: statusTone(r.status) === "bad", start: r.started_at, end: r.ended_at,
    cost: r.cost_usd, models: r.models, debussy: r.debussy, applied: r.applied, turns: r.turns, asked: d.messages.filter((m) => m.run === r.id), steps: traced.get(r.id)?.steps ?? [], result: outcome(r, tongue),
  }));
  const queue = d.messages.filter((m) => m.state === "pending");
  return { runs, queue, last: runs[runs.length - 1] ?? null, persona, who, harness: d.session.harness, inForce: d.instructions, started: d.session.started_at, waiting: queue.length > 0 && !runs.some((r) => r.live) };
}

/** The current run from the scroll position: the last whose marker went past the top; at the very bottom, the last run. */
export function currentRun(anchors: readonly { n: number; top: number }[], scrollTop: number, atBottom: boolean, slack = 24): number {
  if (!anchors.length) return 0;
  if (atBottom) return anchors[anchors.length - 1]!.n;
  const passed = anchors.filter((a) => a.top - scrollTop <= slack);
  return (passed[passed.length - 1] ?? anchors[0]!).n;
}

/** The run bar is one line whatever the volume; only beyond this number of runs does it add its timeline of ticks. */
export const TICKS_AFTER = 12;
export const ticksShown = (count: number) => count > TICKS_AFTER;

/** The icon of a Claude Code tool (static names: the icon tool finds them at build). */
const ICONS: Record<string, string> = {
  Read: "i-lucide-file-text", Grep: "i-lucide-search", Glob: "i-lucide-folder-search", Edit: "i-lucide-pencil", Write: "i-lucide-file-plus",
  Bash: "i-lucide-terminal", Skill: "i-lucide-sparkles", Agent: "i-lucide-bot", WebFetch: "i-lucide-globe", WebSearch: "i-lucide-globe",
};
export const toolIcon = (name: string) => ICONS[name] ?? "i-lucide-wrench";
