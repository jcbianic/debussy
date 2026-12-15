// « À toi »: what waits for the Director on a card, without Vue or Nuxt. Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { type CardDetail, type CardShelf, CARD_TALK_TAB, CARD_JOURNAL_TAB, cardAnswerAwaited, cardVerdictPieces } from "./cards.ts";
import { cardCourseRows } from "./cardCourse.ts";

/** An entry of « À toi », the list of what waits for the Director: `kind` says which of the five (an answer open, a decision awaited, a conversation that waits, the handler's unread message, a new piece),
 *  `tab` the view it opens; `done` once it no longer waits (it stays in its place, ticked, until the list is tidied). */
export type CardForYouEntry = { key: string; kind: "answer" | "decision" | "conversation" | "handler" | "piece"; tab: string; label: string; sub: string; done: boolean };

/** What the browser alone knows: whether the handler said something not read, and the pieces (their types) whose version was not shown. Nothing new on the server. */
export type CardNews = { talk: boolean; pieces: readonly string[] };

/** What a card's list needs of its detail. */
export type CardWaitsOn = Pick<CardDetail, "awaited" | "waiting" | "handler" | "course" | "groups">;

/** What waits, before it is worded: the entry without its label. */
type Wait = Pick<CardForYouEntry, "key" | "kind" | "tab"> & { say: (t: Tongue["t"]) => [label: string, sub: string] };

/** What waits for the Director, in the order of priority, the single order « À toi » lists and the page opens on: the answers (a questionnaire or a DAG open, a prototype with no answer), the verdicts awaited,
 *  the conversations that wait (the journal's `question` lines: the handler's `awaits` says only that its last run ended on a word, which it almost always does), the handler's unread message, the pieces new in the order of the course. */
function waits(d: CardWaitsOn, news: CardNews): Wait[] {
  const shelves = d.groups.flatMap((g) => g.types);
  const now: Wait[] = [];
  for (const s of cardAnswerAwaited(d.groups)) now.push({ key: `answer:${s.type}`, kind: "answer", tab: s.type, say: (t) => [s.label, t("card.questions.open", { n: s.open })] });
  const last = (s: CardShelf) => Math.max(0, ...s.versions.flatMap((v) => v.deposits.map((x) => x.id)));
  const deposited = shelves.filter((s) => s.count > 0).sort((a, b) => last(b) - last(a));
  const judged = shelves.find((s) => s.awaited && s.count > 0);
  // A prototype has no verdict of its own, so it stays "undecided" for good: it asks for the Director only while it is newer than what a verdict awaits on, or, when none awaits, than every other deposit.
  const prototype = shelves.find((s) => s.form === "prototype" && s.count > 0 && s.versions.at(-1)?.decision === null && (judged ? last(s) > last(judged) : deposited[0] === s));
  if (prototype) now.push({ key: `answer:${prototype.type}`, kind: "answer", tab: prototype.type, say: (t) => [prototype.label, t("card.forYou.tryPrototype")] });
  for (const x of d.awaited) {
    const piece = cardVerdictPieces([x], d.groups)[0];
    const shelf = shelves.find((s) => s.type === piece?.type);
    if (piece) now.push({ key: `decision:${x.id}`, kind: "decision", tab: piece.type, say: (t) => [x.label, t("card.forYou.decisionOn", { piece: piece.label, n: shelf?.versions.at(-1)?.n ?? 1 })] });
    // No piece deposited to judge on (a before / after "if deposited"): the proof is the journal's text.
    else now.push({ key: `decision:${x.id}`, kind: "decision", tab: CARD_JOURNAL_TAB, say: (t) => [x.label, t("card.forYou.decisionInJournal")] });
  }
  for (const w of d.waiting) now.push({ key: `conversation:${w.id}`, kind: "conversation", tab: CARD_TALK_TAB, say: () => [w.actor_name, w.label] });
  const handler = d.handler;
  if (news.talk && handler) now.push({ key: "handler", kind: "handler", tab: CARD_TALK_TAB, say: (t) => [t("card.forYou.talkWith"), handler.awaits ? t("card.forYou.talkAwaits") : t("card.forYou.handlerSaid")] });
  const listed = new Set(now.map((i) => i.tab));
  for (const r of cardCourseRows(d)) {
    if (r.kind !== "piece" || !news.pieces.includes(r.tab) || listed.has(r.tab) || !r.version) continue;
    const version = r.version;
    now.push({ key: `piece:${r.tab}`, kind: "piece", tab: r.tab, say: (t) => [r.label, version > 1 ? t("card.forYou.newVersion", { n: version }) : t("card.forYou.newPiece")] });
  }
  return now;
}

/** What the browser knows of a card when its page opens (card 532, H6): a card loaded `direct`ly keeps the tab the server drew, so it knows nothing (what is unread goes into « À toi » and the tab does not move under the Director's eyes); a card reached from the console takes its news. */
export const cardOpeningNews = (direct: boolean, seen: { opened: boolean; arrived: readonly string[] }): CardNews => (direct ? { talk: false, pieces: [] } : { talk: seen.opened, pieces: seen.arrived });

/** The tab a card's page opens on: the view of the first entry of « À toi » (see `waits`), else the type deposited last, else the talk with the handler: never the journal (reached by its own tab). */
export function cardOpening(d: CardWaitsOn, news: CardNews): string {
  const first = waits(d, news)[0];
  // A verdict with no piece to judge lists the journal, but the page still opens on the talk.
  if (first) return first.tab === CARD_JOURNAL_TAB ? CARD_TALK_TAB : first.tab;
  const last = (s: CardShelf) => Math.max(0, ...s.versions.flatMap((v) => v.deposits.map((x) => x.id)));
  return d.groups.flatMap((g) => g.types).filter((s) => s.count > 0).sort((a, b) => last(b) - last(a))[0]?.type ?? CARD_TALK_TAB;
}

/** « À toi », in the order of priority of `waits`. An entry of `kept` (what was listed before) that no longer waits stays in its place, `done`;
 *  what is new takes its rank among those still waiting, and an entry that waited on the same view gives it its place. A piece already listed as awaiting is not listed again as new. */
export function cardForYou(d: CardWaitsOn, news: CardNews, { t }: Tongue, kept: readonly CardForYouEntry[] = []): CardForYouEntry[] {
  const now: CardForYouEntry[] = waits(d, news).map(({ say, ...w }) => { const [label, sub] = say(t); return { ...w, label, sub, done: false }; });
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

const FOR_YOU_RANK: readonly CardForYouEntry["kind"][] = ["answer", "decision", "conversation", "handler", "piece"];

/** The list tidied: the entries dealt with leave it. */
export const cardForYouTidy = (list: readonly CardForYouEntry[]) => list.filter((i) => !i.done);

/** What an entry dealt with says: « ouverte » when it is the one open, else « tranché », « répondu » or « lue » by its kind. */
export function cardForYouDone(i: Pick<CardForYouEntry, "kind" | "tab">, active: string, { t }: Tongue): string {
  return i.tab === active ? t("card.forYou.opened") : i.kind === "decision" ? t("card.forYou.decided") : i.kind === "answer" ? t("card.forYou.answered") : t("card.forYou.read");
}

/** The key of the next entry not dealt with after the one whose view is `tab` (the first when that view is not one), going round; none when every entry is dealt with. */
export function cardForYouNext(list: readonly CardForYouEntry[], tab: string): string | null {
  const at = list.findIndex((i) => i.tab === tab);
  const order = [...list.slice(at + 1), ...list.slice(0, Math.max(at, 0))];
  return order.find((i) => !i.done)?.tab ?? null;
}
