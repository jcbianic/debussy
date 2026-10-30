// Tous les libellés affichés par les écrans du périmètre de la console v2 : en-tête, barre latérale,
// board d'auto-amélioration, page de détail d'une carte. Mots classiques (Board, Cadrage, Release, Session…),
// pas le lexique musical. Le glossaire peut changer un mot ici sans toucher aux composants.
// Les libellés qui viennent du snapshot (noms d'étapes, d'instance, de contextes) restent ceux du cœur.
// Hors périmètre (non migrés) : Accueil, Panneau de contrôle, Conversations, Réglages, volet de discussion,
// et les panneaux internes du détail (Diff, Tests, Écrans, Métriques, Livraison, Post-mortem, Pistes, Questions).

const plural = (n: number, one: string, many: string) => (n > 1 ? many : one);

export const L = {
  brand: { poweredBy: "sur Debussy", self: "Mauricio s'améliore", selfScope: "Mauricio s'améliore lui-même", title: "Debussy" },

  boards: { self: "Auto-amélioration", production: "Production", productionSoonTitle: "Board de production",
    productionSoon: "Les boards Data et Tempo arrivent avec les workflows de production du cœur. Pour l'instant, Debussy ne gère que l'auto-amélioration." },

  header: {
    home: "Accueil", breadcrumb: "Fil d'Ariane", openNav: "Ouvrir la navigation", simulated: "Données simulées",
    simulatedProd: "Données simulées : cœur non branché", search: "Rechercher",
    simulatedHint: "Le cœur n'est pas branché : données de démonstration",
    simulatedProdHint: "Console de production sans cœur : CONSOLE_CORE_URL est probablement oubliée",
    conversations: "Conversations", control: "Panneau de contrôle", settings: "Réglages",
    chatDock: "Volet de discussion avec les agents", chatDockOpen: "Ouvrir le volet de discussion avec les agents",
    chatDockWaiting: (n: number) => `Volet de discussion · ${n} attendent ta réponse`,
  },

  // Quota et compte (pastille de l'en-tête, page Ressources › Quota). Le compte vient du snapshot, l'email y est masqué par la passerelle.
  quota: {
    title: "Quota", detail: "Détail du quota", chip: (pct: string) => `Quota : ${pct} %. Ouvrir le détail`, fiveHour: "5 h", sevenDay: "7 j",
    unknownAccount: "compte inconnu", loggedOut: "Non connecté", mismatch: "Compte inattendu", expected: "Compte attendu",
    notMeasured: "Quota non mesuré pour l'instant.", probe: "Sonder maintenant", probeFailed: "Sonde impossible",
    page: "Quota", pageWithConsumption: "Quota et consommation",
    left: (inMin: string, until: string) => `reste ${inMin} · jusqu'à ${until}`,
  },

  sidebar: {
    nav: "Navigation principale", home: "Accueil", flow: "Flux", toYou: (n: number) => `${n} à toi`,
    expand: "Déplier la barre latérale", collapse: "Replier la barre latérale", close: "Fermer la navigation",
    context: "Contexte", nextToDecide: "Prochain à trancher", noneToDecide: "Aucun autre à trancher",
    nextToDecideTitle: (t: string) => `Prochain à trancher : ${t}`,
    toDecideOrAnswer: (n: number) => `${n} à trancher ou à répondre`, unread: (n: number) => `${n} non lus`,
    conversations: "Conversations", soon: "bientôt", newTask: "Nouvelle tâche", control: "Panneau de contrôle",
    sessionsRunning: (n: number) => `${n} ${plural(n, "session", "sessions")} en cours`,
    controlTitle: (n: number) => `Panneau de contrôle · ${n} ${plural(n, "session", "sessions")} en cours`,
    settings: "Réglages", settingsTitle: "Réglages de l'instance", behind: (n: number) => `${n} composant(s) en retard de version`,
    context_: (label: string) => `contexte ${label}`,
    openCard: (task: string, title: string) => `Carte ouverte ${task} : ${title}, retour en haut`,
    steps: "Étapes",
  },

  board: {
    all: "Tout", mine: "À moi", live: "En cours", bySubject: "Par sujet", groupBySubject: "Regrouper les cartes par sujet dans chaque colonne",
    density: "Densité des cartes", full: "Cartes détaillées", compact: "Cartes repliées", newTask: "Nouvelle tâche",
    columns: "Colonnes du board", medianDelay: "de délai médian · cible", delivered: (n: number) => plural(n, "livrée", "livrées"), onDays: "sur", days: "j",
    waitingYou: (n: number) => `${n} attendent ton verdict ou ta réponse`,
    sessionsOnCards: (s: number, c: number) => [`${s} ${plural(s, "session", "sessions")}`, `en cours sur`, `${c} ${plural(c, "carte", "cartes")}`] as const,
    spent: "dépensés", showAll: "Tout afficher", onlyThose: "Ne voir que celles-là",
    noCard: "Aucune carte", deliveredRecently: "Livré récemment", archive: "Archive des livraisons",
    ungroup: "Dégrouper cette étape", group: "Grouper cette étape par sujet", subjectInferred: "Sujet déduit du titre",
    groupStep: (label: string) => `Grouper ${label} par sujet`,
  },

  tile: {
    copyId: (id: string) => `Copier ${id}`, copyIdAria: (id: string) => `Copier l'identifiant ${id}`, copied: (id: string) => `Identifiant ${id} copié`,
    expand: "Déplier la carte", fold: "Replier la carte", close: "Fermer", closeCard: (id: string) => `Fermer la carte ${id}`,
    running: "En cours", idle: "À l'arrêt · aucune session", idleShort: "à l'arrêt", idleHint: "Étape active, aucune session ne tourne",
    activeSession: "Session active", sessionActive: "session active", sessionWaiting: "session en attente",
    toYou: "À toi", toYouAsk: (a: string) => `À toi : ${a}`, answer: "répondre", decide: "trancher",
    stopped: "arrêtée", framingFailed: "cadrage en échec", awaitingMerge: "en attente de fusion", awaitingPublish: "en attente de publication",
    awaitingPublishHint: "En attente de publication", openPr: "Ouvrir la PR de la carte", pr: "PR",
    unread: (n: number) => `${n} message(s) non lu(s)`, sessionOf: (id: string) => `Session ${id}`,
    deliveredIn: (d: string) => `livré en ${d}`, rejected: "rejeté", waitingSince: "attend depuis", runningSince: "en cours depuis",
    inStep: "dans l'étape", sinceWord: "depuis",
  },

  card: {
    notFound: "Carte introuvable", content: "Contenu de la carte", close: "Fermer la carte",
    loading: "Chargement du détail de la carte…", detailUnavailable: "Détail indisponible", retry: "Réessayer",
    comingWhen: "Arrivent quand le cœur les produira",
    awaitingMerge: "en attente de fusion", awaitingPublish: "en attente de publication", seePr: "voir la PR",
    awaitingMergeHint: "La PR attend une fusion humaine (fusion automatique désactivée)",
    awaitingPublishHint: "PR fusionnée, pas encore dans le cœur en marche : mettre à jour le cœur",
    groups: { framing: "Cadrage", review: "Review", delivery: "Livraison", observability: "Observabilité" },
    tabs: { cadrage: "Cadrage", pistes: "Pistes", questions: "Questions", diff: "Diff", tests: "Tests", ecrans: "Écrans", metriques: "Métriques",
      livraison: "Livraison", postmortem: "Post-mortem", sessions: "Sessions", orchestration: "Orchestration", journal: "Journal", thread: "Fil de la tâche" },
    thread: { intro: "Le fil de la tâche : tes messages, tes réponses et ce que le moteur en a fait.", introReadOnly: "Le fil de la tâche : l'idée, les réponses du cadreur et tes verdicts. Il se lit ici ; ce cœur ne reçoit pas de message sur une carte." },
    postmortem: { readOnly: "Aucun post-mortem n'est écrit : ce cœur ne sait pas en recevoir. Ce qu'il mesure est ci-dessus." },
    missing: { diff: "diff", visual: "écrans", metrics: "métriques", pistes: "pistes", questions: "questions", postmortem: "post-mortem", comments: "commentaires", thread: "fil de discussion", usage: "tokens et coût" },
    // Tête de fiche
    status: { rejected: "Rejeté", delivered: "Livré", stopped: "Livraison arrêtée", nothing: "Rien à faire", running: "En cours — rien à faire", decide: "À toi : trancher", answer: "À toi : répondre" },
    since: (t: string) => `depuis ${t}`, inMin: (d: string) => `en ${d}`, deliveredIn: (d: string) => `livré en ${d}`,
    prev: "Carte précédente", next: "Carte suivante", near: "Cartes proches",
    askNotSent: "Demande de point non envoyée",
    // Barre de verdict
    verdict: { aria: "Ce qui est attendu de toi", decide: "À toi : trancher", noVerdict: "Ce cœur n'offre pas le verdict à la console.", noteRequired: "Une note est nécessaire", adjustNote: "Dis ce qu'il faut ajuster.", rejectNote: "Dis pourquoi tu rejettes.",
      notTaken: "Verdict non pris en compte", unconfirmed: "Verdict non confirmé", unconfirmedWhy: "le cœur n'a pas confirmé à temps, la carte est revenue à son état reçu", later: "Pas maintenant", laterHint: "Garde la carte à décider, sans la reproposer tant qu'elle n'a pas expiré (la note est facultative)", deferred: "Mise de côté : pas maintenant", go: "Go donné", adjusted: "Cadrage renvoyé à l'ajustement", rejected: "Cadrage rejeté", closeRefused: "Fermeture refusée",
      questionsNoAnswer: (n: number) => `${n} ${plural(n, "question sans réponse", "questions sans réponse")}`,
      questionsOpen: (n: number) => `${n} ${plural(n, "question ouverte", "questions ouvertes")}`,
      recommendation: "La recommandation fait foi : le go reste possible sans réponse.", afterGo: "Après le go, la proposition s'applique sans relecture du diff (ADR 0001).",
      framingFailed: (r: string) => `Cadrage en échec : ${r}.`, framingRetry: "Le cœur ne le relance pas seul : « Relancer » refait le cadrage.",
      deliveryStopped: (c?: string) => `Livraison arrêtée : ${c}. Le cœur ne la relance pas seul.`, deliveryRetry: "« Relancer » redonne un go à la livraison : le plafond d'itérations repart de zéro." },
    // Bande d'étapes
    strip: { title: "Étapes de la carte", caption: "Étapes", totals: "Totaux", time: "Temps", humanWait: "attente humaine", tokens: "Tokens", cost: "Coût",
      removeFocus: "Retirer le focus sur cette étape", openStep: (s: string) => `Ouvrir l'étape « ${s} »` },
  },
} as const;
