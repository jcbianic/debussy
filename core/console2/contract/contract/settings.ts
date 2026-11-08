// Copié de debussy@791c1b0 (src/gateway/contract/settings.ts), ne pas éditer ici.
// ─── Les Réglages (ADR 0012) : la configuration en couches, avec provenance ──────────────────────
// Types seulement : rien n'est servi tant que le cœur ne nomme pas la fonctionnalité dans `Snapshot.features`.
// `SettingsView` (instance.ts) est l'état des leviers du panneau (ADR 0009) ; la vue de la configuration effective s'appelle
// donc `EffectiveSettingsView`, et son résumé dans le snapshot `settingsState`.

// Les fonctionnalités des Réglages (ADR 0012). Chacune n'est servie que si le cœur la nomme dans `Snapshot.features`.
export const SETTINGS_FEATURES = ["settings-read", "settings-levers", "settings-write", "settings-assistant", "roles-models", "secrets", "extensions-registry"] as const;
export type SettingsFeature = (typeof SETTINGS_FEATURES)[number];

// Les couches, de la plus faible à la plus forte : la valeur effective est celle de la plus haute qui définit la clé.
export type SettingLayer = "core" | "instance" | "host" | "lever" | "env";
// Le moment où un changement prend effet, axe distinct de la couche où il s'écrit.
export type SettingEffect = "immediate" | "next-sessions" | "reload" | "restart";

// Une clé du schéma (`GET /api/settings/schema`, à venir). `layers` : où elle peut s'écrire (jamais `core` ni `env`).
// `produced: false` : le cœur ne l'applique pas, la console la masque (« le réel ou rien »). `secret` : la valeur n'est jamais servie.
export type SettingKeyView = {
  key: string;
  type: "string" | "int" | "number" | "bool" | "duration" | "enum" | "command" | "list" | "table";
  enum?: string[];
  min?: number;
  max?: number;
  default?: unknown;
  label: string;
  doc: string;
  docLong?: string;
  effect: SettingEffect;
  layers: ("instance" | "host" | "lever")[];
  risk: "low" | "medium" | "high";
  // Clé protégée : toute écriture exige une confirmation humaine ligne par ligne, quelle que soit l'origine.
  protected?: true;
  secret?: true;
  produced: boolean;
  group: string;
  // La clé se surcharge par contexte.
  scope?: "context";
};
export type SettingsSchemaView = { schema: number; keys: SettingKeyView[] };

// La valeur effective d'une clé et d'où elle vient. `source` est lisible : « debussy.toml:42 », « env DEBUSSY_MAIN »,
// « défaut du cœur : sessions.ts ». `shadowed` : les valeurs des couches plus basses qu'elle masque.
export type SettingValueView = {
  key: string;
  // Absente pour un secret : seule sa source est dite.
  value: unknown;
  layer: SettingLayer;
  source: string;
  shadowed?: { layer: SettingLayer; value: unknown; source: string }[];
  // Écart : un levier diffère du manifeste, l'environnement impose la valeur, ou le manifeste fusionné n'est pas encore tiré.
  drift?: "lever-differs" | "env-override" | "not-pulled";
  lever?: { until?: string; by: "human"; at: string; reason?: string };
  editable: boolean;
  why?: "env" | "unavailable" | "protected-locked" | "no-manifest";
};

// La configuration effective (`GET /api/settings`, à venir). `manifest` : `toml` si l'instance a son `debussy.toml`,
// `legacy` tant qu'elle est lue depuis l'existant (env, contexts.json). `rev` : le commit du manifeste chargé ;
// `head` : celui d'origin/main de l'instance (dérive si différent).
export type EffectiveSettingsView = {
  rev?: string;
  head?: string;
  manifest: "toml" | "legacy";
  values: SettingValueView[];
  // Fichiers de l'instance qu'aucune clé ne référence.
  orphans: string[];
  // Variables d'environnement qui imposent une valeur ; `obsoleteEnv` : celles qui doublonnent le manifeste.
  envOverrides: string[];
  obsoleteEnv: string[];
};

// Une ligne de l'Historique des réglages : un lot appliqué, un levier, un commit fait à la main, un secret (son nom seulement).
export type SettingsHistoryEntry = {
  at: string;
  sha?: string;
  title: string;
  author: "human" | "assistant" | "loop" | "hand" | "migration";
  lot?: string;
  pr?: { n: number; url: string };
  kind: "lot" | "lever" | "commit" | "secret";
  keys?: string[];
};

// L'état d'un lot de changements. Figé ici parce que le résumé du snapshot le porte ; le reste du lot l'est en T6.
export type LotStatus = "draft" | "applying" | "applied" | "failed" | "proposed" | "reverted";

// Le résumé des Réglages dans le snapshot : ce qui change par événement (manifeste chargé, écarts, lot ouvert), jamais les valeurs.
export type SettingsStateView = {
  rev?: string;
  head?: string;
  // Nombre de clés en écart.
  drift: number;
  lot?: { id: string; ops: number; status: LotStatus };
};

// Conception, figée en T6 (le manifeste de T5 dira ce qu'une op doit savoir écrire) :
//
//   type SettingOp = { id: string; op: "set" | "unset" | "add" | "remove" | "move" | "file.write";
//     key: string;                     // chemin de clé du schéma, ou "file:prompts/build.md"
//     value?: unknown; layer: "instance" | "host"; scope?: { context?: string } };
//   type LotView = { id; title; status: LotStatus; ops: (SettingOp & { before; after; author: "human" | "assistant";
//     protected: boolean; confirmed?: boolean; validation: { ok: true } | { ok: false; message: string } })[];
//     impact: { effect: SettingEffect; restart: boolean; sessionsAffected: { running; queued }; cost?; warnings: string[] };
//     pr?: { n; url; state }; steps?: { id: "worktree" | "write" | "validate" | "push" | "merge" | "pull" | "reload"; state }[] };
//
//   Commandes : settings.draft { lot?, ops, from?: { proposal } }, settings.drop { lot, opIds? }, settings.confirm { lot, opId }
//   (humain seulement), settings.apply { lot, mode: "apply" | "propose" }, settings.revert { lot } ; secret.put { name },
//   secret.delete { name } (la valeur passe par une route dédiée, jamais journalisée).
//
//   Leviers : les commandes de l'ADR 0009 (`sessions-ceiling`, `profile-model`…) et `Snapshot.settings` sont déjà la couche
//   des leviers. T3 décide comment elles se nomment par clé du schéma (`lever.set { key, value, until?, reason? }`,
//   `lever.clear`, `lever.inscribe`) et si un `Snapshot.levers` s'ajoute ; ce contrat ne pose pas une seconde liste.
