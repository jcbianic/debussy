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

// Le mode d'exécution d'un board (proposition 2026-11-04-d16) : où part un Go. `local` ou `cloud` seulement, ou `both` (Go part au `default`,
// un second Go à l'autre lieu). Servi pour « self » seulement (ProposalFlow.modes) ; réglé par la commande `board-mode`.
export type BoardWhereView = { mode: "local" | "cloud" | "both"; default: "local" | "cloud" };

export type ProductionContextView = {
  id: string;
  label: string;
  where?: BoardWhereView;    // absent : le board n'a pas de mode (un contexte de production, ou un cœur qui ne le sert pas)
  cards?: "classic" | "orchestrated";   // absent : le board n'a pas de mode de carte (self seulement) ; comment naissent ses nouvelles cartes (`card_mode`), réglé par `board-cards`
  focus?: boolean;           // absent : pas de Mode présence (self seulement) ; allumé, les Go des cartes orchestrées restent en réserve (`card_focus`), réglé par `board-focus`
  held?: number;             // allumé seulement : le nombre de Go en réserve (une estimation : les journaux dont la dernière ligne est le Go)
  steps?: StepView[];        // les étapes du workflow du contexte, avec ses libellés : les colonnes de son board
  read?: ContextReadView;    // absent : pas de dépôt déclaré, rien à lire
};

// Les ENTRÉES d'un contexte (MAPPING.md § 28) : `GET /api/context/<id>/intake`, servi seulement pour un contexte qui déclare `intake` (sinon 404).
// Ses issues ouvertes assignées sur un projet GitHub, rangées par leur statut au projet en groupes (« À cadrer », « À reprendre ») ; aucune
// n'est une carte tant qu'on ne lui a pas donné son Go : la commande `problem` du contrat, `description` = la `ref` de l'entrée et `context`
// = le contexte. Implémenté par console2/gateway/guildery_gateway/production.py (`intake_view`).
export type IntakeItemView = {
  ref: string;               // <propriétaire>/<dépôt>#<n> : l'id de l'entrée (le dépôt en fait partie : un même numéro existe dans deux dépôts)
  repo: string;
  number: number;
  title: string;
  url?: string;
  status: string;            // son statut au projet
  updatedAt: string;
  card?: string;             // la carte qu'un Go en a déjà faite
};

export type IntakeGroupView = {
  id: string;
  label: string;             // « À cadrer »
  go: string;                // le libellé de son Go : « Partir au cadrage »
  statuses: string[];
  items: IntakeItemView[];
};

export type ContextIntakeView = {
  context: string;
  label: string;
  project: string;           // <propriétaire>/<numéro> du projet GitHub
  read: ContextReadView;     // `failed` : aucune entrée lue (reason dit pourquoi, un scope read:project manquant compris) ; `stale` : celles de `at`
  pending: number;           // les entrées sans carte : le (n) du bouton « Entrées »
  groups: IntakeGroupView[];
};
