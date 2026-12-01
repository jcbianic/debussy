// How a board's workflow is laid out on the page. The rank, the edges, which of them go back, the columns (the big steps) and the
// edges between them are the Board brick's (`workflow`); here they only become coordinates. A board whose columns hold one state each
// is flat: a box per state in the column of its rank, a curve per `from`. Otherwise a zone per column, left to right: unfolded, its
// states stacked, with their links and their returns; folded, one box, and the links in or out of it become one per pair of zones.
// Without Vue or Nuxt: tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import type { BoardFlow, WorkflowEdge, WorkflowStage, WorkflowState } from "./boards";

export const FLOW_BOX = { w: 156, h: 48, gapX: 64, gapY: 28, pad: 16 };
/** A zone: its side room (for the links inside it), its header (its name, its fold), the room under its boxes, the room between two. */
export const FLOW_ZONE = { side: 36, head: 38, foot: 18, gap: 40 };

export type FlowNode = { state: WorkflowState; x: number; y: number; lit: boolean };
/** A link: `stage` when it is one of the aggregated links between zones, which no click selects. */
export type FlowLink = { edge: WorkflowEdge; key: string; d: string; lit: boolean; stage: boolean };
export type FlowZone = { stage: WorkflowStage; x: number; y: number; w: number; h: number; folded: boolean; lit: boolean };
export type FlowLayout = { width: number; height: number; nodes: FlowNode[]; links: FlowLink[]; zones: FlowZone[] };

type Rect = { x: number; y: number; w: number; h: number };

/** A link's identity, `source>target`. */
export const flowKey = (e: { source: string; target: string }) => `${e.source}>${e.target}`;

/** A forward link leaves the right side of its source and enters the left side of its target; one that goes back (or stays) leaves
 *  the bottom of its source, swings under both boxes and enters the bottom of its target. */
function curve(a: Rect, b: Rect, back: boolean, floor = 0): string {
  if (!back) {
    const x1 = a.x + a.w, y1 = a.y + a.h / 2, x2 = b.x, y2 = b.y + b.h / 2, mid = (x1 + x2) / 2;
    return `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`;
  }
  const x1 = a.x + a.w / 2, y1 = a.y + a.h, x2 = b.x + b.w / 2, y2 = b.y + b.h, drop = Math.max(y1, y2, floor) + FLOW_BOX.gapY * 0.9;
  return `M${x1},${y1} C${x1},${drop} ${x2},${drop} ${x2},${y2}`;
}

/** A link back to the zone on the left leaves the left side of its source and enters the right side of its target: it crosses the
 *  room between the zones, never the boxes stacked under its source. */
function against(a: Rect, b: Rect): string {
  const x1 = a.x, y1 = a.y + a.h / 2, x2 = b.x + b.w, y2 = b.y + b.h / 2, mid = (x1 + x2) / 2;
  return `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`;
}

/** A link to a zone further on goes over the ones between: from the top of its source to the top of its target. */
function over(a: Rect, b: Rect, lift: number): string {
  const x1 = a.x + a.w / 2, x2 = b.x + b.w / 2, top = Math.min(a.y, b.y) - lift * 1.2;
  return `M${x1},${a.y} C${x1},${top} ${x2},${top} ${x2},${b.y}`;
}

/** A link between two boxes of one zone: forward on its right side, a return on its left. */
function beside(a: Rect, b: Rect, back: boolean): string {
  const x = back ? a.x : a.x + a.w, bulge = back ? -FLOW_ZONE.side * 0.8 : FLOW_ZONE.side * 0.8, y1 = a.y + a.h / 2, y2 = b.y + b.h / 2;
  return `M${x},${y1} C${x + bulge},${y1} ${x + bulge},${y2} ${x},${y2}`;
}

/** The workflow placed. `type` (a card type's id, or "" for the board): what is not on its path is left unlit. `folded`: the zones
 *  (stage ids) drawn as one box. A link goes round the zones between its ends, not through them. A flat board (the brick says so) has no zone. */
export function flowLayout(flow: BoardFlow, type = "", folded: readonly string[] = []): FlowLayout {
  return flow.flat ? flatLayout(flow, type) : zonedLayout(flow, type, folded);
}

function flatLayout(flow: BoardFlow, type: string): FlowLayout {
  const { w, h, gapX, gapY, pad } = FLOW_BOX;
  const row = new Map<number, number>();
  const at = new Map<string, Rect>();
  const nodes: FlowNode[] = flow.states.map((s) => {
    const y = row.get(s.rank) ?? 0;
    row.set(s.rank, y + 1);
    const p = { x: pad + s.rank * (w + gapX), y: pad + y * (h + gapY), w, h };
    at.set(s.id, p);
    return { state: s, x: p.x, y: p.y, lit: !type || s.types.includes(type) };
  });
  const rows = Math.max(1, ...row.values());
  const links = flow.edges.map((e): FlowLink => ({ edge: e, key: flowKey(e), d: curve(at.get(e.source)!, at.get(e.target)!, e.back), lit: !type || e.types.includes(type), stage: false }));
  const last = Math.max(...flow.states.map((s) => s.rank), 0);
  return { width: pad * 2 + (last + 1) * w + last * gapX, height: pad * 2 + rows * h + (rows - 1) * gapY + gapY, nodes, links, zones: [] };
}

function zonedLayout(flow: BoardFlow, type: string, folded: readonly string[]): FlowLayout {
  const { w, h, gapY, pad } = FLOW_BOX;
  const { side, head, foot, gap } = FLOW_ZONE;
  const zw = w + side * 2;
  const zones: FlowZone[] = [];
  const nodes: FlowNode[] = [];
  const box = new Map<string, Rect>();
  const place = new Map(flow.stages.map((g, i) => [g.id, i]));
  const jumps = (e: WorkflowEdge) => !e.back && place.get(e.target)! - place.get(e.source)! > 1;
  // A link that goes over a zone needs the room above the zones, only then.
  const lift = flow.stage_edges.some((e) => jumps(e) && (folded.includes(e.source) || folded.includes(e.target))) ? gapY : 0;
  const top = pad + lift;
  flow.stages.forEach((g, i) => {
    const members = flow.states.filter((s) => s.stage === g.id), closed = folded.includes(g.id), x = pad + i * (zw + gap);
    const inner = closed ? h : members.length * h + Math.max(0, members.length - 1) * gapY;
    zones.push({ stage: g, x, y: top, w: zw, h: head + inner + foot, folded: closed, lit: !type || members.some((s) => s.types.includes(type)) });
    if (closed) return;
    members.forEach((s, j) => {
      const p = { x: x + side, y: top + head + j * (h + gapY), w, h };
      box.set(s.id, p);
      nodes.push({ state: s, x: p.x, y: p.y, lit: !type || s.types.includes(type) });
    });
  });
  const tall = Math.max(0, ...zones.map((z) => z.h));
  const frame = new Map(zones.map((z) => [z.stage.id, z]));
  const open = (id: string) => !frame.get(id)!.folded;
  const stageOf = new Map(flow.states.map((s) => [s.id, s.stage]));
  const links: FlowLink[] = [];
  const lit = (e: WorkflowEdge) => !type || e.types.includes(type);
  for (const e of flow.edges) {
    const a = stageOf.get(e.source)!, b = stageOf.get(e.target)!;
    if (!open(a) || !open(b)) continue;  // one end is folded: the link is aggregated below
    // Between two zones, back is where the zones stand (the columns may run against the states' order); in one, the states' order.
    const d = a === b ? beside(box.get(e.source)!, box.get(e.target)!, e.back) : place.get(b)! < place.get(a)! ? against(box.get(e.source)!, box.get(e.target)!) : curve(box.get(e.source)!, box.get(e.target)!, false);
    links.push({ edge: e, key: flowKey(e), d, lit: lit(e), stage: false });
  }
  for (const e of flow.stage_edges) {
    if (open(e.source) && open(e.target)) continue;
    const a = frame.get(e.source)!, b = frame.get(e.target)!;
    links.push({ edge: e, key: `stage:${flowKey(e)}`, d: jumps(e) ? over(a, b, lift) : curve(a, b, e.back, top + tall), lit: lit(e), stage: true });
  }
  return { width: pad * 2 + zones.length * zw + (zones.length - 1) * gap, height: top + pad + tall + gapY, nodes, links, zones };
}

const HANDS = [
  { hand: "director", label: tk("board.flowFacts.hand.director") },
  { hand: "handler", label: tk("board.flowFacts.hand.handler") },
  { hand: "children", label: tk("board.flowFacts.hand.children") },
] as const;
const NEEDS = {
  artifact: tk("board.flowFacts.need.artifact"),
  decision: tk("board.flowFacts.need.decision"),
  demanded: tk("board.flowFacts.need.demandedAll"),
  children: tk("board.flowFacts.need.children"),
  tested: tk("board.flowFacts.need.tested"),
};

/** What it takes to enter a state, one phrase per hand (you, the handler, the sub-cards), in the catalogue's words; the file's own labels stay as written. Empty: nothing. */
export function entryWords(state: BoardFlow["states"][number], { t, label }: Pick<Tongue, "t" | "label">): { hand: string; needs: string }[] {
  const word = (n: BoardFlow["states"][number]["entry"][number]) =>
    n.kind === "demanded" && n.demandable.length ? t("board.flowFacts.need.demanded", { types: n.demandable.join(", ") }) : label(NEEDS[n.kind], { label: n.label });
  return HANDS.flatMap(({ hand, label: title }) => {
    const own = state.entry.filter((n) => n.hand === hand);
    return own.length ? [{ hand: label(title), needs: own.map(word).join(t("board.flowFacts.and")) }] : [];
  });
}

/** What a selected state or link says, for the rail: a line per fact, in words. */
export function flowFacts(flow: BoardFlow, selected: string, tongue: Tongue): { title: string; lines: string[]; line: number } | null {
  const { t } = tongue;
  const s = flow.states.find((x) => x.id === selected);
  if (s) {
    const from = flow.edges.filter((e) => e.target === s.id).map((e) => e.source);
    return {
      title: s.label, line: s.line,
      lines: [
        ...(s.start ? [t("board.flowFacts.born")] : []),
        ...(s.end ? [s.end === "success" ? t("board.flowFacts.endSuccess") : t("board.flowFacts.endFailure")] : []),
        s.anywhere ? t("board.flowFacts.anywhere") : t("board.flowFacts.from", { from: from.join(", ") || t("board.flowFacts.noState") }),
        ...(s.entry.length ? entryWords(s, tongue).map((w) => t("board.flowFacts.entry", w)) : [t("board.flowFacts.nothing")]),
        ...(s.types.length ? [t("board.flowFacts.types", { types: s.types.join(", ") })] : []),
      ],
    };
  }
  const e = flow.edges.find((x) => flowKey(x) === selected);
  if (!e) return null;
  const to = flow.states.find((x) => x.id === e.target);
  return {
    title: `${e.source} → ${e.target}`, line: to?.line ?? 0,
    lines: [
      ...(e.back ? [t("board.flowFacts.back")] : []),
      e.types.length ? t("board.flowFacts.edgeTypes", { types: e.types.join(", ") }) : t("board.flowFacts.edgeNoType"),
      ...(to?.entry.length ? [t("board.flowFacts.enter", { state: to.label, needs: entryWords(to, tongue).map((w) => t("board.flowFacts.group", w)).join(" ; ") })] : []),
    ],
  };
}
