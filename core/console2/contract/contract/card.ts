// Copié de debussy@791c1b0 (src/gateway/contract/card.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (n° 3, `landing` ; n° 7, `scopeWait` ; n° 10, `orchestrated` ; n° 14, `blocked.pool` ; n° 16, `waitingDirector` ; n° 17, `orchestrated.held` ; n° 19, `total` ; n° 20, `orchestrated.parent`/`children`).
// Les cartes du tableau : l'étape, le cadrage, la file de tests, et la ligne de carte du snapshot.

export type StepView = { id: string; label: string; waitCause?: string };

export type FramingView = {
  version: number;
  status: "awaiting-verdict" | "validated" | "adjusting" | "rejected";
  fields: Record<string, string>;
  note?: string;
};

// Où en est la suite de tests d'une carte dans la file du cœur (une suite à la fois). Les instants sont en ISO : la durée écoulée
// et le délai restant se calculent côté lecture (`deadline` − maintenant), le snapshot reste stable.
export type CardTestQueue = {
  // « queued » attend son tour (`since` : entrée dans la file) ; « running » s'exécute (`since` : son départ).
  state: "queued" | "running";
  since: string;
  // Rang parmi les cartes en attente (1 = la prochaine) ; seulement pour « queued ».
  position?: number;
  // Échéance de la suite en cours (départ + `testTimeoutMs`) ; seulement pour « running ».
  deadline?: string;
  // Remises en file après dépassement de délai, depuis le dernier go.
  requeues: number;
  // Une suite coincée en file (au-delà du seuil de `test-queue-stalled`, ou remise en file) : la commande `retry` la relance.
  retryable?: true;
};

export type CardView = {
  // Le contexte de travail de la carte : « self », l'un des contextes que l'instance déclare (`Snapshot.contexts`) : une étiquette
  // dans le workflow de « self », ou un contexte de production qui a son propre workflow et son dépôt.
  context: string;
  task: string;
  step: string;
  // Entrée dans l'étape courante, ISO. La durée se calcule côté lecture : le snapshot reste stable.
  since: string;
  title?: string;
  description?: string;
  framing?: FramingView;
  // Le thème du cadrage (`framing.fields.theme`) : le sujet sous lequel le board range la carte (regroupement par sujet).
  theme?: string;
  // Optionnels : le cœur ne les produit pas encore (voir FUTURE_FEATURES), un adaptateur peut les fournir.
  session?: string;
  // Le lieu de la session en cours de la carte (local|cloud) ; absent quand aucune session ne tourne pour elle.
  where?: "local" | "cloud";
  pr?: { n: number; state: "draft" | "open" | "merged" | "closed"; checks: "pass" | "fail" | "pending" };
  // Du go à l'atterrissage, pour une carte livrée (ADR 0004, tranche 2).
  deliveryMs?: number;
  // Carte livrée dont le commit atterri n'est pas encore dans le cœur en marche : « en attente de publication ».
  unpublished?: true;
  // La PR de la carte (ADR 0011), dès qu'elle est ouverte : `pr.opened`, `landing.awaiting-merge` ou `landing.succeeded`.
  publishPr?: { url: string };
  // À l'atterrissage, la PR attend une fusion humaine (fusion automatique désactivée) : « en attente de fusion ».
  awaitingMerge?: true;
  // Empreinte stable du contenu de la carte (jamais de l'horloge) : la console recharge le détail quand elle change.
  rev?: string;
  // Livraison arrêtée (dernier événement de livraison = `delivery.stopped`, effacé par un `build.started` ultérieur) :
  // la même règle que `DeliveryDetailView.stopped`, mais lisible sans ouvrir la fiche.
  stopped?: { reason: string; at: string };
  // Bloquée jusqu'à une action humaine : livraison arrêtée ou cadrage en échec. La commande `retry` la relance.
  // ÉCART LOCAL Guildery n° 14 (LOCAL-PATCHES.md) : `pool` quand la carte n'a aucune session faute de place (le pool d'auto-amélioration est plein) ; `running` / `max` : le compte du motif.
  blocked?: { kind: "delivery" | "framing"; reason: string; at: string; pool?: { running: number; max: number } };
  // La suite de tests de la carte attend son tour ou s'exécute ; absent sinon.
  testQueue?: CardTestQueue;
  // Écart local n° 3 (LOCAL-PATCHES.md, à proposer à Debussy) : bin/land est en file (« queued », il attend le verrou) ou en cours
  // (« running ») pour cette carte ; `since` : début de la phase, ISO. Absent sinon. Ce n'est pas une session : rien n'y consomme de quota.
  landing?: { phase: "queued" | "running"; since: string };
  scopeWait?: { session: string; since: string; text: string };
  // Une carte dont le journal est en mode orchestrated (n° 10) : sa dernière phase, ce que le moteur dit de son état (`why`, `who`), et ce qu'elle attend du Director.
  // ÉCART LOCAL Guildery n° 17 : `held` quand son Go attend l'extinction du Mode présence (`why` en dit la raison) : elle attend exprès, elle n'est pas arrêtée.
  orchestrated?: { phase?: string; why: string; who: string; awaiting?: true; validating?: true; agents?: number; held?: true; parent?: string; children?: string[] };
  // Écart local n° 20 : `parent` : la carte mère dont celle-ci est une sous-carte ; `children` : les sous-cartes d'une mère, dans l'ordre du découpage ; absents sinon.
  // Une carte orchestrée qui attend le Director (n° 16, SUP-5) : depuis quand, l'item (`verdict` ou l'id de la question), le geste, la phrase ; `overdue` : en retard sur un Director présent.
  waitingDirector?: { since: string; item: string; gesture: "answer" | "go" | "validate"; cta: string; overdue?: true };
  // Écart local n° 19 : le temps et le coût cumulés de la carte, du dépôt de l'idée (`since`) à sa livraison (`until`, absent tant qu'elle n'est pas livrée) ; `costUsd` : la somme des coûts connus de ses runs, absent sans coût connu.
  total?: { since: string; until?: string; costUsd?: number };
};
