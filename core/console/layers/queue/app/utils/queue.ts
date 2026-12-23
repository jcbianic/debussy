import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import type { Tone } from "~/utils/tone";
import { duration, hour, lasting, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type QueueJob = Schemas["JobView"];
export type QueueState = QueueJob["state"];
export type QueueCeilings = Schemas["QueueCeilings"];
export type SetQueueCeilings = Schemas["SetQueueCeilings"];
export type QueueOutput = Schemas["OutputView"];

const STATE_WORDS: Record<QueueState, MessageKey> = {
  queued: tk("queue.state.queued"),
  running: tk("queue.state.running"),
  done: tk("queue.state.done"),
  cancelled: tk("queue.state.cancelled"),
  expired: tk("queue.state.expired"),
};

export const queueStateWords = (state: QueueState, { label }: Tongue): string => label(STATE_WORDS[state]);

export const queueWorking = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state === "running");
export const queueWaiting = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state === "queued").sort((a, b) => (a.place ?? 0) - (b.place ?? 0));
/** the gateway gives them in the order they were asked */
export const queueRecent = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state !== "queued" && j.state !== "running").reverse();
export const queueBusy = (jobs: readonly QueueJob[]): boolean => jobs.some((j) => j.state === "queued" || j.state === "running");

export const queueWaited = (j: QueueJob, now: number, tongue: Tongue): string => duration(j.requested_at, j.started_at ?? j.ended_at, now, tongue);

export const queueRan = (j: QueueJob, now: number, tongue: Tongue): string => (j.started_at ? duration(j.started_at, j.ended_at, now, tongue) : "");

export function queueRemaining(j: QueueJob, now: number, tongue: Tongue): string {
  const { t } = tongue;
  if (j.state !== "running" || !j.started_at) return "";
  const left = j.timeout_s - (now - Date.parse(j.started_at)) / 1000;
  return left > 0 ? t("queue.left", { time: lasting(left, tongue) }) : t("queue.state.expired");
}

export function queueGio(mib: number, { t, language }: Tongue, decimals = 1): string {
  const gio = mib / 1024;
  return t("queue.size", { n: Number.isInteger(gio) ? gio : language === "fr" ? gio.toFixed(decimals).replace(".", ",") : gio.toFixed(decimals) });
}

/** a dash for a job never measured (too short, or from before the measure); Mio under a tenth of a Gio */
export function queuePeak(j: QueueJob, tongue: Tongue): string {
  const { t } = tongue;
  if (j.peak_mib === null) return "—";
  return j.peak_mib > 0 && j.peak_mib < 102.4 ? t("queue.sizeMio", { n: Math.round(j.peak_mib) }) : queueGio(j.peak_mib, tongue);
}

/** the domain's `ending` is the one definition (the card's timeline reads it too) */
export function queueEnded(j: QueueJob, tongue: Tongue): string {
  const { t } = tongue;
  switch (j.ending) {
    case "memory": return j.peak_mib === null ? t("queue.ended.memory", { limit: queueGio(j.mem_limit_mib, tongue) }) : t("queue.ended.memoryPeak", { peak: queueGio(j.peak_mib, tongue), limit: queueGio(j.mem_limit_mib, tongue) });
    case "lost": return t("queue.ended.lost");
    case "ok": return t("queue.ended.done");
    case "failed": return t("queue.ended.failed", { code: j.returncode });
    case "expired": return t("queue.ended.expired");
    default: return t("queue.ended.cancelled");
  }
}

export function queueTone(j: QueueJob): Tone {
  switch (j.ending) {
    case "memory": case "lost": case "failed": return "bad";
    case "ok": return "ok";
    case "expired": return "warn";
    case "cancelled": return "neutral";
    default: return j.state === "running" ? "active" : "neutral";
  }
}

const SOURCE_WORDS = { ledger: tk("queue.source.ledger"), env: tk("queue.source.env"), default: tk("queue.source.default") } as const;
export const queueSourceWords = (source: QueueCeilings["cap_source"], { label }: Tongue): string => label(SOURCE_WORDS[source]);

/** the memory a job may weigh now, and where it comes from: by default a quarter of the machine's, which the figure alone would not say */
export function queueMemWords(c: Pick<QueueCeilings, "mem_mib" | "mem_source">, tongue: Tongue): string {
  const { t } = tongue;
  return t("queue.memNow", { size: c.mem_mib ? queueGio(c.mem_mib, tongue, 2) : t("queue.memNone"), source: c.mem_source === "default" ? t("queue.memDefault") : queueSourceWords(c.mem_source, tongue) });
}

/** the gateway keeps seconds */
export const queueMinutes = (seconds: number): number => Math.round(seconds / 60);

export const queuePauseLabel = (pausedAt: string | null, { t }: Tongue): string => (pausedAt ? t("queue.pausing.resume") : t("queue.pausing.pause"));

export const queuePausedSince = (pausedAt: string | null, zone: string, { t }: Tongue): string => (pausedAt ? t("queue.pausing.since", { time: hour(pausedAt, zone) }) : "");

export const QUEUE_COMMANDS: PageCommands = { page: tk("queue.title"), list: [
  { id: "queue.pause", label: tk("queue.pausing.command"), icon: "i-lucide-circle-pause", keys: ["shift+p"] },
] };

const PLACE_PAGES: Record<string, string> = { card: "/cards", board: "/boards" };
/** `owner_where`'s opaque key: `agent:<id>`, `card:<n>`, `board:<id>`; none for a kind with no page */
export function queuePlacePath(key: string, agentPage: (id: string) => string): string | null {
  const [kind = "", ...rest] = key.split(":");
  if (!rest.length) return null;
  const id = rest.join(":");
  if (kind === "agent") return agentPage(id);   // the Agent layer's `agentPath`, handed in: a layer calls no other's utils
  const page = PLACE_PAGES[kind];
  return page ? `${page}/${encodeURIComponent(id)}` : null;
}

/** a window over its end; the gateway reads 1 MiB at most at a time */
export const QUEUE_WINDOW = 1 << 20;

/** the head is cut on a line boundary (a single line longer than the window keeps its last `max` characters); `cut`, once said (`was`), stays said */
export function queueWindow(text: string, added: string, max: number, was = false): { text: string; cut: boolean } {
  const whole = text + added;
  if (whole.length <= max) return { text: whole, cut: was };
  const from = whole.length - max;
  if (whole[from - 1] === "\n") return { text: whole.slice(from), cut: true };
  const line = whole.indexOf("\n", from);
  return { text: line < 0 || line === whole.length - 1 ? whole.slice(from) : whole.slice(line + 1), cut: true };
}

/** a link for a new tab, never a path */
export const queueRawUrl = (id: number): string => `/api/queue/jobs/${id}/output/raw`;

/** past it the count stays exact and the rest is plain text */
export const QUEUE_MARKS = 1000;

/** literal, whatever the case, never a regex; `segments` join back to `text` */
export function queueMatches(text: string, query: string): { segments: { text: string; match: boolean }[]; count: number } {
  if (!text) return { segments: [], count: 0 };
  if (!query) return { segments: [{ text, match: false }], count: 0 };
  const hay = text.toLowerCase(), needle = query.toLowerCase();
  if (hay.length !== text.length) return { segments: [{ text, match: false }], count: 0 };  // a case change that moves offsets: no search rather than a wrong one
  const segments: { text: string; match: boolean }[] = [];
  let count = 0, from = 0, at = hay.indexOf(needle);
  while (at >= 0) {
    count++;
    if (count <= QUEUE_MARKS) {
      if (at > from) segments.push({ text: text.slice(from, at), match: false });
      segments.push({ text: text.slice(at, at + needle.length), match: true });
      from = at + needle.length;
    }
    at = hay.indexOf(needle, at + needle.length);
  }
  if (from < text.length) segments.push({ text: text.slice(from), match: false });
  return { segments, count };
}
