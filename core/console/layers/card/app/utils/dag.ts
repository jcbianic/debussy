// Without Vue or Nuxt. The domain says each box's state and level (`NodeView`); nothing here decides one.
import type { Schemas } from "~/utils/gateway.gen";
import { cardDraftState } from "./cardDrafts.ts";
import type { CardAnswerDraft, CardBoxDraft, CardBoxDrafts } from "./cardDrafts";
import { hour, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type CardDagNode = Schemas["NodeView"];
type Shape = Pick<CardDagNode, "id" | "needs" | "level" | "state">;
export type CardDagBoxView = Shape & { label: string; unblocks: readonly string[]; sub: string; bar: boolean[]; live: boolean; comments?: number; fresh?: CardDagFreshness };
export type CardDagFreshness = "new" | "refined";
export const CARD_DAG_FRESH: Readonly<Record<CardDagFreshness, MessageKey>> = { new: tk("card.dag.fresh.new"), refined: tk("card.dag.fresh.refined") };
export const cardDagComments = (n: number, { t }: Tongue) => t("card.dag.comments", { n });
export const cardDagAria = (b: Pick<CardDagBoxView, "comments" | "fresh">, tongue: Tongue) =>
  [b.fresh && tongue.label(CARD_DAG_FRESH[b.fresh]), b.comments && cardDagComments(b.comments, tongue)].filter(Boolean).map((x) => `${x}. `).join("");
export const CARD_DAG_STATES: Readonly<Record<string, MessageKey>> = { done: tk("card.dag.state.done"), ready: tk("card.dag.state.ready"), blocked: tk("card.dag.state.blocked"), dashed: tk("card.dag.state.dashed"), reopened: tk("card.dag.state.reopened") };
export type CardDagOrient = "h" | "v";
type Pos = { x: number; y: number };
export type CardDagLayout = { pos: Record<string, Pos>; w: number; h: number; W: number; Ht: number };
export type CardDagLink = { from: string; to: string; d: string; dashed: boolean; done: boolean };

/** So that links cross as little as they can; the file's order breaks a tie. */
export function cardDagLevels<T extends Shape>(nodes: readonly T[]): T[][] {
  const levels: T[][] = [];
  for (const n of nodes) (levels[n.level] ??= []).push(n);
  const at: Record<string, number> = {};
  const order = (n: T) => nodes.indexOf(n);
  const middle = (n: T) => { const p = n.needs.filter((id) => id in at); return p.length ? p.reduce((a, id) => a + at[id]!, 0) / p.length : 0; };
  return levels.filter(Boolean).map((ids, l) => {
    const sorted = l ? [...ids].sort((a, b) => middle(a) - middle(b) || order(a) - order(b)) : ids;
    sorted.forEach((n, i) => { at[n.id] = i - (sorted.length - 1) / 2; });
    return sorted;
  });
}

const SIZES = {
  big: { h: { W: 222, Ht: 104, gx: 54, gy: 18, P: 18 }, v: { W: 220, Ht: 104, gx: 16, gy: 50, P: 18 } },
  mini: { W: 18, Ht: 10, gx: 9, gy: 4, P: 2 },
};

/** `h`: the levels left to right; `v`: top to bottom; `mini`: the small one, always left to right. */
export function cardDagLayout(nodes: readonly Shape[], orient: CardDagOrient, mini = false): CardDagLayout {
  const levels = cardDagLevels(nodes);
  const { W, Ht, gx, gy, P } = mini ? SIZES.mini : SIZES.big[orient];
  const across = !mini && orient === "v" ? false : true;
  const max = Math.max(1, ...levels.map((l) => l.length));
  const pos: Record<string, Pos> = {};
  levels.forEach((ids, l) => ids.forEach((n, i) => {
    const k = i + (max - ids.length) / 2;
    pos[n.id] = across ? { x: P + l * (W + gx), y: P + k * (Ht + gy) } : { x: P + k * (W + gx), y: P + l * (Ht + gy) };
  }));
  const w = across ? 2 * P + levels.length * (W + gx) - gx : 2 * P + max * (W + gx) - gx;
  const h = across ? 2 * P + max * (Ht + gy) - gy : 2 * P + levels.length * (Ht + gy) - gy;
  return { pos, w, h, W, Ht };
}

/** Rounded down, so that it never overflows by a pixel; past `floor` the sheet scrolls instead. */
export const cardDagFit = (zone: number, width: number, floor = 0.6) => (zone <= 0 || width <= zone ? 1 : Math.max(floor, Math.floor((zone / width) * 100) / 100));

export function cardDagLinks(nodes: readonly Shape[], layout: CardDagLayout, orient: CardDagOrient): CardDagLink[] {
  const { pos, W, Ht } = layout;
  const done = new Set(nodes.filter((n) => n.state === "done").map((n) => n.id));
  return nodes.flatMap((n) => n.needs.filter((id) => pos[id] && pos[n.id]).map((id) => {
    const a = pos[id]!, b = pos[n.id]!;
    const d = orient === "h"
      ? `M${a.x + W},${a.y + Ht / 2} C${(a.x + W + b.x) / 2},${a.y + Ht / 2} ${(a.x + W + b.x) / 2},${b.y + Ht / 2} ${b.x},${b.y + Ht / 2}`
      : `M${a.x + W / 2},${a.y + Ht} C${a.x + W / 2},${(a.y + Ht + b.y) / 2} ${b.x + W / 2},${(a.y + Ht + b.y) / 2} ${b.x + W / 2},${b.y}`;
    return { from: id, to: n.id, d, dashed: n.state === "dashed", done: done.has(id) };
  }));
}

export const cardDagAsks = (n: Pick<CardDagNode, "state">) => n.state === "ready" || n.state === "reopened";

export function cardDagReady(nodes: readonly CardDagNode[], from: string, dir: 1 | -1): string | undefined {
  const i = nodes.findIndex((n) => n.id === from), at = Math.max(i, 0);
  const seq = dir > 0 ? [...nodes.slice(i + 1), ...nodes.slice(0, i + 1)] : [...nodes.slice(0, at).reverse(), ...nodes.slice(at).reverse()];
  return seq.find((n) => n.id !== from && cardDagAsks(n))?.id;
}

const STATE_WORDS: [string, MessageKey][] = [["done", tk("card.dag.count.done")], ["ready", tk("card.dag.count.ready")], ["reopened", tk("card.dag.count.reopened")], ["blocked", tk("card.dag.count.blocked")], ["dashed", tk("card.dag.count.dashed")]];
export const cardDagCounts = (tally: Readonly<Record<string, number>>, { label }: Tongue): { state: string; n: number; text: string }[] =>
  STATE_WORDS.filter(([s]) => tally[s]).map(([s, key]) => ({ state: s, n: tally[s]!, text: label(key, { n: tally[s] }) }));
export const cardDagCount = (tally: Readonly<Record<string, number>>, tongue: Tongue): string => cardDagCounts(tally, tongue).map((c) => c.text).join(" · ");

export const cardDagSentAt = (n: Pick<CardDagNode, "questions">, zone: string) => hour(n.questions.flatMap((q) => (q.answer ? [q.answer.at] : [])).sort().at(-1) ?? "", zone);
const sentWord = (n: CardDagNode, zone: string, { t }: Tongue) => { const at = cardDagSentAt(n, zone); return at === "—" ? t("card.dag.sent") : t("card.dag.sentAt", { at }); };
const joined = (a: readonly string[], { t }: Tongue) => (a.length < 2 ? a.join("") : t("card.dag.and", { head: a.slice(0, -1).join(", "), last: a.at(-1) }));
const quoted = (label: string, { t }: Tongue) => t("card.dag.quoted", { label });

export const cardDagMissing = (n: Pick<CardDagNode, "needs">, nodes: readonly CardDagNode[]): string[] =>
  n.needs.map((id) => nodes.find((x) => x.id === id)).filter((x): x is CardDagNode => !!x && x.state !== "done").map((x) => x.label);

export function cardDagWaits(n: Pick<CardDagNode, "state" | "needs">, nodes: readonly CardDagNode[], tongue: Tongue): string {
  const { t } = tongue;
  const missing = cardDagMissing(n, nodes).map((l) => quoted(l, tongue));
  if (n.state === "blocked") return t("card.dag.waits.blocked", { boxes: joined(missing, tongue) });
  if (n.state === "dashed") return missing.length ? t("card.dag.waits.dashedAfter", { n: missing.length, boxes: joined(missing, tongue) }) : t("card.dag.waits.dashed");
  return "";
}

export function cardDagSub(n: CardDagNode, nodes: readonly CardDagNode[], drafted: number, zone: string, tongue: Tongue): string {
  const { t } = tongue;
  if (n.progress === "taken") return t("card.dag.takenIn", { n: n.taken });
  if (n.progress === "working") return t("card.dag.working");
  if (n.progress === "sent" || n.state === "done") return sentWord(n, zone, tongue);
  const N = n.questions.length, asked = t("card.dag.questions", { n: N });
  const missing = cardDagMissing(n, nodes).join(", ");
  if (n.state === "dashed") return missing ? t("card.dag.afterBoxes", { boxes: missing }) : t("card.dag.willSpecify");
  if (n.state === "blocked") return missing ? t("card.dag.askedAfter", { asked, boxes: missing }) : asked;
  return drafted ? t("card.dag.drafted", { drafted, n: N }) : asked;
}

export function cardDagTrack(n: CardDagNode, zone: string, tongue: Tongue): { text: string; on: "done" | "cur" | "todo" }[] {
  if (!n.progress) return [];
  const { t } = tongue;
  const level = ["sent", "working", "taken"].indexOf(n.progress);
  return [
    { text: sentWord(n, zone, tongue), on: "done" },
    { text: t("card.dag.working"), on: level > 1 ? "done" : level === 1 ? "cur" : "todo" },
    { text: n.progress === "taken" ? t("card.dag.takenIn", { n: n.taken }) : t("card.dag.taken"), on: level > 1 ? "done" : "todo" },
  ];
}

export const cardDagBecameReady = (before: readonly CardDagNode[] | undefined, after: readonly CardDagNode[]): CardDagNode[] =>
  before ? after.filter((n) => cardDagAsks(n) && !before.some((b) => b.id === n.id && cardDagAsks(b))) : [];

export function cardDagStatus(e: { sent?: { label: string; at: string }; version?: { n: number; at: string }; ready: readonly string[] }, zone: string, tongue: Tongue): string {
  const { t } = tongue;
  const ready = e.ready.length ? t("card.dag.becameReady", { n: e.ready.length, boxes: joined(e.ready.map((l) => quoted(l, tongue)), tongue) }) : "";
  if (e.sent) return [t("card.dag.sentTold", { label: e.sent.label, at: e.sent.at }), ready].filter(Boolean).join(" ");
  if (e.version) return [`v${e.version.n} · ${hour(e.version.at, zone)}`, ready].filter(Boolean).join(" · ");
  return "";
}

export const cardDagBoxKey = (type: string, box: string) => `${type}:${box}`;

/** A draft stays while its question is the same (its print), is lost when the question was rewritten; a box that is gone, or has none left, is forgotten. Other types' boxes are left alone. */
export function cardDagReconcile(boxes: CardBoxDrafts, type: string, nodes: readonly CardDagNode[]): CardBoxDrafts {
  const mine = `${type}:`;
  return Object.fromEntries(Object.entries(boxes).flatMap(([key, e]) => {
    if (!key.startsWith(mine)) return [[key, e]];
    const n = nodes.find((x) => x.id === key.slice(mine.length));
    const ids = Object.keys(e.drafts).filter((id) => n && e.prints[id] === n.prints[id]);
    return ids.length ? [[key, { drafts: Object.fromEntries(ids.map((id) => [id, e.drafts[id]!])), prints: Object.fromEntries(ids.map((id) => [id, e.prints[id]!])) }]] : [];
  }));
}

/** Each draft's question print is that of the first time it was drafted, so that a rewrite after it is seen. */
export function cardDagKeep(kept: CardBoxDraft | undefined, drafts: Record<string, CardAnswerDraft>, node: Pick<CardDagNode, "prints">): CardBoxDraft | null {
  const ids = Object.keys(drafts);
  return ids.length ? { drafts, prints: Object.fromEntries(ids.map((id) => [id, kept?.prints[id] ?? node.prints[id] ?? ""])) } : null;
}

const drafted = (d: CardAnswerDraft | undefined) => !!d && cardDraftState(d) === "done";

export const cardDagBar = (n: Pick<CardDagNode, "questions">, drafts: Readonly<Record<string, CardAnswerDraft>> = {}): boolean[] =>
  n.questions.map((q) => (q.id in drafts ? drafted(drafts[q.id]) : !!q.answer));

export const cardDagDrafted = (drafts: Readonly<Record<string, CardAnswerDraft>>): number => Object.values(drafts).filter(drafted).length;

export function cardDagThread(n: CardDagNode, zone: string, { t }: Tongue): { kind: "send" | "comment"; text: string; at: string; hour: string }[] {
  const answered = n.questions.flatMap((q) => (q.answer ? [q.answer.at] : []));
  const sent = n.progress || n.state === "done" ? [{ kind: "send" as const, text: t("card.dag.threadSent", { n: answered.length }), at: [...answered].sort().at(-1) ?? "" }] : [];
  const said = n.comments.map((c) => ({ kind: "comment" as const, text: c.text, at: c.at }));
  return [...sent, ...said].sort((a, b) => (a.at < b.at ? -1 : a.at > b.at ? 1 : 0)).map((m) => ({ ...m, hour: hour(m.at, zone) }));
}

export function cardDagStep(nodes: readonly CardDagNode[], from: string, way: "need" | "unblock" | "prev" | "next"): string {
  const at = nodes.find((n) => n.id === from);
  if (!at) return nodes[0]?.id ?? "";
  if (way === "need") return at.needs.find((id) => nodes.some((n) => n.id === id)) ?? from;
  if (way === "unblock") return at.unblocks.find((id) => nodes.some((n) => n.id === id)) ?? from;
  const level = cardDagLevels(nodes).find((l) => l.some((n) => n.id === from)) ?? [];
  return level[level.indexOf(at) + (way === "next" ? 1 : -1)]?.id ?? from;
}

export const cardDagSnapshot = (nodes: readonly CardDagNode[]): Record<string, boolean> => Object.fromEntries(nodes.map((n) => [n.id, n.questions.length > 0]));

/** None without a snapshot: the first read is nothing to compare with. */
export function cardDagFresh(before: Readonly<Record<string, boolean>> | undefined, nodes: readonly CardDagNode[]): Record<string, CardDagFreshness> {
  if (!before) return {};
  return Object.fromEntries(nodes.flatMap((n): [string, CardDagFreshness][] => (!(n.id in before) ? [[n.id, "new"]] : !before[n.id] && n.questions.length ? [[n.id, "refined"]] : [])));
}

export function cardDagLevelLine(box: Pick<CardDagBoxView, "level" | "needs" | "unblocks">, boxes: readonly Pick<CardDagBoxView, "id" | "label" | "level">[], { t }: Tongue): string {
  const names = (ids: readonly string[]) => ids.map((id) => boxes.find((b) => b.id === id)?.label ?? id).join(", ");
  const L = Math.max(0, ...boxes.map((b) => b.level)) + 1;
  return [t("card.dag.level", { n: box.level + 1, total: L }), box.needs.length ? t("card.dag.afterNames", { names: names(box.needs) }) : t("card.dag.firstBox"), box.unblocks.length ? t("card.dag.unblocksNames", { names: names(box.unblocks) }) : t("card.dag.lastBox")].join(" · ");
}
