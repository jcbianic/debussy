// Vocabulaire du panneau de contrôle : activités, modèles, causes d'échec, dimensions de regroupement, valeurs par défaut des leviers.
// Fichier sans dépendance Nuxt : importable par les tests (node --test).
import type { Activity, FailCause, Model, QueueReason, SessionState } from "../data/types.ts";

export const ACTIVITIES: Activity[] = ["cadrage", "production", "review", "orchestration", "discussion", "moteur"];
export const ACTIVITY_LABEL: Record<Activity, string> = {
  cadrage: "Cadrage", production: "Production", review: "Review", orchestration: "Orchestration", discussion: "Discussion", moteur: "Moteur",
};
export const ACTIVITY_HINT: Record<Activity, string> = {
  cadrage: "Rédaction du cadrage d'une carte", production: "Construction (build) d'une tâche", review: "Revue indépendante du diff",
  orchestration: "Run d'orchestration d'une tâche", discussion: "Discussion avec un agent", moteur: "Run du moteur (tâche de fond)",
};
export const MODELS: Model[] = ["opus", "sonnet", "haiku"];
export const MODEL_LABEL: Record<Model, string> = { opus: "Opus", sonnet: "Sonnet", haiku: "Haiku" };
export const CAUSES: FailCause[] = ["rate-limit", "timeout", "tool", "context", "permission", "turns", "cancelled"];
export const CAUSE_LABEL: Record<FailCause, string> = {
  "rate-limit": "Limite de débit", timeout: "Délai dépassé", tool: "Erreur d'outil", context: "Contexte saturé",
  permission: "Permission refusée", turns: "Tours max atteints", cancelled: "Annulée",
};
export const QUEUE_LABEL: Record<QueueReason, string> = {
  ceiling: "plafond de sessions atteint", pressure: "pression machine", quota: "quota de la fenêtre 5 h", group: "plafond du groupe",
};

// Dimension de regroupement partagée par les deux onglets.
export type GroupBy = "context" | "activity" | "task";
export const GROUP_BYS: { value: GroupBy; label: string }[] = [
  { value: "context", label: "Contexte" }, { value: "activity", label: "Activité" }, { value: "task", label: "Tâche" },
];

export type Place = "machine" | "cloud" | "auto";
export type Strategy = "linear" | "early" | "reserve";

// Les leviers du panneau : une seule source, partagée avec les pages Réglages.
export type Levers = {
  maxRunning: number;
  strategy: Strategy;
  reserve: number;
  placement: Record<Activity, Place>;
  model: Record<Activity, Model>;
  maxTurns: Record<Activity, number>;
};

export const defaultLevers = (maxRunning: number): Levers => ({
  maxRunning,
  strategy: "linear",
  reserve: 15,
  placement: { cadrage: "machine", production: "auto", review: "auto", orchestration: "cloud", discussion: "auto", moteur: "auto" },
  model: { cadrage: "sonnet", production: "opus", review: "opus", orchestration: "opus", discussion: "sonnet", moteur: "haiku" },
  maxTurns: { cadrage: 30, production: 60, review: 30, orchestration: 120, discussion: 20, moteur: 15 },
});

export const STRATEGIES: { value: Strategy; label: string; description: string }[] = [
  { value: "linear", label: "Étaler", description: "Viser un rythme linéaire jusqu'à l'objectif de fin de fenêtre." },
  { value: "early", label: "Consommer tôt", description: "Dépenser dès que du travail attend, quitte à attendre la réinitialisation." },
  { value: "reserve", label: "Garder une réserve", description: "Ne jamais descendre sous la réserve de l'auto-amélioration." },
];
export const PLACES: { value: Place; label: string }[] = [{ value: "machine", label: "Machine" }, { value: "cloud", label: "Cloud" }, { value: "auto", label: "Auto" }];

export const CTL_STATE_LABEL: Record<SessionState, string> = {
  running: "Active", "waiting-human": "Attend l'humain", done: "Terminée", failed: "Échec", queued: "En file", paused: "En pause", stopped: "Arrêtée",
};
export const CTL_STATE_COLOR: Record<SessionState, "success" | "warning" | "neutral" | "error"> = {
  running: "success", "waiting-human": "warning", done: "neutral", failed: "error", queued: "neutral", paused: "neutral", stopped: "neutral",
};
