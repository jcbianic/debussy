// A session's conversation, without Vue or Nuxt: from the gateway's two reads (Detail, light and read again and again; Trace, what the
// runs said and did, read again while a run goes) to the runs the conversation shows. A run carries what was asked of it (the messages
// it read), what it said on the way, its tool calls and its answer; the messages not read yet wait apart. Tested by `pnpm test`.
import { isRunning, type Detail, type MessageView, type RunStatus, type RunView, type ToolView, type Trace } from "./sessions.ts";

export interface ChatRun {
  n: number; id: string; status: RunStatus; live: boolean; start: string; end: string | null; cost: number | null; turns: number | null;
  asked: MessageView[]; says: string[]; tools: ToolView[]; order: string; result: string;
}
export interface Chat { runs: ChatRun[]; queue: MessageView[]; last: ChatRun | null }

/** « Read ×3, Edit, Bash »: a series of tools summed up by name, in order of first appearance. */
export function toolSummary(tools: readonly ToolView[]): string {
  const counts = new Map<string, number>();
  for (const t of tools) counts.set(t.name, (counts.get(t.name) ?? 0) + 1);
  return [...counts].map(([name, n]) => (n > 1 ? `${name} ×${n}` : name)).join(", ");
}

/** What a run returned: its result, or, if it was stopped without a result, the stop and its reason. */
function outcome(r: RunView): string {
  if (r.result || r.status !== "stopped") return r.result;
  return r.stop_reason ? `arrêté : ${r.stop_reason}` : "arrêté";
}

/** The conversation: a run per run of the ledger (the messages it read, what it said on the way and its tools taken from the trace when it
 * is there, its answer), the queue apart. */
export function buildChat(d: Detail, trace: Trace | null = null): Chat {
  const traced = new Map((trace?.runs ?? []).map((r) => [r.id, r]));
  const runs = d.runs.map((r): ChatRun => ({
    n: r.n, id: r.id, status: r.status, live: isRunning(r.status), start: r.started_at, end: r.ended_at, cost: r.cost_usd, turns: r.turns,
    asked: d.messages.filter((m) => m.run === r.id), says: traced.get(r.id)?.says ?? [], tools: traced.get(r.id)?.tools ?? [], order: traced.get(r.id)?.order ?? "", result: outcome(r),
  }));
  return { runs, queue: d.messages.filter((m) => m.state === "pending"), last: runs[runs.length - 1] ?? null };
}

/** The current run from the scroll position: the last whose marker went past the top; at the very bottom, the last run. */
export function currentRun(anchors: readonly { n: number; top: number }[], scrollTop: number, atBottom: boolean, slack = 24): number {
  if (!anchors.length) return 0;
  if (atBottom) return anchors[anchors.length - 1]!.n;
  const passed = anchors.filter((a) => a.top - scrollTop <= slack);
  return (passed[passed.length - 1] ?? anchors[0]!).n;
}

/** Up to this number of runs, the bar shows them flat; beyond it becomes compact (a fixed size whatever the volume). */
export const FLAT_MAX = 6;
export const isCompact = (count: number) => count > FLAT_MAX;

/** The icon of a Claude Code tool (static names: the icon tool finds them at build). */
const ICONS: Record<string, string> = {
  Read: "i-lucide-file-text", Grep: "i-lucide-search", Glob: "i-lucide-folder-search", Edit: "i-lucide-pencil", Write: "i-lucide-file-plus",
  Bash: "i-lucide-terminal", Skill: "i-lucide-sparkles", Agent: "i-lucide-bot", WebFetch: "i-lucide-globe", WebSearch: "i-lucide-globe",
};
export const toolIcon = (name: string) => ICONS[name] ?? "i-lucide-wrench";
