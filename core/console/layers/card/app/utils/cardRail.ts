// A card's rail, without Vue or Nuxt: its cost, what it holds, its next act, its course at a glance, its targets and its figures. Tested
// by `pnpm test`.
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { lasting, usd, type Tongue } from "../../../../app/utils/format.ts";
import { type CardDetail, type CardCost, type CardLinkState, type CardStage, type CardGroup, type CardShelf, cardAnswerAwaited, cardVerdictPieces } from "./cards.ts";
import type { CardTimelineView } from "./cardTimeline.ts";

const COST_PARTS: Record<CardCost["parts"][number]["part"], MessageKey> = { handler: tk("card.cost.part.handler"), delegation: tk("card.cost.part.delegation"), direct: tk("card.cost.part.direct"), "sub-cards": tk("card.cost.part.subCards") };
const COST_FAMILIES: Record<string, string | MessageKey> = { opus: "Opus", sonnet: "Sonnet", haiku: "Haiku", other: tk("card.cost.family.other") };

/** A line of the split by who worked: its part, and the agent when there is one (several assignments of it: how many). */
export const cardCostPartLabel = (p: CardCost["parts"][number], { label }: Tongue) => [label(COST_PARTS[p.part]), p.agent, p.count > 1 ? `×${p.count}` : ""].filter(Boolean).join(" · ");
/** A line of the split by model: its family, marked when the run did not say which model served it (the one asked for stands in). */
export const cardCostFamilyLabel = (f: CardCost["families"][number], { t, label }: Tongue) => `${f.family === "other" ? label(COST_FAMILIES.other as MessageKey) : (COST_FAMILIES[f.family] ?? f.family)}${f.estimated ? t("card.cost.estimated") : ""}`;
/** Each split as bars: a bar a line, as tall as its cost, its share of the total in its text. */
export const cardCostBars = (rows: readonly { label: string; cost_usd: number }[], total: number) =>
  rows.map((r, i) => ({ key: i, label: r.label, value: r.cost_usd, text: `${usd(r.cost_usd)} · ${total ? Math.round((r.cost_usd / total) * 100) : 0} %` }));

// ---- the rail: what the brick computed, picked and worded for a column that answers « where is this card? ».

/** An agent that intervened on the card, as the brick lists them (`CardDetail.agents`). */
export type CardAgent = CardDetail["agents"][number];

/** A card's own first gesture, offered at the head of its rail: open the tab where the Director answers or decides, or the open pull
 * request; none when nothing waits for them, or the card is archived. What waits is the brick's (`activity.word`, `awaited`, groups). */
export type CardRailAction = { label: string; tab?: string; href?: string; decide?: true };

/** The links of a link type, the newest first: a version is one address, shown by its last deposit. */
export function cardLinkItems(shelf: Pick<CardShelf, "versions">): CardShelf["versions"][number]["deposits"] {
  return shelf.versions.flatMap((v) => v.deposits.at(-1) ?? []).reverse();
}

/** The pull requests deposited on a card, the domain saying which links are (`LinkState.kind`), with what GitHub said of them. */
export function cardPulls(groups: readonly CardGroup[], links: Readonly<Record<number, CardLinkState>>): { id: number; title: string; url: string; state: string }[] {
  return groups.flatMap((g) => g.types).filter((t) => t.form === "link").flatMap((t) => t.versions).flatMap((v) => v.deposits.at(-1) ?? [])
    .filter((d) => links[d.id]?.kind === "pull")
    .map((d) => ({ id: d.id, title: links[d.id]!.title || d.name, url: d.url, state: links[d.id]!.state }));
}

export function cardRailAction(d: Pick<CardDetail, "card" | "activity" | "awaited" | "groups">, links: Readonly<Record<number, CardLinkState>>, { t }: Tongue): CardRailAction | null {
  if (d.card.archived_at) return null;
  const word = d.activity.word;
  if (word === "asks") { const tab = cardAnswerAwaited(d.groups)[0]?.type; return tab ? { label: t("card.rail.answer"), tab } : null; }
  if (word === "awaits") { const tab = cardVerdictPieces(d.awaited, d.groups)[0]?.type; return tab ? { label: t("card.rail.decide"), tab, decide: true } : null; }
  const open = cardPulls(d.groups, links).find((p) => p.state === "open");
  return open ? { label: t("card.rail.openPull"), href: open.url } : null;
}

/** Where the card is on its course: its place among the states of its type's path (every stage's, in order), and the state's label. */
export function cardRailCourse(course: readonly CardStage[]): { at: number; of: number; label: string } | null {
  const steps = course.flatMap((g) => g.steps);
  const at = steps.findIndex((s) => s.status === "current");
  return at < 0 ? null : { at: at + 1, of: steps.length, label: steps[at]!.label };
}

/** The cost's split in a bar: who worked, by part (the handler, the delegations together, what was given by hand), each with its
 * share of the total; the models in a line (« Sonnet 83 % · Opus 17 % »). */
export function cardRailCost(c: CardCost, tongue: Tongue): { parts: { part: CardCost["parts"][number]["part"]; label: string; cost_usd: number; pct: number }[]; models: string } {
  const labels = { handler: tk("card.cost.rail.handler"), delegation: tk("card.cost.rail.delegation"), direct: tk("card.cost.rail.direct"), "sub-cards": tk("card.cost.rail.subCards") } as const;
  const sum = (p: keyof typeof labels) => c.parts.filter((x) => x.part === p).reduce((n, x) => n + x.cost_usd, 0);
  const pct = (n: number) => (c.total_usd ? Math.round((n / c.total_usd) * 100) : 0);
  const parts = (Object.keys(labels) as (keyof typeof labels)[]).map((p) => ({ part: p, label: tongue.label(labels[p]), cost_usd: sum(p), pct: pct(sum(p)) })).filter((p) => p.cost_usd > 0);
  const models = c.families.filter((f) => f.cost_usd > 0).map((f) => `${cardCostFamilyLabel(f, tongue)} ${pct(f.cost_usd)} %`).join(" · ");
  return { parts, models };
}

/** The rail's targets (ADR 0078): a row per target that applies, the brick's `GapView` worded (a lead and a stay are the time elapsed when the card was
 * read); `gap` is signed (« +$1.20 ») or « dans la cible »; `over`: how many rows are over their target. */
export function cardRailTargets(targets: readonly CardDetail["targets"][number][], tongue: Tongue): { rows: { key: string; label: string; value: string; target: string; gap: string; over: boolean }[]; over: number } {
  const say = (g: CardDetail["targets"][number], n: number) => (g.measure === "cost" ? usd(n) : lasting(n, tongue));
  const { t } = tongue;
  const label = (g: CardDetail["targets"][number]) => (g.measure === "cost" ? t("card.targets.cost") : g.measure === "lead" ? t("card.targets.lead") : t("card.targets.stay", { state: g.state_label || g.state }));
  const rows = targets.map((g) => ({
    key: `${g.measure}:${g.state}`, label: label(g), value: say(g, g.value), target: say(g, g.target),
    gap: g.over ? `+${say(g, g.delta)}` : t("card.targets.within"), over: g.over,
  }));
  return { rows, over: rows.filter((r) => r.over).length };
}

/** The card's figures that its timeline gives: its five times, its runs, its sessions and the Director's interventions. */
export function cardRailMetrics(tl: CardTimelineView, tongue: Tongue): { label: string; value: string }[] {
  const { t } = tongue;
  return [
    { label: t("card.metrics.work"), value: lasting(tl.split.work_s, tongue) },
    { label: t("card.metrics.jobRun"), value: lasting(tl.split.job_run_s, tongue) },
    { label: t("card.metrics.jobQueued"), value: lasting(tl.split.job_queued_s, tongue) },
    { label: t("card.metrics.wait"), value: lasting(tl.split.wait_s, tongue) },
    { label: t("card.metrics.system"), value: lasting(tl.split.system_s, tongue) },
    { label: t("card.metrics.runs"), value: String(tl.runs) },
    { label: t("card.metrics.sessions"), value: String(tl.sessions) },
    { label: t("card.metrics.interventions"), value: String(tl.interventions) },
  ];
}
