// A card's course, without Vue or Nuxt: the rows of its frieze (its stages, its decisions, its pieces), and « À toi », what waits for the
// Director on it. Tested by `pnpm test`.
import { type CardDetail, type CardStage, CARD_JOURNAL_TAB, CARD_DIFF_TAB, CARD_TALK_TAB, CARD_TIMELINE_TAB, CARD_METRICS_TAB, CARD_CONTRACT_TAB } from "./cards.ts";

/** What the course's piece says of itself: awaiting the Director's answer or verdict, decided, deposited, or not yet (expected, or optional). */
export type CardPieceState = "awaits" | "decided" | "deposited" | "expected" | "optional";
/** The titled groups of the frieze: the pieces to answer, just before the decision they come with, and the foot (the Échange, the Journal, the Timeline). */
export type CardCourseSection = "interactive" | "undeclared" | "observability";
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
 *  state, then the piece judged, the Diff, the Metrics, the pieces of the stage and the group to answer, no piece after; with several, the diamonds close it. What the course does not place follows, under « Hors déclaration ». The foot, titled « Observabilité »,
 *  holds the Échange, the Journal and the Timeline. The rule that places a piece (and spares one) is the module Cycle's; this only orders. */
export function cardCourseRows(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract">>): CardCourseRow[] {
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
  // What the card deposited that its type's course does not place (a free deposit `free:<word>`, a type its board no longer declares) stays one click away, under « Hors déclaration ».
  const placed = new Set(rows.flatMap((r) => (r.kind === "piece" ? [r.tab] : [])));
  const strays = shelves.filter((s) => s.count > 0 && !placed.has(s.type)).flatMap((s) => piece({ type: s.type, role: "free" }, false, undefined, "undeclared"));
  const body = [...rows, ...(strays.length ? [{ kind: "heading", key: "heading:undeclared", section: "undeclared", future: false } as const] : []), ...strays];
  // The Contrat line follows the first piece of the type that carries the contract (the framing), once; without a grid there is none.
  const at = d.contract ? body.findIndex((r) => r.kind === "piece" && r.tab === d.contract!.type) : -1;
  if (at >= 0) body.splice(at + 1, 0, tool(CARD_CONTRACT_TAB));
  return [...body, { kind: "heading", key: "heading:observability", section: "observability", future: false }, tool(CARD_TALK_TAB, true), tool(CARD_JOURNAL_TAB, true), tool(CARD_TIMELINE_TAB, true)];
}

/** The view `by` lines away from `tab` among the lines of the frieze that open one (1 the next, −1 the previous), in the order of the frieze, the Échange among them; none at its ends; from a view the frieze does not hold, the first or the last. */
export function cardCourseStep(rows: readonly CardCourseRow[], tab: string, by: number): string | null {
  const tabs = rows.flatMap((r) => (r.kind === "piece" || r.kind === "tool" ? [r.tab] : []));
  const at = tabs.indexOf(tab);
  if (at < 0) return (by > 0 ? tabs[0] : tabs.at(-1)) ?? null;
  return tabs[at + Math.sign(by)] ?? null;
}

/** Whether the open `tab` is an artifact, which puts the card in focus (459): the Diff, or a shelf that holds at least one version. The card's own views (the Échange, the Journal, the Timeline, the Metrics, the Contract) and a piece still expected are not. */
export function cardIsArtifact(d: Pick<CardDetail, "groups">, tab: string): boolean {
  return tab === CARD_DIFF_TAB || d.groups.some((g) => g.types.some((s) => s.type === tab && s.versions.length > 0));
}

/** `cardCourseStep` along the artifacts alone (`[` and `]` in focus): the lines of the frieze for which `cardIsArtifact` holds, so the Échange, the Journal and the Metrics are skipped. */
export function cardArtifactStep(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract">>, tab: string, by: number): string | null {
  const rows = cardCourseRows(d).filter((r) => (r.kind === "piece" || r.kind === "tool") && cardIsArtifact(d, r.tab));
  return cardCourseStep(rows, tab, by);
}
