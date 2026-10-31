// Releases simulées, pour la démo sans cœur : la forme est celle de `utils/releases.ts`, le contenu est inventé.
// Le jour de départ de la release en route est relatif à `now`, pour que la démo reste dans le même rythme.
import type { Diff, Finding, GrillQuestion, Release, ReleaseCard, ReleaseState, Ticket } from "../utils/releases.ts";

const D = (kind: Diff["kind"], text: string): Diff => ({ kind, text });
const T = (n: number, title: string, dept: string, obj: string, size: Ticket["size"], src: string, inn = false): Ticket => ({ n, title, dept, obj, size, src, in: inn });
const newPublish = () => ({ running: false, done: false, steps: ["Construire l'image", "Pousser au registre", "Déployer la pile", "Test de fumée"].map((label) => ({ label, state: "todo" as const })) });
const blank = (): Omit<ReleaseState, "scope" | "grill"> => ({
  cards: [], grillAt: 0, findings: [], findingAt: 0, checks: [], ci: { rounds: [], max: 3, script: ["green"] }, bullets: [], merged: false,
  publish: newPublish(), postmortem: { closed: false, lessons: {} }, incidents: [],
});

const liveCards = (): ReleaseCard[] => [
  { id: "2441", title: "Épingler les observations de lecture à chaque passage", dept: "tech", step: "delivered", pr: 2468, issue: 2441, sinceMin: 2880 },
  { id: "2443", title: "Activer annotations et observations par défaut", dept: "product", step: "delivered", pr: 2470, issue: 2443, sinceMin: 2880 },
  { id: "2447", title: "Bouton afficher/masquer les entités dans le texte", dept: "design", step: "delivered", pr: 2474, issue: 2447, sinceMin: 1440 },
  { id: "2450", title: "Marges latérales : mise à jour à l'exploration d'une entité", dept: "tech", step: "delivered", pr: 2477, issue: 2450, sinceMin: 1440 },
  { id: "2452", title: "Corriger le copier-coller de session", dept: "tech", step: "delivered", pr: 2481, issue: 2452, sinceMin: 1320 },
  { id: "2455", title: "Navigation entre projets : conserver la position de lecture", dept: "tech", step: "landing", pr: 2484, issue: 2455, sinceMin: 180 },
  { id: "2458", title: "Notifications individuelles par bêta-lecteur", dept: "product", step: "review", pr: 2486, issue: 2458, sinceMin: 300 },
  { id: "2460", title: "Messages d'erreur à la création de projet", dept: "design", step: "building", pr: 2488, issue: 2460, sinceMin: 40, session: "build · 40 min · 0,84 $" },
  { id: "2463", title: "Compteur de points traités sur la carte Prima Lectio", dept: "tech", step: "building", pr: null, issue: 2463, sinceMin: 60, session: "build · 1 h · 1,12 $" },
  { id: "2466", title: "Densité des annotations : seuil par chapitre", dept: "data", step: "awaiting-verdict", pr: null, issue: 2466, sinceMin: 360, needsYou: true },
  { id: "2469", title: "Suivi 1.3.14 : tests instables du panneau Notes", dept: "qa", step: "framing", pr: null, issue: 2469, sinceMin: 20 },
  { id: "2471", title: "Suivi 1.3.14 : migration Alembic, deuxième tête", dept: "tech", step: "awaiting-verdict", pr: null, issue: 2471, sinceMin: 120, needsYou: true, blocker: "Re-parenter la chaîne sur main maintenant ou après la revue ?" },
];

const findings = (): Finding[] => [
  { id: "r1", sev: "blocker", title: "Le compteur de points traités ignore les chapitres archivés", verdict: null, chosen: null, file: "frontend/src/prima-lectio/ProgressCounter.vue",
    context: ["La PR #2488 (carte Prima Lectio) lit tous les chapitres, archivés compris.", "Le dénominateur exclut les archivés : le total peut dépasser 100 %.", "Vu en croisant avec #2481, qui archive les chapitres."],
    diff: [D("hunk", "@@ -38,9 +38,10 @@ const progress = computed(() => {"), D("ctx", "   const chapters = project.chapters"), D("del", "-  const total = chapters.length"), D("flag", "+  const total = chapters.filter(c => !c.archived).length"), D("ctx", "   const done = chapters.filter(c => c.treated).length"), D("ctx", "   return Math.round((done / total) * 100)")],
    proof: { kind: "counter", caption: "Projet de test : 9 chapitres, 3 archivés et traités." },
    suggestions: [
      { id: "a", label: "Exclure les archivés du numérateur et du dénominateur", effect: "+1 ligne, +1 test. Le compteur ne dépasse plus 100 %.", patch: [D("del", "-  const done = chapters.filter(c => c.treated).length"), D("add", "+  const live = chapters.filter(c => !c.archived)"), D("add", "+  const done = live.filter(c => c.treated).length")] },
      { id: "b", label: "Borner le résultat à 100 %", effect: "1 ligne. Masque l'écart sans le corriger.", patch: [D("del", "-  return Math.round((done / total) * 100)"), D("add", "+  return Math.min(100, Math.round((done / total) * 100))")] }] },
  { id: "r2", sev: "major", title: "Deux chemins de code pour l'épinglage (carte et marge)", verdict: null, chosen: null, file: "frontend/src/pins/ (2 fichiers)",
    context: ["#2468 épingle depuis la carte, #2477 depuis la marge : même logique écrite deux fois.", "Dette ajoutée : environ 140 lignes dupliquées, deux jeux de tests.", "Le troisième point d'entrée (#2450) copiera l'un des deux."],
    diff: [D("hunk", "card/PinButton.vue:22  ·  margin/MarginPin.vue:31"), D("ctx", " async function pin(obs) {"), D("ctx", "   const res = await api.post('/pins', { obs: obs.id })"), D("flag", "+  if (!res.ok) return toast(t('pin.error'))"), D("flag", "+  store.pins.push({ ...obs, at: Date.now() })"), D("ctx", "   emit('pinned', obs)"), D("ctx", " }")],
    proof: { kind: "dup", caption: "Les deux fichiers se recouvrent à 87 %." },
    suggestions: [
      { id: "a", label: "Extraire un composable usePin()", effect: "−140 lignes, un seul jeu de tests. Une PR de taille S dans la release.", patch: [D("add", "+// pins/usePin.ts"), D("add", "+export function usePin() { /* pin, unpin, erreurs */ }")] },
      { id: "b", label: "Ouvrir une issue de suivi", effect: "Ne bloque pas. La dette reste d'ici la prochaine mineure.", patch: [] }] },
  { id: "r3", sev: "minor", title: "Libellé « dépingler » incohérent entre FR et EN", verdict: null, chosen: null, file: "frontend/locales/en.json",
    context: ["FR : « Dépingler ». EN : « Remove pin » côté carte, « Unpin » côté marge.", "Aucun risque produit, mais deux traductions pour une action."],
    diff: [D("hunk", "@@ -112,3 +112,3 @@"), D("del", "-  \"pin.remove\": \"Remove pin\","), D("add", "+  \"pin.remove\": \"Unpin\",")],
    proof: { kind: "label", caption: "Même action, deux libellés en anglais." },
    suggestions: [{ id: "a", label: "Aligner l'anglais sur « Unpin »", effect: "1 ligne dans en.json.", patch: [D("add", "+  \"pin.remove\": \"Unpin\",")] }] },
  { id: "r4", sev: "minor", title: "Test de la marge sans assertion sur l'ordre", verdict: null, chosen: null, file: "frontend/tests/margin-pins.spec.ts",
    context: ["Le test de #2477 vérifie la présence des épingles, pas leur ordre.", "Le bug d'ordre de la CI finale vient peut-être de là."],
    diff: [D("hunk", "@@ -27,6 +27,7 @@ it('affiche les épingles', async () => {"), D("ctx", "   const pins = await screen.findAllByRole('listitem')"), D("ctx", "   expect(pins).toHaveLength(3)"), D("flag", "+  // aucune assertion sur l'ordre")],
    proof: { kind: "test", caption: "Le test passe aussi avec les épingles mélangées." },
    suggestions: [{ id: "a", label: "Ajouter l'assertion d'ordre", effect: "+3 lignes. Le test échoue si l'ordre change.", patch: [D("add", "+  expect(pins.map(p => p.textContent)).toEqual(['a', 'b', 'c'])")] }] },
];

const grillLive = (): GrillQuestion[] => [
  { id: "g1", text: "Que fait-on des observations déjà épinglées par les bêta-lecteurs ?", high: true, why: "Touche des données existantes : une migration ratée perd des notes de lecture.",
    tickets: [{ n: 2441, title: "Épingler les observations à chaque passage" }, { n: 2450, title: "Marges : mise à jour à l'exploration" }],
    options: [{ label: "Les conserver telles quelles", effect: "Aucune migration. Deux formats coexistent." }, { label: "Les migrer vers le nouveau format", effect: "Un script, une revue de données, un rollback à prévoir." }],
    rec: { label: "Les conserver telles quelles", by: "Product", why: "Zéro risque sur les données ; la migration peut venir plus tard." }, answer: "Les conserver telles quelles", thread: [], pool: [] },
  { id: "g2", text: "Le seuil de densité est-il réglable par l'écrivain ?", high: true, why: "Décide si l'objectif de la direction (densité) est mesurable.",
    tickets: [{ n: 2466, title: "Densité des annotations : seuil par chapitre" }, { n: 2443, title: "Annotations activées par défaut" }],
    options: [{ label: "Non, valeur fixe", effect: "Simple à mesurer, pas de réglage à maintenir." }, { label: "Oui, un curseur dans les réglages", effect: "Plus de contrôle, plus de cas à tester." }],
    rec: { label: "Non, valeur fixe", by: "Data", why: "Une seule valeur à observer avant de l'ouvrir." }, answer: "Non, valeur fixe", thread: [], pool: [] },
  { id: "g3", text: "Les notifications bêta-lecteur passent-elles aussi par courriel ?", high: true, why: "Coût d'envoi et RGPD.", tickets: [{ n: 2458, title: "Notifications individuelles par bêta-lecteur" }],
    options: [{ label: "Non, dans l'application seulement", effect: "Rien à déclarer de plus." }, { label: "Oui, avec opt-in", effect: "Consentement, désinscription, registre à jour." }],
    rec: { label: "Non, dans l'application seulement", by: "Security", why: "Pas de nouveau traitement de données." }, answer: "Non, dans l'application seulement", thread: [], pool: [] },
  { id: "g4", text: "Où placer les follow-up de 1.3.14 dans l'ordre de build ?", high: false, why: "Confort de planification, sans conséquence produit.",
    tickets: [{ n: 2469, title: "Tests instables du panneau Notes" }, { n: 2471, title: "Migration Alembic, deuxième tête" }],
    options: [{ label: "En premier", effect: "Débloque la CI plus tôt." }, { label: "À la fin", effect: "Les cartes visibles passent d'abord." }],
    rec: { label: "En premier", by: "Tech", why: "Un test instable coûte un tour de CI." }, answer: null, thread: [], pool: [] },
];
const grillNew = (a: { q1: string; w1: string; t1: { n: number; title: string }[]; q2: string; w2: string; t2: { n: number; title: string }[] }): GrillQuestion[] => [
  { id: "g1", text: a.q1, high: true, why: a.w1, tickets: a.t1,
    options: [{ label: "Oui, dans cette release", effect: "Entre dans le budget ; repousse deux tickets." }, { label: "Non, en suivi", effect: "Une issue de suivi ; la release reste dans son budget." }],
    rec: { label: "Non, en suivi", by: "Product", why: "Le budget est déjà presque consommé par le cœur du périmètre." }, answer: null, thread: [],
    pool: [{ reply: "Le coût estimé est de 7 $ environ, soit un quart du budget. Je peux aussi le découper : la partie lecture seule d'abord.", option: { label: "Lecture seule d'abord", effect: "≈ 3,5 $ ; l'écriture passe en suivi." } }, { reply: "Rien d'autre à ajouter. Les deux options restent ouvertes." }] },
  { id: "g2", text: a.q2, high: true, why: a.w2, tickets: a.t2,
    options: [{ label: "Un seul type de lien", effect: "Plus simple à valider auprès des bêta-lecteurs." }, { label: "Plusieurs types dès le départ", effect: "Plus riche ; schéma de données à figer maintenant." }],
    rec: { label: "Un seul type de lien", by: "Tech", why: "Un schéma figé trop tôt coûte une migration." }, answer: null, thread: [],
    pool: [{ reply: "Une voie intermédiaire : un seul type, mais un champ libre « nature » qui ne bloque pas le schéma.", option: { label: "Un type + champ libre", effect: "Garde le schéma souple, sans migration." } }, { reply: "Je n'ai rien de plus à ajouter." }] },
];

export function makeReleases(now: Date): Release[] {
  const day = 86_400_000;
  const cards = liveCards();
  const live: ReleaseState = {
    ...blank(), cards, grillAt: 0, findingAt: 0,
    scope: {
      frozen: true, frozenAt: "12 oct.", direction: "Attraper tous les follow-up des releases 1.3.x récentes. Pas de nouvelle fonctionnalité, seulement ce qui a été laissé derrière.",
      objectives: [{ id: "o1", label: "Finir ce qui a été laissé derrière" }, { id: "o2", label: "Lecture : épingles et annotations" }, { id: "o3", label: "Fiabilité technique" }],
      tickets: cards.map((c, i) => ({ n: c.issue ?? 0, title: c.title, dept: c.dept, obj: ["o2", "o2", "o2", "o2", "o3", "o1", "o2", "o1", "o2", "o2", "o3", "o3"][i]!, size: (["M", "S", "M", "M", "S", "M", "M", "S", "M", "M", "S", "M"] as const)[i]!, src: "jalon", in: true })),
    },
    grill: grillLive(), findings: findings(),
    checks: [
      { id: "s1", title: "Branche rebasée sur main", detail: "release/1.3.15 est à jour de main@a41c9e2", ok: true },
      { id: "s2", title: "Chaque issue du jalon a un dept:* et un type:*", detail: "2 issues sans type:* (#2469, #2471)", ok: false, fix: "Ajouter type:bug aux deux issues" },
      { id: "s3", title: "Chaque issue du jalon a une PR fusionnée", detail: "Toutes les cartes livrées ont leur PR", ok: true },
      { id: "s4", title: "Aucune PR du jalon avec un état pr:* périmé", detail: "#2481 garde pr:in-review alors qu'elle est fusionnée", ok: false, fix: "Retirer le label pr:in-review de #2481" },
      { id: "s5", title: "La PR vers main ferme chaque issue (Closes #N)", detail: "11 sur 12 fermées dans la description", ok: false, fix: "Ajouter Closes #2471 à la PR vers main" },
      { id: "s6", title: "La pile en direct est sur la tête de la branche", detail: "Pile à 7f3e1b0 = tête de branche", ok: true }],
    ci: { rounds: [], max: 3, script: ["red", "green"] },
    bullets: [
      { id: "n1", text: "Épinglez vos observations de lecture à chaque passage ; elles restent jusqu'à ce que vous les dépingliez.", pr: 2468, verdict: null },
      { id: "n2", text: "Les annotations de l'assistant sont activées par défaut.", pr: 2470, verdict: null },
      { id: "n3", text: "Un bouton affiche ou masque les entités dans votre texte.", pr: 2474, verdict: null },
      { id: "n4", text: "Chaque bêta-lecteur a sa notification, qui remonte à chaque commentaire.", pr: null, verdict: null }],
    incidents: [
      { id: "i1", at: "13 oct.", gate: "build", sev: "major", title: "Quota 5 h épuisé pendant le build de #2455", cause: "Deux sessions build en parallèle sur le même quota.", response: "Une seule session build à la fois.", open: false, minutes: 190 },
      { id: "i2", at: "18 oct.", gate: "build", sev: "minor", title: "File de vérification coincée 40 min", cause: "Un test en attente d'un service arrêté.", response: "Relance manuelle ; délai d'expiration ajouté.", open: false, minutes: 40 },
      { id: "i3", at: "27 oct.", gate: "build", sev: "major", title: "Test instable du panneau Notes (2 tours de CI perdus)", cause: "Ordre non déterministe dans le rendu.", response: "", open: true, minutes: 0 }],
  };
  const planned = (direction: string, objectives: { id: string; label: string }[], tickets: Ticket[], grill: GrillQuestion[]): ReleaseState => ({ ...blank(), scope: { frozen: false, direction, objectives, tickets }, grill });
  const r3 = planned("Relier les entités entre elles et voir le récit d'un coup d'œil.",
    [{ id: "o1", label: "Relier les entités entre elles" }, { id: "o2", label: "Vue d'ensemble du récit" }, { id: "o3", label: "Dette de l'éditeur" }],
    [T(2490, "Créer un lien typé entre deux entités", "product", "o1", "M", "demande bêta", true), T(2491, "Afficher les liens dans la marge", "design", "o1", "M", "demande bêta", true),
      T(2492, "Graphe minimal des relations d'un personnage", "tech", "o1", "L", "demande bêta", true), T(2493, "Frise des scènes par chapitre", "design", "o2", "L", "rétro", true),
      T(2494, "Filtrer la frise par entité", "tech", "o2", "M", "rétro"), T(2495, "Remplacer le gestionnaire d'état du panneau Notes", "tech", "o3", "M", "revue 1.3.15", true),
      T(2496, "Supprimer l'ancien chemin d'épinglage", "tech", "o3", "S", "revue 1.3.15", true), T(2497, "Export des relations en CSV", "data", "o1", "S", "demande bêta", true),
      T(2498, "Raccourcis clavier entre entités", "design", "o2", "S", "rétro")],
    grillNew({ q1: "Le graphe des relations est-il inclus dans cette release ?", w1: "C'est le plus gros ticket du périmètre (≈ 25 % du budget).", t1: [{ n: 2492, title: "Graphe minimal des relations d'un personnage" }, { n: 2490, title: "Créer un lien typé entre deux entités" }],
      q2: "Combien de types de liens à la première version ?", w2: "Le choix fige le schéma de données.", t2: [{ n: 2490, title: "Créer un lien typé entre deux entités" }, { n: 2491, title: "Afficher les liens dans la marge" }, { n: 2497, title: "Export des relations en CSV" }] }));
  const r4 = planned("Rendre le panneau Notes rapide et sans dette.", [{ id: "o1", label: "Performance du panneau Notes" }, { id: "o2", label: "Dette" }],
    [T(2510, "Virtualiser la liste des notes", "tech", "o1", "M", "rétro", true), T(2511, "Mesurer le temps d'ouverture du panneau", "data", "o1", "S", "rétro", true), T(2512, "Supprimer les styles morts du panneau", "design", "o2", "S", "revue 1.3.15", true)],
    grillNew({ q1: "La virtualisation change-t-elle le comportement du défilement ?", w1: "Peut surprendre les lecteurs habitués.", t1: [{ n: 2510, title: "Virtualiser la liste des notes" }], q2: "Seuil de performance à tenir ?", w2: "Sans seuil, pas de critère de sortie.", t2: [{ n: 2511, title: "Mesurer le temps d'ouverture du panneau" }] }));
  const r5 = planned("Un projet peut contenir plusieurs œuvres.", [{ id: "o1", label: "Modèle de données multi-œuvres" }, { id: "o2", label: "Migration des projets existants" }],
    [T(2520, "Introduire l'entité Œuvre dans le modèle", "tech", "o1", "L", "stratégie", true), T(2521, "Interface de sélection d'œuvre", "design", "o1", "L", "stratégie", true), T(2522, "Migrer les projets existants vers une œuvre unique", "tech", "o2", "L", "stratégie", true),
      T(2523, "Droits de partage par œuvre", "security", "o1", "L", "stratégie", true), T(2524, "Facturation : un projet, plusieurs œuvres", "product", "o1", "M", "stratégie")],
    grillNew({ q1: "Les bêta-lecteurs gardent-ils l'accès à tout le projet ?", w1: "Droits et vie privée.", t1: [{ n: 2523, title: "Droits de partage par œuvre" }], q2: "La migration est-elle réversible ?", w2: "Détermine la stratégie de déploiement.", t2: [{ n: 2522, title: "Migrer les projets existants" }] }));
  const done: ReleaseState = { ...blank(), scope: { frozen: true, direction: "", objectives: [], tickets: [] }, grill: [], merged: true,
    publish: { running: false, done: true, steps: newPublish().steps.map((s) => ({ ...s, state: "done" as const })) }, postmortem: { closed: true, lessons: {} },
    incidents: [{ id: "i1", at: "2 oct.", gate: "ci", sev: "major", title: "CI rouge deux tours de suite", cause: "Test faussé par une horloge système.", response: "Horloge figée dans les tests.", open: false, minutes: 75 }] };
  return [
    { id: "r1", type: "patch", title: "Attraper les follow-up de 1.3.13 et 1.3.14", version: "1.3.14", merged: true, budget: { usd: 30, days: 14 }, spent: 24.1, state: done },
    { id: "r2", type: "patch", title: "Follow-up des releases récentes", startedAt: new Date(now.getTime() - 19 * day).toISOString(), budget: { usd: 40, days: 21 }, spent: 27.4, state: live },
    { id: "r3", type: "minor", title: "Relier les entités entre elles", budget: { usd: 30, days: 28 }, spent: 0, state: r3 },
    { id: "r4", type: "patch", title: "Panneau Notes rapide et sans dette", budget: { usd: 8, days: 7 }, spent: 0, state: r4 },
    { id: "r5", type: "major", title: "Projets multi-œuvres", budget: { usd: 90, days: 49 }, spent: 0, state: r5 },
  ];
}
export const RELEASE_BASE_VERSION = "1.3.14";
