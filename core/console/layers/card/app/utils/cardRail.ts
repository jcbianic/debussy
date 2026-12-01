// A card's rail, without Vue or Nuxt: its cost, what it holds, its next act, its course at a glance, its targets and its figures. Tested
// by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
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

export type CardMeasureRow = Schemas["MeasureRow"];
export type CardMeasured = Schemas["Measured"];

const QUALITY_LABELS = { lines: tk("card.quality.lines"), concentration: tk("card.quality.concentration"), hotspots: tk("card.quality.hotspots"), coverage: tk("card.quality.coverage"), tests: tk("card.quality.tests"), complexity: tk("card.quality.complexity"), debts: tk("card.quality.debts"), structure: tk("card.quality.structure") } as const;

// The words of the repository's report (ADR 0070), by metric: a figure is named in its metric, so « lines » of the coverage is not the lines'.
const QUALITY_REPORTED: Record<string, Record<string, MessageKey>> = {
  coverage: { total: tk("card.quality.reported.total"), lines: tk("card.quality.reported.lines"), branches: tk("card.quality.reported.branches"), patch_covered: tk("card.quality.reported.patchCovered"), patch_total: tk("card.quality.reported.patchTotal") },
  debts: { lists: tk("card.quality.reported.lists"), escapes: tk("card.quality.reported.escapes") },
  tests: { total: tk("card.quality.reported.all"), slow: tk("card.quality.reported.slow") },
  complexity: { total: tk("card.quality.reported.total") },
};
// A name that is no French word (a tool, a unit: « pytest », « Python », « p95 ») is not in the catalogue: it is the same in every language.
const QUALITY_TOOLS: Record<string, Record<string, string>> = { complexity: { python: "Python", console: "console" }, tests: { pytest: "pytest", console: "console", e2e: "e2e" } };
const QUALITY_PERCENT = new Set(["total", "lines", "branches"]);
const QUALITY_HOT: Record<string, MessageKey> = { touched: tk("card.quality.hot.touched"), top5_share: tk("card.quality.hot.top5Share") };

/** A number with its sign, comma for decimals: `+2`, `−1`, `+0,2`; a zero has none. */
function signed(v: number): string {
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${String(Math.abs(v)).replace(".", ",")}`;
}

/** A measure's named number in words: `source +120`, `test −0`, `source 49010`, `ratio 1,15`; an unknown name is shown as it is. */
function cardQualityFigure(f: Schemas["MeasureFigure"], metric = "", { t, label }: Tongue): string {
  const reported = (name: string) => (QUALITY_REPORTED[metric]?.[name] ? label(QUALITY_REPORTED[metric]![name]!) : QUALITY_TOOLS[metric]?.[name]);
  const spread = (change: string) => (change === "grown" ? t("card.quality.grown") : change === "p95" ? "p95" : change === "top5" ? "top 5 %" : undefined);
  if (metric === "structure") {  // what the card moved against its merge-base: a signed count by name
    const [kind, module] = f.name.split(".");
    return `${kind === "interface" ? t("card.quality.moved.interface", { module }) : label(kind === "deps" ? tk("card.quality.moved.deps") : tk("card.quality.moved.edges"))} ${signed(f.value)}`;
  }
  const duration = (name: string) => t("card.quality.duration", { of: name === "time.total" ? t("card.quality.total") : name.slice(5) });
  if (f.name.endsWith("_delta")) {  // the card against the reference, frozen when it was measured
    const name = f.name.slice(0, -6);
    const word = name.startsWith("time.") ? duration(name) : (reported(name) ?? name);
    return `Δ ${word} ${signed(f.value)}${name.startsWith("time.") ? " s" : metric === "coverage" ? " pt" : ""}`;
  }
  if (metric === "hotspots" && QUALITY_HOT[f.name]) return `${label(QUALITY_HOT[f.name]!)} ${f.name === "top5_share" ? `${Math.round(f.value * 100)} %` : f.value}`;
  if (f.name.startsWith("time.")) return `${duration(f.name)} ${String(f.value).replace(".", ",")} s`;
  const word = reported(f.name);
  if (word) return `${word} ${String(f.value).replace(".", ",")}${metric === "coverage" && QUALITY_PERCENT.has(f.name) ? " %" : ""}`;
  const [kind, change] = f.name.split("_");
  const spreadWord = spread(change ?? "");
  if (spreadWord) return `${kind} ${spreadWord} ${change === "top5" ? `${Math.round(f.value * 100)} %` : f.value}`;
  if (change === "added" || change === "removed") return `${kind} ${change === "added" ? "+" : "−"}${f.value}`;
  return `${f.name} ${String(f.value).replace(".", ",")}`;
}

/** The eight metrics of a card's measure, each with the card's reading (its delta) and the repository's, in words: a reading the
 * measure does not give is « absente », never 0. */
export function cardQualityRows(rows: readonly CardMeasureRow[], tongue: Tongue): { metric: string; label: string; card: string; repo: string }[] {
  const { t } = tongue;
  const reading = (metric: string, figures: CardMeasureRow["card"], files: readonly string[] = []) =>
    figures?.length === 0 ? t("card.quality.unchanged") : figures ? figures.map((f) => cardQualityFigure(f, metric, tongue)).join(" · ") + (files.length ? ` (${files.join(", ")})` : "") : t("card.quality.absent");
  return rows.map((r) => ({ metric: r.metric, label: tongue.label(QUALITY_LABELS[r.metric]), card: reading(r.metric, r.card, r.files), repo: reading(r.metric, r.repo) }));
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

/** What a card's measure is worth, said before its figures (ADR 0072): `tone`, « ok » when the suite passed on a committed tree, « warn »
 * when it did not, cannot be compared or its report does not read, « none » before a first measure; `head`, the verdict in a line; `notes`,
 * what the figures below lack and why. */
export function cardMeasureVerdict(m: CardMeasured | null | undefined, { t }: Tongue): { tone: "ok" | "warn" | "none"; head: string; notes: string[] } {
  if (!m) return { tone: "none", head: t("card.measured.never"), notes: [t("card.measured.neverWhy")] };
  const notes = [
    ...(m.dirty ? [t("card.measured.dirty")] : []),
    ...(m.based ? [] : [t("card.measured.noBase")]),
    ...(m.report === "unreadable" ? [t("card.measured.unreadable")] : m.report === "none" ? [t("card.measured.noReport")] : []),
  ];
  const warn = m.dirty || !m.based || m.report === "unreadable";
  return { tone: warn ? "warn" : "ok", head: m.dirty ? t("card.measured.passedDirty", { commit: m.commit }) : t("card.measured.passed", { commit: m.commit }), notes };
}

/** A measure's readings apart: those it gives, a fact each (« Lignes · carte »), and the metrics it gives nothing of, by their names. */
export function cardQualitySplit(rows: readonly CardMeasureRow[], tongue: Tongue): { given: { label: string; value: string }[]; absent: string[] } {
  const { t } = tongue;
  const said = cardQualityRows(rows, tongue);
  const given = said.flatMap((r, i) => [
    ...(rows[i]!.card ? [{ label: t("card.quality.ofCard", { metric: r.label }), value: r.card }] : []),
    ...(rows[i]!.repo ? [{ label: t("card.quality.ofRepository", { metric: r.label }), value: r.repo }] : []),
  ]);
  return { given, absent: said.filter((_, i) => !rows[i]!.card && !rows[i]!.repo).map((r) => r.label) };
}
