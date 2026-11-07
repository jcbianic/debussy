// Copié de debussy@791c1b0 (src/gateway/contract/postmortem.ts), ne pas éditer ici.
// ─── Post-mortem (ADR 0005, 0007) : consultatif, écrit par un humain après la livraison ───────────
export const POSTMORTEM_OUTCOMES = ["atteint", "partiel", "manqué"] as const;
export type PostmortemOutcome = (typeof POSTMORTEM_OUTCOMES)[number];
export const FOLLOWUP_KINDS = ["carte", "issue"] as const;
export type FollowupKind = (typeof FOLLOWUP_KINDS)[number];
// `task` : l'identifiant de la carte créée pour une suite de `kind: "carte"` ; absent pour une issue ou sans effet de création.
export type PostmortemFollowupView = { title: string; kind: FollowupKind; task?: string };
export type PostmortemFollowupInput = { title: string; kind: FollowupKind };
// Présent pour toute carte livrée. « à écrire » : seuls les éléments déterministes sont là (effet attendu du cadrage, délai contre
// la cible, coût d'usage) ; l'issue et le constaté ne viennent que de l'humain (« écrit »). Le dernier post-mortem fait foi.
export type PostmortemView = {
  status: "à écrire" | "écrit";
  expected?: string;
  deliveryMs?: number;
  targetDeliveryMs?: number;
  costUsd?: number;
  outcome?: PostmortemOutcome;
  observed?: string;
  wentWell?: string[];
  toImprove?: string[];
  followups?: PostmortemFollowupView[];
  recordedAt?: string;
};
