// Le détail réduit : tant que le détail du cœur n'est pas arrivé (chargement) ou n'a pas pu l'être (erreur), la fiche
// n'affiche que ce que le snapshot fournit (cadrage, verdict, étape courante). Cette fonction pure construit ce détail :
// aucune durée, aucun token, aucun coût, aucune question inventés.
import type { CardDetail, StepId, StepMetric } from "../data/types";

const ZERO = { in: 0, out: 0, cache: 0 };

export function reducedDetail(card: { task: string; step: string; description?: string }, stepIds: string[]): CardDetail {
  const ids = stepIds.filter((s) => s !== "rejected");
  // Un refus se prononce au verdict : l'étape courante est alors « à trancher ».
  const current = card.step === "rejected" ? "awaiting-verdict" : card.step;
  // Une carte livrée a fini son parcours : plus d'étape « en cours ».
  const at = current === "delivered" ? ids.length : ids.indexOf(current);
  const steps: StepMetric[] = ids.map((id, i) => ({
    step: id as StepId, status: i < at ? "done" : i === at ? "now" : "planned",
    min: 0, humanWaitMin: 0, tokens: ZERO, cost: 0, sessions: 0,
  }));
  return {
    task: card.task, description: card.description ?? "", reduced: true, steps, questions: [],
    evidence: { tests: [], captures: [], journal: [] }, graph: { nodes: [], edges: [] }, journal: [], runs: [],
  };
}
