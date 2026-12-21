import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "./format.ts";
import { tileSpan } from "./tile.ts";

export type CardJob = Schemas["CardJob"];

export const jobPath = (id: number) => `/observability/queue?job=${id}`;

const waited = (j: CardJob, now: number, tongue: Tongue) => tileSpan(j.requested_at, j.started_at || null, now, tongue);
const ran = (j: CardJob, now: number, tongue: Tongue) => tileSpan(j.started_at, null, now, tongue);

export function jobTimes(j: CardJob, now: number, tongue: Tongue): string {
  const { t } = tongue;
  return j.started_at
    ? t("shell.job.both", { queued: waited(j, now, tongue), run: ran(j, now, tongue) })
    : t("shell.job.queued", { span: waited(j, now, tongue) });
}

export const jobSpan = (j: CardJob, now: number, tongue: Tongue): string => (j.started_at ? ran(j, now, tongue) : waited(j, now, tongue));

export const jobLong = (j: CardJob, now: number): boolean => (j.started_at ? Date.parse(j.started_at) : now) >= Date.parse(j.long_at);
