// Extension Guildery au contrat de la passerelle : le DAG de session d'une carte orchestrée (onglet Observabilité). Ce fichier n'est PAS
// vendu : il appartient à Guildery, à côté de `contract/`. Implémenté par console2/gateway/guildery_gateway/dag.py (calcul pur :
// src/guildery/domain/card_dag.py). Lecture : `GET /api/card/{task}/dag` ; 404 pour une carte classique ou inconnue.
// Les nœuds sont dans l'ordre du temps ; les instants sont des ISO 8601 en UTC ; un champ absent est un fait inconnu (jamais simulé).

export type DagLane = "director" | "orchestrator" | "po" | "architect" | "planner" | "implementer" | "reviewer" | "prover" | "land" | "other";
export type DagRunView = { n: number; session: string; startedAt: string; endedAt?: string; state: "running" | "done" | "failed"; costUsd?: number };
export type DagNodeView = {
  id: string; lane: DagLane; kind: "director" | "orchestrator" | "agent" | "land" | "land-refused"; label: string; caption?: string;
  at: string; endedAt?: string; run?: number; digest?: true;
  step?: string; phase?: string;            // l'étape console (framing, awaiting-verdict, go-sent, building, validation, delivering, delivered, closed) et la phase posées à ce nœud
  title: string; brief?: string; returned?: string;
  artifacts?: string[];                     // un nœud d'agent : les chemins écrits (Write/Edit/MultiEdit/NotebookEdit), tels qu'écrits, 50 au plus
  artifactsPartial?: true;                  // fichier du sous-agent lu en partie (tête et queue) : la liste peut être incomplète
  kept?: string; note?: string; command?: string; model?: string;
  tools?: { name: string; n: number }[]; calls?: number; transcript?: string;
  waitFrom?: string;                        // un nœud du Directeur : l'id du nœud dont il a attendu
  running?: true;
  agentId?: string;                         // un nœud d'agent : l'id de son sous-agent (`subagents/agent-<id>.jsonl`)
  costUsd?: number;                         // estimation au barème MODEL_PRICES, déjà comprise dans stats.costUsd : jamais à ajouter
  tokens?: { in: number; out: number; cacheRead: number; cacheWrite: number };
  costApprox?: true;                        // fichier du sous-agent lu en partie : le coût est un minimum
};
export type DagEdgeView = { from: string; to: string; kind: "dispatch" | "return" | "human" | "flow" };
export type CardDagView = {
  task: string; at: string; live: boolean; partial?: true; runs: DagRunView[]; nodes: DagNodeView[]; edges: DagEdgeView[];
  stats: { durationMs: number; agents: number; agentMs: number; waitMs: number; runs: number; tools: number; costUsd?: number };
};
// Le fil d'un sous-agent : `GET /api/card/{task}/agent/{agent}/thread` (dag.agent_thread), lecture seule, même forme que `SessionThreadView`.
// Les 200 dernières étapes de `subagents/agent-<id>.jsonl` du dernier run ; `live` tant que l'agent (meta `finished: false`) et ce run tournent.
// 404 : tâche ou id (`[\w-]{1,64}`) mal formés, carte classique ou inconnue, run sans transcript, fichier absent.
export type AgentThreadView = { live: boolean; steps: { at?: string; kind: string; text: string }[] };
