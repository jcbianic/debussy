// « À toi »: what waits for the Director on a card, without Vue or Nuxt. Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { type CardDetail, CARD_TALK_TAB, cardAnswerAwaited, cardVerdictPieces } from "./cards.ts";
import { cardCourseRows } from "./cardCourse.ts";

/** An entry of « À toi », the list of what waits for the Director: `kind` says which of the five (a decision awaited, questions open, a conversation that waits, the handler's unread message, a new piece),
 *  `tab` the view it opens; `done` once it no longer waits (it stays in its place, ticked, until the list is tidied). */
export type CardForYouEntry = { key: string; kind: "decision" | "questions" | "conversation" | "handler" | "piece"; tab: string; label: string; sub: string; done: boolean };

/** What the browser alone knows: whether the handler said something not read, and the pieces (their types) whose version was not shown. Nothing new on the server. */
export type CardNews = { talk: boolean; pieces: readonly string[] };

/** « À toi », in the order of priority: the decisions awaited, the interactive pieces without an answer, the conversations that wait (the handler's, then the journal's lines),
 *  which the brick gives in its own order; then the browser's, the handler's unread message and the pieces new, in the order of the course. An entry of `kept` (what was listed before) that no longer waits stays in its place, `done`;
 *  what is new takes its rank among those still waiting, and an entry that waited on the same view gives it its place. A piece already listed as awaiting is not listed again as new. */
export function cardForYou(d: Pick<CardDetail, "awaited" | "waiting" | "handler" | "course" | "groups">, news: CardNews, { t }: Tongue, kept: readonly CardForYouEntry[] = []): CardForYouEntry[] {
  const shelves = d.groups.flatMap((g) => g.types);
  const entry = (key: string, kind: CardForYouEntry["kind"], tab: string, label: string, sub: string): CardForYouEntry => ({ key, kind, tab, label, sub, done: false });
  const now: CardForYouEntry[] = [];
  for (const x of d.awaited) {
    const piece = cardVerdictPieces([x], d.groups)[0];
    const shelf = shelves.find((s) => s.type === piece?.type);
    if (piece) now.push(entry(`decision:${x.id}`, "decision", piece.type, x.label, t("card.forYou.decisionOn", { piece: piece.label, n: shelf?.versions.at(-1)?.n ?? 1 })));
  }
  for (const s of cardAnswerAwaited(d.groups)) now.push(entry(`questions:${s.type}`, "questions", s.type, s.label, t("card.questions.open", { n: s.open })));
  if (d.handler?.awaits) now.push(entry("conversation:handler", "conversation", CARD_TALK_TAB, t("card.forYou.talkWith"), t("card.forYou.talkAwaits")));
  for (const w of d.waiting) now.push(entry(`conversation:${w.id}`, "conversation", CARD_TALK_TAB, w.actor_name, w.label));
  if (news.talk && !d.handler?.awaits && d.handler) now.push(entry("handler", "handler", CARD_TALK_TAB, t("card.forYou.handler"), t("card.forYou.handlerSaid")));
  const listed = new Set(now.map((i) => i.tab));
  for (const r of cardCourseRows(d)) {
    if (r.kind !== "piece" || !news.pieces.includes(r.tab) || listed.has(r.tab) || !r.version) continue;
    now.push(entry(`piece:${r.tab}`, "piece", r.tab, r.label, r.version > 1 ? t("card.forYou.newVersion", { n: r.version }) : t("card.forYou.newPiece")));
  }
  const alive = new Map(now.map((i) => [i.key, i]));
  const added = now.filter((i) => !kept.some((k) => k.key === i.key));
  // An entry no longer waiting gives its place to the one that waits on the same view (the handler's unread message, then its question): same target, not ticked read and a second one at the foot.
  const list = kept.map((k) => {
    const same = alive.get(k.key) ?? added.find((a) => a.tab === k.tab);
    if (same && !alive.has(k.key)) added.splice(added.indexOf(same), 1);
    return same ?? { ...k, done: true };
  });
  // What is new takes its rank among the entries still waiting, after the last one dealt with: nothing already there moves up.
  for (const a of added) {
    const from = list.findLastIndex((i) => i.done) + 1;
    const at = list.findIndex((i, n) => n >= from && FOR_YOU_RANK.indexOf(i.kind) > FOR_YOU_RANK.indexOf(a.kind));
    list.splice(at < 0 ? list.length : at, 0, a);
  }
  return list;
}

const FOR_YOU_RANK: readonly CardForYouEntry["kind"][] = ["decision", "questions", "conversation", "handler", "piece"];

/** The list tidied: the entries dealt with leave it. */
export const cardForYouTidy = (list: readonly CardForYouEntry[]) => list.filter((i) => !i.done);

/** What an entry dealt with says: « ouverte » when it is the one open, else « tranché », « répondu » or « lue » by its kind. */
export function cardForYouDone(i: Pick<CardForYouEntry, "kind" | "tab">, active: string, { t }: Tongue): string {
  return i.tab === active ? t("card.forYou.opened") : i.kind === "decision" ? t("card.forYou.decided") : i.kind === "questions" ? t("card.forYou.answered") : t("card.forYou.read");
}

/** The key of the next entry not dealt with after the one whose view is `tab` (the first when that view is not one), going round; none when every entry is dealt with. */
export function cardForYouNext(list: readonly CardForYouEntry[], tab: string): string | null {
  const at = list.findIndex((i) => i.tab === tab);
  const order = [...list.slice(at + 1), ...list.slice(0, Math.max(at, 0))];
  return order.find((i) => !i.done)?.tab ?? null;
}
