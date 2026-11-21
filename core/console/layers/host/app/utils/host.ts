// The Host brick's pure model in the console: the shapes the gateway returns (GET /host, /host/history) and what is said of them.
// The measures, their levels and the history's buckets and gaps are the brick's; this only words and draws them. Without Vue or Nuxt;
// tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import { dayTime, FRENCH, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** The machine now: its numbers (null: not read), its measures, its level (the worst measure's). */
export type HostView = Schemas["HostView"];
/** One vital sign: its share used in % (higher is worse), its level, its limits. */
export type HostMeasure = Schemas["MeasureView"];
/** A period of samples, in buckets; `gap` on a point: nothing was read in the bucket before. */
export type HostHistoryView = Schemas["HostHistory"];
export type HostPoint = Schemas["PointView"];
export type HostPeriod = HostHistoryView["period"];
export type HostKey = HostMeasure["key"];

export const HOST_PERIODS: readonly { id: HostPeriod; label: MessageKey }[] = [
  { id: "24h", label: tk("host.period.day") },
  { id: "7d", label: tk("host.period.week") },
  { id: "30d", label: tk("host.period.month") },
];
export const HOST_KEYS: readonly HostKey[] = ["cpu", "mem", "swap", "disk"];
export const HOST_LABELS: Record<HostKey, MessageKey> = { cpu: tk("host.measure.cpu"), mem: tk("host.measure.mem"), swap: tk("host.measure.swap"), disk: tk("host.measure.disk") };
/** The labels of the header's card, where room is short. */
export const HOST_SHORT: Record<HostKey, MessageKey> = { cpu: tk("host.short.cpu"), mem: tk("host.short.mem"), swap: tk("host.short.swap"), disk: tk("host.short.disk") };
const LEVEL_WORDS: Record<HostView["level"], MessageKey> = { ok: tk("host.level.ok"), warn: tk("host.level.warn"), bad: tk("host.level.bad") };

const GIB = 2 ** 30;
const dec = (x: number, digits: number, { language }: Tongue) => (language === "fr" ? x.toFixed(digits).replace(".", ",") : x.toFixed(digits));
const gib = (x: number, tongue: Tongue) => { const { t } = tongue; return t("host.size", { n: dec(x / GIB, 1, tongue) }); };

export const hostTone = (level: HostView["level"]): Tone => level;
export const hostLevelWords = (level: HostView["level"], { label }: Tongue = FRENCH): string => label(LEVEL_WORDS[level]);
export const hostPct = (pct: number): string => `${Math.round(pct)} %`;

/** The numbers behind a measure, in words: what a person checks the share against. */
export function hostDetail(v: HostView, key: HostKey, tongue: Tongue = FRENCH): string {
  const { t } = tongue;
  if (key === "cpu") return `${t("host.load", { load: dec(v.load ?? 0, 2, tongue), n: v.cores })}${v.cpu_wait !== null ? ` · ${t("host.wait", { wait: dec(v.cpu_wait, 1, tongue) })}` : ""}`;
  if (key === "mem" && v.mem_total !== null && v.mem_used !== null) return `${gib(v.mem_used, tongue)} / ${gib(v.mem_total, tongue)}`;
  if (key === "swap" && v.swap_total !== null && v.swap_used !== null) return `${gib(v.swap_used, tongue)} / ${gib(v.swap_total, tongue)}`;
  if (key === "disk" && v.disk_used !== null && v.disk_free !== null) return t("host.free", { size: gib(v.disk_free, tongue) });
  return "";
}

/** What the history says of itself: its step, since when it holds samples, or that it holds none yet. */
export function hostHistoryStatus(h: HostHistoryView, zone: string, tongue: Tongue = FRENCH): string {
  const { t } = tongue;
  if (!h.points.length) return t("host.noHistory");
  const step = h.step < 3600 ? t("host.everyMin", { n: h.step / 60 }) : t("host.everyHour");
  return t("host.historyStatus", { step, since: dayTime(h.since ?? h.points[0]!.at, zone, tongue) });
}

/** The machine's history as the chart draws it: a series per measure, in pieces as (t in ms, % used); a piece stops at a gap and where
 * the measure was not read, never drawn through it. */
export function hostSeries(points: readonly HostPoint[], { label }: Tongue = FRENCH): { key: HostKey; label: string; pieces: { t: number; v: number }[][] }[] {
  return HOST_KEYS.map((key) => ({ key, label: label(HOST_LABELS[key]), pieces: hostSegments(points, key) }));
}

function hostSegments(points: readonly HostPoint[], key: HostKey): { t: number; v: number }[][] {
  const out: { t: number; v: number }[][] = [];
  let open = false;
  for (const p of points) {
    const v = p[key];
    if (v === null || p.gap) open = false;
    if (v === null) continue;
    if (!open) out.push([]);
    out.at(-1)!.push({ t: Date.parse(p.at), v });
    open = true;
  }
  return out;
}
