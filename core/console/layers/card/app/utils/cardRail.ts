// Without Vue or Nuxt.
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { usd, type Tongue } from "../../../../app/utils/format.ts";
import { tileAct, tileTheirs } from "../../../../app/utils/tile.ts";
import { type CardDetail, type CardCost, type CardLinkState, type CardStage, type CardGroup, type CardShelf, cardAnswerAwaited, cardVerdictPieces } from "./cards.ts";

const COST_PARTS: Record<CardCost["parts"][number]["part"], MessageKey> = { handler: tk("card.cost.part.handler"), delegation: tk("card.cost.part.delegation"), direct: tk("card.cost.part.direct"), "sub-cards": tk("card.cost.part.subCards") };
const COST_FAMILIES: Record<string, string | MessageKey> = { opus: "Opus", sonnet: "Sonnet", haiku: "Haiku", other: tk("card.cost.family.other") };

export const cardCostPartLabel = (p: CardCost["parts"][number], { label }: Tongue) => [label(COST_PARTS[p.part]), p.agent, p.count > 1 ? `×${p.count}` : ""].filter(Boolean).join(" · ");
/** The family is marked when the run did not say which model served it (the one asked for stands in). */
export const cardCostFamilyLabel = (f: CardCost["families"][number], { t, label }: Tongue) => `${f.family === "other" ? label(COST_FAMILIES.other as MessageKey) : (COST_FAMILIES[f.family] ?? f.family)}${f.estimated ? t("card.cost.estimated") : ""}`;
export const cardCostBars = (rows: readonly { label: string; cost_usd: number }[], total: number, tongue: Tongue) =>
  rows.map((r, i) => ({ key: i, label: r.label, value: r.cost_usd, text: `${usd(r.cost_usd, tongue)} · ${total ? Math.round((r.cost_usd / total) * 100) : 0} %` }));


export type CardAgent = CardDetail["agents"][number];

/** What waits is the brick's (`activity.word`, `awaited`, groups). */
export type CardRailAction = { label: string; tab?: string; href?: string; decide?: true; theirs?: true };

export function cardLinkItems(shelf: Pick<CardShelf, "versions">): CardShelf["versions"][number]["deposits"] {
  return shelf.versions.flatMap((v) => v.deposits.at(-1) ?? []).reverse();
}

export function cardPulls(groups: readonly CardGroup[], links: Readonly<Record<number, CardLinkState>>): { id: number; title: string; url: string; state: string }[] {
  return groups.flatMap((g) => g.types).filter((t) => t.form === "link").flatMap((t) => t.versions).flatMap((v) => v.deposits.at(-1) ?? [])
    .filter((d) => links[d.id]?.kind === "pull")
    .map((d) => ({ id: d.id, title: links[d.id]!.title || d.name, url: d.url, state: links[d.id]!.state }));
}

export function cardRailAction(d: Pick<CardDetail, "card" | "activity" | "awaited" | "groups" | "for_reader">, links: Readonly<Record<number, CardLinkState>>, { t }: Tongue): CardRailAction | null {
  if (d.card.archived_at) return null;
  const word = d.activity.word;
  // It waits for another Director: its reader may open what waits, nothing calls them to decide (ADR 0102 D4).
  if (tileTheirs(d)) { const tab = (word === "asks" ? cardAnswerAwaited(d.groups)[0] : cardVerdictPieces(d.awaited, d.groups)[0])?.type; return tab ? { label: t("card.rail.look"), tab, theirs: true } : null; }
  if (word === "asks") { const tab = cardAnswerAwaited(d.groups)[0]?.type; return tab ? { label: t("card.rail.answer"), tab } : null; }
  if (word === "awaits") { const tab = cardVerdictPieces(d.awaited, d.groups)[0]?.type; return tab ? { label: t("card.rail.decide"), tab, decide: true } : null; }
  const open = cardPulls(d.groups, links).find((p) => p.state === "open");
  return open ? { label: t("card.rail.openPull"), href: open.url } : null;
}

export function cardRailCourse(course: readonly CardStage[]): { at: number; of: number; label: string } | null {
  const steps = course.flatMap((g) => g.steps);
  const at = steps.findIndex((s) => s.status === "current");
  return at < 0 ? null : { at: at + 1, of: steps.length, label: steps[at]!.label };
}

export function cardRailCost(c: CardCost, tongue: Tongue): { parts: { part: CardCost["parts"][number]["part"]; label: string; cost_usd: number; pct: number }[]; models: string } {
  const labels = { handler: tk("card.cost.rail.handler"), delegation: tk("card.cost.rail.delegation"), direct: tk("card.cost.rail.direct"), "sub-cards": tk("card.cost.rail.subCards") } as const;
  const sum = (p: keyof typeof labels) => c.parts.filter((x) => x.part === p).reduce((n, x) => n + x.cost_usd, 0);
  const pct = (n: number) => (c.total_usd ? Math.round((n / c.total_usd) * 100) : 0);
  const parts = (Object.keys(labels) as (keyof typeof labels)[]).map((p) => ({ part: p, label: tongue.label(labels[p]), cost_usd: sum(p), pct: pct(sum(p)) })).filter((p) => p.cost_usd > 0);
  const models = c.families.filter((f) => f.cost_usd > 0).map((f) => `${cardCostFamilyLabel(f, tongue)} ${pct(f.cost_usd)} %`).join(" · ");
  return { parts, models };
}

/** What sets a card that stands still going again, as its board says it (`tileActivity`): relaunch its handler, or start its first; nothing when a card is
 *  archived, or when its handler rests while its sub-cards go on (UX 47, 57). */
export function cardRestart(d: Pick<CardDetail, "card" | "activity" | "split">): "relaunch" | "start" | "" {
  if (d.card.archived_at || cardFollows(d)) return "";
  const act = tileAct(d.activity.word);
  return act === "relaunch" || act === "start" ? act : "";
}

/** The split a card follows: its own, still open, while its handler rests. */
export const cardFollows = (d: Pick<CardDetail, "card" | "activity" | "split">): NonNullable<CardDetail["split"]> | null =>
  (d.split && d.activity.word === "idle" && d.split.parent === d.card.id && d.split.done < d.split.total ? d.split : null);

export const cardSplitText = (s: Pick<NonNullable<CardDetail["split"]>, "done" | "total" | "waiting">, { t }: Tongue): string =>
  [t("card.split.count", { done: s.done, total: s.total }), ...(s.waiting ? [t("card.split.waiting", { n: s.waiting }, s.waiting)] : [])].join(" · ");

/** Why a card stands still: its handler's last run ended without the deposit it owes. Said only of a handler that ran. */
export function cardStalled(d: Pick<CardDetail, "activity" | "handler">, { t }: Tongue): string {
  const a = d.activity;
  if (a.word !== "idle" || a.waits_for !== "handler" || !d.handler?.runs || !a.waits_on.length || a.waits_on.some((w) => w.verb !== "deposit")) return "";
  return t("card.rail.stalled", { labels: a.waits_on.map((w) => t("card.rail.quoted", { label: w.label })).join(", ") });
}
