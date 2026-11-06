// Données simulées (synthétiques) de l'instance « Mauricio ». Réalistes dans la forme, jamais réelles.
import type { BoardRole, BoardRoleField, RoleField, RoleTemplate, RoleView, RolesView } from "../../contract-guildery/roles";
import type { Card, Context, Incident, Release, Session, Step, Thread } from "./types";

// Cartes de la démo bloquées jusqu'à une action humaine (relançables par `retry`) : la passerelle mock les porte dans `CardView.blocked`,
// et dans `CardView.stopped` quand c'est une livraison arrêtée, comme le fait un cœur. `sinceMin` : depuis quand elles sont bloquées.
export const BLOCKED_DEMO: Record<string, { kind: "delivery" | "framing"; reason: string; sinceMin: number }> = {
  "si-0140": { kind: "delivery", reason: "main-moved", sinceMin: 75 },
  "si-0147": { kind: "framing", reason: "réponse illisible : aucun objet JSON", sinceMin: 20 },
};

// Cartes de la démo qui attendent le Director (SUP-5, `CardView.waitingDirector`) : une par geste que la démo sait montrer. La question
// de si-0141 (en construction) attend depuis 41 min alors qu'il est là (`overdue`) ; le cadrage de si-0142 attend son Go, à l'heure.
// Une validation n'a pas d'étape « À valider » dans la démo : elle se voit sur un vrai cœur.
export const WAITING_DEMO: Record<string, { sinceMin: number; item: string; gesture: "answer" | "go" | "validate"; cta: string; overdue?: true }> = {
  "si-0141": { sinceMin: 41, item: "q2", gesture: "answer", overdue: true,
    cta: "Choisis entre A (message court, 72 caractères) et B (message complet replié) ; l'orchestrateur recommande A parce que la barre de menu le coupe." },
  "si-0142": { sinceMin: 38, item: "verdict", gesture: "go", cta: "Le cadrage attend ton Go : Une commande Bash par appel" },
};

export const NOW_LABEL = "mer. 28 oct. 2026, 10:30";

export const steps: Step[] = [
  { id: "framing", label: "Cadrage", hint: "L'agent rédige le cadrage" },
  { id: "awaiting-verdict", label: "À trancher", hint: "Attend ton go" },
  { id: "building", label: "Construction", hint: "Une session construit" },
  { id: "review", label: "Review", hint: "Revue indépendante" },
  { id: "landing", label: "Atterrissage", hint: "Fusion et vérification" },
  { id: "delivered", label: "Livré", hint: "En production" },
  { id: "rejected", label: "Rejeté", hint: "Refusé au verdict" },
  { id: "closed", label: "Fermé", hint: "Abandonné avant la fin" },
];

const f = (title: string, o: Partial<Record<string, string>> = {}) => ({
  title,
  trigger: o.trigger ?? "revue quotidienne",
  problem: o.problem ?? "Le comportement observé s'écarte de la consigne du dépôt.",
  evidence: o.evidence ?? "3 occurrences dans le journal de la semaine.",
  change: o.change ?? "Ajuster la charte et ajouter un garde-fou testé.",
  scope: o.scope ?? "prompts/ et un test de contrat.",
  outOfScope: o.outOfScope ?? "Le cœur de Debussy.",
  expectedEffect: o.expectedEffect ?? "Moins de relances humaines sur ce cas.",
  risk: o.risk ?? "Faible : changement de prompt réversible.",
  ...(o.notUnderstood ? { notUnderstood: o.notUnderstood } : {}),
});

export const contexts: { id: Context; label: string; hint: string; color: string }[] = [
  { id: "self", label: "Self", hint: "Auto-amélioration de Mauricio", color: "var(--sk-accent)" },
  { id: "data", label: "Data", hint: "Analyses et métriques Libon", color: "var(--sk-info)" },
  { id: "tempo", label: "Tempo", hint: "Projet Tempo", color: "var(--sk-human)" },
];

const base: Omit<Card, "context">[] = [
  { task: "si-0142", step: "awaiting-verdict", sinceMin: 38, totalMin: 71, costUsd: 1.76, title: "Une commande Bash par appel", trigger: "revue quotidienne", unread: 2,
    framing: { version: 2, status: "awaiting-verdict", fields: f("Une commande Bash par appel", {
      problem: "Les sessions de build enchaînent des commandes avec && ; la permission « dontAsk » refuse alors tout l'appel et la session perd 2 à 4 tours.",
      evidence: "Journal du 26-27 oct. : 11 refus sur 40 sessions de build ; 7 tours perdus en moyenne par refus.",
      change: "Ajouter la règle « une commande par appel » aux chartes dev et review, et un test qui échoue si une charte l'omet.",
      scope: "prompts/dev-debussy.md, prompts/review.md, test/chartes.test.ts.",
      outOfScope: "Les profils de permission eux-mêmes (debussy.toml).",
      expectedEffect: "Refus de commande divisés par trois ; sessions de build plus courtes de ~4 min.",
      risk: "Les sessions deviennent un peu plus bavardes ; aucun effet sur la sécurité." }) } },
  { task: "si-0143", step: "awaiting-verdict", sinceMin: 126, title: "Cadrage : citer la preuve du journal", trigger: "problème décrit",
    framing: { version: 3, status: "awaiting-verdict", fields: f("Cadrage : citer la preuve du journal", {
      trigger: "problème décrit",
      problem: "Les champs « Preuves » résument sans référence ; impossible de vérifier un cadrage sans rouvrir le journal.",
      evidence: "5 cadrages sur les 12 derniers n'ont aucune référence vérifiable.",
      change: "Exiger un identifiant d'événement dans « Preuves » et refuser le cadrage sinon (FramingError).",
      scope: "src/framing.ts, test/framing.test.ts.", outOfScope: "Le gabarit docs/cadrage.md.",
      expectedEffect: "Chaque go s'appuie sur une preuve cliquable.", risk: "Moyen : touche au cœur, passe par une PR sur debussy.",
      notUnderstood: "Je ne sais pas si les événements d'un autre workflow comptent comme preuve." }) } },
  { task: "si-0141", step: "building", sinceMin: 52, totalMin: 118, costUsd: 3.42, title: "Message de décalage v1 plus court", trigger: "revue hebdomadaire",
    session: "s-8841", pr: { n: 204, state: "draft", checks: "pending" },
    framing: { version: 1, status: "validated", fields: f("Message de décalage v1 plus court") } },
  { task: "si-0139", step: "building", sinceMin: 14, title: "Alerte quota avant 90 %", trigger: "problème décrit",
    session: "s-8847", blocker: "La session pose une question", unread: 1,
    framing: { version: 1, status: "validated", fields: f("Alerte quota avant 90 %", { trigger: "problème décrit" }) } },
  // Livraison arrêtée (démo) : la branche principale a avancé pendant la construction ; le titre est long comme ceux des cartes réelles.
  { task: "si-0140", step: "building", sinceMin: 75, totalMin: 205, costUsd: 6.1, title: "Les sessions de build se relancent sans fin quand la branche principale avance. Il faudrait que la livraison reprenne depuis la nouvelle base.", trigger: "problème décrit",
    session: "s-8839",
    framing: { version: 1, status: "validated", fields: f("Reprendre la livraison depuis la nouvelle base", { trigger: "problème décrit" }) } },
  // Cadrage en échec (démo) : la session de cadrage a rendu une réponse que le cœur n'a pas pu lire ; la carte attend une relance.
  { task: "si-0147", step: "framing", sinceMin: 20, totalMin: 34, costUsd: 0.92, title: "Résumer le journal au démarrage d'une session", trigger: "problème décrit" },
  { task: "si-0137", step: "review", sinceMin: 21, totalMin: 86, costUsd: 2.14, title: "Verrou d'atterrissage relâché en échec", trigger: "revue quotidienne",
    session: "s-8838", pr: { n: 201, state: "open", checks: "pass" },
    framing: { version: 2, status: "validated", fields: f("Verrou d'atterrissage relâché en échec") } },
  { task: "si-0135", step: "landing", sinceMin: 6, totalMin: 143, costUsd: 4.2, title: "Reprise de file après redémarrage", trigger: "revue quotidienne",
    pr: { n: 199, state: "open", checks: "pass" }, deliveryMin: 17,
    framing: { version: 1, status: "validated", fields: f("Reprise de file après redémarrage") } },
  { task: "si-0133", step: "delivered", sinceMin: 190, totalMin: 96, costUsd: 2.35, title: "Chemins du cœur avec espace", trigger: "problème décrit", pr: { n: 196, state: "merged", checks: "pass" }, deliveryMin: 12, unpublished: true,
    framing: { version: 1, status: "validated", fields: f("Chemins du cœur avec espace", { trigger: "problème décrit" }) } },
  { task: "si-0131", step: "delivered", sinceMin: 640, totalMin: 74, costUsd: 1.8, title: "Mise à jour du cœur en fast-forward", trigger: "revue hebdomadaire", pr: { n: 193, state: "merged", checks: "pass" }, deliveryMin: 21,
    framing: { version: 2, status: "validated", fields: f("Mise à jour du cœur en fast-forward") } },
  { task: "si-0129", step: "delivered", sinceMin: 1380, title: "Mauricio construit ses issues", trigger: "revue quotidienne", pr: { n: 188, state: "merged", checks: "pass" }, deliveryMin: 14,
    framing: { version: 1, status: "validated", fields: f("Mauricio construit ses issues") } },
  { task: "si-0127", step: "delivered", sinceMin: 2900, title: "Verrou d'atterrissage par branche", trigger: "revue quotidienne", pr: { n: 181, state: "merged", checks: "pass" }, deliveryMin: 16, framing: { version: 1, status: "validated", fields: f("Verrou d'atterrissage par branche") } },
  { task: "si-0126", step: "delivered", sinceMin: 3300, title: "Reprise des landings interrompus", trigger: "problème décrit", pr: { n: 178, state: "merged", checks: "pass" }, deliveryMin: 22, framing: { version: 1, status: "validated", fields: f("Reprise des landings interrompus") } },
  { task: "si-0124", step: "delivered", sinceMin: 4100, title: "Charte dev : -j 3 maximum", trigger: "revue hebdomadaire", pr: { n: 172, state: "merged", checks: "pass" }, deliveryMin: 9, framing: { version: 1, status: "validated", fields: f("Charte dev : -j 3 maximum") } },
  { task: "si-0122", step: "delivered", sinceMin: 5000, title: "Charte : une commande par appel Bash", trigger: "revue quotidienne", pr: { n: 169, state: "merged", checks: "pass" }, deliveryMin: 12, framing: { version: 1, status: "validated", fields: f("Charte : une commande par appel Bash") } },
  { task: "si-0120", step: "rejected", sinceMin: 5400, title: "Remplacer launchd par cron", trigger: "problème décrit", framing: { version: 1, status: "rejected", fields: f("Remplacer launchd par cron") } },
  { task: "si-0144", step: "framing", sinceMin: 4, totalMin: 9, costUsd: 0.24, title: "Revues muettes si diff vide", trigger: "problème décrit", session: "s-8849" },
  { task: "si-0138", step: "rejected", sinceMin: 460, title: "Console en Rust", trigger: "problème décrit",
    framing: { version: 1, status: "rejected", fields: f("Console en Rust", { trigger: "problème décrit", risk: "Élevé : hors budget de 15 min." }) } },
];

const baseSessions: Omit<Session, "context">[] = [
  { id: "s-8847", task: "si-0139", agent: "dev-debussy", profile: "build", state: "waiting-human", startedMin: 14, cost: 0.62, budget: 2.0, turns: 11, maxTurns: 60, where: "local", branch: "feat/v2-alerte-quota", activity: "production", model: "opus", tokens: 190 },
  { id: "s-8841", task: "si-0141", agent: "dev-debussy", profile: "build", state: "running", startedMin: 52, cost: 1.38, budget: 2.0, turns: 39, maxTurns: 60, where: "cloud", branch: "feat/v2-message-decalage", activity: "production", model: "opus", tokens: 410 },
  { id: "s-8838", task: "si-0137", agent: "review", profile: "review", state: "running", startedMin: 21, cost: 0.44, budget: 1.5, turns: 14, maxTurns: 30, where: "local", activity: "review", model: "sonnet", tokens: 150 },
  { id: "s-8849", task: "si-0144", agent: "cadrage", profile: "cadrage", state: "running", startedMin: 4, cost: 0.11, budget: 2.0, turns: 3, maxTurns: 30, where: "local", activity: "cadrage", model: "sonnet", tokens: 40 },
  { id: "s-8830", task: "si-0133", agent: "dev-debussy", profile: "build", state: "done", startedMin: 210, cost: 0.97, budget: 2.0, turns: 28, maxTurns: 60, where: "cloud", activity: "production", model: "sonnet", tokens: 280 },
  { id: "s-8826", task: "si-0138", agent: "cadrage", profile: "cadrage", state: "failed", startedMin: 480, cost: 0.3, budget: 2.0, turns: 30, maxTurns: 30, where: "local", activity: "cadrage", model: "sonnet", tokens: 120 },
  { id: "s-8851", task: "", agent: "discussion", profile: "lecture", state: "running", startedMin: 9, cost: 0.08, budget: 1.0, turns: 5, maxTurns: 20, where: "cloud", activity: "discussion", model: "sonnet", tokens: 30 },
  { id: "s-8852", task: "", agent: "moteur", profile: "lecture", state: "running", startedMin: 3, cost: 0.02, budget: 0.5, turns: 2, maxTurns: 15, where: "cloud", activity: "moteur", model: "haiku", tokens: 12 },
  { id: "s-8853", task: "si-0141", agent: "orchestrateur", profile: "build", state: "running", startedMin: 95, cost: 3.5, budget: 4.0, turns: 52, maxTurns: 120, where: "cloud", activity: "orchestration", model: "opus", tokens: 900 },
  { id: "s-8856", task: "si-0131", agent: "dev-debussy", profile: "build", state: "running", startedMin: 63, cost: 0.9, budget: 2.0, turns: 22, maxTurns: 60, where: "local", branch: "feat/v2-maj-coeur", activity: "production", model: "sonnet", tokens: 220, idleMin: 14 },
  { id: "s-8854", task: "si-0135", agent: "dev-debussy", profile: "build", state: "queued", startedMin: 6, cost: 0, budget: 2.0, turns: 0, maxTurns: 60, where: "local", activity: "production", model: "opus", tokens: 0, queueReason: "ceiling" },
  { id: "s-8855", task: "si-0126", agent: "review", profile: "review", state: "queued", startedMin: 2, cost: 0, budget: 1.5, turns: 0, maxTurns: 30, where: "local", activity: "review", model: "opus", tokens: 0, queueReason: "pressure" },
];

const baseThreads: Omit<Thread, "context">[] = [
  { id: "t-si-0139", title: "Quota : alerte avant 90 %", kind: "session", ref: "s-8847", agent: "dev-debussy", state: "waiting-you", unread: 1, lastMin: 3, messages: [
    { id: "m1", from: "system", author: "Debussy", atMin: 14, kind: "event", text: "Session s-8847 démarrée · profil build · branche feat/v2-alerte-quota" },
    { id: "m2", from: "agent", author: "dev-debussy", atMin: 12, text: "Je lis src/account.ts : le seuil danger est codé à 90 % dans console.ts, pas dans le cœur du quota." },
    { id: "m3", from: "agent", author: "dev-debussy", atMin: 11, kind: "tool", text: "", tool: { name: "Grep", arg: "level\\(", result: "src/console.ts:84  const level = (percent) => …" } },
    { id: "m4", from: "agent", author: "dev-debussy", atMin: 9, text: "Je prévois d'émettre l'alerte à 80 % dans le cœur, avec un événement `quota.alert` au journal. Le cadrage dit « avant 90 % » sans chiffre." },
    { id: "m5", from: "agent", author: "dev-debussy", atMin: 3, text: "Question : 80 % te convient-il, ou préfères-tu un seuil réglable dans debussy.toml ? Je continue sur 80 % en attendant (réversible)." },
  ] },
  { id: "t-si-0142", title: "Une seule commande Bash par appel", kind: "card", ref: "si-0142", agent: "cadrage", state: "waiting-you", unread: 2, lastMin: 38, messages: [
    { id: "m1", from: "agent", author: "cadrage", atMin: 41, text: "Cadrage v1 proposé. Tu avais demandé d'inclure le chiffre de tours perdus ; il est dans « Preuves »." },
    { id: "m2", from: "human", author: "Jean-Christophe", atMin: 40, kind: "verdict", text: "Ajuster — la preuve doit citer les 11 sessions, pas une moyenne." },
    { id: "m3", from: "agent", author: "cadrage", atMin: 38, text: "Cadrage v2 : les 11 refus sont listés avec leurs identifiants de session. Il attend ton verdict." },
  ] },
  { id: "t-s-8841", title: "Message de décalage v1", kind: "session", ref: "s-8841", agent: "dev-debussy", state: "active", unread: 0, lastMin: 1, messages: [
    { id: "m1", from: "agent", author: "dev-debussy", atMin: 8, text: "Les tests de contrat passent à -j 3. Je rédige le message de session." },
    { id: "m2", from: "human", author: "Jean-Christophe", atMin: 6, kind: "intervention", text: "Garde le message sous 72 caractères, on l'affiche dans la barre de menu." },
    { id: "m3", from: "agent", author: "dev-debussy", atMin: 5, text: "Compris : 72 caractères max, je l'ajoute au test." },
  ] },
  { id: "t-direct-mauricio", title: "Parler à Mauricio", kind: "direct", agent: "mauricio", state: "idle", unread: 0, lastMin: 190, messages: [
    { id: "m1", from: "human", author: "Jean-Christophe", atMin: 195, text: "Où en est la file des issues instance:mauricio ?" },
    { id: "m2", from: "agent", author: "mauricio", atMin: 194, text: "Deux issues prêtes (#212, #215). Une session de build est libre dans le quota partagé ; je lance #212 quand tu me le dis." },
  ] },
];

export const incidents: Incident[] = [
  { id: "i-31", sev: "moyen", text: "3 sessions de build refusées en 1 h (commandes chaînées)", atMin: 55, open: true },
  { id: "i-30", sev: "bas", text: "Quota de la fenêtre 7 j à 71 %", atMin: 300, open: true },
];

export const releases: Release[] = [
  { id: "r-2026-10-28-0951", at: "28 oct. 09:51", state: "active", commit: "f5eee58", note: "Chemins du cœur : décoder l'URL (#196)", port: 4181 },
  { id: "r-2026-10-27-1704", at: "27 oct. 17:04", state: "standby", commit: "c77f193", note: "Reprise des branches debussy-2", port: 4180 },
  { id: "r-2026-10-26-1022", at: "26 oct. 10:22", state: "failed", commit: "ab3910a", note: "Build en échec : test de contrat n° 14" },
];

// Cloud : plafond de sessions simultanées et budget du jour (simulés).
export const cloud = { maxSessions: 6, budgetDay: 20 };

// Rôles et modèles de la démo (exemple, à la forme de `GET /api/roles`) : quelques rôles, trois boards. Les valeurs, les skills et les surcharges
// sont inventés ; un vrai cœur répond ce qu'il lit dans operating/model-policy.json, guildery.conf et contexts/<id>.json.
const rf = <V>(value: V, source: string, applied = true): RoleField<V> => ({ value, source, applied });
const POLICY = "operating/model-policy.json";
const demoTemplate = (model: string, o: { budget?: number; skill?: string; enabled?: boolean; alert?: number; total?: number } = {}): RoleTemplate => ({
  model: rf(model, POLICY), modelId: `claude-${model}-demo`, effort: rf("high", POLICY), budget: rf(o.budget ?? 5, "guildery.conf SESSION_BUDGET_USD"),
  alert: o.alert ? rf(o.alert, "guildery.conf BUILD_ALERT_USD") : null, total: o.total ? rf(o.total, "guildery.conf CARD_BUDGET_USD") : null,
  skill: rf(o.skill ?? null, o.skill ? "exemple" : "aucun skill", false), enabled: rf(o.enabled ?? true, o.enabled === false ? "exemple" : "défaut : aucune clé enabled"),
});
const inheritBoard = (t: RoleTemplate, state: BoardRole["state"] = t.enabled.value ? "inherit" : "offInh"): BoardRole => {
  const h = <V>(f: RoleField<V>): BoardRoleField<V> => ({ ...f, state: "inherit" });
  return { state, model: h(t.model), effort: h(t.effort), budget: h(t.budget), skill: h(t.skill), enabled: h(t.enabled) };
};
const demoRole = (key: string, dept: string | null, template: RoleTemplate, boards: Partial<Record<"tempo" | "data", Partial<BoardRole>>> = {}): RoleView => ({
  key, dept, session: true, template,
  boards: { self: inheritBoard(template), tempo: { ...inheritBoard(template), ...boards.tempo }, data: { ...inheritBoard(template), ...boards.data } },
});
// Les deux boards de la démo ne sont pas câblés : leurs surcharges sont montrées, non appliquées (comme le cœur les sert).
const overField = <V>(value: V, file: string, applied = false): BoardRoleField<V> => ({ value, source: `surchargé · ${file}`, state: "over", applied });
const noField: BoardRoleField<null> = { value: null, source: "sans objet", state: "na", applied: false };
const buildTemplate = demoTemplate("default", { budget: 30, alert: 10, skill: "tdd" });
const reviewTemplate = demoTemplate("default");
const shaperTemplate = demoTemplate("slow", { enabled: false });

export const demoRoles: RolesView = {
  rev: "demo", at: "2026-10-28T10:30:00Z", permission: "bypassPermissions",
  models: [{ key: "scout", id: "claude-scout-demo" }, { key: "default", id: "claude-default-demo" }, { key: "slow", id: "claude-slow-demo" }],
  skills: ["tdd", "code-review", "grilling"],
  boards: [
    { id: "self", label: "Self", wired: true, why: null, status: null, file: "", faults: [], summary: { fields: 0, disabled: 0, reenabled: 0 } },
    { id: "tempo", label: "Tempo", wired: false, why: "aucun lancement ne passe encore ce board", status: "declared-not-wired", file: "contexts/tempo.json", faults: [], summary: { fields: 1, disabled: 1, reenabled: 0 } },
    { id: "data", label: "Data", wired: false, why: "aucun lancement ne passe encore ce board", status: "declared-not-wired", file: "contexts/data.json", faults: [], summary: { fields: 2, disabled: 0, reenabled: 1 } },
  ],
  roles: [
    demoRole("grill", "product", demoTemplate("slow", { skill: "grilling" })),
    demoRole("shaper", null, shaperTemplate, { data: { state: "re", enabled: overField(true, "contexts/data.json") } }),
    demoRole("build", "tech", buildTemplate, {
      tempo: { state: "off", model: noField, effort: noField, budget: noField, skill: noField, enabled: overField(false, "contexts/tempo.json") },
      data: { state: "over", budget: overField(15, "contexts/data.json"), skill: overField("code-review", "contexts/data.json", false) },
    }),
    demoRole("review", "qa", reviewTemplate, { tempo: { state: "over", effort: overField("low", "contexts/tempo.json") } }),
    demoRole("card", null, demoTemplate("default", { budget: 20, total: 60 })),
  ],
};

export const instance = {
  name: "mauricio", label: "MAURICIO", id: "01a1342f-475b-741a-9267-787b87ce0990", core: "debussy 0.1", host: "macOS · launchd", port: 4174,
  quota: { fiveHour: 62, sevenDay: 71, reserved: 1, shared: 2, maxRunning: 6, account: "jcbianic@libon.com" },
  profiles: demoRoles,
  extensions: [
    { id: "github", label: "Forge GitHub", on: true, note: "jcbianic/debussy" },
    { id: "swiftbar", label: "Barre de menu SwiftBar", on: true, note: "plugin installé" },
    { id: "discord", label: "Canal Discord", on: false, note: "non configuré" },
    { id: "cloud", label: "Builds cloud", on: true, note: "6 sessions max, 20 $ par jour" },
  ],
  stats: { deliveryMin: 17, targetMin: 15, delivered7d: 9, blocked: 1 },
};

// État système simulé : compte, quota, machine, versions. Mêmes formes que ce que le cœur sait lire
// (src/account.ts : QuotaWindow ; src/update.ts : tête amont du dépôt).
export const system = {
  account: { email: "jcbianic@libon.com", org: "Libon", plan: "Claude Max", expected: true },
  quota: {
    probedMin: 2,
    fiveHour: { percent: 62, resetsInMin: 125, resetAt: "12:35" },
    // cible = rythme linéaire vers l'objectif de fin de fenêtre (endTarget), à cet instant
    sevenDay: { percent: 71, target: 57, endTarget: 100, resetsInMin: 4350, resetAt: "sam. 10:00" },
  },
  host: {
    name: "macbook-jc", os: "macOS 27", cores: 10,
    cpu: { percent: 48, load: [4.1, 3.6, 3.2] },
    mem: { usedGb: 21.4, totalGb: 32, swapGb: 1.8 },
    diskFreeGb: 212,
    // Capteurs Apple Silicon simulés (en vrai : macmon, via le cœur).
    sensors: {
      source: "macmon" as const, at: "2026-10-28T14:12:00.000Z",
      cpu: { e: { percent: 38, mhz: 1580 }, p: { percent: 52, mhz: 2610 } }, gpu: { percent: 14, mhz: 520 },
      powerW: { cpu: 11.8, gpu: 0.9, ane: 0, ram: 1.2, total: 13.9, system: 21.4 }, tempC: { cpu: 78.4 },
      mem: { usedGb: 21.4, totalGb: 32, swapUsedGb: 1.8, swapTotalGb: 4 },
    },
    procs: [
      { id: "s-8841", what: "dev-debussy · tests -j 3", cpu: 212, memGb: 3.1 },
      { id: "s-8847", what: "dev-debussy · typecheck", cpu: 96, memGb: 1.4 },
      { id: "s-8838", what: "review · lecture du diff", cpu: 12, memGb: 0.6 },
      { id: "core", what: "debussy (cœur, console)", cpu: 6, memGb: 0.4 },
    ],
  },
  versions: {
    core: { name: "Debussy", version: "0.1.0", running: "f5eee58", latest: "9c1d0ab", behind: 3 },
    instance: { name: "MAURICIO", version: "instance", running: "2cb069d", latest: "2cb069d", behind: 0 },
  },
};

// Self = l'existant ; Data et Tempo : données synthétiques pour montrer le filtrage par contexte.
const tag = <T extends object>(list: T[], context: Context) => list.map((x) => ({ ...x, context }));
const mk = (task: string, step: Card["step"], sinceMin: number, title: string, extra: Partial<Card> = {}): Omit<Card, "context"> => ({ task, step, sinceMin, title, trigger: "revue hebdomadaire", ...extra });
const dataCards = [
  mk("da-0021", "awaiting-verdict", 70, "MAU de septembre, définition officielle", { framing: { version: 1, status: "awaiting-verdict", fields: f("MAU de septembre, définition officielle", { problem: "Le chiffre publié utilise une définition de MAU antérieure à la définition validée.", evidence: "Écart de 4,2 % entre la datasource certifiée et le tableau de bord.", change: "Recalculer depuis la datasource certifiée et annoter le tableau de bord.", scope: "Requête MAU et annotation du dashboard.", outOfScope: "Les autres métriques d'engagement.", expectedEffect: "Un chiffre unique, cité avec son niveau de confiance.", risk: "Faible : lecture seule." }) } }),
  mk("da-0020", "building", 33, "Rétention à 30 j, dashboard corridors", { session: "s-9102", unread: 1 }),
  mk("da-0018", "review", 90, "Écart de revenu Tableau / BigQuery", { session: "s-9099", pr: undefined }),
  mk("da-0015", "delivered", 800, "Définition d'ARPU au référentiel", { deliveryMin: 19 }),
];
const tempoCards = [
  mk("te-0007", "awaiting-verdict", 240, "Durée de session mal comptée", { framing: { version: 1, status: "awaiting-verdict", fields: f("Durée de session mal comptée", { problem: "Les sessions coupées par un changement de réseau sont comptées deux fois.", evidence: "Échantillon synthétique de 40 sessions : 6 doublons.", change: "Fusionner les segments d'une même session sur 5 min.", scope: "Module de calcul de durée.", outOfScope: "L'affichage.", expectedEffect: "Durées moyennes fiables.", risk: "Moyen : change des chiffres historiques." }) } }),
  mk("te-0006", "building", 18, "Tests de fuseaux horaires", { session: "s-9110" }),
  mk("te-0004", "delivered", 1500, "Durées arrondies à la seconde", { deliveryMin: 11 }),
];
// Thèmes : regroupent les cartes terminées (voir BoardColumn). Un thème = le sujet de la tâche, pas son état.
const THEMES: Record<string, string> = {
  "si-0142": "Chartes", "si-0122": "Chartes", "si-0124": "Chartes", "si-0143": "Cadrage",
  "si-0141": "Mise à jour", "si-0131": "Mise à jour", "si-0139": "Quota", "si-0137": "Atterrissage", "si-0135": "Atterrissage",
  "si-0133": "Atterrissage", "si-0127": "Atterrissage", "si-0126": "Atterrissage", "si-0129": "Livraison", "si-0144": "Revues",
  "si-0140": "Livraison", "si-0138": "Console", "si-0147": "Cadrage", "si-0120": "Console", "da-0021": "Métriques", "da-0020": "Dashboards", "da-0018": "Métriques", "da-0015": "Métriques",
  "te-0007": "Durées", "te-0006": "Durées", "te-0004": "Durées",
};
export const allCards: Card[] = [...tag(base, "self"), ...tag(dataCards, "data"), ...tag(tempoCards, "tempo")].map((c) => ({ ...c, theme: THEMES[c.task] }));
const dataSessions: Omit<Session, "context">[] = [
  { id: "s-9102", task: "da-0020", agent: "dev-data", profile: "build", state: "running", startedMin: 33, cost: 0.71, budget: 2, turns: 18, maxTurns: 60, where: "local", branch: "feat/retention-30j", activity: "production", model: "sonnet", tokens: 260 },
  { id: "s-9099", task: "da-0018", agent: "review", profile: "review", state: "waiting-human", startedMin: 90, cost: 0.4, budget: 1.5, turns: 12, maxTurns: 30, where: "local", activity: "review", model: "sonnet", tokens: 130 },
];
const tempoSessions: Omit<Session, "context">[] = [
  { id: "s-9110", task: "te-0006", agent: "dev-tempo", profile: "build", state: "running", startedMin: 18, cost: 0.36, budget: 2, turns: 9, maxTurns: 60, where: "cloud", branch: "test/fuseaux", activity: "production", model: "haiku", tokens: 140 },
];
export const allSessions: Session[] = [...tag(baseSessions, "self"), ...tag(dataSessions, "data"), ...tag(tempoSessions, "tempo")];
const dataThreads: Omit<Thread, "context">[] = [
  { id: "t-da-0020", title: "Rétention à 30 jours", kind: "session", ref: "s-9102", agent: "dev-data", state: "active", unread: 1, lastMin: 5, messages: [{ id: "m1", from: "agent", author: "dev-data", atMin: 6, text: "J'utilise la définition de rétention du référentiel : utilisateur actif à J+30 parmi la cohorte d'inscription. Je vérifie les cohortes vides." }] },
];
const tempoThreads: Omit<Thread, "context">[] = [
  { id: "t-te-0007", title: "Durée de session", kind: "card", ref: "te-0007", agent: "cadrage", state: "waiting-you", unread: 1, lastMin: 240, messages: [{ id: "m1", from: "agent", author: "cadrage", atMin: 240, text: "Cadrage v1 proposé. Il attend ton verdict." }] },
];
export const allThreads: Thread[] = [...tag(baseThreads, "self"), ...tag(dataThreads, "data"), ...tag(tempoThreads, "tempo")];
