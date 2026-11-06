// Modèles purs du board décrit (operating/board-self.yaml, servi par GET /api/board/self/flow) : la vue kanban, la vue workflow
// et les phrases des conditions. Aucun Vue, aucun fetch : le composant ne fait que les dessiner.
//
// Le YAML DÉCRIT le board ; ces fonctions ne décident de rien (l'ordre d'une carte dans le board reste celui de stage.py).

import { L } from "./labels.ts";

// Le corps de BoardFlowView (console2/gateway/guildery_gateway/models.py). `from: "start"` : la carte naît là.
export type FlowEnter = { from: string; when: string };
export type FlowExit = { to: string; when: string; verdict?: string | null };   // `verdict` : le geste du Directeur (go, reframe, close) ; absent, c'est le moteur
export type FlowStep = { id: string; label: string; column: string; optional: boolean; enters: FlowEnter[]; exits: FlowExit[] };
export type FlowColumn = { id: string; label: string; steps: string[] };
export type BoardFlow = { kind: string; mode: string; columns: FlowColumn[]; steps: FlowStep[] };

export type KanbanColumn = { id: string; label: string; steps: FlowStep[] };

// Les colonnes dans l'ordre du flow, chacune avec ses étapes dans l'ordre de sa liste ; un identifiant inconnu est ignoré.
export function kanbanOf(flow: BoardFlow): KanbanColumn[] {
  const byId = new Map(flow.steps.map((s) => [s.id, s]));
  return flow.columns.map((c) => ({ id: c.id, label: c.label, steps: c.steps.flatMap((id) => byId.get(id) ?? []) }));
}

export type EdgeKind = "forward" | "back" | "aside";
export type WorkflowEdge = { from: string; to: string; when: string; verdict: string | null; kind: EdgeKind };
// `anchor` : l'étape obligatoire d'où l'optionnelle part (null si rien ne la précède).
export type WorkflowAside = { step: FlowStep; anchor: string | null };
export type Workflow = { path: FlowStep[]; asides: WorkflowAside[]; edges: WorkflowEdge[] };

// `path` : les étapes obligatoires dans l'ordre du flow, la ligne principale. `asides` : les optionnelles, ancrées à la première
// étape obligatoire qui les alimente, à défaut à l'obligatoire qui les précède. `edges` : une par sortie déclarée, sans rien inventer
// entre deux étapes de la ligne principale que le YAML ne relie pas.
// Sorte : fermer (close) et toute arête qui touche une optionnelle sont « aside » ; le recadrage (reframe) et tout retour en arrière
// sont « back » ; le reste avance (« forward »). Le recadrage l'emporte sur l'optionnelle : renvoyer à la session est un retour.
export function workflowOf(flow: BoardFlow): Workflow {
  const path = flow.steps.filter((s) => !s.optional);
  const required = new Set(path.map((s) => s.id));
  const order = new Map(flow.steps.map((s, i) => [s.id, i]));
  const optional = new Set(flow.steps.filter((s) => s.optional).map((s) => s.id));
  const asides = flow.steps.flatMap((step, i): WorkflowAside[] => {
    if (!step.optional) return [];
    const fed = step.enters.find((e) => required.has(e.from));
    const before = flow.steps.slice(0, i).reverse().find((s) => !s.optional);
    return [{ step, anchor: fed?.from ?? before?.id ?? null }];
  });
  const kindOf = (from: string, to: string, verdict: string | null): EdgeKind => {
    if (verdict === "close") return "aside";
    if (verdict === "reframe") return "back";
    if (optional.has(from) || optional.has(to)) return "aside";
    return (order.get(to) ?? 0) < (order.get(from) ?? 0) ? "back" : "forward";
  };
  const edges = flow.steps.flatMap((s) => s.exits.map((x): WorkflowEdge => {
    const verdict = x.verdict ?? null;
    return { from: s.id, to: x.to, when: x.when, verdict, kind: kindOf(s.id, x.to, verdict) };
  }));
  return { path, asides, edges };
}

// Une condition est une phrase du Directeur qui commence par une majuscule : dans « Entre quand … » elle perd la sienne, sauf un nom
// propre (AIOps : deuxième lettre en majuscule).
const lowerFirst = (t: string) => (t.length > 1 && t[1] === t[1]!.toUpperCase() && t[1] !== t[1]!.toLowerCase() ? t : t.charAt(0).toLowerCase() + t.slice(1));

const stepLabels = L.card.dag.steps;
const knownLabel = (id: string) => stepLabels[id] ?? id;

// Les phrases d'une étape : « Entre quand … » par entrée, « Sort vers X quand … » par sortie, le verdict nommé (Go, Ajuster, Rejeter).
// `labelOf` donne le libellé d'une étape destination : par défaut celui qu'en connaît la console (L.card.dag.steps), sinon l'identifiant.
export function conditionsOf(step: FlowStep, labelOf: (id: string) => string = knownLabel): { enters: string[]; exits: string[] } {
  const named = (v: string | null | undefined) => (v ? L.boardDef.verdicts[v] ?? v : null);
  return {
    enters: step.enters.map((e) => L.boardDef.enterLine(lowerFirst(e.when))),
    exits: step.exits.map((x) => L.boardDef.exitLine(labelOf(x.to), named(x.verdict), lowerFirst(x.when))),
  };
}
