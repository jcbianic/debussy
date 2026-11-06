// La disposition du graphe des sessions d'une carte (components/card/SessionGraph.vue), lue de haut en bas comme un diagramme de séquence :
// l'orchestrateur en tête avec sa ligne de vie, les sessions dans l'ordre du temps (passé en haut, planifié en bas). Sans Vue, sans DOM : des nœuds et
// des arêtes en entrée, des positions et des tracés en sortie. Le présentateur garde la sélection, l'infobulle et le clavier.
import type { GraphEdge, GraphNode, StepId } from "../data/types.ts";

export const GRAPH_GEO = { W: 780, LX: 390, NW: 168, NH: 92, HW: 220, HH: 92, ARROW: 96, GAP: 36, PAD: 14, INDENT: 28, LANE: 5 } as const;
const { LX, NW, NH, HW, HH, ARROW, GAP, PAD, INDENT, LANE } = GRAPH_GEO;

// Les itérations d'une même étape sont déjà regroupées (nœud-groupe) : le graphe n'en déplie que ce qu'on lui demande, avec une borne d'affichage.
export const GRAPH_MEMBER_LIMIT = 40;

export type Placed = GraphNode & { x: number; y: number; w: number; h: number; side: "l" | "r" | "c"; parent: string | null; depth: number };
export type GraphRow = { y: number; step: StepId; show: boolean };
export type GraphLayout = { placed: Placed[]; rows: GraphRow[]; height: number };

export type Expansion = { expanded: ReadonlySet<string>; olderShown: ReadonlySet<string> };

// Les nœuds et arêtes qu'on montre : les groupes dépliés laissent place à leurs membres (les plus récents, tous si on le demande).
export function expandGraph(nodes: GraphNode[], edges: GraphEdge[], x: Expansion) {
  const groups = nodes.filter((n) => n.members);
  const members = (g: GraphNode) => (x.olderShown.has(g.id) ? g.members! : g.members!.slice(-GRAPH_MEMBER_LIMIT));
  const nodesAll = nodes.flatMap((n) => (n.members && x.expanded.has(n.id) ? members(n) : [n]));
  const open = new Set(groups.filter((g) => x.expanded.has(g.id)).map((g) => g.id));
  const shown = new Set(nodesAll.map((n) => n.id));
  const edgesAll: GraphEdge[] = [
    ...edges.filter((e) => !open.has(e.to)),
    ...groups.filter((g) => open.has(g.id)).flatMap((g) => g.memberEdges!.filter((e) => shown.has(e.to))),
  ];
  return {
    groups, nodesAll, edgesAll,
    // Tout nœud et toute arête connus, groupes et membres compris (libellés, inspecteur).
    everyNode: [...nodes, ...groups.flatMap((g) => g.members!)],
    everyEdge: [...edges, ...groups.flatMap((g) => g.memberEdges!)],
  };
}

export const graphHub = (nodesAll: GraphNode[]): GraphNode | null => nodesAll.find((n) => n.role === "orchestrator") ?? [...nodesAll].sort((a, b) => a.col - b.col)[0] ?? null;

export function layoutGraph(nodesAll: GraphNode[], edges: GraphEdge[], showPlanned: boolean): GraphLayout {
  const h = graphHub(nodesAll);
  if (!h) return { placed: [], rows: [], height: 0 };
  const rest = nodesAll.filter((n) => n.id !== h.id && (showPlanned || n.state !== "planned"));
  const idx = new Map(nodesAll.map((n, i) => [n.id, i]));
  const cmp = (a: GraphNode, b: GraphNode) => a.col - b.col || idx.get(a.id)! - idx.get(b.id)!;
  const ids = new Set(rest.map((n) => n.id));
  const par = (n: GraphNode) => { const p = edges.find((e) => e.to === n.id)?.from ?? h.id; return p === h.id || ids.has(p) ? p : h.id; };
  const kids = (id: string) => rest.filter((n) => par(n) === id).sort(cmp);

  const placed: Placed[] = [{ ...h, x: LX - HW / 2, y: PAD, w: HW, h: HH, side: "c", parent: null, depth: 0 }];
  const rows: GraphRow[] = [];
  const top = PAD + HH + 40;
  let y = top;
  const done = new Set<string>();
  const pushRow = (items: { n: GraphNode; side: "l" | "r"; depth: number; x: number }[]) => {
    const prev = rows[rows.length - 1];
    rows.push({ y, step: items[0]!.n.step, show: !prev || prev.step !== items[0]!.n.step });
    items.forEach((it) => { done.add(it.n.id); placed.push({ ...it.n, x: it.x, y, w: NW, h: NH, side: it.side, parent: par(it.n), depth: it.depth }); });
    y += NH + GAP;
  };
  const rightX = LX + ARROW, leftX = LX - ARROW - NW;
  const chain = (n: GraphNode, side: "l" | "r", depth: number) => {
    kids(n.id).forEach((c) => {
      pushRow([{ n: c, side, depth, x: (side === "r" ? rightX + INDENT * depth : leftX - INDENT * depth) }]);
      chain(c, side, depth + 1);
    });
  };
  const roots = kids(h.id);
  // deux sessions de même colonne sont parallèles : même ligne, une de chaque côté
  for (let i = 0; i < roots.length; ) {
    const g = roots.slice(i).filter((r) => r.col === roots[i]!.col).slice(0, 2);
    pushRow(g.map((n, k) => ({ n, side: k === 0 ? "r" as const : "l" as const, depth: 0, x: k === 0 ? rightX : leftX })));
    g.forEach((n, k) => chain(n, k === 0 ? "r" : "l", 1));
    i += g.length;
  }
  // sécurité : orphelins ou cycles
  rest.filter((n) => !done.has(n.id)).forEach((n) => pushRow([{ n, side: "r", depth: 0, x: rightX }]));
  return { placed, rows, height: rows.length ? y - GAP + PAD : top };
}

export type EdgeGeo = { e: GraphEdge; sent: string; back: string; hit: string; dots: number[][]; icons: number[][]; cx: number; cy: number };

// Le tracé d'une délégation : « envoyé » à l'aller, « renvoyé » au retour, une zone de survol au milieu, et les icônes de chaque sens.
export function edgeGeometry(e: GraphEdge, a: Placed, b: Placed): EdgeGeo {
  if (a.side === "c") {
    const right = b.side === "r", cy = b.y + NH / 2, t = right ? -2 : 2;
    const x2 = right ? b.x : b.x + NW, mx = (LX + x2) / 2;
    return { e, sent: `M${LX},${cy - LANE} L${x2 + t},${cy - LANE}`, back: `M${x2 + t},${cy + LANE} L${LX},${cy + LANE}`, hit: `M${LX},${cy} L${x2},${cy}`, dots: [[LX, cy - LANE], [LX, cy + LANE]], icons: [[mx - 6, cy - LANE - 16], [mx - 6, cy + LANE + 4]], cx: mx, cy };
  }
  const x0 = Math.max(a.x, b.x), xs = x0 + 22, xr = x0 + 36, y1 = a.y + NH, y2 = b.y - 2, my = (y1 + y2) / 2;
  return { e, sent: `M${xs},${y1} L${xs},${y2}`, back: `M${xr},${y2} L${xr},${y1}`, hit: `M${(xs + xr) / 2},${y1} L${(xs + xr) / 2},${y2}`, dots: [], icons: [[xs - 17, my - 6], [xr + 6, my - 6]], cx: (xs + xr) / 2, cy: my };
}
