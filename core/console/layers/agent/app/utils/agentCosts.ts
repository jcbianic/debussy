import type { Tongue } from "../../../../app/utils/format.ts";
import { dayTime, usd } from "../../../../app/utils/format.ts";
import { usualBounds, usualDomain, usualInsufficient } from "../../../../app/utils/usualRange.ts";
import type { AgentCosts } from "./assignments.ts";

/** How many days the window holds; 0 for the whole history. */
const windowDays = (c: Pick<AgentCosts, "since" | "until">): number => (c.since ? Math.round((Date.parse(c.until) - Date.parse(c.since)) / 86_400_000) + 1 : 0);

export function agentCostFigures(c: AgentCosts, tongue: Tongue): { key: string; value: string; label: string }[] {
  const { t } = tongue;
  const total = c.own_usd + c.delegated_usd;
  const days = windowDays(c);
  const window = days ? t("agent.costs.days", { n: days }) : t("agent.costs.whole");
  return [
    { key: "total", value: usd(total, tongue), label: t("agent.costs.ofWhich", { delegated: usd(c.delegated_usd, tongue), window }) },
    { key: "median", value: usd(c.sessions.median_usd, tongue), label: t("agent.costs.perSession", { sessions: t("agent.cost.session", { n: c.sessions.count }) }) },
    { key: "share", value: t("agent.costs.percent", { n: total > 0 ? Math.round((c.delegated_usd / total) * 100) : 0 }), label: t("agent.costs.delegatedShare") },
  ];
}

/** The props of the chart, a point per session of the window, the oldest first (the brick's order), each a piece of its own since no cost leads to the next, hollow while it runs (its cost is not whole), up to `now` and never beyond: its `id` is the session, its label the date and the exact cost; the scale of the data, from 0 at the lowest (a cost is never negative: that cut is drawing); the rows of the table that says the same to a screen reader. Null with no session. */
export function agentCostChart(c: AgentCosts, tongue: Tongue, zone: string, now: number) {
  if (!c.points.length) return null;
  const { t } = tongue;
  const u = c.sessions.usual;
  const enough = u.low !== null && u.high !== null;
  const band = enough ? { low: Math.max(0, u.low!), high: u.high! } : undefined;   // the one cut: a cost is never negative, and it is drawing only
  const { min, max } = usualDomain(c.points.map((p) => p.cost_usd), band ?? { low: null, high: null });
  const low = Math.max(0, min);
  const days = windowDays(c);
  const last = days ? t("agent.costs.lastDays", { n: days }) : t("agent.costs.lastAll");
  const over = days ? t("agent.costs.overDays", { n: days }) : t("agent.costs.overAll");
  const bounds = usualBounds({ low: u.low !== null && u.low < 0 ? null : u.low, high: u.high }, (v) => usd(v, tongue), tongue);
  const note = enough
    ? t("agent.costs.usual", { range: bounds, sessions: t("agent.cost.session", { n: u.n }), window: last })
    : t("agent.costs.insufficient", { note: usualInsufficient(u.n, u.need, tongue), window: over });
  const label = enough ? t("agent.costs.chartUsual", { chart: t("agent.costs.chart"), high: usd(u.high!, tongue), median: usd(c.sessions.median_usd, tongue) }) : t("agent.costs.chart");
  return {
    label,
    start: c.since ? `${c.since}T00:00:00Z` : c.points[0]!.at,
    end: new Date(Math.min(Date.parse(`${c.until}T23:59:59Z`), Math.max(now, Date.parse(c.points.at(-1)!.at)))).toISOString(),
    min: low,
    max,
    grid: [0, 1, 2, 3, 4].map((i) => low + ((max - low) * i) / 4),
    tick: (v: number) => usd(v, tongue),
    unit: t("agent.costs.legend"),
    series: [{
      key: "cost",
      label: t("agent.costs.sessionCost"),
      pieces: c.points.map((p) => [{ t: Date.parse(p.at), v: p.cost_usd, id: p.session, hollow: p.live, label: `${dayTime(p.at, zone, tongue)} · ${usd(p.cost_usd, tongue)}${p.live ? ` · ${t("agent.costs.live")}` : ""}` }]),
    }],
    band,
    note,
    rows: c.points.map((p) => ({ key: p.session, when: dayTime(p.at, zone, tongue), cost: usd(p.cost_usd, tongue) })),
  };
}
