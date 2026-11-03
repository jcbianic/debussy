// Extension Guildery au contrat de la passerelle : ce qu'un contexte de production porte en plus de `{id, label}` dans `Snapshot.contexts`
// (console2/MAPPING.md § 25). Ce fichier n'est PAS vendu : il appartient à Guildery, à côté de `contract/` (vendu, intouchable). Des champs
// optionnels : un cœur qui ne les sert pas (Debussy, « self ») laisse le contexte tel que le contrat le dit. Implémenté par
// console2/gateway/guildery_gateway/production.py (`context_views`, `read_view`).

import type { StepView } from "../contract/contract.ts";

// La lecture GitHub d'un contexte : `pending` (pas encore faite), `ok`, `stale` (en échec : les cartes servies sont celles de `at`),
// `failed` (jamais réussie : aucune carte). `failedAt` et `reason` disent le dernier échec quand la lecture n'est pas `ok`.
export type ContextReadView = {
  state: "pending" | "ok" | "stale" | "failed";
  at?: string;
  failedAt?: string;
  reason?: string;
};

export type ProductionContextView = {
  id: string;
  label: string;
  steps?: StepView[];        // les étapes du workflow du contexte, avec ses libellés : les colonnes de son board
  read?: ContextReadView;    // absent : pas de dépôt déclaré, rien à lire
};
