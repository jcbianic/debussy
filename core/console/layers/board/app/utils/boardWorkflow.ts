// How a board's workflow is laid out on the page: a box per state in the column of its rank, a curve per `from`. The rank, the edges
// and which of them go back are the Board brick's (`workflow`); here they only become coordinates. Without Vue or Nuxt: tested by `pnpm test`.
import type { BoardFlow, WorkflowEdge, WorkflowState } from "./boards";

export const FLOW_BOX = { w: 156, h: 48, gapX: 64, gapY: 28, pad: 16 };

export type FlowNode = { state: WorkflowState; x: number; y: number; lit: boolean };
export type FlowLink = { edge: WorkflowEdge; key: string; d: string; lit: boolean };
export type FlowLayout = { width: number; height: number; nodes: FlowNode[]; links: FlowLink[] };

/** A link's identity, `source>target`. */
export const flowKey = (e: { source: string; target: string }) => `${e.source}>${e.target}`;

/** The workflow placed. `type` (a card type's id, or "" for the board): what is not on its path is left unlit. */
export function flowLayout(flow: BoardFlow, type = ""): FlowLayout {
  const { w, h, gapX, gapY, pad } = FLOW_BOX;
  const row = new Map<number, number>();
  const at = new Map<string, { x: number; y: number }>();
  const nodes: FlowNode[] = flow.states.map((s) => {
    const y = row.get(s.rank) ?? 0;
    row.set(s.rank, y + 1);
    const p = { x: pad + s.rank * (w + gapX), y: pad + y * (h + gapY) };
    at.set(s.id, p);
    return { state: s, ...p, lit: !type || s.types.includes(type) };
  });
  const rows = Math.max(1, ...row.values());
  const links = flow.edges.map((e): FlowLink => {
    const a = at.get(e.source)!, b = at.get(e.target)!;
    const lit = !type || e.types.includes(type);
    // A forward link leaves the right side of its source and enters the left side of its target; one that goes back (or stays) swings
    // under the boxes, from the bottom of its source to the bottom of its target.
    if (!e.back) {
      const x1 = a.x + w, y1 = a.y + h / 2, x2 = b.x, y2 = b.y + h / 2, mid = (x1 + x2) / 2;
      return { edge: e, key: flowKey(e), d: `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`, lit };
    }
    const x1 = a.x + w / 2, x2 = b.x + w / 2, y = Math.max(a.y, b.y) + h, drop = y + gapY * 0.9;
    return { edge: e, key: flowKey(e), d: `M${x1},${y} C${x1},${drop} ${x2},${drop} ${x2},${y}`, lit };
  });
  return { width: pad * 2 + (Math.max(...flow.states.map((s) => s.rank), 0) + 1) * w + Math.max(...flow.states.map((s) => s.rank), 0) * gapX, height: pad * 2 + rows * h + (rows - 1) * gapY + gapY, nodes, links };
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
