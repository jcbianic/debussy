// The Host brick's pure model in the console: the shapes the gateway returns (GET /host, /host/history) and what is said of them.
// The measures, their levels and the history's buckets and gaps are the brick's; this only words and draws them. Without Vue or Nuxt;
// tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";
import { dayTime } from "../../../../app/utils/format.ts";

/** The machine now: its numbers (null: not read), its measures, its level (the worst measure's). */
export type HostView = Schemas["HostView"];
/** One vital sign: its share used in % (higher is worse), its level, its limits. */
export type HostMeasure = Schemas["MeasureView"];
/** A period of samples, in buckets; `gap` on a point: nothing was read in the bucket before. */
export type HostHistoryView = Schemas["HostHistory"];
export type HostPoint = Schemas["PointView"];
export type HostPeriod = HostHistoryView["period"];
export type HostKey = HostMeasure["key"];

export const HOST_PERIODS: readonly { id: HostPeriod; label: string }[] = [
  { id: "24h", label: "24 h" },
  { id: "7d", label: "7 j" },
  { id: "30d", label: "30 j" },
];
export const HOST_KEYS: readonly HostKey[] = ["cpu", "mem", "swap", "disk"];
export const HOST_LABELS: Record<HostKey, string> = { cpu: "CPU", mem: "Mémoire", swap: "Swap", disk: "Disque" };
/** The labels of the header's card, where room is short. */
export const HOST_SHORT: Record<HostKey, string> = { cpu: "CPU", mem: "RAM", swap: "Swap", disk: "Disque" };
const LEVEL_WORDS: Record<HostView["level"], string> = { ok: "machine au calme", warn: "machine à surveiller", bad: "machine saturée" };

const GIB = 2 ** 30;
const dec = (x: number, digits = 1) => x.toFixed(digits).replace(".", ",");
const gib = (x: number) => `${dec(x / GIB)} Gio`;

export const hostTone = (level: HostView["level"]): Tone => level;
export const hostLevelWords = (level: HostView["level"]): string => LEVEL_WORDS[level];
export const hostPct = (pct: number): string => `${Math.round(pct)} %`;

/** The numbers behind a measure, in words: what a person checks the share against. */
export function hostDetail(v: HostView, key: HostKey): string {
  if (key === "cpu") return `charge ${dec(v.load ?? 0, 2)} / ${v.cores} cœurs${v.cpu_wait !== null ? ` · attente ${dec(v.cpu_wait)} %` : ""}`;
  if (key === "mem" && v.mem_total !== null && v.mem_available !== null) return `${gib(v.mem_total - v.mem_available)} / ${gib(v.mem_total)}`;
  if (key === "swap" && v.swap_total !== null && v.swap_used !== null) return `${gib(v.swap_used)} / ${gib(v.swap_total)}`;
  if (key === "disk" && v.disk_used !== null && v.disk_free !== null) return `${gib(v.disk_free)} libres`;
  return "";
}

/** The time of an instant, in French, to the minute (UTC). */
export function hostTime(at: string): string {
  return new Date(at).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
}

/** What the history says of itself: its step, since when it holds samples, or that it holds none yet. */
export function hostHistoryStatus(h: HostHistoryView): string {
  if (!h.points.length) return "Pas encore de relevé : la passe en prend un toutes les 5 minutes tant que Debussy tourne.";
  const step = h.step < 3600 ? `toutes les ${h.step / 60} min` : "toutes les heures";
  return `Un point ${step}, depuis le ${dayTime(h.since ?? h.points[0]!.at)} (UTC).`;
}

/** The machine's history as the chart draws it: a series per measure, in pieces as (t in ms, % used); a piece stops at a gap and where
 * the measure was not read, never drawn through it. */
export function hostSeries(points: readonly HostPoint[]): { key: HostKey; label: string; pieces: { t: number; v: number }[][] }[] {
  return HOST_KEYS.map((key) => ({ key, label: HOST_LABELS[key], pieces: hostSegments(points, key) }));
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
