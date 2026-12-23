// Without Vue or Nuxt.
import { type CardDetail, type CardStage, cardArtifactPath, cardArtifactHasPage, cardTabPath, CARD_DIFF_TAB } from "./cards.ts";

export type CardPieceState = "awaits" | "decided" | "deposited" | "expected" | "optional";
/** The rail draws the stages and the decisions (`cardCourseRail`); this only orders the pieces. The rule that places a piece (and spares one) is the module Cycle's. */
export type CardCourseRow =
  | { kind: "piece"; key: string; tab: string; label: string; state: CardPieceState; version: number }
  | { kind: "tool"; key: string; tab: string };

/** Before a decision, the pieces to answer (role `answer`), then the others; the free pieces of the stage before a decision (the plan, the architecture) follow that decision, after the piece it judges. In the result stage with one decision: the piece judged, the Diff, the pieces of the stage, no piece after (a card that touches no code has no Diff: `codes`); with several, the pieces of the stage come after those of the decisions. */
export function cardCourseRows(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "codes">>): CardCourseRow[] {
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
  /** The verdict comes with what it judges and the plan around it. */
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
      ...(d.codes === false ? [] : [tool(CARD_DIFF_TAB)]),
      ...g.decisions.flatMap((x) => later(x).flatMap((p) => piece(p, x))), ...g.pieces.flatMap((p) => piece(p)),
      ...g.decisions.flatMap((x) => x.pieces.filter((p) => p.role === "answer").flatMap((p) => piece(p, x))),
    );
  });
  // What the card deposited that its type's course does not place (a free deposit `free:<word>`, a type its board no longer declares) stays one click away.
  const placed = new Set(rows.flatMap((r) => (r.kind === "piece" ? [r.tab] : [])));
  const once = rows.filter((r, i) => rows.findIndex((x) => x.key === r.key) === i);   // a piece two stages take is drawn where it comes first
  return [...once, ...shelves.filter((s) => s.count > 0 && !placed.has(s.type)).flatMap((s) => piece({ type: s.type, role: "free" }))];
}

/** The one rule the rail and the bar both apply, in a stage; the list is the domain's (Board), this only orders. */
const ranked = (first: readonly string[] | undefined) => (type: string) => { const at = first?.indexOf(type) ?? -1; return at < 0 ? first?.length ?? 0 : at; };

export type CardRailRow =
  | { kind: "stage"; key: string; stage: string; label: string; status: CardStage["status"]; ended: "" | "success" | "failure"; seconds: number; waiting: string; again: { label: string; visits: number }[]; pieces: string[] }
  | { kind: "decision"; key: string; decision: string; label: string; status: "awaited" | "held" | "taken" | "upcoming"; option: string };

/** A decision stands before the stage it opens (its `before` is that stage's first state), or after the line of its stage when it stands inside it (the result stage); its pieces belong to the stage drawn above its diamond (the first, when none is). At an end, the stage the card is in says it and does not count the time since. */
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

/** The card's own views (the Échange, the Journal, the Timeline, the Metrics, the Contract) and a piece still expected are not artifacts. */
export function cardIsArtifact(d: Pick<CardDetail, "groups"> & Partial<Pick<CardDetail, "codes">>, tab: string): boolean {
  return (tab === CARD_DIFF_TAB && d.codes !== false) || d.groups.some((g) => g.types.some((s) => s.type === tab && s.versions.length > 0));
}

export type CardArtifactTab = { tab: string; label: string; awaits: boolean };
export type CardArtifactBar = { groups: { key: string; stage: string; tabs: CardArtifactTab[] }[]; at: number | null; count: number; prev: string | null; next: string | null };

/** Stages are told apart by their key, not their name; the Diff is in the result stage. Given a `stage`, the groups are that stage's and the strays, the Diff apart. What the stage expects, or could still take, is the rail's (`cardRailPieces`). */
export function cardArtifactBar(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "artifacts_first" | "codes">>, tab: string, stage?: string): CardArtifactBar {
  // Membership only (which stage holds a type): the rank is applied below, not through the rail's order.
  const stages = cardCourseRail({ course: d.course, outcome: "" }).flatMap((r, at) => (r.kind === "stage" ? [{ key: r.stage, label: r.label, at, pieces: r.pieces }] : []));
  const result = d.course.find((g) => g.result)?.stage;
  const place = (type: string) => stages.find((g) => g.pieces.includes(type));
  const found = cardCourseRows(d).flatMap((r) => {
    if (!cardIsArtifact(d, r.tab)) return [];
    const home = r.kind === "tool" ? stages.find((g) => g.key === result) : place(r.tab);
    return [{ key: home?.key ?? "", stage: home?.label ?? "", at: home?.at ?? Infinity, item: { tab: r.tab, label: r.kind === "piece" ? r.label : "", awaits: r.kind === "piece" && r.state === "awaits" } }];
  });
  // The Diff goes with the piece before it in its stage (the piece judged), at the head when none is; what the course does not place keeps its order.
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

export function cardStageChoice(d: Pick<CardDetail, "course">, tab: string): string {
  const stages = d.course;
  return cardStageOf(d, tab) || stages.find((g) => g.status === "current")?.stage || stages[0]?.stage || "";
}

export function cardArtifactStep(d: Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "artifacts_first" | "codes">>, tab: string, by: number): string | null {
  const bar = cardArtifactBar(d, tab), tabs = bar.groups.flatMap((g) => g.tabs);
  return bar.at === null ? ((by > 0 ? tabs[0] : tabs.at(-1))?.tab ?? null) : by > 0 ? bar.next : bar.prev;
}

export function cardArtifactTarget(d: Pick<CardDetail, "card" | "groups">, tab: string): string {
  const shelf = d.groups.flatMap((g) => g.types).find((s) => s.type === tab);
  const last = shelf?.versions.at(-1);
  return shelf && last && cardArtifactHasPage(shelf) ? cardArtifactPath(d.card, tab, last.n) : cardTabPath(d.card, tab);
}

/** `decided`: when the last version of a piece judged was, empty on any other. */
export type CardRailLine = { tab: string; label: string; state: CardPieceState; asked: "" | "optional" | "required"; ask: boolean; require: { state: string; label: string } | null; held: "" | "missing" | "answers" | "feedback"; decided: string };
export type CardRailTray = { tab: string; label: string; form: string };

/** The state, the label and the version are the course's (`cardCourseRows`): the rule is not written again. A card archived is read and no longer asked. */
export function cardRailPieces(d: Pick<CardDetail, "course" | "groups" | "demands" | "ask_steps" | "type" | "card"> & Partial<Pick<CardDetail, "held">>, pieces: readonly string[]): { lines: CardRailLine[]; tray: CardRailTray[] } {
  const rows = cardCourseRows(d).flatMap((r) => (r.kind === "piece" ? [r] : []));
  const open = !d.card.archived_at;
  const shelfDecided = (type: string) => d.groups.flatMap((g) => g.types).find((s) => s.type === type)?.versions.at(-1)?.decision?.at ?? "";
  const lines = pieces.flatMap((type) => {
    const r = rows.find((x) => x.tab === type);
    if (!r) return [];
    const of = r.version > 0 ? [] : d.demands.filter((x) => x.type === type);
    const asked = of.some((x) => x.required) ? "required" : of.length ? "optional" : "";
    const step = asked === "optional" && open ? d.ask_steps.find((s) => s.demandable.includes(type)) : undefined;
    // Why the Gate is shut on this piece, when it is: absent, deposited before the answers (`count` 0) or before the Director's feedback.
    const why = (d.held ?? []).flatMap((x) => x.reasons).find((x) => x.type === type && (x.kind === "missing" || x.kind === "stale"));
    const held = !why ? "" : why.kind === "missing" ? "missing" : why.count > 0 ? "feedback" : "answers";
    return [{ tab: type, label: r.label, state: r.state, asked, ask: open && r.version === 0 && !asked, require: step ? { state: step.state, label: step.label } : null, held, decided: r.state === "decided" ? shelfDecided(type) : "" } satisfies CardRailLine];
  });
  const shelved = new Set(d.groups.flatMap((g) => g.types.map((s) => s.type)));
  const tray = open ? pieces.flatMap((type) => { const a = shelved.has(type) ? undefined : d.type?.artifacts.find((x) => x.id === type); return a ? [{ tab: type, label: a.label, form: a.form }] : []; }) : [];
  return { lines, tray };
}

export type CardRailGesture = { ask: string } | { require: string; step: string } | { dismiss: true };
