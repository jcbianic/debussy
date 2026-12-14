// A card's course, without Vue or Nuxt: the rows of its frieze (its stages, its decisions, its pieces), and « À toi », what waits for the
// Director on it. Tested by `pnpm test`.
import { type CardDetail, type CardStage, cardArtifactPath, cardArtifactHasPage, cardTabPath, CARD_JOURNAL_TAB, CARD_DIFF_TAB, CARD_TIMELINE_TAB, CARD_METRICS_TAB, CARD_CONTRACT_TAB } from "./cards.ts";

/** What the course's piece says of itself: awaiting the Director's answer or verdict, decided, deposited, or not yet (expected, or optional). */
export type CardPieceState = "awaits" | "decided" | "deposited" | "expected" | "optional";
/** The titled groups of the frieze: the pieces to answer, just before the decision they come with, and the foot (the Journal, the Timeline). */
export type CardCourseSection = "interactive" | "undeclared" | "observability";
/** The decision a result stage absorbs into its own line: one block, one title, the decision's state beside it. */
export type CardCourseVerdict = { decision: string; label: string; status: "awaited" | "taken" | "upcoming"; option: string };
/** A line of the frieze, in the order of the course. `future`: what is yet to come (drawn dotted). A `tool` is a view every card has (the Diff and the Metrics in the result stage, the Journal and the Timeline at the foot; the Échange heads the frieze, drawn by the presenter, not a row).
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
 *  holds the Journal and the Timeline. The rule that places a piece (and spares one) is the module Cycle's; this only orders. */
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
  return [...body, { kind: "heading", key: "heading:observability", section: "observability", future: false }, tool(CARD_JOURNAL_TAB, true), tool(CARD_TIMELINE_TAB, true)];
}

/** A line of the rail (523): what the course draws once the pieces and the tools have left it, a stage or a decision. `ended`: the end of the card, on the stage it is in; `seconds`: the stage's time, without the time since that end;
 *  `again`: the states visited more than once; `pieces`: the types the stage holds, in the order of the course. */
export type CardRailRow =
  | { kind: "stage"; key: string; stage: string; label: string; status: CardStage["status"]; ended: "" | "success" | "failure"; seconds: number; waiting: string; again: { label: string; visits: number }[]; pieces: string[] }
  | { kind: "decision"; key: string; decision: string; label: string; status: "awaited" | "taken" | "upcoming"; option: string };

/** The rail of a card's course: its stages and its decisions, in two rules. A decision stands before the stage it opens (its `before` is that stage's first state), or after the line of its stage when it stands inside it (the result stage);
 *  the pieces of a decision belong to the stage drawn above its diamond (the first, when none is), the pieces of a stage stay in it. At an end, the stage the card is in says it and does not count the time since. */
export function cardCourseRail(d: Pick<CardDetail, "course" | "outcome">): CardRailRow[] {
  const ended = d.outcome === "success" || d.outcome === "failure" ? d.outcome : "";
  const before = (g: CardStage, x: CardStage["decisions"][number]) => g.steps[0]?.state === x.before;
  const rows: CardRailRow[] = [];
  const asked = new Map<string, string[]>(), own = new Map<string, string[]>();   // the pieces of the decisions above a stage, then its own, by its key
  const hold = (into: Map<string, string[]>, key: string, pieces: readonly { type: string }[]) => into.set(key, [...(into.get(key) ?? []), ...pieces.map((p) => p.type)]);
  const diamond = (x: CardStage["decisions"][number]): CardRailRow => ({ kind: "decision", key: `decision:${x.decision}`, decision: x.decision, label: x.label, status: x.status, option: x.option_label });
  const ordered = (x: CardStage["decisions"][number]) => [...x.pieces.filter((p) => p.role === "answer"), ...x.pieces.filter((p) => p.role !== "answer")];
  d.course.forEach((g, n) => {
    const key = `stage:${g.stage}`;
    const above = n === 0 ? key : `stage:${d.course[n - 1]!.stage}`;
    const current = g.steps.find((s) => s.status === "current");
    const here = g.status === "current" && ended ? ended : "";
    const stage: CardRailRow = {
      kind: "stage", key, stage: g.stage, label: g.label, status: g.status, ended: here, seconds: Math.max(0, g.seconds - (here ? current?.seconds ?? 0 : 0)),
      waiting: current && g.steps.length > 1 && current.state !== g.steps[0]!.state ? current.label : "",
      again: g.steps.filter((s) => s.visits.length > 1).map((s) => ({ label: s.label, visits: s.visits.length })), pieces: [],
    };
    const first = g.decisions.filter((x) => before(g, x)), inside = g.decisions.filter((x) => !before(g, x));
    first.forEach((x) => hold(asked, above, ordered(x)));
    inside.forEach((x) => hold(asked, key, ordered(x)));
    hold(own, key, g.pieces);
    rows.push(...first.map(diamond), stage, ...inside.map(diamond));
  });
  return rows.map((r) => (r.kind === "stage" ? { ...r, pieces: [...new Set([...(asked.get(r.key) ?? []), ...(own.get(r.key) ?? [])])] } : r));
}

/** Whether the open `tab` is an artifact, which puts the card in focus (459): the Diff, or a shelf that holds at least one version. The card's own views (the Échange, the Journal, the Timeline, the Metrics, the Contract) and a piece still expected are not. */
export function cardIsArtifact(d: Pick<CardDetail, "groups">, tab: string): boolean {
  return tab === CARD_DIFF_TAB || d.groups.some((g) => g.types.some((s) => s.type === tab && s.versions.length > 0));
}

/** A tab of the bar of the artifacts: the piece's name and whether it waits for the Director (`awaits`, the dot). The Diff has no label of its own: the bar says it. */
export type CardArtifactTab = { tab: string; label: string; awaits: boolean };
/** What the bar of the artifacts draws (459): the artifacts of the frieze, in its order, under the stage each belongs to (`""`: a deposit the course does not place); the open tab's place (`at`, from 1, none outside the list) among `count`, and its neighbours. */
export type CardArtifactBar = { groups: { stage: string; tabs: CardArtifactTab[] }[]; expected: { tab: string; label: string }[]; at: number | null; count: number; prev: string | null; next: string | null };

/** The course drawn as a band: the lines of the frieze for which `cardIsArtifact` holds (so the Échange, the Journal, the Timeline, the Metrics and the Contract are not there), grouped by the stage the course places each piece in, the Diff in the result stage. */
export function cardArtifactBar(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract">>, tab: string, stage?: string): CardArtifactBar {
  const stages = cardCourseRail({ course: d.course, outcome: "" }).flatMap((r, at) => (r.kind === "stage" ? [{ key: r.stage, label: r.label, at, pieces: r.pieces }] : []));
  const place = (type: string) => stages.find((g) => g.pieces.includes(type));
  const result = d.course.find((g) => g.result)?.label ?? "";
  const resultAt = stages.find((g) => g.label === result)?.at ?? -1;
  const found = cardCourseRows(d).flatMap((r) => (r.kind === "piece" || r.kind === "tool") && cardIsArtifact(d, r.tab)
    ? [{ stage: r.kind === "tool" ? result : place(r.tab)?.label ?? "", at: r.kind === "tool" ? resultAt : place(r.tab)?.at ?? Infinity, item: { tab: r.tab, label: r.kind === "piece" ? r.label : "", awaits: r.kind === "piece" && r.state === "awaits" } }] : []);
  const tabs = found.map((x, i) => ({ ...x, i })).sort((a, b) => a.at - b.at || a.i - b.i);   // grouped by the stage of the rail, in its order; the course's own order inside
  // For a stage (523 E2): its pieces and the stray ones (no stage), not the Diff, which is a tool; what it expects and has not got is `expected`. `at`, `count`, `prev` and `next` stay on every piece.
  const shown = stage === undefined ? tabs : tabs.filter((x) => x.item.tab !== CARD_DIFF_TAB && (x.stage === "" || x.stage === stages.find((g) => g.key === stage)?.label));
  const groups = shown.reduce<CardArtifactBar["groups"]>((all, { stage: label, item }) => {
    if (all.at(-1)?.stage === label) all.at(-1)!.tabs.push(item); else all.push({ stage: label, tabs: [item] });
    return all;
  }, []);
  const shelves = d.groups.flatMap((g) => g.types);
  const expected = stage === undefined ? [] : (stages.find((g) => g.key === stage)?.pieces ?? []).flatMap((type) => { const s = shelves.find((x) => x.type === type); return s && s.versions.length === 0 ? [{ tab: type, label: s.label }] : []; });
  const at = tabs.findIndex((x) => x.item.tab === tab);
  return { groups, expected, at: at < 0 ? null : at + 1, count: tabs.length, prev: tabs[at - 1]?.item.tab ?? null, next: at < 0 ? null : tabs[at + 1]?.item.tab ?? null };
}

/** The stage of the rail (its key) that holds the piece `tab`, none for a tool, the Diff or a piece the course does not place. */
export function cardStageOf(d: Pick<CardDetail, "course">, tab: string): string {
  return cardCourseRail({ course: d.course, outcome: "" }).flatMap((r) => (r.kind === "stage" && r.pieces.includes(tab) ? [r.stage] : []))[0] ?? "";
}

/** The stage the bar shows when a card is opened on `tab`: the one that holds the piece open, else the one the card is in, else the first. */
export function cardStageChoice(d: Pick<CardDetail, "course">, tab: string): string {
  const stages = d.course;
  return cardStageOf(d, tab) || stages.find((g) => g.status === "current")?.stage || stages[0]?.stage || "";
}

/** The artifact `by` lines away from `tab` (1 the next, −1 the previous: `[` and `]`, ‹ and ›), none at the ends; from a view that is not one (the Échange), the first or the last. */
export function cardArtifactStep(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "contract">>, tab: string, by: number): string | null {
  const bar = cardArtifactBar(d, tab), tabs = bar.groups.flatMap((g) => g.tabs);
  return bar.at === null ? ((by > 0 ? tabs[0] : tabs.at(-1))?.tab ?? null) : by > 0 ? bar.next : bar.prev;
}

/** Where a tab of the bar leads from the page of an artifact (459 T3): the page of its artifact, on its latest version, when it has one; else the card, on that tab (the Diff, a link). */
export function cardArtifactTarget(d: Pick<CardDetail, "card" | "groups">, tab: string): string {
  const shelf = d.groups.flatMap((g) => g.types).find((s) => s.type === tab);
  const last = shelf?.versions.at(-1);
  return shelf && last && cardArtifactHasPage(shelf) ? cardArtifactPath(d.card, tab, last.n) : cardTabPath(d.card, tab);
}
