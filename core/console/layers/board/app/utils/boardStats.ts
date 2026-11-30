// A board's figures, without Vue or Nuxt: its facts, its targets by type and the stays of its cards in its states. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { lasting, usd, type Tongue } from "../../../../app/utils/format.ts";

export type BoardStats = Schemas["BoardStats"];

/** What a board has cost and delivered as the rail's facts: the brick computed every figure, this words them (« — »: nothing to draw it from). */
export function boardStatsFacts(s: BoardStats, tongue: Tongue) {
  const { t } = tongue;
  return [
    { label: t("board.stats.cost24h"), value: usd(s.cost_24h_usd) },
    { label: t("board.stats.cost7d"), value: usd(s.cost_7d_usd) },
    { label: t("board.stats.costTotal"), value: usd(s.cost_usd) },
    { label: t("board.stats.perCard"), value: s.budget_per_card_usd === null ? "—" : usd(s.budget_per_card_usd) },
    { label: t("board.stats.median"), value: lasting(s.delivery_median_s ?? 0, tongue) },
    { label: t("board.stats.failureRate"), value: s.failure_rate === null ? "—" : t("board.percent", { n: Math.round(s.failure_rate * 100) }) },
    { label: t("board.stats.delivered"), value: s.delivered },
    { label: t("board.stats.failed"), value: s.failed },
    { label: t("board.stats.running"), value: s.running },
  ];
}

/** A board's types that have a target as the rail's « Par type » rows (ADR 0078): each measure's median beside its target (« $1.80 / $2.00 »), « — » when
 * no card ended, the target « — » (titled « sans cible ») when the board sets none; `miss`: the median is above its target, the one comparison here: the aggregate
 * warns no one. */
export function boardTargetRows(types: readonly BoardStats["by_type"][number][], tongue: Tongue) {
  const { t } = tongue;
  const cell = (median: number | null, target: number | null, say: (n: number) => string) => ({
    text: median === null ? "—" : `${say(median)} / ${target === null ? "—" : say(target)}`,
    miss: median !== null && target !== null && median > target,
    title: median !== null && target === null ? t("board.stats.noTarget") : "",
  });
  return types.map((r) => ({ type: r.type, label: r.label, cost: cell(r.cost_median_usd, r.cost_target_usd, usd), lead: cell(r.lead_median_s, r.lead_target_s, (n) => lasting(n, tongue)) }));
}

export type BoardStays = Schemas["BoardStays"];

const MINUS = "\u2212";

/** A board's stays as its stats page draws them (ADR 0078, D11), a row per state in the brick's order. Nothing is counted here but the two rules of
 * presentation: the gap to the 30 days before is `down` from a drop of 10 % and `flat` otherwise (a rise is read, never alarmed), and the p90 is
 * `over` when a target exists and it is above it. `target` is null when the state has none (the page says it once, over two columns); a state with
 * no entry is `empty`, « — » in each figure, its row and its place kept. */
export function boardStayRows(stays: BoardStays, tongue: Tongue) {
  const { t } = tongue;
  const dash = "—";
  const nothing = (n: number | null) => (n === null ? dash : lasting(n, tongue));
  return stays.states.map((s) => {
    const empty = s.entries === 0;
    const target = s.target_s;
    const was = s.net_median_before_s;
    const gap = s.net_median_s !== null && was !== null ? s.net_median_s - was : null;
    const delta = (() => {
      if (gap === null || was === null) return { text: dash, label: "", tone: "flat" as const };
      const span = lasting(Math.abs(gap), tongue);
      const before = lasting(was, tongue);
      const sign = Math.abs(gap) < 30 ? "±" : gap < 0 ? MINUS : "+";
      return {
        text: `${sign}${Math.abs(gap) < 30 ? "0" : span} (${t("board.stays.was", { was: before })})`,
        label: Math.abs(gap) < 30 ? t("board.stays.same", { was: before }) : gap < 0 ? t("board.stays.down", { span, was: before }) : t("board.stays.up", { span, was: before }),
        tone: gap < 0 && was > 0 && -gap / was >= 0.1 ? ("down" as const) : ("flat" as const),
      };
    })();
    const p90Over = !empty && target !== null && s.net_p90_s !== null && s.net_p90_s > target;
    const share = s.wait_share === null ? null : `${Math.round(s.wait_share * 100)} %`;
    return {
      state: s.state,
      label: s.label,
      empty,
      entries: empty ? dash : s.returns ? `${s.entries} · ${t("board.stays.returns", { n: s.returns })}` : String(s.entries),
      median: empty ? dash : nothing(s.net_median_s),
      delta: empty ? null : delta,
      p90: { text: empty ? dash : nothing(s.net_p90_s), over: p90Over, title: p90Over ? t("board.stays.p90Over", { target: lasting(target!, tongue) }) : "" },
      wait: { text: empty || share === null ? dash : share, title: empty || share === null ? "" : t("board.stays.waitTitle", { share, raw: nothing(s.raw_median_s) }) },
      target: target === null ? null : {
        text: lasting(target, tongue),
        over: empty || s.over === null ? dash : `${s.over} / ${s.entries}`,
        warn: !empty && (s.over ?? 0) > 0,
        title: empty || s.over === null ? "" : t("board.stays.overTitle", { over: s.over, n: s.entries, target: lasting(target, tongue) }),
      },
    };
  });
}
