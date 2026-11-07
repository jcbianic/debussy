// L'historique de la machine (page Machine › Historique) : le modèle pur des courbes, à partir de `GET /api/host/history` (contract-guildery/host-history.ts).
// Un relevé absent ou à plus de deux pas du précédent coupe la courbe : un trou reste un trou, jamais un zéro.
import type { HostHistoryView, HostReading } from "../../contract-guildery/host-history";

export type HostMetric = "cpu" | "mem" | "swap";
export type HostPoint = { t: number; v: number };

const num = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);

// Chaque courbe, en % de 0 à 100 : le CPU est la charge par cœur, la mémoire ce qui est disponible, le swap ce qui est utilisé.
export const HOST_METRICS: Record<HostMetric, (r: HostReading) => number | undefined> = {
  cpu: (r) => (num(r.load) && num(r.cores) && r.cores > 0 ? (r.load / r.cores) * 100 : undefined),
  mem: (r) => r.mem_avail_pct,
  swap: (r) => r.swap_pct,
};

export function segments(view: HostHistoryView, metric: HostMetric): HostPoint[][] {
  const out: HostPoint[][] = [];
  let last: number | undefined;
  for (const r of view.points) {
    const t = Date.parse(r.at);
    const v = HOST_METRICS[metric](r);
    if (!num(v) || Number.isNaN(t)) { last = undefined; continue; }
    if (last === undefined || t - last > 2 * view.stepS * 1000) out.push([]);
    out[out.length - 1]!.push({ t, v });
    last = t;
  }
  return out;
}
