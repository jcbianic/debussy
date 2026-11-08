// Mock ou vrai cœur : tout ce qui change dans la fiche d'une carte, nommé par sa raison. Un seul endroit décide (`cardMode`) ; les règles et les
// gabarits lisent ces drapeaux et ne demandent jamais « suis-je en démo ? ». Ajouter un mode (lecture seule, par exemple) se fait ici.
// Les gestes (répondre, choisir, commenter…) ne passent pas par ces drapeaux : chaque onglet a deux adaptateurs (démo, cœur) choisis une fois
// (composables/card-detail/).
export type CardMode = {
  simulated: boolean;                 // toute la fiche est simulée (pas de CONSOLE_CORE_URL) ; sert seulement à dire « mock » et à ne rien lire au cœur
  // Questions
  namesSessions: boolean;             // les questions et les tours nomment la session qui parle ; un cœur dit « Agent »
  answerReframes: boolean;            // répondre part à AIOps, qui recadre la carte : on le dit, et on dit la version du cadrage
  clarifyIsAsync: boolean;            // l'effet d'une précision est asynchrone au cœur et peut ne rien produire : une panne se dit
  // Pistes
  choiceIsFinal: boolean;             // le choix d'une piste se fait une fois ; en démo il se change
  wireframesDrawn: boolean;           // une piste sans écran dit qu'elle ne change pas l'interface
  annotatesArtifacts: boolean;        // retours par piste et par écran, en brouillon puis renvoyés à la session
  // Diff
  feedbackToSession: boolean;         // les retours sur le diff sont « renvoyés à la session » ; sur un cœur, ils sont lus par la prochaine itération de build
  // Écrans, fil, post-mortem
  screensFromProofs: boolean;         // les écrans sont les captures du cœur (ProofImages) ; en démo, des fils de fer simulés
  simulatedConversation: boolean;     // la conversation d'orchestration est une démo locale ; un cœur a le fil de la tâche
  postmortemFromCore: boolean;        // le post-mortem vient du cœur ; en démo il est écrit sur place
  // Onglets
  tabsFollowFeatures: boolean;        // un onglet existe dès que la fonctionnalité est servie ; sur un cœur, seulement si le cœur a produit sa section
  taskThreadLabel: boolean;           // « Orchestration » devient « Fil de la tâche » : le moteur est un orchestrateur, pas un agent à qui parler en direct
};

export function cardMode(simulated: boolean): CardMode {
  return {
    simulated,
    namesSessions: simulated, answerReframes: !simulated, clarifyIsAsync: !simulated,
    choiceIsFinal: !simulated, wireframesDrawn: simulated, annotatesArtifacts: simulated,
    feedbackToSession: simulated,
    screensFromProofs: !simulated, simulatedConversation: simulated, postmortemFromCore: !simulated,
    tabsFollowFeatures: simulated, taskThreadLabel: !simulated,
  };
}
