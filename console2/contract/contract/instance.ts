// Copié de debussy@791c1b0 (src/gateway/contract/instance.ts), ne pas éditer ici.
// L'état de l'instance dans le snapshot : quota, versions, incidents, statistiques, arrêt des agents, leviers du panneau, marque.

export type QuotaWindowView = { percent: number; resetsAt?: string };

export type QuotaView = {
  account: { known: boolean; loggedIn?: boolean; email?: string; organization?: string; subscription?: string; reason?: string };
  fiveHour?: QuotaWindowView;
  sevenDay?: QuotaWindowView;
  probedAt?: string;
  error?: string;
  mismatch?: string;
  limit?: { message: string; resetsAt?: string };
};

export type VersionView = { running: string; latest?: string; behind: boolean | "unknown" };

export type IncidentView = {
  key: string;
  type: "framing-iterations" | "slow-delivery" | "repeated-test-failure" | "test-queue-stalled";
  task: string;
  threshold: number;
  evidence: Record<string, unknown>;
};

export type StatsView = {
  windowDays: number;
  delivered: { count: number; meanMs: number | null; medianMs: number | null };
  targetDeliveryMs: number;
  rejected: number;
  reverted: number;
  // Livraisons de la fenêtre dont le commit n'est pas sur origin/main ; absent quand le cœur ne sait pas le mesurer.
  unpublished?: number;
  waitingMs: Record<string, number>;
};

// ─── Pilotage de l'instance (ADR 0007) ───────────────────────────────────────────────────────────
// État des agents : « suspended » empêche toute nouvelle session de démarrer ; les sessions en cours terminent.
// `contexts` : l'état propre à chaque contexte déjà suspendu ou repris (`self` compris). Un contexte est à l'arrêt quand
// l'instance l'est ou quand son propre état l'est.
export type ContextAgentsView = { state: "active" | "suspended"; since?: string; reason?: string };
export type AgentsView = ContextAgentsView & { contexts?: Record<string, ContextAgentsView> };

// Les réglages de l'instance que les leviers modifient (ADR 0009). Une valeur absente : celle du cœur ou du profil.
export type SettingsView = {
  sessionsCeiling?: number;
  quotaStrategy: "none" | "protect";
  quotaReserve: number;
  placement?: "local" | "cloud";
  profileModels: Record<string, string>;
  maxTurns: Record<string, number>;
  // Clé `context:<workflow>` ou `activity:<activité>` : au plus N sessions à la fois dans ce groupe.
  groupCeilings: Record<string, number>;
  alertThresholds: { framingVersions?: number; deliveryMinutes?: number; testFailures?: number };
};

// La marque de l'instance : son nom et l'URL de son icône (`/api/brand/icon` si elle en déclare une, sinon `/debussy.svg`, servi par la console).
// Ajout optionnel : sans lui, la console garde l'icône de Debussy.
export type BrandView = { name: string; icon: string };
