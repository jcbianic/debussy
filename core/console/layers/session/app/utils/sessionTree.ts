// A session's tree in the console, without Vue or Nuxt: its shapes (generated from the gateway's OpenAPI), the pairs to show and the sequence's
// geometry (a column per session, a row per event, the runs as activation bars). The links (what a sub-session and its owner said to each other,
// and the results of its runs) are made by the brick (`tree.links`): the console only shows them, and itself groups only what was said outside
// any link (the Director, a sister, someone from elsewhere). Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { hour, minutes, usd, type Tongue } from "../../../../app/utils/format.ts";
import { DIRECTOR, isDirectorKey, roleHue, roleHues } from "../../../../app/utils/role.ts";

export type TreeRun = Schemas["TreeRun"];
export type TreeNode = Schemas["TreeNode"];
export type TreeMessage = Schemas["TreeMessage"];
export type TreeLink = Schemas["TreeLink"];
export type Tree = Schemas["Tree"];

/** What a session cost alone, and what its tree cost when that is more (a session with nothing below it says one figure). */
const nodeCost = (s: TreeNode, { t }: Tongue): string => (s.tree_cost_usd > s.cost_usd ? t("session.tree.subTree", { cost: usd(s.cost_usd), tree: usd(s.tree_cost_usd) }) : usd(s.cost_usd));

/** The colour slot of a party: the Director keeps its own, a session or an outsider takes its role's, as the view's `hues` gave it. */
const partyHue = (p: Party | undefined, hues: Map<string, string>): string => (p?.id === DIRECTOR ? "director" : hues.get(p?.role ?? "") ?? roleHue(p?.role ?? ""));

/** The party a message comes from: every Director, anonymous or named (`director:alice`), is the one Director of the tree (ADR 0102); the
 * message keeps its `sender_name`, which says which. */
const speaker = (m: TreeMessage): string => (isDirectorKey(m.sender) ? DIRECTOR : m.sender);

/** Who speaks or is spoken to: the Director, a session of the tree, or someone outside the tree (their name, without a role). */
export interface Party { id: string; name: string; role: string; title: string; inTree: boolean; cost?: string }

export function partiesOf(tree: Tree, tongue: Tongue): Map<string, Party> {
  const { t } = tongue;
  const out = new Map<string, Party>([[DIRECTOR, { id: DIRECTOR, name: t("session.tree.director"), role: "", title: t("session.tree.console"), inTree: false }]]);
  for (const s of tree.sessions) out.set(s.id, { id: s.id, name: s.label || s.name, role: s.role, title: s.title, inTree: true, cost: nodeCost(s, tongue) });
  for (const m of tree.messages) if (!out.has(speaker(m))) out.set(speaker(m), { id: speaker(m), name: m.sender_name, role: "", title: t("session.tree.outside"), inTree: false });
  return out;
}

/** The colour of each role of a tree, in the order the roles arrive in its columns (the sessions depth first, then those from outside): the
 * same family, read as relations, gives the same colours (`roleHues`). */
export const treeHues = (tree: Tree, tongue: Tongue): Map<string, string> => roleHues([...partiesOf(tree, tongue).values()].map((p) => p.role));

export type PairKind = "link" | "director" | "side";
/** Two parties and what they said to each other. A link of the brick: (owner, sub-session), `link` its index in `tree.links`.
 * Otherwise, a display grouping of what was said outside any link: the Director's messages, or a sister's. */
export interface Pair { a: string; b: string; kind: PairKind; link?: number }

const keyOf = (a: string, b: string) => [a, b].sort().join("|");
const sameParties = (p: Pair, a: string, b: string) => keyOf(p.a, p.b) === keyOf(a, b);

/** The pairs to show: first the links, as the brick made them (in the tree's order: pair i is link i), then what was said outside any
 * link, by parties, in the order of the messages. */
export function buildPairs(tree: Tree): Pair[] {
  const pairs: Pair[] = tree.links.map((l, i) => ({ a: l.owner, b: l.session, kind: "link", link: i }));
  for (const m of tree.messages) {
    if (m.link !== null || pairs.some((p) => p.kind !== "link" && sameParties(p, speaker(m), m.session))) continue;
    pairs.push({ a: speaker(m), b: m.session, kind: speaker(m) === DIRECTOR ? "director" : "side" });
  }
  return pairs;
}

/** The index of the pair where a message is shown: its link, or the grouping of its parties. */
const pairOf = (pairs: Pair[], m: TreeMessage) => (m.link !== null ? m.link : pairs.findIndex((p) => p.kind !== "link" && sameParties(p, speaker(m), m.session)));

/** The index of the pair of two parties (either way round), -1 if they said nothing to each other. */
export const pairIndex = (pairs: Pair[], a: string, b: string) => pairs.findIndex((p) => sameParties(p, a, b));

export type Item =
  | { kind: "msg"; id: string; at: string; message: TreeMessage }
  | { kind: "result"; id: string; at: string; session: TreeNode; run: TreeRun };

export const messageId = (m: TreeMessage) => `m${m.id}`;
export const resultId = (s: TreeNode, r: TreeRun) => `${s.id}-r${r.n}`;
const ms = (iso: string) => Date.parse(iso);

const byTime = (x: { at: string; kind: string }, y: { at: string; kind: string }) =>
  ms(x.at) - ms(y.at) || (x.kind === y.kind ? 0 : x.kind === "msg" ? -1 : 1);

/** A link's items, in the order the brick put them: its messages and the results of the sub-session's runs. */
function linkItems(tree: Tree, link: TreeLink): Item[] {
  const said = new Map(tree.messages.map((m) => [m.id, m]));
  const child = tree.sessions.find((s) => s.id === link.session)!;
  return link.steps.flatMap((step): Item[] => {
    const m = step.message !== null ? said.get(step.message) : undefined;
    if (m) return [{ kind: "msg", id: messageId(m), at: m.at, message: m }];
    const r = child.runs.find((x) => x.n === step.run);
    return r ? [{ kind: "result", id: resultId(child, r), at: step.at, session: child, run: r }] : [];
  });
}

/** What a pair said to each other, in order: a link as the brick made it; otherwise these two parties' messages outside any link. */
export function pairItems(tree: Tree, p: Pair): Item[] {
  if (p.link !== undefined) return linkItems(tree, tree.links[p.link]!);
  return tree.messages.filter((m) => m.link === null && sameParties(p, speaker(m), m.session)).map((m): Item => ({ kind: "msg", id: messageId(m), at: m.at, message: m }));
}

/** ↓ messages from a to b (from the owner to the sub-session, for a link: the brick's counts), ↑ from b to a, and the results. */
export function pairCounts(tree: Tree, p: Pair): { down: number; up: number; res: number } {
  if (p.link !== undefined) {
    const l = tree.links[p.link]!;
    return { down: l.down, up: l.up, res: l.results };
  }
  const said = pairItems(tree, p).flatMap((i) => (i.kind === "msg" ? [i.message] : []));
  return { down: said.filter((m) => speaker(m) === p.a).length, up: said.filter((m) => speaker(m) === p.b).length, res: 0 };
}

export const countsText = (c: { down: number; up: number; res: number }, { t }: Tongue) => `↓${c.down} ↑${c.up}` + (c.res ? ` · ${t("session.tree.results", { n: c.res })}` : "");

/** How long a message waited: « en attente · 3 min » (without `now`, just « en attente »), « lu 14:45 par r2 (+15 min) », « lu par r2 ». */
export function waitText(m: { at: string; delivered_at: string | null; run: number | null }, zone: string, now: number | undefined, { t }: Tongue): string {
  if (m.delivered_at === null) return now === undefined ? t("session.tree.waiting") : t("session.tree.waitingFor", { n: minutes(m.at, now) });
  const waited = minutes(m.at, m.delivered_at);
  const by = m.run ? t("session.tree.readBy", { n: m.run }) : "";
  return waited >= 2 ? t("session.tree.readLate", { at: hour(m.delivered_at, zone), by, n: waited }) : t("session.tree.read", { by });
}

/** An item of the exchange as the panel says it: time, who → whom, wait, exact text. */
/** `brief`: what a message's start put first (a delegation's brief of birth), drawn apart from what was written. */
export interface ItemView { id: string; kind: "msg" | "result" | "journal"; dir: string; time: string; route: string; wait: string; pending: boolean; hue: string; body: string; brief?: { label: string; text: string } }
export interface PairView { index: number; total: number; kind: PairKind; title: string; what: string; summary: string; items: ItemView[] }

export function pairView(tree: Tree, pairs: Pair[], index: number, zone: string, now: number | undefined, tongue: Tongue): PairView | null {
  const { t } = tongue;
  const p = pairs[index];
  if (!p) return null;
  const who = partiesOf(tree, tongue), hues = treeHues(tree, tongue);
  const name = (id: string) => who.get(id)?.name ?? id;
  const child = who.get(p.b);
  const what = p.kind === "link" ? (child?.title ? t("session.tree.linkTitled", { title: child.title }) : t("session.tree.link")) : p.kind === "director" ? t("session.tree.directorSaid") : t("session.tree.side");
  const items = pairItems(tree, p).map((i): ItemView => {
    if (i.kind === "result") {
      return { id: i.id, kind: "result", dir: "◇", time: hour(i.at, zone), route: t("session.tree.resultOf", { name: i.session.label || i.session.name, n: i.run.n }), wait: "", pending: false, hue: hues.get(i.session.role) ?? roleHue(i.session.role), body: i.run.result };
    }
    const m = i.message;
    const dir = p.kind === "link" ? (speaker(m) === p.a ? "↓" : "↑") : "→";
    const route = `${m.sender_name}${m.sender_run ? ` · run ${m.sender_run}` : ""} → ${name(m.session)}${m.run ? ` · run ${m.run}` : ""}`;
    const waited = m.delivered_at === null ? (now === undefined ? t("session.tree.waiting") : t("session.tree.waitingSince", { n: minutes(m.at, now) })) : minutes(m.at, m.delivered_at) >= 2 ? t("session.tree.readAt", { at: hour(m.delivered_at, zone), n: minutes(m.at, m.delivered_at) }) : "";
    return { id: i.id, kind: "msg", dir, time: hour(m.at, zone), route, wait: waited, pending: m.delivered_at === null, hue: partyHue(who.get(speaker(m)), hues), body: m.body };
  });
  return { index, total: pairs.length, kind: p.kind, title: `${name(p.a)} ⇄ ${name(p.b)}`, what, summary: `${what} · ${countsText(pairCounts(tree, p), tongue)}`, items };
}

// ---------------------------------------------------------------- the sequence's geometry

/** `colWidth` is a column's width when space does not run out; with a given width, the columns narrow down to `minColWidth` to fit,
 * and beyond that the diagram scrolls. */
export const GEOMETRY = { colWidth: 168, minColWidth: 124, top: 74, row: 60, left: 52 } as const;
/** Under this width of the tree, the link's panel is no longer beside the diagram: it is a bottom sheet. */
export const BESIDE_MIN = 1000;
const PANEL = 380 + 16;   // the panel and the space between it and the diagram (.tree in session.css)
/** The diagram's room in a tree of this width (0: unknown, before the first measure). */
export const sequenceWidth = (treeWidth: number) => (treeWidth >= BESIDE_MIN ? treeWidth - PANEL : treeWidth);

export interface Column { id: string; name: string; full: string; role: string; hue: string; title: string; head: string; cost: string; x: number }
/** `labelX`: a run's label is on the left of its bar, since the arrows' labels start from its right. */
export interface Bar { session: string; n: number; x: number; y1: number; y2: number; open: boolean; label: string; labelX: number }
export interface Arrow {
  id: string; pair: number; kind: "msg" | "result"; from: string; to: string; x1: number; x2: number; y: number;
  label: string; sub: string; side: boolean; hue: string; time: string;
}
export interface Layout { width: number; height: number; colWidth: number; columns: Column[]; bars: Bar[]; arrows: Arrow[] }

const truncate = (s: string, room: number) => (s.length > room ? `${s.slice(0, Math.max(8, room - 1))}…` : s);
const firstLine = (s: string) => s.split("\n", 1)[0] ?? "";

/** The sequence: a column per party (the Director, the sessions of the tree depth first, then those who speak from outside), a row per event
 * (a message said, or the result of a sub-session's run) in time order; the runs are activation bars placed by interpolation between the
 * rows, the bar of a run that goes is open. `now` (ms) dates the waits; `width` (px), the diagram's room: the columns narrow to fit in it
 * (see GEOMETRY). */
export function sequence(tree: Tree, pairs: Pair[], zone: string, now: number | undefined, width: number | undefined, tongue: Tongue): Layout {
  const { top, row, left } = GEOMETRY;
  const { t } = tongue;
  const who = partiesOf(tree, tongue), hues = treeHues(tree, tongue);
  const ids = [DIRECTOR, ...tree.sessions.map((s) => s.id), ...[...who.values()].filter((p) => p.id !== DIRECTOR && !p.inTree).map((p) => p.id)];
  const fit = width ? Math.floor((width - left - 10) / ids.length) : GEOMETRY.colWidth;
  const colWidth = Math.max(GEOMETRY.minColWidth, Math.min(GEOMETRY.colWidth, fit));
  const cx = (id: string) => left + ids.indexOf(id) * colWidth + colWidth / 2;
  type Event = { at: string; kind: "msg"; m: TreeMessage } | { at: string; kind: "result"; s: TreeNode; r: TreeRun; link: number };
  const results = tree.links.flatMap((l, i) => linkItems(tree, l).flatMap((x): Event[] => (x.kind === "result" ? [{ at: x.at, kind: "result", s: x.session, r: x.run, link: i }] : [])));
  const events: Event[] = [...tree.messages.map((m): Event => ({ at: m.at, kind: "msg", m })), ...results].sort(byTime);
  const ys = events.map((_, i) => top + 20 + i * row);
  const times = events.map((e) => ms(e.at));
  const yAt = (t: number): number => {
    if (!events.length || t <= times[0]!) return top + 6;
    for (let i = 1; i < events.length; i++) {
      if (t > times[i]!) continue;
      const a = times[i - 1]!, b = times[i]!;
      return b === a ? ys[i]! : ys[i - 1]! + ((ys[i]! - ys[i - 1]!) * (t - a)) / (b - a);
    }
    return ys[ys.length - 1]! + row * Math.min(1, (t - times[times.length - 1]!) / 3000);
  };
  const total = left + ids.length * colWidth + 10;
  const height = (ys.length ? ys[ys.length - 1]! : top) + row + 10;

  const columns = ids.map((id): Column => {
    const p = who.get(id)!;
    return { id, name: truncate(p.name, Math.floor((colWidth - 24) / 7.2)), full: p.name, role: p.role, hue: partyHue(p, hues), title: p.title, head: truncate(p.title, Math.floor((colWidth - 24) / 6.4)), cost: p.cost ?? "", x: cx(id) };
  });
  const bars = tree.sessions.flatMap((s) =>
    s.runs.map((r): Bar => {
      const y1 = yAt(ms(r.started_at));
      const open = r.ended_at === null;
      return { session: s.id, n: r.n, x: cx(s.id), y1, y2: open ? height - 6 : yAt(ms(r.ended_at!)), open, label: `r${r.n}`, labelX: cx(s.id) - 9 };
    }),
  );
  const arrows = events.map((e, i): Arrow => {
    const from = e.kind === "msg" ? speaker(e.m) : e.s.id;
    const to = e.kind === "msg" ? e.m.session : tree.links[e.link]!.owner;   // the link's owner: the session that carries it, whoever owns it
    const dir = cx(to) > cx(from) ? 1 : -1;
    const x1 = cx(from) + dir * 7, x2 = cx(to) - dir * 8;
    const room = Math.floor((Math.abs(x2 - x1) - 24) / 6.1);   // 24 px left at the arrival, for the label of the run that is there (labelX)
    const text = e.kind === "msg" ? firstLine(e.m.body) : t("session.tree.resultLine", { n: e.r.n, text: firstLine(e.r.result) });
    const sub = e.kind === "msg" ? `${e.m.sender_run ? `r${e.m.sender_run} → ` : ""}${waitText(e.m, zone, now, tongue)}` : "";
    const index = e.kind === "msg" ? pairOf(pairs, e.m) : e.link;
    return {
      id: e.kind === "msg" ? messageId(e.m) : resultId(e.s, e.r), pair: index, kind: e.kind, from, to, x1, x2, y: ys[i]!,
      label: truncate(text, room), sub, side: pairs[index]?.kind === "side", hue: partyHue(who.get(from), hues), time: hour(e.at, zone),
    };
  });
  return { width: total, height, colWidth, columns, bars, arrows };
}
