// A card's course, without Vue or Nuxt: the rows of its frieze (its stages, its decisions, its pieces), and « À toi », what waits for the
// Director on it. Tested by `pnpm test`.
import { type CardDetail, type CardStage, cardArtifactPath, cardArtifactHasPage, cardTabPath, CARD_DIFF_TAB } from "./cards.ts";

/** What the course's piece says of itself: awaiting the Director's answer or verdict, decided, deposited, or not yet (expected, or optional). */
export type CardPieceState = "awaits" | "decided" | "deposited" | "expected" | "optional";
/** A line of the course read as a list, in its order: a piece the course places and its shelf holds, or the Diff (the one view the course places, in the result stage). The rail draws the stages and the decisions (`cardCourseRail`); this only orders the pieces. */
export type CardCourseRow =
  | { kind: "piece"; key: string; tab: string; label: string; state: CardPieceState; version: number }
  | { kind: "tool"; key: string; tab: string };

/** The pieces of a card's course, in its order: before a decision, the pieces to answer (role `answer`), then the others; the free pieces of the stage before a decision (the plan, the architecture) follow that decision, after the piece it judges.
 *  In the result stage with one decision: the piece judged, the Diff, the pieces of the stage, no piece after; with several, the pieces of the stage come after those of the decisions. What the course does not place follows, as the strays.
 *  The rule that places a piece (and spares one) is the module Cycle's; this only orders. */
export function cardCourseRows(d: Pick<CardDetail, "course" | "groups">): CardCourseRow[] {
  const shelves = d.groups.flatMap((g) => g.types);
  const piece = (p: { type: string; role: string }, decision?: CardStage["decisions"][number]): CardCourseRow[] => {
    const shelf = shelves.find((s) => s.type === p.type);
    if (!shelf) return [];
    const state: CardPieceState = shelf.awaited || shelf.open > 0 ? "awaits" : !shelf.count ? (p.role === "judged" || p.role === "entry" ? "expected" : "optional") : p.role === "judged" && decision?.status === "taken" ? "decided" : "deposited";
    return [{ kind: "piece", key: `piece:${p.type}`, tab: p.type, label: shelf.label, state, version: shelf.versions.at(-1)?.n ?? 0 }];
  };
  type Pick1 = { type: string; role: string };
  const decision = (x: CardStage["decisions"][number], rest: readonly Pick1[]): CardCourseRow[] => [...x.pieces.filter((p) => p.role === "answer"), ...rest].flatMap((p) => piece(p, x));
  const tool = (tab: string): CardCourseRow => ({ kind: "tool", key: `tool:${tab}`, tab });
  const rows: CardCourseRow[] = [];
  /** The free pieces of a stage move under the decision of the next stage when that one is an ordinary stage with a decision: the verdict comes with what it judges and the plan around it. */
  const moves = (n: number) => { const g = d.course[n], next = d.course[n + 1]; return !!g && !g.result && !!next && !next.result && next.decisions.length > 0; };
  d.course.forEach((g, n) => {
    if (!g.result) {
      const carried = moves(n - 1) ? d.course[n - 1]!.pieces.filter((p) => p.role === "free") : [];
      rows.push(...g.decisions.flatMap((x) => decision(x, x.pieces.filter((p) => p.role !== "answer"))), ...carried.flatMap((p) => piece(p)), ...g.pieces.filter((p) => !moves(n) || p.role !== "free").flatMap((p) => piece(p)));
      return;
    }
    const later = (x: CardStage["decisions"][number]) => x.pieces.filter((p) => p.role !== "judged" && p.role !== "answer");
    rows.push(
      ...g.decisions.flatMap((x) => x.pieces.filter((p) => p.role === "judged").flatMap((p) => piece(p, x))),
      tool(CARD_DIFF_TAB),
      ...g.decisions.flatMap((x) => later(x).flatMap((p) => piece(p, x))), ...g.pieces.flatMap((p) => piece(p)),
      ...g.decisions.flatMap((x) => x.pieces.filter((p) => p.role === "answer").flatMap((p) => piece(p, x))),
    );
  });
  // What the card deposited that its type's course does not place (a free deposit `free:<word>`, a type its board no longer declares) stays one click away.
  const placed = new Set(rows.flatMap((r) => (r.kind === "piece" ? [r.tab] : [])));
  return [...rows, ...shelves.filter((s) => s.count > 0 && !placed.has(s.type)).flatMap((s) => piece({ type: s.type, role: "free" }))];
}

/** The place of a type among those its board reads first (556): its rank in `artifacts_first`, after all of them for the others. The one rule the rail and the bar both apply, in a stage; the list is the domain's (Board), this only orders. */
const ranked = (first: readonly string[] | undefined) => (type: string) => { const at = first?.indexOf(type) ?? -1; return at < 0 ? first?.length ?? 0 : at; };

/** A line of the rail (523): what the course draws once the pieces and the tools have left it, a stage or a decision. `ended`: the end of the card, on the stage it is in; `seconds`: the stage's time, without the time since that end;
 *  `again`: the states visited more than once; `pieces`: the types the stage holds, in the order of the course. */
export type CardRailRow =
  | { kind: "stage"; key: string; stage: string; label: string; status: CardStage["status"]; ended: "" | "success" | "failure"; seconds: number; waiting: string; again: { label: string; visits: number }[]; pieces: string[] }
  | { kind: "decision"; key: string; decision: string; label: string; status: "awaited" | "held" | "taken" | "upcoming"; option: string };

/** The rail of a card's course: its stages and its decisions, in two rules. A decision stands before the stage it opens (its `before` is that stage's first state), or after the line of its stage when it stands inside it (the result stage);
 *  the pieces of a decision belong to the stage drawn above its diamond (the first, when none is), the pieces of a stage stay in it. At an end, the stage the card is in says it and does not count the time since. */
export function cardCourseRail(d: Pick<CardDetail, "course" | "outcome"> & Partial<Pick<CardDetail, "artifacts_first">>): CardRailRow[] {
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
  const rank = ranked(d.artifacts_first);   // the types listed first in each stage, the others in the course's order (the sort is stable)
  return rows.map((r) => (r.kind === "stage" ? { ...r, pieces: [...new Set([...(asked.get(r.key) ?? []), ...(own.get(r.key) ?? [])])].sort((a, b) => rank(a) - rank(b)) } : r));
}

/** Whether the open `tab` is an artifact, which puts the card in focus (459): the Diff, or a shelf that holds at least one version. The card's own views (the Échange, the Journal, the Timeline, the Metrics, the Contract) and a piece still expected are not. */
export function cardIsArtifact(d: Pick<CardDetail, "groups">, tab: string): boolean {
  return tab === CARD_DIFF_TAB || d.groups.some((g) => g.types.some((s) => s.type === tab && s.versions.length > 0));
}

/** A tab of the bar of the artifacts: the piece's name and whether it waits for the Director (`awaits`, the dot). The Diff has no label of its own: the bar says it. */
export type CardArtifactTab = { tab: string; label: string; awaits: boolean };
/** What the bar of the artifacts draws (459): the artifacts of the course, in its order, under the stage each belongs to (`key` and `stage`, its name; `key: ""`: a deposit the course does not place); the open tab's place (`at`, from 1, none outside the list)
 *  among `count`, and its neighbours. With a stage chosen (523 E2), the groups are that stage's. What the stage expects, or could still take, is the rail's (`cardRailPieces`). */
export type CardArtifactBar = { groups: { key: string; stage: string; tabs: CardArtifactTab[] }[]; at: number | null; count: number; prev: string | null; next: string | null };

/** The course drawn as a band: the pieces of the course for which `cardIsArtifact` holds (so the Échange, the Journal, the Timeline, the Metrics and the Contract are not there), grouped by the stage of the rail that holds each piece
 *  (stages are told apart by their key, not their name), the Diff in the result stage. Given a `stage` (its key), the groups are that stage's and the strays, the Diff apart. `at`, `count`, `prev` and `next` stay on every piece. */
export function cardArtifactBar(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "artifacts_first">>, tab: string, stage?: string): CardArtifactBar {
  // Membership only (which stage holds a type): the rank is applied below, not through the rail's order.
  const stages = cardCourseRail({ course: d.course, outcome: "" }).flatMap((r, at) => (r.kind === "stage" ? [{ key: r.stage, label: r.label, at, pieces: r.pieces }] : []));
  const result = d.course.find((g) => g.result)?.stage;
  const place = (type: string) => stages.find((g) => g.pieces.includes(type));
  const found = cardCourseRows(d).flatMap((r) => {
    if (!cardIsArtifact(d, r.tab)) return [];
    const home = r.kind === "tool" ? stages.find((g) => g.key === result) : place(r.tab);
    return [{ key: home?.key ?? "", stage: home?.label ?? "", at: home?.at ?? Infinity, item: { tab: r.tab, label: r.kind === "piece" ? r.label : "", awaits: r.kind === "piece" && r.state === "awaits" } }];
  });
  // Grouped by the stage of the rail, in its order; inside, the types listed first (556), then the course's own order. The Diff goes with the piece before it in its stage (the piece judged), at the head when none is; what the course does not place keeps its order.
  const rank = ranked(d.artifacts_first);
  const lead = found.map((x, i) => (x.item.tab === CARD_DIFF_TAB ? found.findLastIndex((y, j) => j < i && y.key === x.key && y.item.tab !== CARD_DIFF_TAB) : i));
  const tabs = found.map((x, i) => ({ ...x, i, by: x.key === "" ? 0 : lead[i]! < 0 ? -1 : rank(found[lead[i]!]!.item.tab), from: lead[i]! < 0 ? i : lead[i]! })).sort((a, b) => a.at - b.at || a.by - b.by || a.from - b.from || a.i - b.i);
  const shown = stage === undefined ? tabs : tabs.filter((x) => x.item.tab !== CARD_DIFF_TAB && (x.key === "" || x.key === stage));
  const groups = shown.reduce<CardArtifactBar["groups"]>((all, { key, stage: label, item }) => {
    if (all.at(-1)?.key === key) all.at(-1)!.tabs.push(item); else all.push({ key, stage: label, tabs: [item] });
    return all;
  }, []);
  const at = tabs.findIndex((x) => x.item.tab === tab);
  return { groups, at: at < 0 ? null : at + 1, count: tabs.length, prev: tabs[at - 1]?.item.tab ?? null, next: at < 0 ? null : tabs[at + 1]?.item.tab ?? null };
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
export function cardArtifactStep(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "artifacts_first">>, tab: string, by: number): string | null {
  const bar = cardArtifactBar(d, tab), tabs = bar.groups.flatMap((g) => g.tabs);
  return bar.at === null ? ((by > 0 ? tabs[0] : tabs.at(-1))?.tab ?? null) : by > 0 ? bar.next : bar.prev;
}

/** Where a tab of the bar leads from the page of an artifact (459 T3): the page of its artifact, on its latest version, when it has one; else the card, on that tab (the Diff, a link). */
export function cardArtifactTarget(d: Pick<CardDetail, "card" | "groups">, tab: string): string {
  const shelf = d.groups.flatMap((g) => g.types).find((s) => s.type === tab);
  const last = shelf?.versions.at(-1);
  return shelf && last && cardArtifactHasPage(shelf) ? cardArtifactPath(d.card, tab, last.n) : cardTabPath(d.card, tab);
}

/** A piece of a stage in the rail, as a line (536): `asked`, how the Director asked for it while nothing is deposited; `ask`, whether the hand is offered (an open card, nothing deposited, not asked); `require`, the step ahead the lock aims at (the first that makes the type demandable), once asked and not yet required. */
export type CardRailLine = { tab: string; label: string; state: CardPieceState; asked: "" | "optional" | "required"; ask: boolean; require: { state: string; label: string } | null; held: "" | "missing" | "answers" | "feedback" };
/** A type a stage places that the card holds no shelf for, named and formed by the card's type: what the tray offers. */
export type CardRailTray = { tab: string; label: string; form: string };

/** What the rail draws under a stage (`pieces`, its row's): the lines of the pieces `cardCourseRows` draws, with the gestures each allows, then the tray of the types it places and the card has no shelf for. A card archived is read and no longer asked.
 *  The state, the label and the version are the course's (`cardCourseRows`), the rule is not written again. */
export function cardRailPieces(d: Pick<CardDetail, "course" | "groups" | "demands" | "ask_steps" | "type" | "card"> & Partial<Pick<CardDetail, "held">>, pieces: readonly string[]): { lines: CardRailLine[]; tray: CardRailTray[] } {
  const rows = cardCourseRows(d).flatMap((r) => (r.kind === "piece" ? [r] : []));
  const open = !d.card.archived_at;
  const lines = pieces.flatMap((type) => {
    const r = rows.find((x) => x.tab === type);
    if (!r) return [];
    const of = r.version > 0 ? [] : d.demands.filter((x) => x.type === type);
    const asked = of.some((x) => x.required) ? "required" : of.length ? "optional" : "";
    const step = asked === "optional" && open ? d.ask_steps.find((s) => s.demandable.includes(type)) : undefined;
    // Why the Gate is shut on this piece, when it is (544): absent, deposited before the answers (`count` 0) or before the Director's feedback.
    const why = (d.held ?? []).flatMap((x) => x.reasons).find((x) => x.type === type && (x.kind === "missing" || x.kind === "stale"));
    const held = !why ? "" : why.kind === "missing" ? "missing" : why.count > 0 ? "feedback" : "answers";
    return [{ tab: type, label: r.label, state: r.state, asked, ask: open && r.version === 0 && !asked, require: step ? { state: step.state, label: step.label } : null, held } satisfies CardRailLine];
  });
  const shelved = new Set(d.groups.flatMap((g) => g.types.map((s) => s.type)));
  const tray = open ? pieces.flatMap((type) => { const a = shelved.has(type) ? undefined : d.type?.artifacts.find((x) => x.id === type); return a ? [{ tab: type, label: a.label, form: a.form }] : []; }) : [];
  return { lines, tray };
}

/** What the rail asks of the page (536): a wish for a type, the requirement of a type before a step, or the refusal let go. */
export type CardRailGesture = { ask: string } | { require: string; step: string } | { dismiss: true };
