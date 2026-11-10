// How a board's workflow is laid out on the page. The rank, the edges, which of them go back, the columns (the big steps) and the
// edges between them are the Board brick's (`workflow`); here they only become coordinates. A board whose columns hold one state each
// is flat: a box per state in the column of its rank, a curve per `from`. Otherwise a zone per column, left to right: unfolded, its
// states stacked, with their links and their returns; folded, one box, and the links in or out of it become one per pair of zones.
// Without Vue or Nuxt: tested by `pnpm test`.
import type { BoardFlow, WorkflowEdge, WorkflowStage, WorkflowState } from "./boards";

export const FLOW_BOX = { w: 156, h: 48, gapX: 64, gapY: 28, pad: 16 };
/** A zone: its side room (for the links inside it), its header (its name, its fold), the room under its boxes, the room between two. */
export const FLOW_ZONE = { side: 36, head: 30, foot: 12, gap: 40 };

export type FlowNode = { state: WorkflowState; x: number; y: number; lit: boolean };
/** A link: `stage` when it is one of the aggregated links between zones, which no click selects. */
export type FlowLink = { edge: WorkflowEdge; key: string; d: string; lit: boolean; stage: boolean };
/** A zone: `at`, the label of the state the card is at when the zone is folded and holds it (empty: none). */
export type FlowZone = { stage: WorkflowStage; x: number; y: number; w: number; h: number; folded: boolean; lit: boolean; at: string };
export type FlowLayout = { width: number; height: number; nodes: FlowNode[]; links: FlowLink[]; zones: FlowZone[] };

type Rect = { x: number; y: number; w: number; h: number };

/** A link's identity, `source>target`. */
export const flowKey = (e: { source: string; target: string }) => `${e.source}>${e.target}`;

/** A forward link leaves the right side of its source and enters the left side of its target; one that goes back (or stays) swings
 *  under the boxes, from the bottom of its source to the bottom of its target. */
function curve(a: Rect, b: Rect, back: boolean): string {
  if (!back) {
    const x1 = a.x + a.w, y1 = a.y + a.h / 2, x2 = b.x, y2 = b.y + b.h / 2, mid = (x1 + x2) / 2;
    return `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`;
  }
  const x1 = a.x + a.w / 2, x2 = b.x + b.w / 2, y = Math.max(a.y + a.h, b.y + b.h), drop = y + FLOW_BOX.gapY * 0.9;
  return `M${x1},${y} C${x1},${drop} ${x2},${drop} ${x2},${y}`;
}

/** A link between two boxes of one zone: forward on its right side, a return on its left. */
function beside(a: Rect, b: Rect, back: boolean): string {
  const x = back ? a.x : a.x + a.w, bulge = back ? -FLOW_ZONE.side * 0.8 : FLOW_ZONE.side * 0.8, y1 = a.y + a.h / 2, y2 = b.y + b.h / 2;
  return `M${x},${y1} C${x + bulge},${y1} ${x + bulge},${y2} ${x},${y2}`;
}

/** The workflow placed. `type` (a card type's id, or "" for the board): what is not on its path is left unlit. `folded`: the zones
 *  (stage ids) drawn as one box; `at`: the state a card is at, named by the folded zone that holds it. */
export function flowLayout(flow: BoardFlow, type = "", folded: readonly string[] = [], at = ""): FlowLayout {
  return flow.stages.every((g) => g.states.length <= 1) ? flatLayout(flow, type) : zonedLayout(flow, type, folded, at);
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

function zonedLayout(flow: BoardFlow, type: string, folded: readonly string[], seen: string): FlowLayout {
  const { w, h, gapY, pad } = FLOW_BOX;
  const { side, head, foot, gap } = FLOW_ZONE;
  const zw = w + side * 2;
  const zones: FlowZone[] = [];
  const nodes: FlowNode[] = [];
  const box = new Map<string, Rect>();
  flow.stages.forEach((g, i) => {
    const members = flow.states.filter((s) => s.stage === g.id), closed = folded.includes(g.id), x = pad + i * (zw + gap);
    const inner = closed ? h : members.length * h + Math.max(0, members.length - 1) * gapY;
    const here = members.find((s) => s.id === seen);
    zones.push({ stage: g, x, y: pad, w: zw, h: head + inner + foot, folded: closed, lit: !type || members.some((s) => s.types.includes(type)), at: closed && here ? here.label : "" });
    if (closed) return;
    members.forEach((s, j) => {
      const p = { x: x + side, y: pad + head + j * (h + gapY), w, h };
      box.set(s.id, p);
      nodes.push({ state: s, x: p.x, y: p.y, lit: !type || s.types.includes(type) });
    });
  });
  const frame = new Map(zones.map((z) => [z.stage.id, z]));
  const open = (id: string) => !frame.get(id)!.folded;
  const stageOf = new Map(flow.states.map((s) => [s.id, s.stage]));
  const links: FlowLink[] = [];
  const lit = (e: WorkflowEdge) => !type || e.types.includes(type);
  for (const e of flow.edges) {
    const a = stageOf.get(e.source)!, b = stageOf.get(e.target)!;
    if (!open(a) || !open(b)) continue;  // one end is folded: the link is aggregated below
    const d = a === b ? beside(box.get(e.source)!, box.get(e.target)!, e.back) : curve(box.get(e.source)!, box.get(e.target)!, e.back);
    links.push({ edge: e, key: flowKey(e), d, lit: lit(e), stage: false });
  }
  for (const e of flow.stage_edges) {
    if (open(e.source) && open(e.target)) continue;
    links.push({ edge: e, key: `stage:${flowKey(e)}`, d: curve(frame.get(e.source)!, frame.get(e.target)!, e.back), lit: lit(e), stage: true });
  }
  const tall = Math.max(0, ...zones.map((z) => z.h));
  return { width: pad * 2 + zones.length * zw + (zones.length - 1) * gap, height: pad * 2 + tall + gapY, nodes, links, zones };
}

/** What a selected state or link says, for the rail: a line per fact, in words. */
export function flowFacts(flow: BoardFlow, selected: string): { title: string; lines: string[]; line: number } | null {
  const s = flow.states.find((x) => x.id === selected);
  if (s) {
    const from = flow.edges.filter((e) => e.target === s.id).map((e) => e.source);
    return {
      title: s.label, line: s.line,
      lines: [
        ...(s.start ? ["Une carte y naît."] : []),
        ...(s.end ? [s.end === "success" ? "Une carte y a fini, réussie." : "Une carte y a fini, échouée."] : []),
        s.anywhere ? "On y vient de partout." : `On y vient de : ${from.join(", ") || "aucun état"}.`,
        ...(s.needs.length ? [`Il faut ${s.needs.join(" et ")}.`] : ["Rien n'est exigé pour y entrer."]),
        ...(s.types.length ? [`Types de carte qui y passent : ${s.types.join(", ")}.`] : []),
      ],
    };
  }
  const e = flow.edges.find((x) => flowKey(x) === selected);
  if (!e) return null;
  const to = flow.states.find((x) => x.id === e.target);
  return {
    title: `${e.source} → ${e.target}`, line: to?.line ?? 0,
    lines: [
      ...(e.back ? ["Un retour en arrière."] : []),
      e.types.length ? `Types de carte qui la prennent : ${e.types.join(", ")}.` : "Aucun type ne la prend.",
      ...(to?.needs.length ? [`Pour entrer en ${to.label} : ${to.needs.join(" et ")}.`] : []),
    ],
  };
}
