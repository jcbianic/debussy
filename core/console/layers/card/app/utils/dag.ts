// A dag on the card, as the console draws it, without Vue or Nuxt: the placement of its boxes (the big drawing and the miniature), the
// words it says (the count, the line under a box, the follow-up of a send, the status line), the next box that is ready, and the drafts
// kept by box. Tested by `pnpm test`. The domain says each box's state and level (`NodeView`); nothing here decides one.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardAnswerDraft, CardBoxDraft, CardBoxDrafts } from "./cards";
import { cardLineHour } from "./cards.ts";

export type CardDagNode = Schemas["NodeView"];
/** What the drawing needs of a box to place it. */
type Shape = Pick<CardDagNode, "id" | "needs" | "level" | "state">;
/** A box as `CardDagMap` draws it, and nothing more: its place in the graph, its state, the line under its title and one mark per question (answered or not). */
export type CardDagBoxView = Shape & { label: string; unblocks: readonly string[]; sub: string; bar: boolean[]; live: boolean };
/** A state in the word the Director reads on a box. */
export const CARD_DAG_STATES: Readonly<Record<string, string>> = { done: "Traitée", ready: "Prête", blocked: "Bloquée", dashed: "À préciser", reopened: "Rouverte" };
export type CardDagOrient = "h" | "v";
type Pos = { x: number; y: number };
export type CardDagLayout = { pos: Record<string, Pos>; w: number; h: number; W: number; Ht: number };
export type CardDagLink = { from: string; to: string; d: string; dashed: boolean; done: boolean };

/** The boxes of the dag by level, each level ordered by the middle of the boxes its boxes need (the file's order breaks a tie), so that links cross as little as they can. */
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

/** Where each box goes (`pos`, its top left corner) and how large the drawing is. `h`: the levels left to right; `v`: top to bottom; `mini`: the small one, always left to right. */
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

/** The links, one per need: a curve from the box needed to the box that needs it; dashed towards a dashed box, tinted once the need is done. */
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

/** A box waits for the Director when it is ready, or reopened. */
export const cardDagAsks = (n: Pick<CardDagNode, "state">) => n.state === "ready" || n.state === "reopened";

/** The box that waits for the Director after (`dir` 1) or before (−1) `from`, in the file's order and coming back round; none when no other does. */
export function cardDagReady(nodes: readonly CardDagNode[], from: string, dir: 1 | -1): string | undefined {
  const i = nodes.findIndex((n) => n.id === from), at = Math.max(i, 0);
  const seq = dir > 0 ? [...nodes.slice(i + 1), ...nodes.slice(0, i + 1)] : [...nodes.slice(0, at).reverse(), ...nodes.slice(at).reverse()];
  return seq.find((n) => n.id !== from && cardDagAsks(n))?.id;
}

const STATE_WORDS: [string, string, string][] = [["done", "traitée", "traitées"], ["ready", "prête", "prêtes"], ["reopened", "rouverte", "rouvertes"], ["blocked", "bloquée", "bloquées"], ["dashed", "à préciser", "à préciser"]];
/** The boxes by state, each in words (« 2 traitées »), in a fixed order; a state with none is left out. */
export const cardDagCounts = (tally: Readonly<Record<string, number>>): { state: string; n: number; text: string }[] =>
  STATE_WORDS.filter(([s]) => tally[s]).map(([s, one, many]) => ({ state: s, n: tally[s]!, text: `${tally[s]} ${tally[s]! > 1 ? many : one}` }));
/** The same as one line: « 2 traitées · 1 prête · 3 à préciser ». */
export const cardDagCount = (tally: Readonly<Record<string, number>>): string => cardDagCounts(tally).map((c) => c.text).join(" · ");

/** The hour a box was sent at: that of its last answer. */
export const cardDagSentAt = (n: Pick<CardDagNode, "questions">) => cardLineHour(n.questions.flatMap((q) => (q.answer ? [q.answer.at] : [])).sort().at(-1) ?? "");
const sentWord = (n: CardDagNode) => { const at = cardDagSentAt(n); return at === "—" ? "Envoyée" : `Envoyée ${at}`; };
const joinFr = (a: readonly string[]) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} et ${a.at(-1)}`);

/** The labels of the boxes a box needs that are not treated yet. */
export const cardDagMissing = (n: Pick<CardDagNode, "needs">, nodes: readonly CardDagNode[]): string[] =>
  n.needs.map((id) => nodes.find((x) => x.id === id)).filter((x): x is CardDagNode => !!x && x.state !== "done").map((x) => x.label);

/** What a box that cannot be answered yet says, in the box: what to send first (blocked), or when the agent will fill it (dashed). Empty for the others. */
export function cardDagWaits(n: Pick<CardDagNode, "state" | "needs">, nodes: readonly CardDagNode[]): string {
  const missing = cardDagMissing(n, nodes).map((l) => `« ${l} »`);
  if (n.state === "blocked") return `Bloquée. Envoyez d'abord ${joinFr(missing)}.`;
  if (n.state === "dashed") return missing.length ? `À préciser. L'agent y mettra ses questions quand ${joinFr(missing)} ${missing.length > 1 ? "seront envoyées" : "sera envoyée"}.` : "À préciser. L'agent va y mettre ses questions.";
  return "";
}

/** The line under a box's title: how far the follow-up of its send went, else what it waits for (`drafted`: the answers begun in it). */
export function cardDagSub(n: CardDagNode, nodes: readonly CardDagNode[], drafted: number): string {
  if (n.progress === "taken") return `Prise en compte (v${n.taken})`;
  if (n.progress === "working") return "L'agent y travaille";
  if (n.progress === "sent" || n.state === "done") return sentWord(n);
  const N = n.questions.length;
  const missing = cardDagMissing(n, nodes);
  if (n.state === "dashed") return missing.length ? `après : ${missing.join(", ")}` : "L'agent va la préciser";
  if (n.state === "blocked") return `${N} questions${missing.length ? ` · après : ${missing.join(", ")}` : ""}`;
  return drafted ? `${drafted}/${N} répondues · pas encore envoyée` : `${N} questions`;
}

/** The follow-up of a box's send, three steps (sent, the agent working on it, taken into account), each done, current or still to come; none for a box never sent. */
export function cardDagTrack(n: CardDagNode): { text: string; on: "done" | "cur" | "todo" }[] {
  if (!n.progress) return [];
  const level = ["sent", "working", "taken"].indexOf(n.progress);
  return [
    { text: sentWord(n), on: "done" },
    { text: "L'agent y travaille", on: level > 1 ? "done" : level === 1 ? "cur" : "todo" },
    { text: n.progress === "taken" ? `Prise en compte (v${n.taken})` : "Prise en compte", on: level > 1 ? "done" : "todo" },
  ];
}

/** The boxes that wait for the Director now and did not at the previous read; none when there is no previous read to compare with. */
export const cardDagBecameReady = (before: readonly CardDagNode[] | undefined, after: readonly CardDagNode[]): CardDagNode[] =>
  before ? after.filter((n) => cardDagAsks(n) && !before.some((b) => b.id === n.id && cardDagAsks(b))) : [];

/** The status line (`aria-live`): the last event, a send just made or the version just read, then what became ready. */
export function cardDagStatus(e: { sent?: { label: string; at: string }; version?: { n: number; at: string }; ready: readonly string[] }): string {
  const ready = e.ready.length ? `${joinFr(e.ready.map((l) => `« ${l} »`))} ${e.ready.length > 1 ? "deviennent prêtes" : "devient prête"}.` : "";
  if (e.sent) return [`« ${e.sent.label} » envoyée à ${e.sent.at}.`, ready].filter(Boolean).join(" ");
  if (e.version) return [`v${e.version.n} · ${cardLineHour(e.version.at)}`, ready].filter(Boolean).join(" · ");
  return "";
}

/** Where the drafts of a box are kept: the type of the dag and the box. */
export const cardDagBoxKey = (type: string, box: string) => `${type}:${box}`;

/** The drafts of the dag's boxes once the card is read: a draft stays while its question is the same (its print), is lost when the question was rewritten; a box that is gone, or has none left, is forgotten. Other types' boxes are left alone. */
export function cardDagReconcile(boxes: CardBoxDrafts, type: string, nodes: readonly CardDagNode[]): CardBoxDrafts {
  const mine = `${type}:`;
  return Object.fromEntries(Object.entries(boxes).flatMap(([key, e]) => {
    if (!key.startsWith(mine)) return [[key, e]];
    const n = nodes.find((x) => x.id === key.slice(mine.length));
    const ids = Object.keys(e.drafts).filter((id) => n && e.prints[id] === n.prints[id]);
    return ids.length ? [[key, { drafts: Object.fromEntries(ids.map((id) => [id, e.drafts[id]!])), prints: Object.fromEntries(ids.map((id) => [id, e.prints[id]!])) }]] : [];
  }));
}

/** What a box keeps once its drafts change: each draft's question print is that of the first time it was drafted, so that a rewrite after it is seen; none when nothing is left. */
export function cardDagKeep(kept: CardBoxDraft | undefined, drafts: Record<string, CardAnswerDraft>, node: Pick<CardDagNode, "prints">): CardBoxDraft | null {
  const ids = Object.keys(drafts);
  return ids.length ? { drafts, prints: Object.fromEntries(ids.map((id) => [id, kept?.prints[id] ?? node.prints[id] ?? ""])) } : null;
}

/** Whether a draft is an answer: an option, or a free text. */
const drafted = (d: CardAnswerDraft | undefined) => !!d && (d.other ? !!d.note.trim() : !!d.option);

/** One mark per question of a box, answered or not: by the draft when there is one, else by the answer kept on it. */
export const cardDagBar = (n: Pick<CardDagNode, "questions">, drafts: Readonly<Record<string, CardAnswerDraft>> = {}): boolean[] =>
  n.questions.map((q) => (q.id in drafts ? drafted(drafts[q.id]) : !!q.answer));

/** How many answers are begun in a box. */
export const cardDagDrafted = (drafts: Readonly<Record<string, CardAnswerDraft>>): number => Object.values(drafts).filter(drafted).length;
