// Without Vue or Nuxt. What a card awaits from the Director, and the tab it opens on.
import { type CardDetail, type CardShelf, CARD_TALK_TAB, CARD_JOURNAL_TAB, cardAnswerAwaited, cardVerdictPieces } from "./cards.ts";
import { cardPieces } from "./cardPieces.ts";

export type CardForYouEntry = { kind: "answer" | "decision" | "conversation"; tab: string };

export type CardNews = { talk: boolean; pieces: readonly string[] };

export type CardWaitsOn = Pick<CardDetail, "awaited" | "waiting" | "course" | "groups"> & Partial<Pick<CardDetail, "type">>;

const lastDeposit = (s: CardShelf) => Math.max(0, ...s.versions.flatMap((v) => v.deposits.map((x) => x.id)));
const deposited = (d: Pick<CardDetail, "groups">) => d.groups.flatMap((g) => g.types).filter((s) => s.count > 0).sort((a, b) => lastDeposit(b) - lastDeposit(a));

/** A prototype has no verdict of its own, so it stays "undecided" for good: it asks for the Director only while it is newer than what a verdict awaits on, or, when none awaits, than every other deposit. */
export function cardTryPrototype(d: Pick<CardDetail, "groups">): CardShelf | undefined {
  const all = deposited(d);
  const judged = d.groups.flatMap((g) => g.types).find((s) => s.awaited && s.count > 0);
  return d.groups.flatMap((g) => g.types).find((s) => s.form === "prototype" && s.count > 0 && s.versions.at(-1)?.decision === null && (judged ? lastDeposit(s) > lastDeposit(judged) : all[0] === s));
}

/** The answers, the decisions, then the conversations that wait. The conversations are the journal's `question` lines: the handler's `awaits` says only that its last run ended on a word, which it almost always does. A new piece or an unread message is not awaited. */
export function cardForYou(d: CardWaitsOn): CardForYouEntry[] {
  const now: CardForYouEntry[] = cardAnswerAwaited(d.groups).map((s) => ({ kind: "answer", tab: s.type }));
  const prototype = cardTryPrototype(d);
  if (prototype) now.push({ kind: "answer", tab: prototype.type });
  // No piece deposited to judge on (a before / after "if deposited"): the proof is the journal's text.
  for (const x of d.awaited) now.push({ kind: "decision", tab: cardVerdictPieces([x], d.groups)[0]?.type ?? CARD_JOURNAL_TAB });
  for (const _ of d.waiting) now.push({ kind: "conversation", tab: CARD_TALK_TAB });
  return now;
}

/** `n` and « À vous » go round: the entry after the one open, else the first. */
export function cardForYouNext(list: readonly CardForYouEntry[], tab: string): string | null {
  const at = list.findIndex((i) => i.tab === tab);
  const order = [...list.slice(at + 1), ...list.slice(0, Math.max(at, 0))];
  return order.find((i) => i.tab !== tab)?.tab ?? null;
}

/** A card loaded directly keeps the tab the server drew, so it knows nothing: what is unread is marked and the tab does not move under the Director's eyes. */
export const cardOpeningNews = (direct: boolean, seen: { opened: boolean; arrived: readonly string[] }): CardNews => (direct ? { talk: false, pieces: [] } : { talk: seen.opened, pieces: seen.arrived });

export function cardOpening(d: CardWaitsOn & Pick<CardDetail, "handler">, news: CardNews): string {
  const first = cardForYou(d)[0]?.tab;
  // A verdict with no piece to judge lists the journal, but the page still opens on the talk.
  if (first) return first === CARD_JOURNAL_TAB ? CARD_TALK_TAB : first;
  if (news.talk && d.handler) return CARD_TALK_TAB;
  const fresh = cardPieces(d, "").groups.flatMap((g) => g.lines).find((l) => l.version > 0 && news.pieces.includes(l.type));
  return fresh?.type ?? deposited(d)[0]?.type ?? CARD_TALK_TAB;
}
