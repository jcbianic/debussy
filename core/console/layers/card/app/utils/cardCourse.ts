// A card's course, without Vue or Nuxt: the rows of its frieze (its stages, its decisions, its pieces), and « À toi », what waits for the
// Director on it. Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { type CardDetail, type CardStage, CARD_JOURNAL_TAB, CARD_DIFF_TAB, CARD_TALK_TAB, CARD_TIMELINE_TAB, CARD_METRICS_TAB, cardAnswerAwaited, cardVerdictPieces } from "./cards.ts";

/** What the course's piece says of itself: awaiting the Director's answer or verdict, decided, deposited, or not yet (expected, or optional). */
export type CardPieceState = "awaits" | "decided" | "deposited" | "expected" | "optional";
/** The titled groups of the frieze: the pieces to answer, just before the decision they come with, and the foot (the Échange, the Journal, the Timeline). */
export type CardCourseSection = "interactive" | "observability";
/** The decision a result stage absorbs into its own line: one block, one title, the decision's state beside it. */
export type CardCourseVerdict = { decision: string; label: string; status: "awaited" | "taken" | "upcoming"; option: string };
/** A line of the frieze, in the order of the course. `future`: what is yet to come (drawn dotted). A `tool` is a view every card has (the Diff and the Metrics in the result stage, the Échange, the Journal and the Timeline at the foot).
 *  A `heading` titles the lines after it that carry its `section`; there is none for an empty group. */
export type CardCourseRow =
  | { kind: "stage"; key: string; stage: string; label: string; status: CardStage["status"]; waiting: string; decision: CardCourseVerdict | null; future: boolean }
  | { kind: "decision"; key: string; decision: string; label: string; status: "awaited" | "taken" | "upcoming"; option: string; future: boolean }
  | { kind: "heading"; key: string; section: CardCourseSection; future: boolean }
  | { kind: "piece"; key: string; tab: string; label: string; role: string; state: CardPieceState; version: number; at: string; form: string; answered: string; section: "" | CardCourseSection; future: boolean }
  | { kind: "tool"; key: string; tab: string; foot: boolean; section: "" | CardCourseSection; future: boolean };

/** The frieze of a card's course: a line per stage, per decision, per piece, in the order of the course. Before a decision, the pieces to answer (role `answer`) under the title « Interactif », the others after it;
 *  the free pieces of the stage before a decision (the plan, the architecture) are drawn under that decision, after the piece it judges. The result stage with one decision is a single block: its line carries the decision's
 *  state, then the piece judged, the Diff, the Metrics, the pieces of the stage and the group to answer, no piece after; with several, the diamonds close it. The foot, titled « Observabilité »,
 *  holds the Échange, the Journal and the Timeline. The rule that places a piece (and spares one) is the module Cycle's; this only orders. */
export function cardCourseRows(d: Pick<CardDetail, "course" | "groups">): CardCourseRow[] {
  const shelves = d.groups.flatMap((g) => g.types);
  const piece = (p: { type: string; role: string }, future: boolean, decision?: CardStage["decisions"][number], section: "" | CardCourseSection = ""): CardCourseRow[] => {
    const shelf = shelves.find((s) => s.type === p.type);
    if (!shelf) return [];
    const last = shelf.versions.at(-1);
    const state: CardPieceState = shelf.awaited || shelf.open > 0 ? "awaits" : !shelf.count ? (p.role === "judged" || p.role === "entry" ? "expected" : "optional") : p.role === "judged" && decision?.status === "taken" ? "decided" : "deposited";
    return [{ kind: "piece", key: `piece:${p.type}`, tab: p.type, label: shelf.label, role: p.role, state, version: last?.n ?? 0, at: last?.deposits.at(-1)?.at ?? "", form: shelf.form, answered: shelf.form === "questionnaire" ? `${shelf.answered}/${shelf.questions}` : "", section, future }];
  };
  type Pick1 = { type: string; role: string };
  /** The group to answer of a decision, titled, or nothing when none of its pieces is drawn. */
  const interactive = (x: CardStage["decisions"][number], future: boolean): CardCourseRow[] => {
    const lines = x.pieces.filter((p) => p.role === "answer").flatMap((p) => piece(p, future, x, "interactive"));
    return lines.length ? [{ kind: "heading", key: `heading:interactive:${x.decision}`, section: "interactive", future }, ...lines] : [];
  };
  const diamond = (x: CardStage["decisions"][number]): CardCourseRow => ({ kind: "decision", key: `decision:${x.decision}`, decision: x.decision, label: x.label, status: x.status, option: x.option_label, future: x.status === "upcoming" });
  const decision = (x: CardStage["decisions"][number], rest: readonly Pick1[]): CardCourseRow[] => {
    const future = x.status === "upcoming";
    return [...interactive(x, future), diamond(x), ...rest.flatMap((p) => piece(p, future, x))];
  };
  const tool = (tab: string, foot = false): CardCourseRow => ({ kind: "tool", key: `tool:${tab}`, tab, foot, section: foot ? "observability" : "", future: false });
  const rows: CardCourseRow[] = [];
  /** The free pieces of a stage move under the decision of the next stage when that one is an ordinary stage with a decision: the verdict comes with what it judges and the plan around it. */
  const moves = (n: number) => { const g = d.course[n], next = d.course[n + 1]; return !!g && !g.result && !!next && !next.result && next.decisions.length > 0; };
  d.course.forEach((g, n) => {
    const future = g.status === "never";
    const current = g.steps.find((s) => s.status === "current");
    const waiting = current && g.steps.length > 1 && current.state !== g.steps[0]!.state ? current.label : "";
    const verdict = (x: CardStage["decisions"][number]): CardCourseVerdict => ({ decision: x.decision, label: x.label, status: x.status, option: x.option_label });
    const one = g.result && g.decisions.length === 1 ? g.decisions[0]! : null;
    const stage: CardCourseRow = { kind: "stage", key: `stage:${g.stage}`, stage: g.stage, label: g.label, status: g.status, waiting, decision: one ? verdict(one) : null, future };
    if (!g.result) {
      const carried = moves(n - 1) ? d.course[n - 1]!.pieces.filter((p) => p.role === "free") : [];
      rows.push(...g.decisions.flatMap((x) => decision(x, x.pieces.filter((p) => p.role !== "answer"))), ...carried.flatMap((p) => piece(p, future)), stage, ...g.pieces.filter((p) => !moves(n) || p.role !== "free").flatMap((p) => piece(p, future)));
      return;
    }
    const later = (x: CardStage["decisions"][number]) => x.pieces.filter((p) => p.role !== "judged" && p.role !== "answer");
    rows.push(
      stage, ...g.decisions.flatMap((x) => x.pieces.filter((p) => p.role === "judged").flatMap((p) => piece(p, x.status === "upcoming", x))),
      tool(CARD_DIFF_TAB), tool(CARD_METRICS_TAB),
      ...g.decisions.flatMap((x) => later(x).flatMap((p) => piece(p, x.status === "upcoming", x))), ...g.pieces.flatMap((p) => piece(p, future)),
      ...g.decisions.flatMap((x) => [...interactive(x, x.status === "upcoming"), ...(one ? [] : [diamond(x)])]),
    );
  });
  // What the card deposited that its type's course does not place (a card on no board, a type its board no longer declares) stays one click away.
  const placed = new Set(rows.flatMap((r) => (r.kind === "piece" ? [r.tab] : [])));
  const strays = shelves.filter((s) => s.count > 0 && !placed.has(s.type)).flatMap((s) => piece({ type: s.type, role: "free" }, false));
  return [...rows, ...strays, { kind: "heading", key: "heading:observability", section: "observability", future: false }, tool(CARD_TALK_TAB, true), tool(CARD_JOURNAL_TAB, true), tool(CARD_TIMELINE_TAB, true)];
}

/** The view `by` lines away from `tab` among the lines of the frieze that open one (1 the next, −1 the previous), in the order of the frieze, the Échange among them; none at its ends; from a view the frieze does not hold, the first or the last. */
export function cardCourseStep(rows: readonly CardCourseRow[], tab: string, by: number): string | null {
  const tabs = rows.flatMap((r) => (r.kind === "piece" || r.kind === "tool" ? [r.tab] : []));
  const at = tabs.indexOf(tab);
  if (at < 0) return (by > 0 ? tabs[0] : tabs.at(-1)) ?? null;
  return tabs[at + Math.sign(by)] ?? null;
}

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
