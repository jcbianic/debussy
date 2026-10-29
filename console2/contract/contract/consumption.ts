// Copié de debussy@791c1b0 (src/gateway/contract/consumption.ts), ne pas éditer ici.
// L'usage d'une session et la consommation par jour (ADR 0009).

// Usage d'une ou de plusieurs sessions (tokens, coût en USD, tours). Absent plutôt que zéro quand rien n'a été mesuré.
export type UsageView = {
  in: number; out: number; cacheRead: number; cacheWrite: number; costUsd: number; turns?: number;
  // Ventilation par modèle, quand le harnais la donne : identifiant du modèle tel quel (« claude-opus-5-5 »), coût et tokens.
  models?: Record<string, { costUsd: number; in: number; out: number }>;
};

// ─── Consommation (ADR 0009) : une ligne par session terminée, dérivée du journal ─────────────────
// Ce que le journal ne porte pas (session d'avant l'enrichissement des événements) vaut « inconnu » ou manque : jamais deviné.
export const ACTIVITIES = ["cadrage", "production", "review", "discussion", "moteur", "orchestration", "inconnu"] as const;
export type ConsumptionActivity = (typeof ACTIVITIES)[number];
export type ConsumptionRow = {
  // Jour UTC de l'arrivée (AAAA-MM-JJ) ; `arrivedAt` : la demande de session, ISO.
  day: string;
  arrivedAt: string;
  // Le contexte (workflow du panneau) : « self » ou un contexte de production.
  context: string;
  task: string;
  activity: ConsumptionActivity;
  // Le modèle du profil, « default » quand le profil n'en fixe pas (celui du CLI) ; « inconnu » sans enrichissement.
  model: string;
  place: "local" | "cloud" | "inconnu";
  durationMs: number;
  // Attente avant le démarrage (emplacement, groupe, quota, pause des agents), en ms.
  queuedMs?: number;
  outcome: "ok" | "failed" | "stopped";
  // Pourquoi une session a mal fini : `timeout`, `aborted`, `stopped`, `exit-code`, le préfixe d'une erreur d'adaptateur, ou `error`.
  cause?: string;
  costUsd?: number;
  // Les fenêtres du compte (pourcentages) à la dernière sonde connue avant la fin de la session.
  quota?: { fiveHour?: number; sevenDay?: number };
  turns?: number;
};
