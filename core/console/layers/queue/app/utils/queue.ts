// The Queue brick's pure model in the console: the shapes the gateway returns (GET /queue/jobs, …/output) and the words of a job: its
// state, since when it runs and what time it has left, how it ended. What the brick computed (a job's place in line, why it waits) is shown,
// never recomputed: this only sorts what it said and words it. Without Vue or Nuxt; tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import type { Tone } from "~/utils/tone";
import { duration, hour, lasting } from "../../../../app/utils/format.ts";

/** A job: who asked for a command, when it was asked, started and ended, how it ended, its place in line and why it waits. */
export type QueueJob = Schemas["JobView"];
export type QueueState = QueueJob["state"];
/** The instance's ceilings: the cap on the jobs at once, the default timeout (seconds), the level that holds the line, the memory a job may weigh (MiB), where each comes from. */
export type QueueCeilings = Schemas["QueueCeilings"];
/** What the Director sets: any of them, or what to hand back to the environment's (`reset`: cap, timeout, hold_at, mem). */
export type SetQueueCeilings = Schemas["SetQueueCeilings"];
/** What a job wrote from a byte on, and where to read from next. */
export type QueueOutput = Schemas["OutputView"];

const STATE_WORDS: Record<QueueState, string> = {
  queued: "en attente",
  running: "en cours",
  done: "terminé",
  cancelled: "annulé",
  expired: "délai dépassé",
};

/** What a person reads for a job's state. */
export const queueStateWords = (state: QueueState): string => STATE_WORDS[state];

/** The jobs that run now. */
export const queueWorking = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state === "running");
/** The jobs that wait, the next to start first (their place in line, which the brick gave). */
export const queueWaiting = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state === "queued").sort((a, b) => (a.place ?? 0) - (b.place ?? 0));
/** The jobs that ended, the latest first (the gateway gives them in the order they were asked). */
export const queueRecent = (jobs: readonly QueueJob[]): QueueJob[] => jobs.filter((j) => j.state !== "queued" && j.state !== "running").reverse();
/** Whether something runs or waits: the list is read again only then, the console rests otherwise. */
export const queueBusy = (jobs: readonly QueueJob[]): boolean => jobs.some((j) => j.state === "queued" || j.state === "running");

/** How long a job waited: from its request to its start, else to its end (a job cancelled in line), else until `now`: « 3 min 00 s ». */
export const queueWaited = (j: QueueJob, now: number): string => duration(j.requested_at, j.started_at ?? j.ended_at, now);

/** How long a job ran: from its start to its end, or until `now`; nothing for a job that never started. */
export const queueRan = (j: QueueJob, now: number): string => (j.started_at ? duration(j.started_at, j.ended_at, now) : "");

/** The time a running job has left before its timeout, or that it is past it; nothing for a job that does not run. */
export function queueRemaining(j: QueueJob, now: number): string {
  if (j.state !== "running" || !j.started_at) return "";
  const left = j.timeout_s - (now - Date.parse(j.started_at)) / 1000;
  return left > 0 ? `reste ${lasting(left)}` : "délai dépassé";
}

/** A size in MiB in Gio, as the rail and the history say it: « 12 Gio », « 12,3 Gio », « 0,5 Gio ». */
export function queueGio(mib: number): string {
  const gio = mib / 1024;
  return `${Number.isInteger(gio) ? gio : gio.toFixed(1).replace(".", ",")} Gio`;
}

/** The most a job's tree weighed (in Mio under a tenth of a Gio, so a small job is not « 0,0 Gio »), or a dash for a job that was never measured (too short, or from before the measure). */
export function queuePeak(j: QueueJob): string {
  if (j.peak_mib === null) return "—";
  return j.peak_mib > 0 && j.peak_mib < 102.4 ? `${Math.round(j.peak_mib)} Mio` : queueGio(j.peak_mib);
}

/** How a job ended, in words. */
export function queueEnded(j: QueueJob): string {
  if (j.stopped_by === "memory") return `tué par la file : mémoire ${j.peak_mib === null ? "" : `${queueGio(j.peak_mib)} `}au-delà de ${queueGio(j.mem_limit_mib)}`;
  if (j.lost) return "perdu : son processus a disparu";
  if (j.state === "done") return j.returncode === 0 ? "terminé, code 0" : `échoué, code ${j.returncode}`;
  return j.state === "expired" ? "délai dépassé, arrêté" : "annulé";
}

/** The tone a job wears: running is active, waiting neutral, a success ok, a failure, a lost one or one the queue killed for its memory bad, past its timeout warn. */
export function queueTone(j: QueueJob): Tone {
  if (j.stopped_by === "memory") return "bad";
  if (j.state === "running") return "active";
  if (j.state === "queued" || j.state === "cancelled") return "neutral";
  if (j.state === "expired") return "warn";
  return j.returncode === 0 ? "ok" : "bad";
}

const SOURCE_WORDS = { ledger: "réglé ici", env: "valeur de l'environnement", default: "valeur par défaut" } as const;
/** Where a ceiling comes from, in words. */
export const queueSourceWords = (source: QueueCeilings["cap_source"]): string => SOURCE_WORDS[source];

/** A timeout of the ceilings in minutes, as the rail's field says it (the gateway keeps seconds). */
export const queueMinutes = (seconds: number): number => Math.round(seconds / 60);

/** The switch's label: pausing the line, or starting it again once the Director's pause is set (`paused_at`). */
export const queuePauseLabel = (pausedAt: string | null): string => (pausedAt ? "Relancer la file" : "Mettre la file en pause");

/** The notice of a paused line, the time in the reader's `zone`; nothing when the line runs. */
export const queuePausedSince = (pausedAt: string | null, zone: string): string => (pausedAt ? `File en pause depuis ${hour(pausedAt, zone)} : aucun job ne démarre` : "");

/** The page's commands (ADR 0031): pausing the line, or starting it again, as the card's pause (shift+p) does for a card. */
export const QUEUE_COMMANDS: PageCommands = { page: "File", list: [
  { id: "queue.pause", label: "Mettre la file en pause, ou la relancer", icon: "i-lucide-circle-pause", keys: ["shift+p"] },
] };

const PLACE_PAGES: Record<string, string> = { agent: "/organisation", card: "/cards", board: "/boards" };
/** The page a place of a job leads to (`owner_where`'s opaque key: `agent:<id>`, `card:<n>`, `board:<id>`), none for a kind that has no page. */
export function queuePlacePath(key: string): string | null {
  const [kind = "", ...rest] = key.split(":");
  const page = PLACE_PAGES[kind];
  return page && rest.length ? `${page}/${encodeURIComponent(rest.join(":"))}` : null;
}

/** The most of an output the console keeps in memory, in characters: a window over its end (the gateway reads 1 MiB at most at a time). */
export const QUEUE_WINDOW = 1 << 20;

/**
 * What is shown once `added` follows `text`: all of it under `max`, else its end, the head cut on a line boundary (a single line longer than
 * the window keeps its last `max` characters). `cut` says the beginning is gone, and once said (`was`) stays said.
 */
export function queueWindow(text: string, added: string, max: number, was = false): { text: string; cut: boolean } {
  const whole = text + added;
  if (whole.length <= max) return { text: whole, cut: was };
  const from = whole.length - max;
  if (whole[from - 1] === "\n") return { text: whole.slice(from), cut: true };
  const line = whole.indexOf("\n", from);
  return { text: line < 0 || line === whole.length - 1 ? whole.slice(from) : whole.slice(line + 1), cut: true };
}

/** The whole file a job wrote, by chunks, from the gateway: a link for a new tab, never a path. */
export const queueRawUrl = (id: number): string => `/api/queue/jobs/${id}/output/raw`;

/** The most occurrences of a search that are marked: past it the count stays exact and the rest is plain text. */
export const QUEUE_MARKS = 1000;

/**
 * An output cut at the occurrences of `query` (literal, whatever the case, never a regex, no overlap): `segments` join back to `text`,
 * `count` is every occurrence, and only the first `QUEUE_MARKS` are marked.
 */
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
