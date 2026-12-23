import type { Tongue } from "../../../../app/utils/format.ts";
import { type CardDetail, type CardShelf, CARD_TALK_TAB, CARD_JOURNAL_TAB, cardAnswerAwaited, cardVerdictPieces } from "./cards.ts";
import { cardCourseRows } from "./cardCourse.ts";

/** `done` once it no longer waits: it stays in its place, ticked, until the list is tidied. */
export type CardForYouEntry = { key: string; kind: "answer" | "decision" | "conversation" | "handler" | "piece"; tab: string; label: string; sub: string; done: boolean };

export type CardNews = { talk: boolean; pieces: readonly string[] };

export type CardWaitsOn = Pick<CardDetail, "awaited" | "waiting" | "handler" | "course" | "groups"> & Partial<Pick<CardDetail, "outcome" | "for_reader" | "card">>;

type Wait = Pick<CardForYouEntry, "key" | "kind" | "tab"> & { say: (t: Tongue["t"]) => [label: string, sub: string] };

/** The conversations that wait are the journal's `question` lines: the handler's `awaits` says only that its last run ended on a word, which it almost always does. */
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
  const other = d.for_reader === false ? d.card?.director_name : "";   // the Director it waits for, when they are not its reader (UX 98)
  if (news.talk && handler) now.push({ key: "handler", kind: "handler", tab: CARD_TALK_TAB, say: (t) => [t("card.forYou.talkWith"), handler.awaits && !d.outcome ? (other ? t("card.forYou.talkAwaitsOther", { name: other }) : t("card.forYou.talkAwaits")) : t("card.forYou.handlerSaid")] });
  const listed = new Set(now.map((i) => i.tab));
  for (const r of cardCourseRows(d)) {
    if (r.kind !== "piece" || !news.pieces.includes(r.tab) || listed.has(r.tab) || !r.version) continue;
    const version = r.version;
    now.push({ key: `piece:${r.tab}`, kind: "piece", tab: r.tab, say: (t) => [r.label, version > 1 ? t("card.forYou.newVersion", { n: version }) : t("card.forYou.newPiece")] });
  }
  return now;
}

/** A card loaded directly keeps the tab the server drew, so it knows nothing: what is unread goes into « À vous » and the tab does not move under the Director's eyes. */
export const cardOpeningNews = (direct: boolean, seen: { opened: boolean; arrived: readonly string[] }): CardNews => (direct ? { talk: false, pieces: [] } : { talk: seen.opened, pieces: seen.arrived });

export function cardOpening(d: CardWaitsOn, news: CardNews): string {
  const first = waits(d, news)[0];
  // A verdict with no piece to judge lists the journal, but the page still opens on the talk.
  if (first) return first.tab === CARD_JOURNAL_TAB ? CARD_TALK_TAB : first.tab;
  const last = (s: CardShelf) => Math.max(0, ...s.versions.flatMap((v) => v.deposits.map((x) => x.id)));
  return d.groups.flatMap((g) => g.types).filter((s) => s.count > 0).sort((a, b) => last(b) - last(a))[0]?.type ?? CARD_TALK_TAB;
}

/** An entry of `kept` that no longer waits stays in its place, `done`; what is new takes its rank among those still waiting. A piece already listed as awaiting is not listed again as new. */
export function cardForYou(d: CardWaitsOn, news: CardNews, { t }: Tongue, kept: readonly CardForYouEntry[] = []): CardForYouEntry[] {
  const now: CardForYouEntry[] = waits(d, news).map(({ say, ...w }) => { const [label, sub] = say(t); return { ...w, label, sub, done: false }; });
  const alive = new Map(now.map((i) => [i.key, i]));
  const added = now.filter((i) => !kept.some((k) => k.key === i.key));
  // An entry no longer waiting gives its place to the one that waits on the same view: same target, not ticked read and a second one at the foot.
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

export const cardForYouTidy = (list: readonly CardForYouEntry[]) => list.filter((i) => !i.done);

export function cardForYouDone(i: Pick<CardForYouEntry, "kind" | "tab">, active: string, { t }: Tongue): string {
  return i.tab === active ? t("card.forYou.opened") : i.kind === "decision" ? t("card.forYou.decided") : i.kind === "answer" ? t("card.forYou.answered") : t("card.forYou.read");
}

export function cardForYouNext(list: readonly CardForYouEntry[], tab: string): string | null {
  const at = list.findIndex((i) => i.tab === tab);
  const order = [...list.slice(at + 1), ...list.slice(0, Math.max(at, 0))];
  return order.find((i) => !i.done)?.tab ?? null;
}
