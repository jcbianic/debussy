import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import { isDirectorKey } from "../../../../app/utils/role.ts";
import { agentVoice, directorVoice, engineVoice, type DirectorSpeaker, type Persona, type Voice } from "../../../../app/utils/persona.ts";
import { isRunning, statusTone, type Detail, type InForceView, type MessageView, type RunStatus, type RunView, type ToolView, type Trace, type TraceStep } from "./sessions.ts";

export interface ChatRun {
  n: number; id: string; status: RunStatus; live: boolean; failed: boolean; start: string; end: string | null; cost: number | null;
  models: RunView["models"]; debussy: string; applied: boolean | null; turns: number | null; asked: MessageView[]; steps: TraceStep[]; result: string;
}
export interface Who { director: DirectorSpeaker | null; agents: Record<string, Persona | null> }
export interface Chat {
  runs: ChatRun[]; queue: MessageView[]; last: ChatRun | null; persona?: Persona | null; who?: Who; harness?: string;
  waiting: boolean;
  /** The text in force for the session, the one it was born with (never the last text given), and when the session was born. */
  inForce?: InForceView; started?: string;
}

export type Report = NonNullable<MessageView["report"]>;
export interface Speaker { voice: Voice; side: "left" | "right"; bubble: "out" | "other" | "peer"; by: string }

export const isSessionSender = (sender: string) => !isDirectorKey(sender) && sender !== "external" && !sender.includes(":");

/** Who says a message, on which side and in which tint, and the name its foot signs (`by`). The reader alone speaks from the right; another Director speaks from
 *  the left under their own name, an anonymous one under the console's word. While the reader is not known (their persona unread), a Director is taken for them. */
export function senderSpeaker(m: Pick<MessageView, "sender" | "sender_name">, who: Who | undefined, tongue: Pick<Tongue, "t">): Speaker {
  const as = (voice: Voice, rest: Omit<Speaker, "voice" | "by">, by = voice.name): Speaker => ({ voice, ...rest, by });
  if (isDirectorKey(m.sender)) {
    const reader = who?.director;
    if (!reader || reader.key === m.sender) return as(directorVoice(reader, tongue), { side: "right", bubble: "out" });
    return as({ name: m.sender.includes(":") ? m.sender_name : directorVoice(null, tongue).name, face: null }, { side: "left", bubble: "peer" });
  }
  if (m.sender.startsWith("engine:")) return as(engineVoice(tongue), { side: "left", bubble: "other" });
  const persona = who?.agents[m.sender] ?? null;
  return as(persona ? agentVoice(persona) : { name: m.sender_name, face: null }, { side: "left", bubble: "other" }, m.sender_name);
}

/** Who a report says ended: the agent by its own name, else the name its message is signed by. */
export const reporter = (m: Pick<MessageView, "sender" | "sender_name">, who?: Who) => who?.agents[m.sender]?.name ?? m.sender_name;

/** What the cost of a run is made of, a line a model; one it did not name is marked as asked for. */
export const costTitle = (models: ChatRun["models"], usd: (n: number) => string, { t }: Pick<Tongue, "t">) =>
  models.map((m) => `${m.model} · ${usd(m.cost_usd)}${m.estimated ? ` (${t("session.runs.modelAsked")})` : ""}`).join("\n");

export const toolName = (name: string) => (/^mcp__[^_]/.test(name) ? name.slice(5).split("__").join(" · ") : name);

const COUNTED = { notes: tk("session.work.notes"), tools: tk("session.work.tools"), failures: tk("session.work.failures") } as const;

export function runWork(steps: readonly TraceStep[], { label }: Tongue): { count: string; tools: string; latest: string } {
  const counted = (n: number, key: keyof typeof COUNTED) => (n ? label(COUNTED[key], { n }) : "");
  const tools = steps.flatMap((s) => (s.tool ? [s.tool] : []));
  const says = steps.flatMap((s) => (s.tool ? [] : [s.say]));
  const count = [counted(says.length, "notes"), counted(tools.length, "tools"), counted(tools.filter((x) => !x.ok).length, "failures")];
  return { count: count.filter(Boolean).join(" · "), tools: toolSummary(tools.map((t) => ({ ...t, name: toolName(t.name) }))), latest: says[says.length - 1] ?? "" };
}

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

export function currentRun(anchors: readonly { n: number; top: number }[], scrollTop: number, atBottom: boolean, slack = 24): number {
  if (!anchors.length) return 0;
  if (atBottom) return anchors[anchors.length - 1]!.n;
  const passed = anchors.filter((a) => a.top - scrollTop <= slack);
  return (passed[passed.length - 1] ?? anchors[0]!).n;
}

/** The run bar is one line whatever the volume; only beyond this number of runs does it add its timeline of ticks. */
export const TICKS_AFTER = 12;
export const ticksShown = (count: number) => count > TICKS_AFTER;

const ICONS: Record<string, string> = {
  Read: "i-lucide-file-text", Grep: "i-lucide-search", Glob: "i-lucide-folder-search", Edit: "i-lucide-pencil", Write: "i-lucide-file-plus",
  Bash: "i-lucide-terminal", Skill: "i-lucide-sparkles", Agent: "i-lucide-bot", WebFetch: "i-lucide-globe", WebSearch: "i-lucide-globe",
};
export const toolIcon = (name: string) => ICONS[name] ?? "i-lucide-wrench";

/** How long the runs of a session took together, in ms, the one that goes on until `now`: what it worked, not what it stayed open. */
export const chatRunTime = (runs: readonly Pick<ChatRun, "start" | "end">[], now: number): number =>
  runs.reduce((sum, r) => sum + Math.max(0, (r.end ? Date.parse(r.end) : now) - Date.parse(r.start)), 0);

const WHY_MAX = 200;
/** Why the last run of a failed session failed, in one line: the first line of its result, its full stop off (a sentence goes on after it). */
export function chatFailure(last: Pick<ChatRun, "result" | "end" | "start"> | null): { at: string; why: string } | null {
  if (!last) return null;
  const line = last.result.trim().split("\n")[0]!.trim().replace(/\.$/, "");
  return { at: last.end ?? last.start, why: line.length > WHY_MAX ? `${line.slice(0, WHY_MAX)}…` : line };
}
