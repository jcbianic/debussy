// A board's figures, without Vue or Nuxt: its facts, its types and the stays of its cards in its states. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { lasting, usd, type Tongue } from "../../../../app/utils/format.ts";
import { rangeScale } from "../../../../app/utils/rangeScale.ts";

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

/** A board's types as its stats draw them (ADR 0078): per type, a cell for the cost and one for the lead. The brick says everything (the median, the range
 * and its kind, each point's side, the cards): nothing is compared or computed here but a position in % (`rangeScale`), and words. A point is flagged (a
 * diamond) when the brick says it is `out`, on either side of the range; the median shown is the brick's. The current card is the point the brick
 * says is the `latest` of the type; the points are counted by the brick (`count`). A cell with no card has `empty`: the page says so, it draws no chart. `range` is « plage habituelle a – b », « cible ≤ x », « histoire
 * insuffisante (n/8) » or « non suivie » (a figure the board does not follow: its median and its points, no band). */
export function boardTypeCells(types: readonly BoardStats["by_type"][number][], tongue: Tongue) {
  const { t } = tongue;
  const cell = (r: BoardStats["by_type"][number], measure: "cost" | "lead") => {
    const f = r[measure];
    const say = (n: number) => (measure === "cost" ? usd(n) : lasting(n, tongue));
    const named = measure === "cost" ? t("board.stats.typeCost") : t("board.stats.typeLead");
    // the brick says the kind of the range and whether the history is `short`; a bound it does not give is never worded as an amount
    const low = f.low ?? f.high;
    const high = f.high ?? f.low;
    const range = f.kind === "target" && f.high !== null ? t("board.stats.rangeTarget", { high: say(f.high) })
      : f.kind === "usual" && f.short ? t("board.stats.rangeShort", { n: f.n, need: f.need })
      : f.kind === "usual" && low !== null && high !== null ? t("board.stats.rangeUsual", { low: say(low), high: say(high) })
      : t("board.stats.rangeNone");
    const scale = rangeScale(f.kind === "" ? { low: null, high: null } : { low: f.low, high: f.high }, f.points.map((p) => p.value));
    const band = f.kind === "" || f.short ? null : scale.band;
    const at = f.median === null ? null : scale.place(f.median);
    const points = f.points.map((p) => {
      const value = say(p.value);
      const where = scale.place(p.value);
      const flag = p.out;
      return {
        card: p.card, pct: where.pct, flag, recent: p.latest,
        title: t("board.stats.pointTitle", { card: p.card, value }),
        reading: !flag ? t("board.stats.pointReading", { card: p.card, value }) : p.side === "below" ? t("board.stats.pointBelow", { card: p.card, value }) : t("board.stats.pointAbove", { card: p.card, value }),
      };
    });
    const median = f.median === null ? null : say(f.median);
    return {
      measure, name: named, median, range, band, empty: f.count === 0, points,
      median_pct: at ? at.pct : null,
      sentence: t("board.stats.sentence", { measure: named, type: r.label, median: median ?? "—", range, n: f.count }),
    };
  };
  return types.map((r) => ({ type: r.type, label: r.label, cells: [cell(r, "cost"), cell(r, "lead")] }));
}

/** One cell of a type: its cost or its lead. */
export type BoardTypeCell = ReturnType<typeof boardTypeCells>[number]["cells"][number];

export type BoardStays = Schemas["BoardStays"];

const MINUS = "\u2212";

/** A board's stays as its stats page draws them (ADR 0078, D11), a row per state in the brick's order. Nothing is computed here: the brick says the change
 * to the 30 days before (`same`, `up`, `down`) and whether the p90 is over the target; this words them, with no tone (a gap at 30 days is read, never
 * alarmed). `target` is null when the state has none (the page says it once, over two columns); a state with no entry is `empty`, « — » in each figure,
 * its row and its place kept. */
export function boardStayRows(stays: BoardStays, tongue: Tongue) {
  const { t } = tongue;
  const dash = "—";
  const nothing = (n: number | null) => (n === null ? dash : lasting(n, tongue));
  return stays.states.map((s) => {
    const empty = s.entries === 0;
    const target = s.target_s;
    const was = s.net_median_before_s;
    const delta = (() => {
      if (s.change === null || s.net_change_s === null || was === null) return { text: dash, label: "" };
      const span = lasting(Math.abs(s.net_change_s), tongue);
      const before = lasting(was, tongue);
      const sign = s.change === "same" ? "±" : s.change === "down" ? MINUS : "+";
      return {
        text: `${sign}${s.change === "same" ? "0" : span} (${t("board.stays.was", { was: before })})`,
        label: s.change === "same" ? t("board.stays.same", { was: before }) : s.change === "down" ? t("board.stays.down", { span, was: before }) : t("board.stays.up", { span, was: before }),
      };
    })();
    const p90Over = !empty && s.p90_over === true;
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
