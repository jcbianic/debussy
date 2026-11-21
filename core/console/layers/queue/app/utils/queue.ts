// The Queue brick's pure model in the console: the shapes the gateway returns (GET /queue/jobs, …/output) and the words of a job: its
// state, since when it runs and what time it has left, how it ended. What the brick computed (a job's place in line, why it waits) is shown,
// never recomputed: this only sorts what it said and words it. Without Vue or Nuxt; tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import { duration, FRENCH, lasting, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** A job: who asked for a command, when it was asked, started and ended, how it ended, its place in line and why it waits. */
export type QueueJob = Schemas["JobView"];
export type QueueState = QueueJob["state"];
/** The instance's ceilings: the cap on the jobs at once, the default timeout (seconds), the level that holds the line, the memory a job may weigh (MiB), where each comes from. */
export type QueueCeilings = Schemas["QueueCeilings"];
/** What the Director sets: any of them, or what to hand back to the environment's (`reset`: cap, timeout, hold_at, mem). */
export type SetQueueCeilings = Schemas["SetQueueCeilings"];
/** What a job wrote from a byte on, and where to read from next. */
export type QueueOutput = Schemas["OutputView"];

const STATE_WORDS: Record<QueueState, MessageKey> = {
  queued: tk("queue.state.queued"),
  running: tk("queue.state.running"),
  done: tk("queue.state.done"),
  cancelled: tk("queue.state.cancelled"),
  expired: tk("queue.state.expired"),
};

/** What a person reads for a job's state. */
export const queueStateWords = (state: QueueState, { label }: Tongue = FRENCH): string => label(STATE_WORDS[state]);

/** The jobs that run now. */
export const queueWorking = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state === "running");
/** The jobs that wait, the next to start first (their place in line, which the brick gave). */
export const queueWaiting = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state === "queued").sort((a, b) => (a.place ?? 0) - (b.place ?? 0));
/** The jobs that ended, the latest first (the gateway gives them in the order they were asked). */
export const queueRecent = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state !== "queued" && j.state !== "running").reverse();
/** Whether something runs or waits: the list is read again only then, the console rests otherwise. */
export const queueBusy = (jobs: readonly QueueJob[]): boolean => jobs.some((j) => j.state === "queued" || j.state === "running");

/** Since when a running job runs: « 5 min 00 s ». */
export const queueSince = (j: QueueJob, now: number, tongue: Tongue = FRENCH): string => (j.started_at ? duration(j.started_at, null, now, tongue) : "—");

/** The time a running job has left before its timeout, or that it is past it; nothing for a job that does not run. */
export function queueRemaining(j: QueueJob, now: number, tongue: Tongue = FRENCH): string {
  const { t } = tongue;
  if (j.state !== "running" || !j.started_at) return "";
  const left = j.timeout_s - (now - Date.parse(j.started_at)) / 1000;
  return left > 0 ? t("queue.left", { time: lasting(left, tongue) }) : t("queue.state.expired");
}

/** A size in MiB in Gio, as the rail and the history say it: « 12 Gio », « 12,3 Gio », « 0,5 Gio ». */
export function queueGio(mib: number, { t, language }: Tongue = FRENCH): string {
  const gio = mib / 1024;
  return t("queue.size", { n: Number.isInteger(gio) ? gio : language === "fr" ? gio.toFixed(1).replace(".", ",") : gio.toFixed(1) });
}

/** The most a job's tree weighed, or a dash for a job that was never measured (too short, or from before the measure). */
export const queuePeak = (j: QueueJob, tongue: Tongue = FRENCH): string => (j.peak_mib === null ? "—" : queueGio(j.peak_mib, tongue));

/** How a job ended, in words. */
export function queueEnded(j: QueueJob, tongue: Tongue = FRENCH): string {
  const { t } = tongue;
  if (j.stopped_by === "memory") return j.peak_mib === null ? t("queue.ended.memory", { limit: queueGio(j.mem_limit_mib, tongue) }) : t("queue.ended.memoryPeak", { peak: queueGio(j.peak_mib, tongue), limit: queueGio(j.mem_limit_mib, tongue) });
  if (j.lost) return t("queue.ended.lost");
  if (j.state === "done") return j.returncode === 0 ? t("queue.ended.done") : t("queue.ended.failed", { code: j.returncode });
  return j.state === "expired" ? t("queue.ended.expired") : t("queue.ended.cancelled");
}

/** The tone a job wears: running is active, waiting neutral, a success ok, a failure, a lost one or one the queue killed for its memory bad, past its timeout warn. */
export function queueTone(j: QueueJob): Tone {
  if (j.stopped_by === "memory") return "bad";
  if (j.state === "running") return "active";
  if (j.state === "queued" || j.state === "cancelled") return "neutral";
  if (j.state === "expired") return "warn";
  return j.returncode === 0 ? "ok" : "bad";
}

const SOURCE_WORDS = { ledger: tk("queue.source.ledger"), env: tk("queue.source.env"), default: tk("queue.source.default") } as const;
/** Where a ceiling comes from, in words. */
export const queueSourceWords = (source: QueueCeilings["cap_source"], { label }: Tongue = FRENCH): string => label(SOURCE_WORDS[source]);

/** A timeout of the ceilings in minutes, as the rail's field says it (the gateway keeps seconds). */
export const queueMinutes = (seconds: number): number => Math.round(seconds / 60);
