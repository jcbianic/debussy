// Tous les libellés affichés par les écrans du périmètre de la console v2 : en-tête, barre latérale,
// board d'auto-amélioration, page de détail d'une carte. Mots classiques (Board, Cadrage, Release, Session…),
// pas le lexique musical. Le glossaire peut changer un mot ici sans toucher aux composants.
// Les libellés qui viennent du snapshot (noms d'étapes, d'instance, de contextes) restent ceux du cœur.
// Hors périmètre (non migrés) : Accueil, Panneau de contrôle, Conversations, Réglages, volet de discussion,
// et les panneaux internes du détail (Diff, Tests, Écrans, Métriques, Livraison, Post-mortem, Pistes, Questions).

import type { PhaseKey } from "./boardModel.ts";

const plural = (n: number, one: string, many: string) => (n > 1 ? many : one);

export const L = {
  // Le nom de l'instance vient du snapshot (brandNameOf) : jamais écrit ici.
  brand: { poweredBy: "sur Debussy", self: (name: string) => `${name} s'améliore`, selfScope: (name: string) => `${name} s'améliore lui-même`, title: "Debussy" },

  boards: { self: "Auto-amélioration", production: "Production", productionSoonTitle: "Board de production", productionAll: "tous les contextes de production",
    productionSoon: "Les boards de production arrivent avec les workflows de production du cœur. Pour l'instant, Debussy ne gère que l'auto-amélioration." },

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
    toDecideOrAnswer: (n: number) => `${n} à trancher ou à répondre`, waitingReply: (n: number) => `${n} ${plural(n, "attend", "attendent")} ta réponse`,
    conversations: "Conversations", soon: "bientôt", newTask: "Nouvelle tâche", logout: "Se déconnecter", control: "Panneau de contrôle",
    sessionsRunning: (n: number) => `${n} ${plural(n, "session", "sessions")} en cours`,
    controlTitle: (n: number) => `Panneau de contrôle · ${n} ${plural(n, "session", "sessions")} en cours`,
    settings: "Réglages", settingsTitle: "Réglages de l'instance",
    context_: (label: string) => `contexte ${label}`,
    openCard: (task: string, title: string) => `Carte ouverte ${task} : ${title}, retour en haut`,
    steps: "Étapes",
  },

  board: {
    all: "Tout", mine: "À moi", live: "En cours", bySubject: "Par sujet", groupBySubject: "Regrouper les cartes par sujet dans chaque colonne",
    groupPhase: "Grouper par sujet (sinon par phase)", noPhase: "Autres",
    phaseGroup: { conception: "Conception", plan: "Planning", implementation: "Implémentation", review: "Review", preuve: "Preuve" } as Record<PhaseKey, string>,
    density: "Densité des cartes", full: "Cartes détaillées", compact: "Cartes repliées", newTask: "Nouvelle tâche",
    columns: "Colonnes du board", medianDelay: "de délai médian · cible", delivered: (n: number) => plural(n, "livrée", "livrées"), onDays: "sur", days: "j",
    waitingYou: (n: number) => `${n} attendent ton verdict ou ta réponse`,
    sessionsOnCards: (s: number, c: number) => [`${s} ${plural(s, "session", "sessions")}`, `en cours sur`, `${c} ${plural(c, "carte", "cartes")}`] as const,
    spent: "dépensés", showAll: "Tout afficher", onlyThose: "Ne voir que celles-là",
    noCard: "Aucune carte", deliveredRecently: "Livré récemment", archive: "Archive des livraisons",
    ungroup: "Dégrouper cette étape", group: "Grouper cette étape par sujet", subjectInferred: "Sujet déduit du titre",
    groupStep: (label: string) => `Grouper ${label} par sujet`,
  },

  // Une carte orchestrée qui attend le Director (SUP-5, utils/waiting.ts) : la tuile, le bandeau du board, le bouton de la fiche.
  waiting: {
    since: (d: string) => `T'attend depuis ${d}`,
    banner: (n: number, title: string, d: string) => (n > 1 ? `${n} cartes t'attendent : la plus ancienne, « ${title} », depuis ${d}` : `1 carte t'attend : « ${title} », depuis ${d}`),
    open: "Ouvrir",
    answer: "Répondre", answerAria: (task: string) => `Répondre à la question de ${task}, dans l'onglet Échanges`,
  },

  // La Définition du board (feuille plein large de l'Auto-amélioration) : les étapes en kanban ou en workflow, et ce qui fait entrer ou sortir une carte.
  // Les noms d'étapes, de colonnes et les conditions viennent de core/etc/board-self.yaml (GET /api/board/self/flow) : jamais écrits ici.
  boardDef: {
    title: "Définition du board", description: "Les étapes du board, ce qui fait entrer une carte dans une étape et ce qui l'en fait sortir, et les fichiers qui le décrivent.",
    open: "Définition du board", openAria: "Ouvrir la définition du board", closeAria: "Fermer la définition du board",
    tabs: { steps: "Étapes", files: "Fichiers" },
    view: { kanban: "Kanban", workflow: "Workflow" }, viewAria: "Vue des étapes",
    optional: "Optionnelle", enters: "Entre quand", exits: "Sort quand",
    verdicts: { go: "Go", reframe: "Ajuster", close: "Rejeter" } as Record<string, string>,
    enterLine: (when: string) => `Entre quand ${when}`,
    exitLine: (to: string, verdict: string | null, when: string) => `Sort vers ${to}${verdict ? ` (${verdict})` : ""} quand ${when}`,
    empty: "Aucune étape à montrer : le cœur ne décrit pas ce board.",
    loading: "Lecture du board…", failed: (m: string) => `La définition du board n'est pas lisible : ${m}`,
  },

  tile: {
    agents: (n: number) => `+${n} agent${n > 1 ? "s" : ""}`,
    orchestrated: "Orchestrée", orchestratedHint: "Carte orchestrée : une seule session, l'orchestrateur, la conduit et te parle dans l'onglet Échanges", phase: (p: string) => `Phase : ${p}`,
    copyId: (id: string) => `Copier ${id}`, copyIdAria: (id: string) => `Copier l'identifiant ${id}`, copied: (id: string) => `Identifiant ${id} copié`,
    expand: "Déplier la carte", fold: "Replier la carte", close: "Fermer", closeCard: (id: string) => `Fermer la carte ${id}`,
    running: "En cours", idle: "À l'arrêt · aucune session", idleShort: "à l'arrêt", idleHint: "Étape active, aucune session ne tourne",
    pending: "En attente · la session démarre", pendingShort: "en attente", pendingHint: "Pas bloquée : l'étape vient de commencer, sa session va démarrer",
    reframing: "Cadrage en cours", reframingHint: "AIOps recadre : rien à faire de ton côté",
    deliveringSoon: "Prête à livrer", deliveringShort: "livraison",
    deliveringSoonHint: "prête : son agent la fusionne dans main et dit « delivered »",
    activeSession: "Session active", sessionActive: "session active", sessionWaiting: "session en attente",
    toYou: "À toi", toYouAsk: (a: string) => `À toi : ${a}`, answer: "répondre", decide: "trancher", answerCta: "Répondre", decideCta: "Trancher",
    // Le pied de la tuile (cases pleine largeur) et son squelette fixe (id, phase, temps total, coût, cloud/local) : toujours au même endroit, en méta.
    openCard: "Ouvrir la carte", openCardAria: (id: string) => `Ouvrir la carte ${id}`, held: "En réserve", done: "Terminée",
    totalTime: "Temps total cumulé", totalCost: "Coût cumulé",
    stopped: "arrêtée", framingFailed: "cadrage en échec", waitingSlot: "en attente d'une place", awaitingMerge: "en attente de fusion", awaitingPublish: "en attente de publication",
    awaitingPublishHint: "En attente de publication", openPr: "Ouvrir la PR de la carte", pr: "PR",
    unread: (n: number) => `${n} message(s) non lu(s)`, sessionOf: (id: string) => `Session ${id}`,
    deliveredIn: (d: string) => `livré en ${d}`, rejected: "rejeté", waitingSince: "attend depuis", runningSince: "en cours depuis",
    inStep: "dans l'étape", sinceWord: "depuis",
    // Le verbe de la ligne « en cours » : les clés sont des préfixes de la phase du journal, sans accent ni majuscule.
    stage: { conception: "Conception", plan: "Planification", implementation: "Implémentation", review: "Review", preuve: "Preuves" },
    // Le cadrage l'emporte sur la phase : il n'est pas un préfixe de phase.
    stageFraming: "Cadrage",
  },

  // Page d'une session : le fil (écart local n° 2), en lecture seule, relu toutes les 5 s tant que la session tourne.
  sessionThread: {
    title: "Fil", loading: "Lecture du fil…", failed: (m: string) => `Le fil n'est pas lisible : ${m}`,
    empty: "Aucune étape lisible : le transcript de cette session est introuvable ou vide.",
    live: "Relu toutes les 5 s tant que la session tourne.", ended: (n: number) => `${n} dernière${n > 1 ? "s" : ""} étape${n > 1 ? "s" : ""} du transcript.`,
    readOnly: "Lecture seule : la console lit le transcript, elle n'écrit pas à la session et ne l'arrête pas. Les textes longs sont coupés.",
    kind: { prompt: "Consigne", say: "Réponse", tool: "Outil", result: "Résultat", error: "Erreur" },
  },

  card: {
    notFound: "Carte introuvable", content: "Contenu de la carte", close: "Fermer la carte",
    loading: "Chargement du détail de la carte…", detailUnavailable: "Détail indisponible", retry: "Réessayer",
    comingWhen: "Arrivent quand le cœur les produira",
    awaitingMerge: "en attente de fusion", awaitingPublish: "en attente de publication", seePr: "voir la PR",
    awaitingMergeHint: "La PR attend une fusion humaine (fusion automatique désactivée)",
    awaitingPublishHint: "PR fusionnée, pas encore dans le cœur en marche : mettre à jour le cœur",
    groups: { framing: "Cadrage", review: "Revue", delivery: "Livraison", observability: "Observabilité" },
    tabs: { echanges: "Échanges", cadrage: "Cadrage", pistes: "Pistes", questions: "Questions", prototype: "Prototype", conception: "Conception", diff: "Diff", tests: "Tests", ecrans: "Écrans", metriques: "Métriques",
      livraison: "Livraison", livrables: "Livrables", postmortem: "Post-mortem", sessions: "Sessions", orchestration: "Orchestration", journal: "Journal", thread: "Fil de la tâche", dag: "DAG de session" },
    // Les signes d'un onglet du rail et le mot de son nombre (singulier, pluriel) : lus par les lecteurs d'écran et en infobulle.
    marks: { running: "en cours", fail: "dernier run en échec", draft: (n: number) => `${n} ${n === 1 ? "brouillon" : "brouillons"} de commentaire`, todo: "à traiter", pickPiste: "piste à choisir", stale: "captures périmées" },
    tabUnit: {
      echanges: ["demande ouverte", "demandes ouvertes"], questions: ["question ouverte", "questions ouvertes"], pistes: ["piste", "pistes"], prototype: ["écran", "écrans"], conception: ["question ouverte", "questions ouvertes"],
      diff: ["fichier", "fichiers"], tests: ["run", "runs"], ecrans: ["capture", "captures"], metriques: ["métrique hors seuil", "métriques hors seuil"],
      sessions: ["nœud", "nœuds"], livraison: ["itération", "itérations"], livrables: ["fichier", "fichiers"], journal: ["entrée", "entrées"],
    } as Record<string, [string, string]>,
    thread: { intro: "Le fil de la tâche : tes messages, tes réponses et ce que le moteur en a fait.", introReadOnly: "Le fil de la tâche : l'idée, les réponses du cadreur et tes verdicts. Il se lit ici ; ce cœur ne reçoit pas de message sur une carte." },
    postmortem: { readOnly: "Aucun post-mortem n'est écrit : ce cœur ne sait pas en recevoir. Ce qu'il mesure est ci-dessus." },
    // Le DAG de session d'une carte orchestrée (onglet Observabilité) : les couloirs, les nœuds, le panneau.
    dag: {
      lanes: { director: "Directeur", orchestrator: "Orchestrateur", po: "Product owner", architect: "Architecte", planner: "planner", implementer: "implementer", reviewer: "reviewer", prover: "preuves", land: "Tick · bin/land", other: "Autre agent" } as Record<string, string>,
      sub: { director: "console", po: "besoin, critères", architect: "forme, risques", planner: "lecture seule", implementer: "écrit le code", reviewer: "contexte neuf", prover: "captures, note", land: "script", other: "" } as Record<string, string>,
      kinds: { director: "Directeur", orchestrator: "Orchestrateur", agent: "Sous-agent", land: "Script", "land-refused": "Script, refus" } as Record<string, string>,
      steps: { framing: "Cadrage", "awaiting-verdict": "Attente du verdict", "go-sent": "Go transmis", building: "Construction", validation: "À valider", delivering: "En livraison", delivered: "Livrée", closed: "Fermée" } as Record<string, string>,
      stats: { duration: "Durée", agents: "Agents", wait: "Attente Directeur", runs: "Runs", tools: "Outils des agents", cost: "Coût" } as Record<string, string>,
      toggles: { returns: "Retours des agents", waits: "Attentes du Directeur", captions: "Légendes" },
      panel: { note: "Ce qui se passe", command: "Commande", transcript: "Transcript", threadLive: "relu toutes les 5 s tant que l'agent tourne", fields: { status: "Statut", commits: "Commits", tests: "Tests" } as Record<string, string> },
      // Le bottom sheet d'une sous-session (SubSessionSheet) : plein large, ◀ ▶ entre les sous-agents du DAG.
      sheet: {
        title: "Sous-session", description: "Le détail d'un nœud du DAG : sa consigne, ce qu'il a produit, ce qu'il a rendu à son coordinateur.",
        rank: (i: number, n: number) => `agent ${i} / ${n}`,
        prev: "◀", next: "▶", prevAria: "Sous-agent précédent", nextAria: "Sous-agent suivant", closeAria: "Fermer la sous-session",
        running: "en cours", partial: "liste peut-être incomplète", files: "Fichiers écrits", commits: "Commits",
        sections: { brief: "Consigne de départ", returned: "Livrable et message au coordinateur", artifacts: "Artefacts", kept: "Ce que l'orchestrateur en retire", budget: "Budget, modèle et outils", tools: "Outils de l'agent", thread: "Fil", node: "Ce nœud" },
        empty: { brief: "Aucune consigne lue pour cet agent.", returned: "Rien rendu pour l'instant.", artifacts: "Aucun fichier écrit.", kept: "Rien n'est retenu pour l'instant.", thread: "Aucun fil à lire pour cet agent." },
      },
      budget: { cost: "≈", costMin: "(minimum)", in: "entrée", out: "sortie", cacheRead: "cache lu", cacheWrite: "cache écrit" },
      prev: "◀ Précédent", next: "Suivant ▶", prevAria: "Nœud précédent", nextAria: "Nœud suivant", digest: "retour", toolsUnit: "outils", stage: "stade", phase: "phase", live: "en direct",
      graphAria: "DAG de la session : orchestrateur, sous-agents, Directeur, tick",
      partial: "Transcript lu en partie : les nœuds les plus anciens manquent.", empty: "Aucun run : la session n'a pas encore démarré.",
      loading: "Chargement du DAG…", unavailable: "DAG indisponible", retry: "Réessayer",
    },
    exchanges: {
      intro: "Le fil de la carte : ce que son orchestrateur te dit et te demande, ce que tu as répondu, les preuves déposées. Tu y réponds aussi, d'un clic ou par écrit.",
      say: { update: "Avancement", plan: "Plan", cadrage: "Cadrage" } as Record<string, string>,
      from: { orchestrator: "Orchestrateur", director: "Toi", engine: "Moteur", taskmaster: "Superviseur de carte" } as Record<string, string>,
      // La note d'un superviseur de carte (SUP-6) : un avis à l'orchestrateur, pas une question pour toi.
      noteTopic: { flag: "Signal", diagnosis: "Diagnostic", act: "Correctif appliqué", escalated: "Remonté" } as Record<string, string>,
      noteOf: "Note", signedBy: (by: string) => `signée ${by}`,
      showNotes: (n: number) => `Afficher les notes du superviseur (${n})`, hideNotes: "Masquer les notes du superviseur",
      armed: "Idée reçue", framed: "Cadrage déposé", ask: "Question", validate: "Demande de validation", recommended: "recommandé", answered: "répondu", closedAsk: "tranchée par le Go",
      awaiting: "à toi", awaitingFrame: "Ton verdict est attendu : Go, Ajuster ou Rejeter dans la barre du bas.", answerOf: "Ta réponse",
      phase: "Phase", ready: "Prête : le tick la lande", blocked: "Bloquée", build: "Worktree créé", proof: "Preuve déposée", note: "Note de preuve",
      noPhase: "Aucune phase", openProof: "Ouvrir", alt: (name: string) => `Preuve : ${name}`, none: "Le journal de la carte est vide.",
      replyLabel: "Écrire à l'orchestrateur", replyHint: "Choisis une option ci-dessus, ou écris-lui librement : il te lit à sa prochaine reprise.", replyDesignHint: "Ta réponse ferme la question de conception en cours : écris-la ici.",
      replyClosed: "La carte est fermée : l'orchestrateur ne lit plus rien.", replyOff: "Ce cœur ne reçoit pas de message pour cette carte.",
      toDesign: (q: string) => `Ta réponse ira à la question de conception : « ${q} »`, openDesign: "Choisir dans l'onglet Conception",
      send: "Envoyer", precise: "Préciser", validateHint: "Valide ou refuse le changement livré.",
      validateBtn: "Valider", refuse: "Refuser", refuseNote: "Dis pourquoi tu refuses (l'orchestrateur le reçoit).", refuseConfirm: "Confirmer le refus", cancel: "Annuler",
      sent: "Envoyé à l'orchestrateur", sentWhy: "il reprend à la prochaine passe du tick (au plus une minute)", notSent: "Non envoyé",
      resumeWhy: "L'orchestrateur reprend à la prochaine passe du tick (au plus une minute)", validated: "Validation donnée", refused: "Refus envoyé",
    },
    // L'onglet Conception (groupe Cadrage) : la phase de conception optionnelle d'une carte orchestrée, sortie d'Échanges.
    conception: {
      intro: "La conception de la carte : les variantes d'écran que l'orchestrateur te propose et la question qui les accompagne. Tu choisis ici, pas dans Échanges.",
      recommended: "recommandé", freeLabel: "Réponse libre", freeHint: "Un mélange, une retouche (« B + les icônes de A »)… : écris-le, l'orchestrateur te lit à sa prochaine reprise.",
      freeOff: "Ce cœur ne reçoit pas de réponse pour cette carte.", freeClosed: "La carte est fermée : l'orchestrateur ne lit plus rien.", send: "Envoyer ma réponse",
      screens: "Écrans proposés", history: "Historique", noOpen: "Aucune question de conception n'attend ta réponse.", noAnswer: "Aucune réponse pour l'instant", answerOf: "Ta réponse",
      screensIntro: "Les variantes d'écran à départager : ce que la carte pourrait donner à voir.",
      optionsAria: "Options de la question de conception",
    },
    proto: { intro: "Les écrans proposés, avant le Go : ce que la carte doit donner à voir.", alt: (name: string) => `Prototype : ${name}` },
    deliverables: {
      intro: "Ce que la carte a déposé : la note de preuve, les fichiers de sa session hors paires avant/après et prototype, le rapport d'étude. En lecture seule.",
      source: { note: "Note de preuve", session: "Session", report: "Rapport d'étude" } as Record<string, string>,
      kind: { image: "image", video: "vidéo", text: "texte" } as Record<string, string>,
      open: "Ouvrir le fichier", loading: "Lecture…", failed: "Fichier illisible", truncated: "Tronqué ici : ouvrir le fichier pour la suite.",
      alt: (name: string) => `Livrable : ${name}`,
    },
    missing: { diff: "diff", visual: "écrans", metrics: "métriques", pistes: "pistes", questions: "questions", postmortem: "post-mortem", comments: "commentaires", thread: "fil de discussion", usage: "tokens et coût" },
    // Tête de fiche
    status: { rejected: "Rejeté", delivered: "Livré", stopped: "Livraison arrêtée", nothing: "Rien à faire", running: "En cours — rien à faire", decide: "À toi : trancher", answer: "À toi : répondre" },
    since: (t: string) => `depuis ${t}`, inMin: (d: string) => `en ${d}`, deliveredIn: (d: string) => `livré en ${d}`,
    prev: "Carte précédente", next: "Carte suivante", near: "Cartes proches",
    askNotSent: "Demande de point non envoyée",
    // Barre de verdict
    verdict: { aria: "Ce qui est attendu de toi", noVerdict: "Ce cœur n'offre pas le verdict à la console.", noteRequired: "Une note est nécessaire", adjustNote: "Dis ce qu'il faut ajuster.", rejectNote: "Dis pourquoi tu rejettes.",
      notTaken: "Verdict non pris en compte", unconfirmed: "Verdict non confirmé", unconfirmedWhy: "le cœur n'a pas confirmé à temps, la carte est revenue à son état reçu", later: "Pas maintenant", laterHint: "Garde la carte à décider, sans la reproposer tant qu'elle n'a pas expiré (la note est facultative)", deferred: "Mise de côté : pas maintenant", go: "Go donné", rejected: "Cadrage rejeté", closeRefused: "Fermeture refusée",
      questionsNoAnswer: (n: number) => `${n} ${plural(n, "question sans réponse", "questions sans réponse")}`,
      questionsOpen: (n: number) => `${n} ${plural(n, "question ouverte", "questions ouvertes")}`,
      // Les questions du cadrage, chaque moment sa seule chose à faire (proposition 2026-11-04-d6) : répondre, attendre le recadrage, trancher.
      answerOrGo: "Réponds, ou Go : la recommandation fait foi",
      reframing: "Cadrage en cours",
      reframingHint: "AIOps recadre : ta réponse ou ta note est déjà chez lui. Go et Ajuster reviennent avec le cadrage recadré.",
      reframed: (n: number) => `Recadrée avec ${n > 1 ? `tes ${n} réponses` : "ta réponse"} : Go si ça te va, Ajuster sinon`,
      poolFull: (r: string) => `Carte retenue : ${r}.`, poolHint: "Aucune session ne tourne pour elle : le pool d'auto-amélioration est plein. Elle repart seule dès qu'une place se libère ; tu peux aussi en ouvrir une ici.",
      framingFailed: (r: string) => `Cadrage en échec : ${r}.`, framingRetry: "Le cœur ne le relance pas seul : « Relancer » refait le cadrage.",
      deliveryStopped: (c?: string) => `Livraison arrêtée : ${c}. Le cœur ne la relance pas seul.`, deliveryRetry: "« Relancer » redonne un go à la livraison : le plafond d'itérations repart de zéro.",
      // Les gestes de la barre, selon l'étape : au cadrage Go / Ajuster ; à « À valider » (propre à Self, revue de l'avant/après) Valider / Renvoyer,
      // le même verdict `adjust` : la carte retourne à sa session (le builder) avec la note.
      words: (validating: boolean) => validating
        ? { ask: "À toi : valider l'avant/après", go: "Valider", adjust: "Renvoyer", adjustIcon: "i-lucide-corner-up-left", adjusted: "Renvoyé à sa session",
            hint: "Après Valider, le tick livre la branche. Renvoyer la renvoie à sa session avec ta note.", placeholder: "Note pour Renvoyer ou Rejeter",
            noteIgnored: "Valider l'ignorerait. Clique Renvoyer pour l'envoyer à la session, ou vide la note." }
        : { ask: "À toi : trancher", go: "Go", adjust: "Ajuster", adjustIcon: "i-lucide-pencil-line", adjusted: "Cadrage renvoyé à l'ajustement",
            hint: "Après le go, la proposition s'applique sans relecture du diff (ADR 0001).", placeholder: "Note pour Ajuster ou Rejeter",
            noteIgnored: "Valider l'ignorerait. Clique Ajuster pour l'envoyer à la session, ou vide la note." },
      noteWritten: "Une note est écrite" },
    // Bande d'étapes
    strip: { title: "Étapes de la carte", caption: "Étapes", totals: "Totaux", time: "Temps", humanWait: "attente humaine", tokens: "Tokens", cost: "Coût",
      removeFocus: "Retirer le focus sur cette étape", openStep: (s: string) => `Ouvrir l'étape « ${s} »` },
    // Visionneuse des captures de preuve (proposition 2026-11-03-d9) : l'image à sa taille naturelle, zoom et déplacement.
    zoom: { open: (alt: string) => `Agrandir : ${alt}`, magnifier: "Agrandir la capture", title: "Visionneuse de capture",
      zoomIn: "Zoomer", zoomOut: "Dézoomer", fit: "Ajuster", fitHint: "L'image entière dans la fenêtre", actual: "Taille réelle", close: "Fermer la visionneuse",
      prev: "Capture précédente", next: "Capture suivante", count: (i: number, n: number) => `${i} sur ${n}`,
      hint: (many: boolean) => `Glisser pour se déplacer · molette ou + / − pour zoomer${many ? " · ← / → capture suivante" : ""} · Échap pour fermer` },
  },
  // Releases : liste, portes et leurs écrans. Les libellés qui viennent des données (titres, directions, constats) restent ceux de la source.
  // Le courrier du Directeur (lot F1) : les conversations avec le maestro et les départements (page Conversations). Les libellés sont ceux de la console v1 ;
  // ceux de la page Décisions (les asks à trancher) sont partis avec elle (proposition 2026-11-03-d7).
  // L'extension Voix (guildery.service.voice) : dictée et lecture à voix haute.
  voice: { dictate: "Dicter", dictateStop: "Arrêter la dictée", transcribing: "Transcription…", listen: "Écouter ce message", listenStop: "Arrêter la lecture", preparing: "Préparation…",
    micDenied: "Micro refusé : autorise-le pour ce site dans le navigateur.", noMic: "Pas de micro (ou page non sécurisée : HTTPS ou localhost seulement).", empty: "Rien entendu.",
    failed: "Voix en panne", diagnose: "Diagnostiquer avec un agent",
    diagnoseHint: "Ouvre une conversation avec l'agent de l'instance (AIOps, sinon le Maestro), avec l'état et la sortie de l'installation. Il cherche la cause et propose ou fait faire le correctif." },

  mail: {
    loadFailed: "Courrier illisible",
    send: "Envoyer", cancel: "annuler", sending: "Envoi…", failed: "Envoi impossible",
    noThreads: "Aucune conversation.", archived: (n: number) => `Archivées · ${n}`, pick: "Choisis une conversation.",
    me: "Toi", to: "À", newConversation: "Nouvelle conversation", replying: (name: string) => `${name} répond…`,
    write: "Écris ici (Ctrl+Entrée pour envoyer)", writeLabel: "Message", empty: "Le message est vide.", tooLong: "Le message est trop long (4000 caractères au plus).",
  },

  // Réglages › Interrupteurs : les mêmes drapeaux que la v1 (operating/), les mêmes mots. Les libellés de chaque interrupteur sont dans utils/switches.ts.
  pool: { title: "Places d'auto-amélioration", hint: (max: number) => `Sessions d'auto-amélioration (une par carte) qui peuvent tourner en même temps, sur un pool de ${max} sessions. Le reste va aux chantiers.`,
    value: (running: number, improve: number) => `${running} en cours sur ${improve} places`, less: "Une place de moins", more: "Une place de plus", full: "Plein : les cartes attendent une place.",
    atMin: "Aucune place : l'auto-amélioration ne démarre rien.", atMax: (max: number) => `Au plus ${max - 1} : il faut garder une place aux chantiers.`,
    set: (n: number) => `Places d'auto-amélioration : ${n}`, failed: "Refusé" },
  // Instance › Machine › Services : redémarrer la console v2 et la passerelle (commande `services-restart`). Le tick se réveille par « Réveiller le governor » (switches.wake).
  services: { title: "Services", intro: "Le commit sur lequel tourne chaque pièce, face au dernier commit disponible sur le distant ; redémarrer la console ou la passerelle sans passer par un terminal.",
    runsOn: "Tourne sur", latest: "Dernier commit disponible", remoteHint: "origin/main", unknown: "inconnu", lastFetch: "(dernier fetch)", unavailable: "indisponible",
    same: "à jour", ahead: (n: number) => `en avance de ${n}`, behind: (n: number) => `en retard de ${n}`, gap: "écart inconnu",
    lag: (n: number | null) => (n === null ? "En retard" : `${n} ${plural(n, "commit", "commits")} de retard`),
    lagAria: (n: number | null) => `${n === null ? "Instance en retard" : `Instance en retard de ${n} ${plural(n, "commit", "commits")}`} sur origin/main. Ouvrir Machine`,
    restart: "Redémarrer", cancel: "Annuler", working: "Redémarrage…",
    unit: { console2: "Console", gateway: "Passerelle", core: "Cœur et tick" } as Record<string, string>,
    unitHint: { console2: "La console web (Nuxt).", gateway: "La passerelle Python entre la console et Guildery.",
      core: "Le code du checkout, relu à chaque passage du tick : « Réveiller le governor » (Interrupteurs) le relance, il n'y a rien à redémarrer." } as Record<string, string>,
    confirmTitle: (unit: string) => `Redémarrer ${unit.toLowerCase()} ?`,
    confirmText: { console2: "La console sera indisponible quelques secondes ; la page se rechargera.",
      gateway: "La console sera indisponible quelques secondes ; la page se rechargera. Les boucles en arrière-plan de la passerelle se mettent en pause ces quelques secondes." } as Record<string, string>,
    done: (unit: string) => `${unit} redémarrée`, back: "La page se recharge…", failed: "Redémarrage refusé",
    notBack: "Le service n'a pas répondu à temps : recharge la page dans un instant.",
    // Reconstruire la console (commande `services-restart` avec build:true) quand son code a changé depuis son build.
    stale: "Le code de la console a changé depuis son build.", rebuild: "Reconstruire et redémarrer", rebuilding: "Reconstruction…",
    rebuildConfirm: "La console est reconstruite à partir de ce checkout, puis redémarrée seulement si la reconstruction réussit. Cela peut prendre quelques minutes ; la page se rechargera.",
    rebuildFailed: "La reconstruction a échoué : la console n'a pas été redémarrée." },
  switches: { page: "Interrupteurs", intro: "Les drapeaux de operating/ que la boucle lit : le geste écrit le même fichier que la console de la v1.",
    demo: "Cette console n'est pas branchée à un cœur : il n'y a pas d'interrupteurs à montrer.", unsupported: "Ce cœur ne sert pas les interrupteurs.", loading: "Lecture des interrupteurs…",
    readFailed: (m: string) => `Les interrupteurs ne sont pas lisibles : ${m}`, since: (t: string) => `depuis ${t}`, confirm: "Confirmer", cancel: "Annuler", working: "…", done: "Fait.",
    failed: "Refusé", halt: "À l'arrêt", running: "En marche", hardstop: "Arrêt de quota", hardstopText: "Le quota hebdomadaire a atteint son arrêt dur : rien ne démarre. « Reprendre » le lève avec la pause.",
    lines: "Lignes de production", linesIntro: "Chaque ligne s'arrête et repart d'un même geste ; à l'arrêt, son motif et son heure.",
    actions: "Gestes", wake: "Réveiller le governor", wakeHint: "Le governor cherche du travail maintenant, comme à chaque battement.", wakeHalted: "La Guildery est à l'arrêt : reprends d'abord.",
    quota: "Relire le quota", quotaHint: "Relire le quota maintenant, sans attendre le cache (changement de compte, fenêtre remise à zéro).",
    budget: { title: "Consigne de budget", intro: "Deux niveaux indépendants, chacun avec son échéance. Appliquée tout de suite par la boucle ; le governor reçoit aussi la consigne.", inForce: (t: string, u: string) => `en vigueur : ${t} jusqu'à ${u}`,
      expired: "échue", normal: "normal", until: "Jusqu'à (Paris)", cap: (k: string) => `Plafond ${k} (%)`, pool: "Pool global", note: "Consigne pour le governor (facultatif)", apply: "Appliquer", applied: "Consigne appliquée.", reset: "Retour au rythme normal" } },
} as const;
