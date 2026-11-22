// A job of the queue as a card shows it, without Vue or Nuxt: the brick says two stamps (`requested_at`, `started_at`) and when the wait in line
// turns long (`long_at`, its threshold); the console words the two durations, which it never adds up, and lets the clock move them on.
// Shared by every place that draws a card's job (its tile, its rail, its timeline). Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "./format.ts";
import { tileSpan } from "./tile.ts";

/** A live job a card's sessions asked for, as the brick computed it (`CardActivity.jobs`). */
export type CardJob = Schemas["CardJob"];

/** Where a job is read in the queue's tab: the panel of the job (`?job=N`). */
export const jobPath = (id: number) => `/observability/queue?job=${id}`;

/** The wait in line, which stops at the start (or goes on until now), and the run, which starts there. */
const waited = (j: CardJob, now: number, tongue: Tongue) => tileSpan(j.requested_at, j.started_at || null, now, tongue);
const ran = (j: CardJob, now: number, tongue: Tongue) => tileSpan(j.started_at, null, now, tongue);

/** What a job says of its time: « en file 3 min » in line; « 3 min en file · en cours 2 min » once it goes, its wait frozen at its start.
 * The two are never added. */
export function jobTimes(j: CardJob, now: number, tongue: Tongue): string {
  const { t } = tongue;
  return j.started_at
    ? t("shell.job.both", { queued: waited(j, now, tongue), run: ran(j, now, tongue) })
    : t("shell.job.queued", { span: waited(j, now, tongue) });
}

/** The length of the phase a job is in now (the wait in line, or the run), for a place that has room for one number; never their sum. */
export const jobSpan = (j: CardJob, now: number, tongue: Tongue): string => (j.started_at ? ran(j, now, tongue) : waited(j, now, tongue));

/** Whether its wait in line is long: it was, at its start, or it is, now, while it waits. */
export const jobLong = (j: CardJob, now: number): boolean => (j.started_at ? Date.parse(j.started_at) : now) >= Date.parse(j.long_at);
