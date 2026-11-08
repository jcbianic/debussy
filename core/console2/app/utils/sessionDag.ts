// Le DAG de session d'une carte orchestrée : la géométrie de la maquette validée (couloirs, bandes de run, reprises, attentes, arêtes) et ses
// textes de statistiques. Pur : le composant dessine ce qu'il reçoit ici, rien n'est calculé dans le gabarit.
import type { CardDagView, DagEdgeView, DagLane, DagNodeView } from "../../contract-guildery/orchestrated.ts";
import { dur, fmtCost, fmtTokens } from "./format.ts";
import { L } from "./labels.ts";

export const X0 = 52, STEP = 78, LH = 68, TOP = 40, W = 62, H = 34, LANE_W = 112;
const RUN_PAD = 6, TAIL = 30, WAIT_MIN = 30, WAIT_MAX = 140, WAIT_PX_PER_MIN = 0.6, ARC = 8;
// L'ordre des couloirs, de haut en bas.
export const LANE_ORDER: DagLane[] = ["director", "orchestrator", "po", "architect", "planner", "implementer", "reviewer", "prover", "land", "other"];

export type EdgeMarker = "a" | "g" | "h" | "l";
export type DagLayout = {
  lanes: { lane: DagLane; y: number }[];
  nodes: { node: DagNodeView; x: number; y: number; i: number }[];
  runs: { n: number; x1: number; x2: number; label: string }[];
  resumes: number[];
  waits: { id: string; x1: number; x2: number; y: number; label: string }[];
  edges: { from: string; to: string; kind: DagEdgeView["kind"]; marker: EdgeMarker; d: string }[];
  width: number;
  height: number;
};

// Règle de la maquette : même couloir, un fil ; de l'orchestrateur vers un agent, un dispatch ; d'un agent vers l'orchestrateur, un retour ;
// avec le Directeur, un geste humain ; le reste (tick, land) est du fil.
export function edgeKind(a: DagLane, b: DagLane): DagEdgeView["kind"] {
  if (a === b) return "flow";
  if (a === "orchestrator" && b !== "director" && b !== "land") return "dispatch";
  if (b === "orchestrator" && a !== "director" && a !== "land") return "return";
  if (a === "director" || b === "director") return "human";
  return "flow";
}
const MARKER: Record<DagEdgeView["kind"], EdgeMarker> = { dispatch: "a", return: "g", human: "h", flow: "l" };
const minutes = (from: string, to: string) => (Date.parse(to) - Date.parse(from)) / 60_000;

export function layout(dag: CardDagView): DagLayout {
  const lanes = LANE_ORDER.filter((l) => dag.nodes.some((n) => n.lane === l)).map((lane, r) => ({ lane, y: TOP + r * LH }));
  const rank = new Map(lanes.map((l, r) => [l.lane, r]));
  const at = new Map<string, { node: DagNodeView; x: number; y: number; i: number }>();
  let x = X0;
  const nodes = dag.nodes.map((node, i) => {
    if (i) {
      const from = node.waitFrom ? at.get(node.waitFrom) : undefined;
      const gap = from ? Math.min(WAIT_MAX, Math.max(WAIT_MIN, Math.round(minutes(from.node.at, node.at) * WAIT_PX_PER_MIN))) : 0;
      x += STEP + gap;
    }
    const placed = { node, x, y: TOP + rank.get(node.lane)! * LH + LH / 2, i };
    at.set(node.id, placed);
    return placed;
  });

  const runs = dag.runs.flatMap((r) => {
    const mine = nodes.filter((p) => p.node.run === r.n);
    if (!mine.length) return [];
    const mn = r.state === "running" ? undefined : Math.max(1, minutes(r.startedAt, r.endedAt ?? dag.at));
    return [{ n: r.n, x1: mine[0]!.x - W / 2 - RUN_PAD, x2: mine.at(-1)!.x + W / 2 + RUN_PAD, label: `run ${r.n} · ${mn === undefined ? "en cours" : dur(mn)}` }];
  });
  const waits = nodes.flatMap((p) => {
    const from = p.node.waitFrom ? at.get(p.node.waitFrom) : undefined;
    return from ? [{ id: p.node.id, x1: from.x + W / 2 - 10, x2: p.x - W / 2 - 4, y: p.y, label: `attend ${dur(minutes(from.node.at, p.node.at))}` }] : [];
  });
  const edges = dag.edges.flatMap((e) => {
    const a = at.get(e.from), b = at.get(e.to);
    if (!a || !b) return [];
    const kind = e.kind ?? edgeKind(a.node.lane, b.node.lane);
    const ex = b.x - W / 2;
    let d: string;
    if (a.node.lane === b.node.lane) d = `M${a.x + W / 2} ${a.y}H${ex}`;
    else {
      const down = b.y > a.y;
      d = `M${a.x} ${a.y + (down ? H / 2 : -H / 2)}V${b.y + (down ? -ARC : ARC)}Q${a.x} ${b.y} ${a.x + ARC} ${b.y}H${ex}`;
    }
    return [{ from: e.from, to: e.to, kind, marker: MARKER[kind], d }];
  });
  return {
    lanes, nodes, runs, resumes: runs.slice(1).map((r) => r.x1), waits, edges,
    width: (nodes.at(-1)?.x ?? X0) + W / 2 + TAIL, height: TOP + lanes.length * LH + 8,
  };
}

// Le stade et la phase au nœud i : les derniers posés en remontant (un nœud sans stade garde celui d'avant).
export function stepAt(nodes: readonly Pick<DagNodeView, "step" | "phase">[], i: number): { step?: string; phase?: string } {
  let step: string | undefined, phase: string | undefined;
  for (let j = Math.min(i, nodes.length - 1); j >= 0 && !(step && phase); j--) {
    step ??= nodes[j]!.step;
    phase ??= nodes[j]!.phase;
  }
  return step || phase ? { step, phase } : {};
}

export const nextIndex = (i: number, d: number, n: number) => Math.max(0, Math.min(n - 1, i + d));

// Les touches du bottom sheet : ← et → passent au sous-agent précédent ou suivant, Échap ferme. Rien avec un modificateur (raccourcis du navigateur), rien dans
// un champ de saisie ou un contenteditable (le curseur garde ses flèches, le champ garde son Échap), rien pour une autre touche. Échap est pris ici et non laissé
// à la primitive : les defineShortcuts({ escape }) du dock et du menu tournent avant elle sur `window`, y font `preventDefault`, et la primitive, qui ne ferme
// que si l'événement n'est pas `defaultPrevented`, ne fermait plus.
export type SheetKeyInput = { key: string; altKey: boolean; ctrlKey: boolean; metaKey: boolean; shiftKey: boolean; targetTag: string; editable: boolean };
export function sheetKey(e: SheetKeyInput): "prev" | "next" | "close" | undefined {
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return undefined;
  if (e.editable || ["INPUT", "TEXTAREA", "SELECT"].includes(e.targetTag.toUpperCase())) return undefined;
  return e.key === "ArrowLeft" ? "prev" : e.key === "ArrowRight" ? "next" : e.key === "Escape" ? "close" : undefined;
}

export type DagStat = { key: "duration" | "agents" | "wait" | "runs" | "tools" | "cost"; value: string };
const minutesOf = (ms: number) => ms / 60_000;
export function stats(dag: CardDagView): DagStat[] {
  const s = dag.stats;
  const out: DagStat[] = [
    { key: "duration", value: dur(minutesOf(s.durationMs)) },
    { key: "agents", value: s.agents ? `${s.agents} · ${dur(minutesOf(s.agentMs))}` : "0" },
    { key: "wait", value: dur(minutesOf(s.waitMs)) },
    { key: "runs", value: s.runs > 1 ? `${s.runs} (dont ${s.runs - 1} reprise${s.runs > 2 ? "s" : ""})` : String(s.runs) },
    { key: "tools", value: String(s.tools) },
  ];
  if (s.costUsd !== undefined) out.push({ key: "cost", value: `$${s.costUsd.toFixed(2)}` });
  return out;
}

// Le résumé d'un agent est parfois un objet JSON : des champs lisibles (statut, commits, tests d'abord, puis les autres clés dans l'ordre),
// sans libellés ni DOM, le panneau les dit. null quand ce n'est pas un objet JSON non vide (texte, JSON tronqué, tableau, scalaire) : il garde le texte brut.
export type ReadableField = { key: string } & (
  | { kind: "text"; text: string }
  | { kind: "list"; items: string[] }
  | { kind: "pairs"; pairs: [string, string][] }
);
const FIRST = ["status", "commits", "tests"];
const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
// Un scalaire se dit tel quel ; tout autre imbriqué, en JSON compact.
const flat = (v: unknown) => (typeof v === "string" ? v : JSON.stringify(v));

export function readable(text: string): ReadableField[] | null {
  const t = text.trim();
  if (!t.startsWith("{")) return null;
  let obj: unknown;
  try { obj = JSON.parse(t); } catch { return null; }
  if (!isObject(obj)) return null;
  const keys = Object.keys(obj);
  if (!keys.length) return null;
  return [...FIRST.filter((k) => k in obj), ...keys.filter((k) => !FIRST.includes(k))].map((key): ReadableField => {
    const v = obj[key];
    if (Array.isArray(v)) return { key, kind: "list", items: v.map(flat) };
    if (isObject(v)) return { key, kind: "pairs", pairs: Object.entries(v).map(([k, x]): [string, string] => [k, flat(x)]) };
    return { key, kind: "text", text: flat(v) };
  });
}

// Le budget d'un nœud d'agent, en puces du panneau : le coût (toujours une estimation au barème, donc « ≈ » ; « (minimum) » quand le fichier du
// sous-agent n'a été lu qu'en partie), puis ses jetons en k. Vide sans l'un ni l'autre. Jamais ajouté à `stats` : c'est déjà dans le total des runs.
export function agentBudget(node: Pick<DagNodeView, "costUsd" | "tokens" | "costApprox">): string[] {
  const B = L.card.dag.budget, out: string[] = [];
  if (node.costUsd !== undefined) out.push(`${B.cost} ${fmtCost(node.costUsd)}${node.costApprox ? ` ${B.costMin}` : ""}`);
  const t = node.tokens;
  if (t) {
    const parts = [`${fmtTokens(t.in)} ${B.in}`, `${fmtTokens(t.out)} ${B.out}`, `${fmtTokens(t.cacheRead)} ${B.cacheRead}`];
    if (t.cacheWrite > 0) parts.push(`${fmtTokens(t.cacheWrite)} ${B.cacheWrite}`);
    out.push(parts.join(" · "));
  }
  return out;
}

// Ce que le panneau lit du fil d'un nœud : l'id du sous-agent et s'il tourne (`running`). Rien pour un nœud qui n'est pas un agent ni pour un
// agent sans `agentId` (transcript d'avant) : pas de fil à demander.
export function agentThreadTarget(node: Pick<DagNodeView, "kind" | "agentId" | "running"> | undefined): { agentId: string; live: boolean } | undefined {
  return node?.kind === "agent" && node.agentId ? { agentId: node.agentId, live: node.running === true } : undefined;
}

// Le modèle du bottom sheet d'un nœud : tout ce que le gabarit affiche, rien à calculer dedans. Le rang et les voisins ◀ ▶ comptent les sous-agents
// (`kind === "agent"`, dans l'ordre du graphe), même depuis un nœud qui n'en est pas un : prev/next sont alors l'agent d'avant et celui d'après.
export type SubSessionView = {
  node: DagNodeView;
  rank?: number; total: number; prev?: string; next?: string;
  brief?: string;
  returned?: { text: string; fields: ReadableField[] | null };
  artifacts: { files: { path: string; short: string }[]; commits: string[]; partial: boolean };
  kept?: string; note?: string; command?: string;
};

// Un livrable est souvent un objet JSON dans un bloc ```json … ``` : on le déballe. Un bloc non refermé n'est pas déballé (readable le refuse).
const FENCE = /^```[\w-]*[ \t]*\n([\s\S]*?)\n?```$/;
const unfence = (text: string) => FENCE.exec(text.trim())?.[1] ?? text;
// « …/.worktrees/<slug>/<chemin> » se dit « <chemin> » ; tout autre chemin se dit tel quel.
const WORKTREE = /\/\.worktrees\/[^/]+\/(.+)$/;
const shortPath = (path: string) => WORKTREE.exec(path)?.[1] ?? path;

export function subSession(dag: CardDagView, id: string): SubSessionView | undefined {
  const node = dag.nodes.find((n) => n.id === id);
  if (!node) return undefined;
  const agents = dag.nodes.filter((n) => n.kind === "agent");
  const at = dag.nodes.indexOf(node);
  const rank = node.kind === "agent" ? agents.indexOf(node) + 1 : undefined;
  const prev = rank ? agents[rank - 2] : dag.nodes.slice(0, at).reverse().find((n) => n.kind === "agent");
  const next = rank ? agents[rank] : dag.nodes.slice(at + 1).find((n) => n.kind === "agent");
  const fields = node.returned === undefined ? null : readable(unfence(node.returned));
  const commits = fields?.find((f) => f.key === "commits");
  const digest = node.kind === "agent"
    ? dag.nodes.find((n) => n.digest && dag.edges.some((e) => e.from === id && e.to === n.id && e.kind === "return"))
    : undefined;
  return {
    node, rank, total: agents.length, prev: prev?.id, next: next?.id,
    brief: node.brief,
    returned: node.returned === undefined ? undefined : { text: node.returned, fields },
    artifacts: {
      files: (node.artifacts ?? []).map((path) => ({ path, short: shortPath(path) })),
      commits: commits?.kind === "list" ? commits.items : [],
      partial: node.artifactsPartial === true,
    },
    kept: node.kind === "agent" ? digest?.kept : node.kept, note: node.note, command: node.command,
  };
}
