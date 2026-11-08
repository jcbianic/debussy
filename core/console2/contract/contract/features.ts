// Copié de debussy@791c1b0 (src/gateway/contract/features.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (n° 4, `card-proto` ; n° 5, `card-deliverables` ; n° 9, `card-exchanges`).
// Les fonctionnalités que la console connaît et que le cœur peut ne pas produire (`Snapshot.unavailable`).

import { SETTINGS_FEATURES } from "./settings.ts";

// Fonctionnalités que la console connaît mais que le cœur ne produit pas (encore).
// Une entrée absente de cette liste est servie ; la console masque ou désactive ce qui y figure.
// Règle à partir des Réglages : une fonctionnalité née après `Snapshot.features` est **positive seulement**. Un cœur plus ancien
// ne la connaît pas, ne la met donc pas dans `unavailable`, et passerait pour la produire (le piège déjà noté par l'ADR 0007
// pour les capteurs). Elle figure ici pour qu'un cœur à jour la déclare indisponible, mais la console ne l'affiche que si
// `Snapshot.features` la nomme (`gw.provides`), jamais sur la seule absence de `unavailable` (`gw.has`).
// `sessions` (liste et détail en lecture), `host`, `agents-switch` et `card-postmortem` sont servis depuis la tranche 5 (ADR 0007) :
// ils restent dans le type, car une ancienne console ou un autre cœur peut encore les nommer.
export const FUTURE_FEATURES = ["sessions", "conversations", "host", "contexts", "agents-switch", "themes", "production-board", "instance-version",
  // Le détail d'une carte (ADR 0004) est servi par morceaux : ce que le journal ne permet pas encore de dire reste ici.
  "card-usage", "card-diff", "card-runs", "card-metrics", "card-questions", "card-comments", "card-thread", "card-pistes", "card-visual", "card-postmortem",
  // ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 4) : le prototype d'une carte, ses écrans avant le Go (`CardDetailView.proto`).
  "card-proto",
  // ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 5) : les livrables d'une carte, ce que sa session a déposé hors paires et prototype (`CardDetailView.deliverables`).
  "card-deliverables",
  // ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 9) : le fil d'une carte orchestrée, son journal (`CardDetailView.exchanges`).
  "card-exchanges",
  // L'historique de consommation par jour (quota, coût, placement, modèles, échecs), distinct de « sessions » (ce qui tourne maintenant) :
  // `GET /api/consumption` (ADR 0009). Produite par ce cœur ; un cœur plus ancien la laisse indisponible.
  "consumption",
  // Les Réglages (ADR 0012). Nés après `Snapshot.features` : la console ne les affiche que sur le signal positif.
  ...SETTINGS_FEATURES,
] as const;
export type FutureFeature = (typeof FUTURE_FEATURES)[number];
