// What an agent's costs say on its Coûts tab (ADR 0104, D5): the three figures and the chart of its sessions, one point each. The brick
// computed every number (`AgentCosts`); this words them and scales the chart, and judges nothing. Pure.
import type { Tongue } from "../../../../app/utils/format.ts";
import { dayTime, usd } from "../../../../app/utils/format.ts";
import { usualDomain } from "../../../../app/utils/usualRange.ts";
import type { AgentCosts } from "./assignments.ts";

/** The three figures: what the agent cost in all (its own sessions and its delegations) with its sessions, the median of a session, and the share of the delegations. */
export function agentCostFigures(c: AgentCosts, { t }: Tongue): { key: string; value: string; label: string }[] {
  const total = c.own_usd + c.delegated_usd;
  return [
    { key: "total", value: usd(total), label: t("agent.cost.session", { n: c.sessions.count }) },
    { key: "median", value: usd(c.sessions.median_usd), label: t("agent.costs.perSession") },
    { key: "share", value: t("agent.costs.percent", { n: total > 0 ? Math.round((c.delegated_usd / total) * 100) : 0 }), label: t("agent.costs.delegatedShare") },
  ];
}

/** The props of the chart, a point per session of the window, the oldest first (the brick's order): its `id` is the session, its label the date and the exact cost; the scale of the data, from 0 at the lowest (a cost is never negative: that cut is drawing); the rows of the table that says the same to a screen reader. Null with no session. */
export function agentCostChart(c: AgentCosts, tongue: Tongue, zone: string) {
  if (!c.points.length) return null;
  const { t } = tongue;
  const { min, max } = usualDomain(c.points.map((p) => p.cost_usd), { low: null, high: null });
  const low = Math.max(0, min);
  const label = t("agent.costs.chart");
  return {
    label,
    start: c.since ? `${c.since}T00:00:00Z` : c.points[0]!.at,
    end: `${c.until}T23:59:59Z`,
    min: low,
    max,
    grid: [0, 1, 2, 3, 4].map((i) => low + ((max - low) * i) / 4),
    unit: t("agent.costs.legend"),
    series: [{
      key: "cost",
      label: t("agent.costs.perSession"),
      pieces: [c.points.map((p) => ({ t: Date.parse(p.at), v: p.cost_usd, id: p.session, label: `${dayTime(p.at, zone, tongue)} · ${usd(p.cost_usd)}` }))],
    }],
    band: undefined,
    rows: c.points.map((p) => ({ key: p.session, when: dayTime(p.at, zone, tongue), cost: usd(p.cost_usd) })),
  };
}
