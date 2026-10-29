// Détail simulé d'une carte (fiche) : synthétique, écrit à la main pour quelques cartes, généré pour les autres.
// Convention : « atMin » = il y a N minutes. Les coûts se déduisent des tokens (même formule partout).
import type {
  Capture, Card, CardDetail, Loc, Metric, PisteSet, Postmortem, ScreenBlock, ScreenSpec, ShotKey, TestFailure, TestRun, VisualEvidence, CardQuestion, Diff, DiffFile, DiffLine, GraphEdge, GraphNode, JournalEvent, StepId, StepMetric, TestResult, Tokens,
} from "./types";

type Base = Omit<CardDetail, "runs">; // détail sans les runs (ajoutés par lot4)
type FlowStep = Exclude<StepId, "rejected" | "closed">;
const FLOW: FlowStep[] = ["framing", "awaiting-verdict", "building", "review", "landing", "delivered"];

// ─── Petits constructeurs ─────────────────────────────────────────────────────────────────────
const T = (i: number, o: number, c: number): Tokens => ({ in: i, out: o, cache: c });
const ZERO = T(0, 0, 0);
const r2 = (n: number) => Math.round(n * 100) / 100;
const price = (t: Tokens) => r2((t.in * 3 + t.out * 15 + t.cache * 0.3) / 1e6);
const sum = (l: Tokens[]) => l.reduce((a, t) => T(a.in + t.in, a.out + t.out, a.cache + t.cache), ZERO);
const used = (t: Tokens) => t.in + t.out + t.cache > 0;

// Une étape : la liste des tokens porte une entrée par session.
const S = (step: FlowStep, status: StepMetric["status"], min: number, humanWaitMin: number, ...tk: Tokens[]): StepMetric => ({
  step, status, min, humanWaitMin, tokens: sum(tk), cost: r2(tk.reduce((a, t) => a + price(t), 0)), sessions: tk.filter(used).length,
});

type NodeOpts = { sessionId?: string; startedMin?: number; durationMin?: number; tokens?: Tokens; turns?: number };
const N = (id: string, role: GraphNode["role"], label: string, agent: string, step: StepId, state: GraphNode["state"], col: number, o: NodeOpts = {}): GraphNode => ({
  id, role, label, agent, step, state, col, ...o, ...(o.tokens ? { cost: price(o.tokens) } : {}),
});

let jn = 0;
const J = (atMin: number, step: StepId, who: string, kind: JournalEvent["kind"], text: string, ref?: string): JournalEvent => ({
  id: `j${++jn}`, atMin, step, who, kind, text, ...(ref ? { ref } : {}),
});

const L = (s: string): DiffLine => ({ t: s[0] === "+" ? "add" : s[0] === "-" ? "del" : "ctx", text: s.slice(1) });
// Fichier de diff : chaque ligne commence par son marqueur (« + », « - » ou espace) ; add/del se déduisent des lignes.
const F = (path: string, status: DiffFile["status"], ...hunks: [string, ...string[]][]): DiffFile => {
  const hs = hunks.map(([header, ...lines]) => ({ header, lines: lines.map(L) }));
  const all = hs.flatMap((x) => x.lines);
  return { path, status, add: all.filter((l) => l.t === "add").length, del: all.filter((l) => l.t === "del").length, hunks: hs };
};
const D = (source: string, label: string, proposed: boolean, ...files: DiffFile[]): Diff => ({ source, label, proposed, files });

const estimate = (step: FlowStep): { min: number; tk: Tokens } => ({
  framing: { min: 6, tk: T(70_000, 10_000, 240_000) },
  "awaiting-verdict": { min: 30, tk: ZERO },
  building: { min: 18, tk: T(150_000, 28_000, 680_000) },
  review: { min: 8, tk: T(60_000, 8_000, 300_000) },
  landing: { min: 4, tk: T(10_000, 2_000, 40_000) },
  delivered: { min: 0, tk: ZERO },
})[step];

// ─── si-0142 : à trancher (la carte de référence) ─────────────────────────────────────────────
const CADRAGE_V1 = T(62_000, 9_000, 210_000);
const CADRAGE_V2 = T(48_000, 7_000, 180_000);

const si0142 = (): Base => ({
  task: "si-0142",
  description: "Interdire les commandes chaînées (&&, ;) dans les appels Bash des sessions de build : 11 refus en 2 jours.",
  steps: [
    S("framing", "done", 6, 0, CADRAGE_V1, CADRAGE_V2),
    S("awaiting-verdict", "now", 38, 38),
    S("building", "planned", 16, 0, T(150_000, 26_000, 660_000)),
    S("review", "planned", 8, 0, T(58_000, 8_000, 280_000)),
    S("landing", "planned", 4, 0, T(10_000, 2_000, 40_000)),
    S("delivered", "planned", 0, 0),
  ],
  questions: [
    { id: "q1", from: "s-8845", step: "awaiting-verdict", atMin: 38,
      text: "Faut-il aussi interdire les pipes ( | ) dans les appels Bash ?",
      context: "Dans le journal, les 11 refus viennent tous de && ou ;. Les pipes passent aujourd'hui sans refus, mais elles chaînent aussi plusieurs commandes.",
      options: [
        { id: "no", label: "Non, seulement && et ;", hint: "Périmètre du cadrage inchangé" },
        { id: "yes", label: "Oui, les pipes aussi", hint: "Ajoute une ligne aux deux chartes" },
        { id: "charter", label: "Laisser la charte décider", hint: "Pas de règle explicite sur les pipes" },
      ], status: "open",
      recommendation: { optionId: "no", why: "Les 11 refus ne concernent que && et ; : les pipes n'ont jamais été refusées." },
      turns: [
        { from: "human", text: "Les pipes ont-elles déjà posé problème dans le journal ?", atMin: 6 },
        { from: "agent", text: "Non : sur 40 sessions de build, 0 refus lié à une pipe. Les 11 refus viennent de && (9) et de ; (2).", atMin: 5 },
      ],
      followups: [
        "Une pipe comme `git log | head` reste une seule commande pour « dontAsk » ; elle passe aujourd'hui. Les interdire ajouterait du bruit sans gain mesuré.",
        "Risque : si une pipe est refusée plus tard, on ajoutera la règle à ce moment-là, avec le même test. Coût d'attendre : nul.",
      ] },
    { id: "q2", from: "s-8845", step: "awaiting-verdict", atMin: 38,
      text: "Le test doit-il échouer ou seulement avertir si une charte omet la règle ?",
      context: "Le test lit prompts/dev-debussy.md et prompts/review.md. Un échec bloque la CI ; un avertissement ne bloque rien.",
      options: [
        { id: "fail", label: "Échouer", hint: "Bloque la CI" },
        { id: "warn", label: "Avertir", hint: "Message au journal, CI verte" },
      ], status: "open",
      recommendation: { optionId: "fail", why: "La règle des chartes doit être garantie : un simple avertissement serait ignoré." },
      followups: [
        "Le test ne lit que deux fichiers et s'exécute en 6 ms : un échec n'a aucun coût de CI, et il signale tout de suite une charte qui perd la règle.",
        "Un avertissement passerait au journal sans que personne le lise ; sur 40 sessions, 11 refus montrent que la règle est oubliée sans garde-fou.",
        "Si une charte doit déroger à la règle un jour, on ajoutera une exception explicite dans le test plutôt que de l'affaiblir.",
      ] },
    { id: "q0", from: "s-8843", step: "framing", atMin: 44,
      text: "Faut-il citer les 11 sessions concernées plutôt qu'une moyenne ?",
      context: "Le premier cadrage ne donne que le nombre moyen de tours perdus.",
      options: [{ id: "yes", label: "Oui" }, { id: "no", label: "Non, une moyenne suffit" }],
      status: "answered", answer: { optionId: "yes", atMin: 40 } },
  ],
  diff: D("cadrage v2", "Proposé par le cadrage v2, pas encore appliqué", true,
    F("prompts/dev-debussy.md", "modified",
      ["@@ -38,6 +38,10 @@ ## Commandes shell",
        " - Lance les tests avec `npm test -- -j 3`.",
        " - Ne lance jamais deux suites de tests en parallèle.",
        "+",
        "+### Une commande par appel",
        "+",
        "+Chaque appel Bash exécute une seule commande. N'enchaîne jamais avec `&&` ni `;` : la permission « dontAsk » refuse l'appel entier et la session perd des tours. Pour plusieurs commandes, fais plusieurs appels.",
        " ",
        " ## Git"]),
    F("prompts/review.md", "modified",
      ["@@ -21,7 +21,8 @@ ## Lecture du diff",
        " Tu relis la PR d'un autre agent, sans la modifier.",
        " ",
        "-- Utilise `git diff` puis `gh pr checks`.",
        "+- Lis le diff avec `git diff`, puis les checks avec `gh pr checks`, en deux appels séparés.",
        "+- Un appel Bash = une commande. Pas de `&&` ni de `;` : l'appel serait refusé en « dontAsk ».",
        " - Cite toujours le fichier et la ligne dans tes remarques."]),
    F("test/chartes.test.ts", "added",
      ["@@ -0,0 +1,22 @@",
        '+import { readFileSync } from "node:fs";',
        '+import { describe, expect, it } from "vitest";',
        "+",
        '+// Les chartes de session doivent interdire les commandes chaînées (cf. si-0142).',
        '+const CHARTES = ["prompts/dev-debussy.md", "prompts/review.md"];',
        "+const REGLE = /une commande par appel/i;",
        "+",
        '+describe("chartes", () => {',
        "+  for (const chemin of CHARTES) {",
        "+    it(`${chemin} interdit les commandes chaînées`, () => {",
        '+      const texte = readFileSync(chemin, "utf8");',
        "+      expect(texte).toMatch(REGLE);",
        '+      expect(texte).toContain("&&");',
        "+    });",
        "+",
        "+    it(`${chemin} reste sous 200 lignes`, () => {",
        '+      const lignes = readFileSync(chemin, "utf8").split("\\n").length;',
        "+      expect(lignes).toBeLessThan(200);",
        "+    });",
        "+  }",
        "+});",
      ]),
  ),
  evidence: {
    tests: [
      { id: "t1", suite: "chartes", title: "prompts/dev-debussy.md existe et se lit", status: "pass", durationMs: 4 },
      { id: "t2", suite: "chartes", title: "prompts/review.md existe et se lit", status: "pass", durationMs: 3 },
      { id: "t3", suite: "chartes", title: "prompts/dev-debussy.md interdit les commandes chaînées", status: "fail", durationMs: 6,
        detail: "Rouge attendu : la règle « une commande par appel » n'existe pas encore dans la charte actuelle. Passe au vert avec le diff proposé." },
      { id: "t4", suite: "chartes", title: "prompts/review.md interdit les commandes chaînées", status: "fail", durationMs: 5,
        detail: "Rouge attendu : même motif, charte review.md." },
      { id: "t5", suite: "chartes", title: "chaque charte reste sous 200 lignes", status: "pass", durationMs: 4 },
    ],
    captures: [
      { id: "c1", kind: "problem", title: "Refus « dontAsk » d'une commande chaînée", ref: "s-8811",
        caption: "Session s-8811, 27 oct. 14:02 · simulé",
        lines: [
          "[14:02:11] Bash  git status && git diff --stat",
          "[14:02:11] permission « dontAsk » : appel refusé",
          "           Erreur : la commande contient un opérateur d'enchaînement (&&).",
          "           Autorisé : une commande simple par appel.",
          "[14:02:12] tour 23 · reprise sur « git status »",
          "[14:02:19] Bash  git diff --stat",
          "[14:02:19] ok · 3 fichiers modifiés",
        ] },
      { id: "c2", kind: "problem", title: "Les 11 refus par session", ref: "journal 26–27 oct.",
        caption: "Journal des sessions de build, 26–27 oct. · simulé",
        lines: [
          "session   refus  tours perdus",
          "s-8764        1              3",
          "s-8771        1              4",
          "s-8775        1              2",
          "s-8779        1              3",
          "s-8783        1              2",
          "s-8790        1              4",
          "s-8794        1              3",
          "s-8799        1              2",
          "s-8806        1              3",
          "s-8811        1              4",
          "s-8819        1              3",
          "total        11             33",
        ] },
    ],
    journal: [
      { id: "e-2641", at: "26 oct. 14:02", text: "Refus « dontAsk » : git add -A && git commit (s-8764)" },
      { id: "e-2703", at: "27 oct. 09:47", text: "Refus « dontAsk » : npm run typecheck && npm test (s-8794)" },
      { id: "e-2719", at: "27 oct. 14:02", text: "Refus « dontAsk » : git status && git diff --stat (s-8811)" },
    ],
  },
  graph: {
    nodes: [
      N("n-orch", "orchestrator", "Orchestration (racine)", "mauricio", "awaiting-verdict", "waiting-human", 0, { startedMin: 46, durationMin: 46 }),
      N("n-c1", "cadrage", "Cadrage v1", "cadrage", "framing", "done", 1, { sessionId: "s-8843", startedMin: 45, durationMin: 3, tokens: CADRAGE_V1, turns: 14 }),
      N("n-c2", "cadrage", "Cadrage v2", "cadrage", "framing", "done", 2, { sessionId: "s-8845", startedMin: 41, durationMin: 3, tokens: CADRAGE_V2, turns: 11 }),
      N("n-b", "build", "Construction", "dev-debussy", "building", "planned", 3),
      N("n-r", "review", "Review", "review", "review", "planned", 4),
      N("n-l", "landing", "Atterrissage", "debussy", "landing", "planned", 5),
    ],
    edges: [
      { id: "e1", from: "n-orch", to: "n-c1",
        sent: { atMin: 45, summary: "Brief : 11 refus de commandes chaînées", payload: "Déclencheur : revue quotidienne.\nSignal : 11 refus « dontAsk » sur les commandes chaînées en 2 jours.\nProduis un cadrage court." },
        returned: { atMin: 42, summary: "Cadrage v1, tours perdus en moyenne", payload: "Problème : && et ; sont refusés, la session perd 2 à 4 tours.\nPreuve : 7 tours perdus en moyenne par refus.\nChangement : règle « une commande par appel » dans les chartes." } },
      { id: "e2", from: "n-orch", to: "n-c2",
        sent: { atMin: 41, summary: "Ajuster : citer les 11 sessions", payload: "Verdict : Ajuster.\n« La preuve doit citer les 11 sessions, pas une moyenne. »" },
        returned: { atMin: 38, summary: "Cadrage v2 : les 11 refus listés", payload: "Preuve : s-8764, s-8771, s-8775, s-8779, s-8783, s-8790, s-8794, s-8799, s-8806, s-8811, s-8819.\nDeux questions ouvertes : pipes, test bloquant ou non." } },
      { id: "e3", from: "n-orch", to: "n-b", planned: true, sent: { summary: "Appliquer le cadrage validé", payload: "Cadrage v2 validé.\nPérimètre : prompts/dev-debussy.md, prompts/review.md, test/chartes.test.ts." } },
      { id: "e4", from: "n-b", to: "n-r", planned: true, sent: { summary: "PR + diff à relire" } },
      { id: "e5", from: "n-r", to: "n-l", planned: true, sent: { summary: "PR relue, checks verts : fusionner" } },
    ],
  },
  journal: [
    J(38, "awaiting-verdict", "Debussy", "step", "Cadrage v2 en attente de ton verdict"),
    J(38, "awaiting-verdict", "cadrage", "question", "Question : faut-il aussi interdire les pipes ( | ) ?", "q1"),
    J(38, "awaiting-verdict", "cadrage", "question", "Question : le test échoue-t-il ou avertit-il seulement ?", "q2"),
    J(38, "framing", "cadrage", "message", "Cadrage v2 : les 11 refus sont listés avec leurs identifiants de session.", "s-8845"),
    J(38, "framing", "Debussy", "session", "Session s-8845 terminée : cadrage v2 (3 min, 0,30 $)", "s-8845"),
    J(40, "framing", "Jean-Christophe", "question", "Réponse à « citer les 11 sessions ? » : Oui", "q0"),
    J(40, "framing", "Jean-Christophe", "verdict", "Ajuster : la preuve doit citer les 11 sessions, pas une moyenne."),
    J(41, "framing", "Debussy", "session", "Session s-8845 démarrée · profil cadrage", "s-8845"),
    J(42, "awaiting-verdict", "Debussy", "step", "Cadrage v1 en attente de ton verdict"),
    J(43, "framing", "cadrage", "question", "Question : citer les 11 sessions plutôt qu'une moyenne ?", "q0"),
    J(43, "framing", "Debussy", "session", "Session s-8843 terminée : cadrage v1 (3 min, 0,38 $)", "s-8843"),
    J(45, "framing", "Debussy", "session", "Session s-8843 démarrée · profil cadrage", "s-8843"),
    J(46, "framing", "Debussy", "step", "Tâche créée : revue quotidienne, 11 refus de commandes chaînées"),
  ],
});

// ─── si-0139 : construction, question ouverte ─────────────────────────────────────────────────
const B39 = T(86_000, 15_000, 430_000);
const C39 = T(52_000, 7_000, 170_000);
const si0139 = (): Base => ({
  task: "si-0139",
  description: "Émettre une alerte de quota avant d'atteindre 90 % de la fenêtre 7 jours, avec un événement au journal.",
  steps: [
    S("framing", "done", 5, 0, C39),
    S("awaiting-verdict", "done", 52, 52),
    S("building", "now", 14, 0, B39),
    S("review", "planned", 8, 0, T(60_000, 8_000, 300_000)),
    S("landing", "planned", 4, 0, T(10_000, 2_000, 40_000)),
    S("delivered", "planned", 0, 0),
  ],
  questions: [
    { id: "q1", from: "s-8847", step: "building", atMin: 3,
      text: "Seuil d'alerte à 80 % : te convient-il, ou préfères-tu un seuil réglable dans debussy.toml ?",
      context: "Le cadrage dit « avant 90 % » sans chiffre. Le seuil danger est codé à 90 % dans src/console.ts. Je continue sur 80 % en attendant, c'est réversible.",
      options: [
        { id: "80", label: "80 %, en dur", hint: "Aucune clé de config" },
        { id: "cfg", label: "Réglable dans debussy.toml", hint: "Clé quota.alert_percent, un test de plus" },
      ], status: "open",
      recommendation: { optionId: "80", why: "Un seuil en dur est réversible et évite une clé de config pour un besoin unique." },
      followups: [
        "Le seuil danger (90 %) est lui-même en dur dans console.ts : rester cohérent évite deux conventions.",
        "Passer en réglable ajoute la clé quota.alert_percent, sa validation et un test : environ 4 minutes de build en plus.",
      ] },
  ],
  diff: D("feat/v2-alerte-quota", "Branche feat/v2-alerte-quota, en cours", false,
    F("src/account.ts", "modified",
      ["@@ -31,6 +31,12 @@ export function quotaLevel",
        " export const QUOTA_DANGER = 90;",
        "+export const QUOTA_ALERT = 80;",
        " ",
        " export function quotaLevel(percent: number): \"ok\" | \"warn\" | \"danger\" {",
        "   if (percent >= QUOTA_DANGER) return \"danger\";",
        "+  if (percent >= QUOTA_ALERT) return \"warn\";",
        "   return \"ok\";",
        " }",
        "+",
        "+export const shouldAlert = (before: number, after: number) => before < QUOTA_ALERT && after >= QUOTA_ALERT;"]),
    F("test/quota.test.ts", "modified",
      ["@@ -18,3 +18,9 @@ describe(\"quota\", () => {",
        "   it(\"signale le danger à 90 %\", () => {",
        "     expect(quotaLevel(90)).toBe(\"danger\");",
        "   });",
        "+",
        "+  it(\"n'alerte qu'au franchissement de 80 %\", () => {",
        "+    expect(shouldAlert(79, 80)).toBe(true);",
        "+    expect(shouldAlert(80, 85)).toBe(false);",
        "+  });"]),
  ),
  evidence: {
    tests: [
      { id: "t1", suite: "quota", title: "signale le danger à 90 %", status: "pass", durationMs: 3 },
      { id: "t2", suite: "quota", title: "n'alerte qu'au franchissement de 80 %", status: "pass", durationMs: 4 },
      { id: "t3", suite: "quota", title: "écrit l'événement quota.alert au journal", status: "pending" },
    ],
    captures: [
      { id: "c1", kind: "result", title: "Tests du quota", ref: "s-8847", caption: "Session s-8847, il y a 6 min · simulé",
        lines: ["$ npm test -- quota", " ✓ signale le danger à 90 % (3 ms)", " ✓ n'alerte qu'au franchissement de 80 % (4 ms)", " ○ écrit l'événement quota.alert au journal", "", "2 passés · 1 en attente"] },
    ],
    journal: [{ id: "e-2802", at: "28 oct. 10:16", text: "Session s-8847 démarrée sur feat/v2-alerte-quota" }],
  },
  graph: {
    nodes: [
      N("n-orch", "orchestrator", "Orchestration", "mauricio", "building", "running", 0, { startedMin: 71, durationMin: 71 }),
      N("n-c", "cadrage", "Cadrage v1", "cadrage", "framing", "done", 1, { sessionId: "s-8832", startedMin: 71, durationMin: 5, tokens: C39, turns: 12 }),
      N("n-b", "build", "Construction", "dev-debussy", "building", "waiting-human", 2, { sessionId: "s-8847", startedMin: 14, durationMin: 14, tokens: B39, turns: 11 }),
      N("n-r", "review", "Review", "review", "review", "planned", 3),
      N("n-l", "landing", "Atterrissage", "debussy", "landing", "planned", 4),
    ],
    edges: [
      { id: "e1", from: "n-orch", to: "n-c", sent: { atMin: 71, summary: "Brief : alerte de quota", payload: "Problème décrit : prévenir avant que le quota 7 j ne soit atteint.\nProduis un cadrage court." },
        returned: { atMin: 66, summary: "Cadrage v1 : alerte avant 90 %", payload: "Changement : émettre une alerte avant 90 %.\nRisque : faible, lecture seule du quota." } },
      { id: "e2", from: "n-orch", to: "n-b", sent: { atMin: 14, summary: "Appliquer le cadrage validé", payload: "Cadrage v1 validé.\nBranche : feat/v2-alerte-quota." },
        returned: { atMin: 3, summary: "Question : 80 % ou seuil réglable ?", payload: "Le cadrage dit « avant 90 % » sans chiffre.\nJe continue sur 80 % en attendant." } },
      { id: "e3", from: "n-b", to: "n-r", planned: true, sent: { summary: "PR + diff à relire" } },
      { id: "e4", from: "n-r", to: "n-l", planned: true, sent: { summary: "PR relue, checks verts : fusionner" } },
    ],
  },
  journal: [
    J(3, "building", "dev-debussy", "question", "Question : 80 % ou seuil réglable dans debussy.toml ?", "q1"),
    J(9, "building", "dev-debussy", "message", "Alerte prévue à 80 % dans le cœur, événement quota.alert au journal.", "s-8847"),
    J(12, "building", "dev-debussy", "message", "Le seuil danger est codé à 90 % dans console.ts, pas dans le cœur.", "s-8847"),
    J(14, "building", "Debussy", "session", "Session s-8847 démarrée · profil build · feat/v2-alerte-quota", "s-8847"),
    J(14, "building", "Debussy", "step", "Construction commencée"),
    J(14, "awaiting-verdict", "Jean-Christophe", "verdict", "Go"),
    J(66, "awaiting-verdict", "Debussy", "step", "Cadrage v1 en attente de ton verdict"),
    J(66, "framing", "Debussy", "session", "Session s-8832 terminée : cadrage v1 (5 min, 0,29 $)", "s-8832"),
    J(71, "framing", "Debussy", "session", "Session s-8832 démarrée · profil cadrage", "s-8832"),
    J(71, "framing", "Debussy", "step", "Tâche créée : problème décrit, alerte de quota"),
  ],
});

// ─── si-0141 : construction, PR brouillon ─────────────────────────────────────────────────────
const B41 = T(196_000, 35_000, 920_000);
const C41 = T(58_000, 8_000, 200_000);
const si0141 = (): Base => ({
  task: "si-0141",
  description: "Raccourcir le message de décalage v1 à 72 caractères pour l'afficher tel quel dans la barre de menu.",
  steps: [
    S("framing", "done", 4, 0, C41),
    S("awaiting-verdict", "done", 33, 33),
    S("building", "now", 52, 0, B41),
    S("review", "planned", 8, 0, T(60_000, 8_000, 300_000)),
    S("landing", "planned", 4, 0, T(10_000, 2_000, 40_000)),
    S("delivered", "planned", 0, 0),
  ],
  questions: [],
  diff: D("feat/v2-message-decalage", "PR #204 (brouillon)", false,
    F("src/update.ts", "modified",
      ["@@ -57,9 +57,12 @@ export function driftMessage",
        " export function driftMessage(behind: number, latest: string): string {",
        "-  return `Le cœur a ${behind} commits de retard sur origin/main (dernier : ${latest}). Mets-le à jour depuis la console.`;",
        "+  const msg = `Cœur en retard de ${behind} commit${behind > 1 ? \"s\" : \"\"} (${latest})`;",
        "+  return msg.length <= MAX_MESSAGE ? msg : msg.slice(0, MAX_MESSAGE - 1) + \"…\";",
        " }",
        "+",
        "+const MAX_MESSAGE = 72;"]),
    F("test/update.test.ts", "modified",
      ["@@ -40,3 +40,8 @@ describe(\"update\", () => {",
        "   it(\"décrit le décalage\", () => {",
        "     expect(driftMessage(3, \"9c1d0ab\")).toContain(\"3 commits\");",
        "   });",
        "+",
        "+  it(\"tient en 72 caractères\", () => {",
        "+    expect(driftMessage(120, \"9c1d0ab\").length).toBeLessThanOrEqual(72);",
        "+  });"]),
  ),
  evidence: {
    tests: [
      { id: "t1", suite: "update", title: "décrit le décalage", status: "pass", durationMs: 5 },
      { id: "t2", suite: "update", title: "tient en 72 caractères", status: "pass", durationMs: 4 },
      { id: "t3", suite: "contrat", title: "le plugin SwiftBar affiche le message", status: "pending" },
    ],
    captures: [
      { id: "c1", kind: "result", title: "Tests de contrat à -j 3", ref: "s-8841", caption: "Session s-8841, il y a 8 min · simulé",
        lines: ["$ npm test -- -j 3", " ✓ update (2 tests)", " ✓ framing (14 tests)", " … contrat (en cours)", "", "16 passés · 1 en cours"] },
    ],
    journal: [{ id: "e-2798", at: "28 oct. 09:38", text: "Session s-8841 démarrée sur feat/v2-message-decalage" }],
  },
  graph: {
    nodes: [
      N("n-orch", "orchestrator", "Orchestration", "mauricio", "building", "running", 0, { startedMin: 89, durationMin: 89 }),
      N("n-c", "cadrage", "Cadrage v1", "cadrage", "framing", "done", 1, { sessionId: "s-8822", startedMin: 89, durationMin: 4, tokens: C41, turns: 10 }),
      N("n-b", "build", "Construction", "dev-debussy", "building", "running", 2, { sessionId: "s-8841", startedMin: 52, durationMin: 52, tokens: B41, turns: 39 }),
      N("n-r", "review", "Review", "review", "review", "planned", 3),
      N("n-l", "landing", "Atterrissage", "debussy", "landing", "planned", 4),
    ],
    edges: [
      { id: "e1", from: "n-orch", to: "n-c", sent: { atMin: 89, summary: "Brief : message de décalage", payload: "Signal : le message de décalage v1 est trop long pour la barre de menu." },
        returned: { atMin: 85, summary: "Cadrage v1 : limite de 72 caractères" } },
      { id: "e2", from: "n-orch", to: "n-b", sent: { atMin: 52, summary: "Appliquer le cadrage validé", payload: "Cadrage v1 validé.\nBranche : feat/v2-message-decalage." } },
      { id: "e3", from: "n-b", to: "n-r", planned: true, sent: { summary: "PR + diff à relire" } },
      { id: "e4", from: "n-r", to: "n-l", planned: true, sent: { summary: "PR relue, checks verts : fusionner" } },
    ],
  },
  journal: [
    J(5, "building", "dev-debussy", "message", "Compris : 72 caractères max, je l'ajoute au test.", "s-8841"),
    J(6, "building", "Jean-Christophe", "message", "Garde le message sous 72 caractères, on l'affiche dans la barre de menu."),
    J(8, "building", "dev-debussy", "message", "Les tests de contrat passent à -j 3. Je rédige le message de session.", "s-8841"),
    J(30, "building", "Debussy", "pr", "PR #204 ouverte (brouillon), checks en cours", "#204"),
    J(52, "building", "Debussy", "session", "Session s-8841 démarrée · profil build · feat/v2-message-decalage", "s-8841"),
    J(52, "building", "Debussy", "step", "Construction commencée"),
    J(52, "awaiting-verdict", "Jean-Christophe", "verdict", "Go"),
    J(85, "awaiting-verdict", "Debussy", "step", "Cadrage v1 en attente de ton verdict"),
    J(89, "framing", "Debussy", "session", "Session s-8822 démarrée · profil cadrage", "s-8822"),
    J(89, "framing", "Debussy", "step", "Tâche créée : revue hebdomadaire"),
  ],
});

// ─── si-0137 : review, PR ouverte, checks verts ───────────────────────────────────────────────
const C37 = T(74_000, 11_000, 260_000);
const B37 = T(150_000, 28_000, 720_000);
const R37 = T(70_000, 9_000, 320_000);
const si0137 = (): Base => ({
  task: "si-0137",
  description: "Relâcher le verrou d'atterrissage quand la fusion échoue, pour que la file suivante ne reste pas bloquée.",
  steps: [
    S("framing", "done", 7, 0, C37),
    S("awaiting-verdict", "done", 41, 41),
    S("building", "done", 17, 0, B37),
    S("review", "now", 21, 0, R37),
    S("landing", "planned", 4, 0, T(10_000, 2_000, 40_000)),
    S("delivered", "planned", 0, 0),
  ],
  questions: [],
  diff: D("PR #201", "PR #201 ouverte, checks verts", false,
    F("src/landing.ts", "modified",
      ["@@ -88,10 +88,14 @@ export async function land",
        "   const lock = await acquireLock(branch);",
        "-  await merge(branch);",
        "-  await releaseLock(lock);",
        "+  try {",
        "+    await merge(branch);",
        "+  } finally {",
        "+    await releaseLock(lock);",
        "+  }",
        "   return verify(branch);",
        " }"]),
    F("test/landing.test.ts", "modified",
      ["@@ -61,3 +61,9 @@ describe(\"land\", () => {",
        "   it(\"fusionne et relâche le verrou\", async () => {",
        "     await expect(land(\"feat/x\")).resolves.toBeTruthy();",
        "   });",
        "+",
        "+  it(\"relâche le verrou si la fusion échoue\", async () => {",
        "+    mergeMock.mockRejectedValueOnce(new Error(\"conflit\"));",
        "+    await expect(land(\"feat/x\")).rejects.toThrow(\"conflit\");",
        "+    expect(lockHeld(\"feat/x\")).toBe(false);",
        "+  });"]),
  ),
  evidence: {
    tests: [
      { id: "t1", suite: "landing", title: "fusionne et relâche le verrou", status: "pass", durationMs: 12 },
      { id: "t2", suite: "landing", title: "relâche le verrou si la fusion échoue", status: "pass", durationMs: 9 },
      { id: "t3", suite: "landing", title: "reprend un atterrissage interrompu", status: "pass", durationMs: 15 },
    ],
    captures: [
      { id: "c1", kind: "result", title: "Checks de la PR #201", ref: "#201", caption: "gh pr checks 201 · simulé",
        lines: ["$ gh pr checks 201", "test        pass   1m12s", "typecheck   pass   0m41s", "lint        pass   0m18s"] },
      { id: "c2", kind: "result", title: "Test de contrat : verrou relâché en échec", ref: "s-8838", caption: "Session s-8838 · simulé",
        lines: ["$ npm test -- landing", " ✓ fusionne et relâche le verrou (12 ms)", " ✓ relâche le verrou si la fusion échoue (9 ms)", " ✓ reprend un atterrissage interrompu (15 ms)", "", "3 passés · verrou libre après échec : oui"] },
    ],
    journal: [{ id: "e-2811", at: "28 oct. 10:09", text: "Session s-8838 (review) démarrée sur la PR #201" }],
  },
  graph: {
    nodes: [
      N("n-orch", "orchestrator", "Orchestration", "mauricio", "review", "running", 0, { startedMin: 86, durationMin: 86 }),
      N("n-c", "cadrage", "Cadrage v2", "cadrage", "framing", "done", 1, { sessionId: "s-8820", startedMin: 86, durationMin: 7, tokens: C37, turns: 18 }),
      N("n-b", "build", "Construction", "dev-debussy", "building", "done", 2, { sessionId: "s-8832", startedMin: 38, durationMin: 17, tokens: B37, turns: 33 }),
      N("n-r", "review", "Review", "review", "review", "running", 3, { sessionId: "s-8838", startedMin: 21, durationMin: 21, tokens: R37, turns: 14 }),
      N("n-l", "landing", "Atterrissage", "debussy", "landing", "planned", 4),
    ],
    edges: [
      { id: "e1", from: "n-orch", to: "n-c", sent: { atMin: 86, summary: "Brief : verrou bloqué", payload: "Signal : un verrou d'atterrissage reste pris après un échec de fusion." },
        returned: { atMin: 79, summary: "Cadrage v2 : try/finally" } },
      { id: "e2", from: "n-orch", to: "n-b", sent: { atMin: 38, summary: "Appliquer le cadrage validé" },
        returned: { atMin: 21, summary: "PR #201 ouverte, tests verts", payload: "Fusion dans un try/finally.\nUn test couvre l'échec de fusion." } },
      { id: "e3", from: "n-b", to: "n-r", sent: { atMin: 21, summary: "PR + diff à relire", payload: "PR #201 · 2 fichiers · +13 −2" } },
      { id: "e4", from: "n-r", to: "n-l", planned: true, sent: { summary: "PR relue, checks verts : fusionner" } },
    ],
  },
  journal: [
    J(4, "review", "review", "message", "Le diff est minimal et couvre l'échec. Je vérifie la reprise après crash.", "s-8838"),
    J(21, "review", "Debussy", "session", "Session s-8838 démarrée · profil review", "s-8838"),
    J(21, "review", "Debussy", "step", "Review commencée"),
    J(21, "building", "Debussy", "pr", "PR #201 ouverte, checks verts", "#201"),
    J(38, "building", "Debussy", "session", "Session s-8832 démarrée · profil build", "s-8832"),
    J(38, "awaiting-verdict", "Jean-Christophe", "verdict", "Go"),
    J(79, "awaiting-verdict", "Debussy", "step", "Cadrage v2 en attente de ton verdict"),
    J(80, "framing", "Jean-Christophe", "verdict", "Ajuster : traiter aussi le cas du crash en cours de fusion."),
    J(86, "framing", "Debussy", "step", "Tâche créée : revue quotidienne"),
  ],
});

// ─── si-0133 : livrée ─────────────────────────────────────────────────────────────────────────
const C33 = T(46_000, 6_500, 160_000);
const B33 = T(135_000, 25_000, 610_000);
const R33 = T(52_000, 7_000, 210_000);
const L33 = T(9_000, 1_500, 36_000);
const si0133 = (): Base => ({
  task: "si-0133",
  description: "Décoder l'URL du cœur avec fileURLToPath pour que les chemins contenant un espace fonctionnent.",
  steps: [
    S("framing", "done", 5, 0, C33),
    S("awaiting-verdict", "done", 24, 24),
    S("building", "done", 8, 0, B33),
    S("review", "done", 2, 0, R33),
    S("landing", "done", 2, 0, L33),
    S("delivered", "done", 0, 0),
  ],
  questions: [],
  diff: D("PR #196", "PR #196 fusionnée", false,
    F("src/paths.ts", "modified",
      ["@@ -9,5 +9,6 @@ export function coreDir",
        " export function coreDir(): string {",
        "-  return new URL(\"..\", import.meta.url).pathname;",
        "+  return fileURLToPath(new URL(\"..\", import.meta.url));",
        " }",
        "+",
        "+export const withSpace = (p: string) => p.includes(\" \");"]),
    F("test/paths.test.ts", "added",
      ["@@ -0,0 +1,7 @@",
        '+import { describe, expect, it } from "vitest";',
        '+import { fileURLToPath } from "node:url";',
        "+",
        '+describe("chemins", () => {',
        '+  it("décode les espaces", () => {',
        '+    expect(fileURLToPath("file:///Users/jc/Mon%20Dossier/")).toBe("/Users/jc/Mon Dossier/");',
        "+  });",
        "+});"]),
  ),
  evidence: {
    tests: [
      { id: "t1", suite: "chemins", title: "décode les espaces", status: "pass", durationMs: 3 },
      { id: "t2", suite: "chemins", title: "le cœur démarre depuis un chemin avec espace", status: "pass", durationMs: 820 },
      { id: "t3", suite: "contrat", title: "suite complète", status: "pass", durationMs: 41_000 },
    ],
    captures: [
      { id: "c1", kind: "result", title: "Démarrage depuis un chemin avec espace", ref: "s-8830", caption: "Session s-8830 · simulé",
        lines: ["$ cd \"/Users/jc/Mon Dossier/debussy\"", "$ debussy start", "cœur démarré · port 4181", "instance : mauricio (v2)"] },
      { id: "c2", kind: "result", title: "Test de contrat vert", ref: "#196", caption: "Suite complète avant fusion · simulé",
        lines: ["$ npm test", " ✓ chemins (2 tests)", " ✓ contrat (41 tests)", "", "43 passés · 0 échec · 41 s"] },
    ],
    journal: [
      { id: "e-2778", at: "28 oct. 07:00", text: "Session s-8830 démarrée · profil build (cloud)" },
      { id: "e-2784", at: "28 oct. 09:51", text: "Version active : f5eee58, chemins du cœur (#196)" },
    ],
  },
  graph: {
    nodes: [
      N("n-orch", "orchestrator", "Orchestration", "mauricio", "delivered", "done", 0, { startedMin: 241, durationMin: 41 }),
      N("n-c", "cadrage", "Cadrage v1", "cadrage", "framing", "done", 1, { sessionId: "s-8819", startedMin: 241, durationMin: 5, tokens: C33, turns: 9 }),
      N("n-b", "build", "Construction", "dev-debussy", "building", "done", 2, { sessionId: "s-8830", startedMin: 210, durationMin: 8, tokens: B33, turns: 28 }),
      N("n-r", "review", "Review", "review", "review", "done", 3, { sessionId: "s-8831", startedMin: 202, durationMin: 2, tokens: R33, turns: 8 }),
      N("n-l", "landing", "Atterrissage", "debussy", "landing", "done", 4, { startedMin: 200, durationMin: 2, tokens: L33, turns: 4 }),
    ],
    edges: [
      { id: "e1", from: "n-orch", to: "n-c", sent: { atMin: 241, summary: "Brief : chemin avec espace" }, returned: { atMin: 236, summary: "Cadrage v1 : décoder l'URL" } },
      { id: "e2", from: "n-orch", to: "n-b", sent: { atMin: 210, summary: "Appliquer le cadrage validé" }, returned: { atMin: 202, summary: "PR #196 ouverte, tests verts" } },
      { id: "e3", from: "n-b", to: "n-r", sent: { atMin: 202, summary: "PR + diff à relire" }, returned: { atMin: 200, summary: "Aucune remarque bloquante" } },
      { id: "e4", from: "n-r", to: "n-l", sent: { atMin: 200, summary: "PR relue, checks verts : fusionner" }, returned: { atMin: 198, summary: "Fusionnée, vérifiée en production" } },
    ],
  },
  journal: [
    J(190, "delivered", "Debussy", "step", "Livré en production · délai 12 min"),
    J(190, "landing", "Debussy", "pr", "PR #196 fusionnée, vérification réussie", "#196"),
    J(200, "landing", "Debussy", "step", "Atterrissage commencé"),
    J(200, "review", "review", "message", "Aucune remarque bloquante.", "s-8831"),
    J(202, "review", "Debussy", "session", "Session s-8831 démarrée · profil review", "s-8831"),
    J(202, "building", "Debussy", "pr", "PR #196 ouverte, checks verts", "#196"),
    J(210, "building", "Debussy", "session", "Session s-8830 démarrée · profil build (cloud)", "s-8830"),
    J(210, "awaiting-verdict", "Jean-Christophe", "verdict", "Go"),
    J(234, "awaiting-verdict", "Debussy", "step", "Cadrage v1 en attente de ton verdict"),
    J(241, "framing", "Debussy", "step", "Tâche créée : problème décrit"),
  ],
});

// ─── Générateur déterministe pour les autres cartes ───────────────────────────────────────────
const hash = (s: string) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
const sid = (seed: number) => `s-${8700 + (seed % 90)}`;
const slug = (s: string) => s.toLowerCase().normalize("NFD").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 28);
const PATHS: Record<Card["context"], string[]> = {
  self: ["src/console.ts", "src/session.ts", "prompts/dev-debussy.md"],
  data: ["queries/retention.sql", "dashboards/corridors.yml", "queries/revenu.sql"],
  tempo: ["src/duree.ts", "src/fuseaux.ts", "src/session.ts"],
};

function generic(card: Card): Base {
  const seed = hash(card.task);
  const rejected = card.step === "rejected";
  const k = rejected ? 1 : FLOW.indexOf(card.step as FlowStep);
  const dm = card.deliveryMin ?? 14;
  const dur: Record<FlowStep, number> = {
    framing: 4 + (seed % 5), "awaiting-verdict": 20 + ((seed >> 2) % 70),
    building: card.step === "delivered" ? Math.round(dm * 0.5) : 12 + ((seed >> 4) % 14),
    review: card.step === "delivered" ? Math.round(dm * 0.3) : 6 + ((seed >> 3) % 6),
    landing: card.step === "delivered" ? dm - Math.round(dm * 0.5) - Math.round(dm * 0.3) : 3 + ((seed >> 5) % 3),
    delivered: 0,
  };
  const jitter = (t: Tokens, n: number): Tokens => { const f = 0.9 + ((seed >> n) % 21) / 100; return T(Math.round(t.in * f), Math.round(t.out * f), Math.round(t.cache * f)); };

  const steps: StepMetric[] = FLOW.map((id, i) => {
    const est = estimate(id);
    if (rejected && i > 1) return S(id, "planned", 0, 0);
    if (i < k || (rejected && i === 1)) return id === "awaiting-verdict" ? S(id, "done", dur[id], dur[id]) : id === "delivered" ? S(id, "done", 0, 0) : S(id, "done", dur[id], 0, jitter(est.tk, i));
    if (i === k) {
      if (id === "awaiting-verdict") return S(id, "now", card.sinceMin, card.sinceMin);
      const f = Math.min(1, card.sinceMin / Math.max(est.min, 1));
      return S(id, "now", card.sinceMin, 0, T(Math.round(est.tk.in * f), Math.round(est.tk.out * f), Math.round(est.tk.cache * f)));
    }
    return id === "awaiting-verdict" ? S(id, "planned", est.min, est.min) : S(id, "planned", est.min, 0, est.tk);
  });
  const tokOf = (id: FlowStep) => steps.find((s) => s.step === id)!;

  // Chronologie : t = minutes depuis la création de la carte.
  const age = steps.filter((s) => s.status !== "planned").reduce((a, s) => a + s.min, 0);
  const base = card.step === "delivered" || rejected ? card.sinceMin : 0;
  const starts: Record<string, number> = {};
  let t = 0;
  for (const s of steps) { starts[s.step] = t; if (s.status !== "planned") t += s.min; }
  const ago = (tt: number) => Math.max(0, Math.round(age - tt + base));

  const cadId = card.step === "framing" && card.session ? card.session : sid(seed);
  const buildId = card.step === "building" && card.session ? card.session : sid(seed >> 3);
  const reviewId = card.step === "review" && card.session ? card.session : sid(seed >> 6);
  const v = card.framing?.version ?? 1;

  // Graphe
  const stateAt = (i: number): GraphNode["state"] => (rejected ? (i === 0 ? "done" : "planned") : i < k ? "done" : i === k ? (card.blocker ? "waiting-human" : "running") : "planned");
  const node = (id: string, role: GraphNode["role"], label: string, agent: string, step: FlowStep, i: number, col: number, session?: string): GraphNode => {
    const st = stateAt(i); const m = tokOf(step);
    return N(id, role, label, agent, step, st, col, st === "planned" ? {} : {
      ...(session ? { sessionId: session } : {}), startedMin: ago(starts[step] ?? 0), durationMin: m.min, tokens: m.tokens, turns: Math.max(3, Math.round(m.min * 1.6)),
    });
  };
  const nodes: GraphNode[] = [
    N("n-orch", "orchestrator", "Orchestration", "mauricio", rejected ? "awaiting-verdict" : card.step, card.step === "delivered" || rejected ? "done" : k === 1 ? "waiting-human" : "running", 0, { startedMin: ago(0), durationMin: age }),
    node("n-c", "cadrage", `Cadrage v${v}`, "cadrage", "framing", 0, 1, cadId),
  ];
  if (!rejected) nodes.push(
    node("n-b", "build", "Construction", "dev-debussy", "building", 2, 2, buildId),
    node("n-r", "review", "Review", "review", "review", 3, 3, reviewId),
    node("n-l", "landing", "Atterrissage", "debussy", "landing", 4, 4),
  );
  const planned = (id: string) => nodes.find((n) => n.id === id)?.state === "planned";
  const edges: GraphEdge[] = [{
    id: "e1", from: "n-orch", to: "n-c",
    sent: { atMin: ago(starts.framing ?? 0), summary: `Brief : ${card.trigger}`, payload: `Déclencheur : ${card.trigger}.\nProduis un cadrage court : « ${card.title} ».` },
    ...(k > 0 ? { returned: { atMin: ago(starts["awaiting-verdict"] ?? 0), summary: `Cadrage v${v} proposé`, ...(card.framing ? { payload: `Problème : ${card.framing.fields.problem}\nChangement : ${card.framing.fields.change}` } : {}) } } : {}),
  }];
  if (!rejected) {
    const e = (id: string, from: string, to: string, sent: string, ret: string, step: FlowStep): GraphEdge => ({
      id, from, to, ...(planned(to) ? { planned: true } : {}), sent: { ...(planned(to) ? {} : { atMin: ago(starts[step] ?? 0) }), summary: sent },
      ...(!planned(from) && nodes.find((n) => n.id === from)?.state === "done" ? { returned: { atMin: ago((starts[step] ?? 0)), summary: ret } } : {}),
    });
    edges.push(
      e("e2", "n-orch", "n-b", "Appliquer le cadrage validé", card.pr ? `PR #${card.pr.n} ouverte` : "Construction terminée", "building"),
      e("e3", "n-b", "n-r", "PR + diff à relire", "Aucune remarque bloquante", "review"),
      e("e4", "n-r", "n-l", "PR relue, checks verts : fusionner", "Fusionnée, vérifiée", "landing"),
    );
  }

  // Questions : 0 ou 1
  const questions: CardQuestion[] = [];
  if (card.task === "si-0143") {
    // Le plus ancien cadrage à trancher de Self : deux questions ouvertes, pour montrer « Répondre d'abord » sur l'Accueil.
    questions.push(
      { id: "q1", from: cadId, step: "awaiting-verdict", atMin: Math.min(card.sinceMin, 120), text: "Une preuve doit-elle citer la ligne de journal ou l'identifiant d'événement ?", context: "Les deux sont stables, mais la ligne change quand le journal est compacté.",
        options: [{ id: "id", label: "L'identifiant d'événement", hint: "<at>:<type>:<rang>" }, { id: "ligne", label: "Le numéro de ligne" }], status: "open",
        recommendation: { optionId: "id", why: "L'identifiant survit à un compactage du journal ; un numéro de ligne devient faux sans prévenir." } },
      { id: "q2", from: cadId, step: "awaiting-verdict", atMin: Math.min(card.sinceMin, 120), text: "Un cadrage sans preuve vérifiable doit-il être refusé ou seulement signalé ?", context: "Aujourd'hui 5 cadrages sur 12 n'ont aucune référence : un refus les renverrait au cadreur à chaque fois.",
        options: [{ id: "refuse", label: "Refuser", hint: "FramingError, le cadreur recommence" }, { id: "warn", label: "Signaler seulement", hint: "Avertissement dans la fiche" }], status: "open",
        recommendation: { optionId: "refuse", why: "Un simple signalement serait ignoré : c'est ce qui se passe déjà avec 5 cadrages sur 12." } },
    );
  } else if (card.step === "building" && card.blocker) {
    questions.push({ id: "q1", from: buildId, step: "building", atMin: Math.min(3, card.sinceMin), text: "Le périmètre du cadrage est ambigu sur ce point : quel comportement garder ?",
      context: card.blocker, options: [{ id: "a", label: "Garder le comportement actuel" }, { id: "b", label: "Appliquer la nouvelle règle partout" }], status: "open",
      recommendation: { optionId: "a", why: "Le cadrage ne demande pas de changer le comportement existant." },
      followups: ["Le comportement actuel est couvert par 3 tests ; la nouvelle règle en casserait 1.", "Je peux faire l'autre choix dans une carte séparée, sans bloquer celle-ci."] });
  } else if (k >= 2 && !rejected && seed % 3 === 0) {
    questions.push({ id: "q1", from: buildId, step: "building", atMin: ago(starts.building ?? 0) - 2, text: "Faut-il aussi couvrir le cas limite relevé pendant la construction ?",
      options: [{ id: "yes", label: "Oui" }, { id: "no", label: "Non, hors périmètre" }], status: "answered", answer: { optionId: "no", atMin: ago(starts.building ?? 0) - 4 } });
  }

  // Diff et preuves : seulement à partir de la construction
  const built = k >= 2 && !rejected;
  const pathList: string[] = PATHS[card.context] ?? [];
  const path = pathList[seed % 3] ?? "src/index.ts";
  const diff: Diff | undefined = built ? D(`feat/v2-${slug(card.title)}`, card.pr ? `PR #${card.pr.n}` : "Branche de construction", false,
    F(path, "modified", [`@@ -${20 + (seed % 40)},6 +${20 + (seed % 40)},9 @@ ${card.title}`,
      " // ...", "-  return legacy(value);", "+  const checked = validate(value);", "+  if (!checked.ok) return fallback(value);", "+  return normalize(checked.value);", " }"])) : undefined;
  const tests: TestResult[] = built ? [
    { id: "t1", suite: "unitaires", title: "cas nominal", status: "pass", durationMs: 4 + (seed % 9) },
    { id: "t2", suite: "unitaires", title: "cas limite relevé au cadrage", status: "pass", durationMs: 6 + (seed % 7) },
    { id: "t3", suite: "contrat", title: "suite complète", status: k >= 3 ? "pass" : "pending", ...(k >= 3 ? { durationMs: 30_000 + seed % 9000 } : {}) },
  ] : [];
  const captures: Capture[] = built ? [{ id: "c1", kind: "result", title: "Sortie des tests", caption: "Simulé", lines: ["$ npm test", ` ✓ cas nominal`, ` ✓ cas limite relevé au cadrage`, k >= 3 ? " ✓ suite complète" : " … suite complète (en cours)"] }] : [];

  // Journal
  const j: JournalEvent[] = [];
  const add = (tt: number, step: StepId, who: string, kind: JournalEvent["kind"], text: string, ref?: string) => j.push({ ...J(ago(tt), step, who, kind, text, ref) });
  add(0, "framing", "Debussy", "step", `Tâche créée : ${card.trigger}`);
  add(0, "framing", "Debussy", "session", `Session ${cadId} démarrée · profil cadrage`, cadId);
  if (k >= 1) add(starts["awaiting-verdict"] ?? 0, "awaiting-verdict", "Debussy", "step", `Cadrage v${v} en attente de ton verdict`);
  if (rejected) add(starts["awaiting-verdict"]! + dur["awaiting-verdict"], "awaiting-verdict", "Jean-Christophe", "verdict", "Rejeter : hors périmètre.");
  if (k >= 2 && !rejected) add(starts.building ?? 0, "awaiting-verdict", "Jean-Christophe", "verdict", "Go");
  if (k >= 2 && !rejected) { add(starts.building ?? 0, "building", "Debussy", "session", `Session ${buildId} démarrée · profil build`, buildId); add(starts.building ?? 0, "building", "Debussy", "step", "Construction commencée"); }
  if (k >= 2 && card.pr) add((starts.building ?? 0) + Math.round(tokOf("building").min * 0.7), "building", "Debussy", "pr", `PR #${card.pr.n} ouverte${card.pr.state === "draft" ? " (brouillon)" : ""}`, `#${card.pr.n}`);
  if (card.blocker && questions[0]) j.push(J(questions[0].atMin, "building", "dev-debussy", "question", questions[0].text, "q1"));
  if (k >= 3) { add(starts.review ?? 0, "review", "Debussy", "session", `Session ${reviewId} démarrée · profil review`, reviewId); add(starts.review ?? 0, "review", "Debussy", "step", "Review commencée"); }
  if (k >= 4) add(starts.landing ?? 0, "landing", "Debussy", "step", "Atterrissage : fusion et vérification");
  if (k >= 5) add(starts.delivered ?? 0, "delivered", "Debussy", "step", `Livré en production${card.deliveryMin ? ` · délai ${card.deliveryMin} min` : ""}`);
  j.sort((a, b) => a.atMin - b.atMin);

  return {
    task: card.task,
    description: card.framing ? `${card.framing.fields.change}` : `${card.title}. Le cadrage est en cours de rédaction.`,
    steps, questions, ...(diff ? { diff } : {}),
    evidence: { tests, captures, journal: built ? [{ id: `e-${card.task}`, at: "28 oct.", text: `Session ${buildId} · ${card.title}` }] : [] },
    graph: { nodes, edges }, journal: j,
  };
}

// ─── API ──────────────────────────────────────────────────────────────────────────────────────
const HAND: Record<string, { step: StepId; make: () => Base }> = {
  "si-0142": { step: "awaiting-verdict", make: si0142 },
  "si-0139": { step: "building", make: si0139 },
  "si-0141": { step: "building", make: si0141 },
  "si-0137": { step: "review", make: si0137 },
  "si-0133": { step: "delivered", make: si0133 },
};

// Post-mortem : seulement en atterrissage ou livré. Textes écrits pour si-0133 et si-0135, déduits des chiffres pour les autres.
const TARGET_MIN = 15;
function postmortemFor(card: Card, d: Base): Postmortem | undefined {
  if (card.step !== "landing" && card.step !== "delivered") return undefined;
  const expected = card.framing?.fields.expectedEffect ?? "Effet attendu non renseigné au cadrage.";
  const cost = r2(d.steps.reduce((a, s) => a + s.cost, 0));
  const dm = card.deliveryMin ?? 0;
  const base = { deliveryMin: dm, targetMin: TARGET_MIN, cost, expected };
  if (card.task === "si-0135") return { ...base, outcome: "partiel", deliveryMin: card.deliveryMin ?? 17,
    observed: "À constater après la bascule : la reprise de file ne se vérifie qu'au prochain redémarrage du cœur.",
    wentWell: ["Les tests de reprise passent en local et en CI.", "La PR #199 est restée sous 40 lignes de diff."],
    toImprove: ["Le délai de 17 min dépasse la cible de 15 : le build a attendu une suite de tests déjà en cours."], followups: [] };
  if (card.task === "si-0133") return { ...base, outcome: "atteint",
    observed: "Le cœur démarre depuis un chemin contenant un espace ; aucun nouvel échec de démarrage au journal depuis la mise en production.",
    wentWell: ["Livré en 12 min, 3 min sous la cible.", "Un test de non-régression sur fileURLToPath couvre le cas.", "Review sans remarque bloquante."],
    toImprove: ["Le cadrage a attendu 24 min un verdict : la part d'attente humaine est de loin la plus grosse."], followups: [] };
  const seed = hash(card.task);
  const hit = dm <= TARGET_MIN;
  const partial = seed % 3 === 0 || !hit;
  const follow = seed % 5 === 0 ? [{ id: `si-0${145 + (seed % 4)}`, title: `Prolonger : ${card.title}`.slice(0, 48), kind: "carte" as const }] : [];
  return { ...base, outcome: partial ? "partiel" : "atteint",
    observed: partial ? "Effet constaté sur le cas principal ; un cas limite reste à surveiller sur la prochaine semaine." : "Effet constaté dès la première semaine : plus de relance humaine sur ce cas.",
    wentWell: [hit ? `Livré en ${dm} min, sous la cible de ${TARGET_MIN} min.` : "Tests verts du premier coup.", "Périmètre tenu : aucun fichier hors cadrage."],
    toImprove: partial ? [hit ? "Un cas limite n'était pas couvert par le cadrage." : `Délai de ${dm} min, ${dm - TARGET_MIN} min au-dessus de la cible.`] : [], followups: follow };
}

// ─── Lot 4 : pistes, runs de tests, écrans, métriques ─────────────────────────────────────────
const lc = (fr: string, en: string): Loc => ({ fr, en });
type Tone = NonNullable<ScreenBlock["tone"]>;
// Bloc d'écran : X("banner", "fr", "en", "warn") ; la valeur (chart, badge, row) passe en 5e argument.
const X = (t: ScreenBlock["t"], fr?: string, en?: string, tone?: Tone, value?: string): ScreenBlock => ({
  t, ...(fr !== undefined ? { text: lc(fr, en ?? fr) } : {}), ...(tone ? { tone } : {}), ...(value !== undefined ? { value } : {}),
});
const SC = (id: string, name: string, ...blocks: ScreenBlock[]): ScreenSpec => ({ id, name, blocks });

// Progression d'un run : suites remplies dans l'ordre, échecs révélés à mi-suite. Pure : le composable l'applique à chaque tick.
export function deriveRun(run: TestRun, done: number): TestRun {
  const d = Math.max(0, Math.min(run.total, done));
  let start = 0;
  const bounds = run.suites.map((s) => { const b = { name: s.name, start, total: s.total }; start += s.total; return b; });
  const at = (f: TestFailure) => { const b = bounds.find((x) => x.name === f.suite); return b ? b.start + Math.ceil(b.total / 2) : run.total; };
  const failures = run.failures.filter((f) => d >= run.total || d >= at(f));
  const suites = run.suites.map((s, i) => ({ name: s.name, total: s.total, done: Math.max(0, Math.min(s.total, d - (bounds[i]?.start ?? 0))), failed: failures.filter((f) => f.suite === s.name).length }));
  const skipped = d >= run.total ? run.skipped : 0;
  return { ...run, done: d, suites, failures, skipped, failed: failures.length, passed: Math.max(0, d - failures.length - skipped) };
}

type RunOpts = { id: string; label: string; commit: string; trigger: TestRun["trigger"]; state: TestRun["state"]; outcome?: "pass" | "fail"; startedMin: number; durationSec?: number; suites: [string, number][]; done?: number; skipped?: number; failures?: TestFailure[]; log?: string[] };
const R = (o: RunOpts): TestRun => {
  const total = o.suites.reduce((a, s) => a + s[1], 0);
  const raw: TestRun = {
    id: o.id, label: o.label, commit: o.commit, trigger: o.trigger, state: o.state, ...(o.outcome ? { outcome: o.outcome } : {}),
    startedMin: o.startedMin, ...(o.durationSec !== undefined ? { durationSec: o.durationSec } : {}),
    total, done: o.done ?? total, passed: 0, failed: 0, skipped: o.skipped ?? 0,
    suites: o.suites.map(([name, t]) => ({ name, total: t, done: 0, failed: 0 })), failures: o.failures ?? [], ...(o.log ? { log: o.log } : {}),
  };
  return deriveRun(raw, raw.done);
};
const FAIL = (id: string, test: string, suite: string, file: string, line: number, message: string, stack: string[], expected?: string, actual?: string): TestFailure => ({
  id, test, suite, file, line, message, ...(expected !== undefined ? { expected } : {}), ...(actual !== undefined ? { actual } : {}), stack,
});

const hex = (seed: number) => (Math.imul(seed, 2654435761) >>> 0).toString(16).padStart(8, "0").slice(0, 7);

const runsFor = (card: Card): TestRun[] => {
  switch (card.task) {
    case "si-0142": return [R({ id: "r-0142-1", label: "Tests de chartes — avant le diff", commit: "a3f9c21", trigger: "manuel", state: "fail", startedMin: 40, durationSec: 6,
      suites: [["chartes/dev", 3], ["chartes/review", 2]],
      failures: [
        FAIL("f1", "la charte dev impose une commande par appel Bash", "chartes/dev", "test/chartes.test.ts", 14, "La charte dev ne contient pas la règle « une commande par appel ».",
          ["at Object.<anonymous> (test/chartes.test.ts:14:38)", "at runTest (node_modules/vitest/dist/runners.js:781:7)", "at runSuite (node_modules/vitest/dist/runners.js:912:15)", "at runFiles (node_modules/vitest/dist/runners.js:964:5)", "at startTests (node_modules/vitest/dist/runners.js:973:3)"],
          "chaîne contenant « Une commande par appel Bash »", "prompts/dev-debussy.md (38 lignes) sans la mention"),
        FAIL("f2", "la charte review rappelle de refuser les commandes chaînées", "chartes/review", "test/chartes.test.ts", 21, "La charte review ne mentionne ni « && » ni « ; ».",
          ["at Object.<anonymous> (test/chartes.test.ts:21:41)", "at runTest (node_modules/vitest/dist/runners.js:781:7)", "at runSuite (node_modules/vitest/dist/runners.js:912:15)", "at runFiles (node_modules/vitest/dist/runners.js:964:5)", "at startTests (node_modules/vitest/dist/runners.js:973:3)"],
          "au moins une occurrence de « && »", "0 occurrence dans prompts/review.md"),
      ],
      log: ["$ npx vitest run test/chartes.test.ts", " RUN  v2.1.4 /debussy/mauricio", " ✓ chartes/dev > charge prompts/dev-debussy.md", " ✗ chartes/dev > la charte dev impose une commande par appel Bash", " ✓ chartes/dev > la charte dev reste sous 60 lignes", " ✓ chartes/review > charge prompts/review.md", " ✗ chartes/review > la charte review rappelle de refuser les commandes chaînées",
        " FAIL  2 tests : rouge attendu avant le diff (la règle n'existe pas encore)", " Test Files  1 failed (1)", "      Tests  2 failed | 3 passed (5)", "   Duration  6.1s"] })];
    case "si-0139": return [
      R({ id: "r-0139-2", label: "Suite quota — branche", commit: "e41b7d0", trigger: "push", state: "running", outcome: "pass", startedMin: 1, done: 31,
        suites: [["quota/seuils", 14], ["quota/bandeau", 12], ["quota/réglages", 10], ["quota/i18n", 12]],
        log: ["$ npx vitest run test/quota", " RUN  v2.1.4 /debussy/mauricio", " ✓ quota/seuils > 71 % : aucun bandeau", " ✓ quota/seuils > 80 % : bandeau ambre", " ✓ quota/seuils > 90 % : bandeau rouge", " ✓ quota/bandeau > se ferme au clic", " ✓ quota/bandeau > réapparaît après 24 h", " ✓ quota/réglages > affiche la jauge", " … quota/réglages > lien vers le détail de consommation"]}),
      R({ id: "r-0139-1", label: "Suite quota — branche", commit: "c09aa35", trigger: "push", state: "fail", startedMin: 11, durationSec: 38,
        suites: [["quota/seuils", 14], ["quota/bandeau", 12], ["quota/réglages", 14]],
        failures: [FAIL("f1", "le bandeau ne s'affiche pas sous 80 %", "quota/bandeau", "test/quota.test.ts", 88, "Le bandeau est rendu à 71 % de quota.",
          ["at Object.<anonymous> (test/quota.test.ts:88:30)", "at renderHeader (src/account.ts:112:9)", "at runTest (node_modules/vitest/dist/runners.js:781:7)", "at runSuite (node_modules/vitest/dist/runners.js:912:15)"], "aucun élément [data-banner]", "1 élément [data-banner] (« Quota à 71 % »)")],
        log: ["$ npx vitest run test/quota", " ✓ quota/seuils (14)", " ✗ quota/bandeau > le bandeau ne s'affiche pas sous 80 %", " ✓ quota/réglages (14)", " Tests  1 failed | 39 passed (40)", "   Duration  38s", " Cause : seuil comparé en pourcentage entier (71 ≥ 70)"] })];
    case "si-0141": return [R({ id: "r-0141-1", label: "Suite mise à jour — brouillon PR #204", commit: "7d2e5b8", trigger: "push", state: "running", outcome: "fail", startedMin: 2, done: 18,
      suites: [["update/message", 22], ["update/barre-menu", 18], ["update/i18n", 14], ["update/migration", 8]],
      failures: [FAIL("f1", "le texte court tient en 24 caractères en anglais", "update/barre-menu", "test/update.test.ts", 57, "Le message anglais fait 31 caractères.",
        ["at Object.<anonymous> (test/update.test.ts:57:27)", "at runTest (node_modules/vitest/dist/runners.js:781:7)", "at runSuite (node_modules/vitest/dist/runners.js:912:15)", "at runFiles (node_modules/vitest/dist/runners.js:964:5)"], "longueur ≤ 24", "31 (« 3 updates behind v1, tap to review »)")],
      log: ["$ npx vitest run test/update.test.ts", " RUN  v2.1.4 /debussy/mauricio", " ✓ update/message > formate le décalage en commits", " ✓ update/message > pluralise « commit(s) »", " ✓ update/message > masque le message à 0 de décalage", " ✓ update/message > lien vers le journal des versions", " … update/barre-menu > le texte court tient en 24 caractères en anglais"] })];
    case "si-0137": return [
      R({ id: "r-0137-2", label: "Suite complète — review", commit: "b82d4f1", trigger: "review", state: "pass", startedMin: 24, durationSec: 47, suites: [["landing/verrou", 21], ["landing/reprise", 13], ["contrat", 9]] }),
      R({ id: "r-0137-1", label: "Suite complète — push", commit: "5fa0c3e", trigger: "push", state: "pass", startedMin: 46, durationSec: 44, suites: [["landing/verrou", 19], ["landing/reprise", 13], ["contrat", 9]] }),
    ];
    case "si-0133": return [R({ id: "r-0133-1", label: "Suite complète", commit: "9c4a1e6", trigger: "push", state: "pass", startedMin: 215, durationSec: 31, suites: [["chemins", 11], ["contrat", 9]] })];
  }
  if (["building", "review", "landing", "delivered"].includes(card.step)) {
    const seed = hash(card.task); const a = 10 + (seed % 14); const b = 6 + ((seed >> 3) % 8);
    return [R({ id: `r-${card.task}-1`, label: "Suite complète", commit: hex(seed), trigger: card.step === "review" ? "review" : "push", state: "pass", startedMin: Math.max(2, Math.min(card.sinceMin, 6 + (seed % 20))), durationSec: 24 + (seed % 30), suites: [["unitaires", a], ["contrat", b]] })];
  }
  return [];
};

const PISTES: Record<string, () => PisteSet> = {
  "si-0142": () => ({ question: "Comment éviter les commandes Bash chaînées dans les sessions de build ?", pistes: [
    { id: "p-chartes", title: "Règle dans les chartes", recommended: true, screens: [],
      summary: "Ajouter « une commande par appel Bash » aux chartes dev et review, avec un test qui échoue si la règle manque.",
      pros: ["Réversible en un revert, aucun effet sur la sécurité.", "Touche seulement prompts/dev-debussy.md et prompts/review.md.", "Le test de charte empêche la régression silencieuse."],
      cons: ["Repose sur l'obéissance du modèle : un refus reste possible.", "Les sessions deviennent un peu plus bavardes (~+6 % de tours)."] },
    { id: "p-hook", title: "Garde-fou dans le profil de permission",
      summary: "Un hook refuse l'appel contenant && ou ; avant exécution, avec un message d'aide qui explique la règle.",
      screens: [],
      pros: ["Fiable : indépendant du modèle, plus aucun appel chaîné.", "Le message d'aide corrige la session au premier refus."],
      cons: ["Touche debussy.toml, hors du périmètre de ce cadrage.", "Plus lourd à retirer ; peut bloquer des chaînes légitimes (cd && ls)."] },
  ] }),
  "si-0139": () => ({ question: "Quelle forme pour l'alerte de quota avant 90 % ?", pistes: [
    { id: "p-bandeau", title: "Bandeau ambre dans l'en-tête", recommended: true, session: "s-8847",
      summary: "Un bandeau ambre sous la barre d'en-tête dès 80 % de quota, fermable pour 24 h.",
      pros: ["Visible sans quitter la page.", "Réutilise le composant de bandeau existant."], cons: ["Pousse le contenu d'une ligne.", "Peut être fermé par réflexe."],
      screens: [
        SC("p-bandeau-1", "En-tête normal, quota à 71 %", X("bar", "Mauricio", "Mauricio"), X("title", "Pour toi", "For you"), X("badge", "Quota 71 %", "Quota 71%", "neutral"), X("row", "2 cartes à trancher", "2 cards to decide"), X("row", "1 session en cours", "1 running session")),
        SC("p-bandeau-2", "En-tête avec bandeau, quota à 82 %", X("bar", "Mauricio", "Mauricio"), X("banner", "Quota à 82 % : il reste 3 h 10 avant la limite.", "Quota at 82%: 3h10 left before the limit.", "warn"), X("title", "Pour toi", "For you"), X("badge", "Quota 82 %", "Quota 82%", "warn"), X("button", "Voir la consommation", "View usage")),
      ] },
    { id: "p-toast", title: "Pastille + toast", session: "s-8847",
      summary: "Une pastille de quota dans l'en-tête ; un toast discret au franchissement de 80 %.",
      pros: ["Ne déplace jamais la mise en page.", "Le toast attire l'œil au bon moment."], cons: ["Le toast disparaît : facile à manquer en plein travail.", "Deux mécanismes à tester au lieu d'un."],
      screens: [
        SC("p-toast-1", "Pastille à 71 %", X("bar", "Mauricio", "Mauricio"), X("badge", "71 %", "71%", "neutral"), X("title", "Pour toi", "For you"), X("row", "2 cartes à trancher", "2 cards to decide")),
        SC("p-toast-2", "Toast au franchissement de 80 %", X("bar", "Mauricio", "Mauricio"), X("badge", "82 %", "82%", "warn"), X("banner", "Quota à 80 %. Détails ?", "Quota at 80%. Details?", "warn"), X("title", "Pour toi", "For you"), X("button", "Voir", "View")),
      ] },
  ] }),
  "si-0141": () => ({ question: "Comment raccourcir le message de décalage v1 dans la barre de menu ?", chosen: "p-texte-court", pistes: [
    { id: "p-texte-court", title: "Texte court", recommended: true,
      summary: "Remplacer la phrase par « v1 : −3 » dans la barre de menu, détail au survol.",
      pros: ["Lisible tout de suite, pas d'apprentissage.", "Tient en 24 caractères dans les deux langues."], cons: ["Le « −3 » est cryptique sans le survol."],
      screens: [SC("p-texte-court-1", "Barre de menu, texte court", X("bar", "Debussy", "Debussy"), X("text", "v1 : −3", "v1: −3", "warn"), X("row", "3 commits de retard", "3 commits behind"), X("button", "Voir le détail", "View details"))] },
    { id: "p-icone", title: "Icône + compteur",
      summary: "Une icône de décalage suivie du nombre de commits, sans texte.",
      pros: ["Occupe le moins de place.", "Indépendant de la langue."], cons: ["Icône ambiguë pour un nouveau venu.", "Moins accessible sans libellé."],
      screens: [SC("p-icone-1", "Barre de menu, icône + compteur", X("bar", "Debussy", "Debussy"), X("badge", "↓ 3", "↓ 3", "warn"), X("row", "3 commits de retard", "3 commits behind"), X("button", "Voir le détail", "View details"))] },
  ] }),
  "da-0020": () => ({ question: "Comment présenter la rétention à 30 jours ?", pistes: [
    { id: "p-courbe", title: "Courbe par cohorte", recommended: true, session: "s-9102",
      summary: "Une courbe de rétention par cohorte mensuelle d'inscription, sur 30 jours.",
      pros: ["La forme de la chute se lit d'un coup d'œil.", "Compare facilement deux cohortes."], cons: ["Illisible au-delà de 6 cohortes superposées."],
      screens: [SC("p-courbe-1", "Rétention J+30 par cohorte", X("bar", "Corridors", "Corridors"), X("title", "Rétention à 30 jours", "30-day retention"), X("chart", "Courbes par cohorte", "Cohort curves", "accent", "6 cohortes"), X("badge", "J+30 : 41 %", "D+30: 41%", "ok"), X("button", "Exporter", "Export"))] },
    { id: "p-tableau", title: "Tableau de cohortes", session: "s-9102",
      summary: "Un tableau cohortes × jours, coloré selon le taux de rétention.",
      pros: ["Montre toutes les cohortes sans superposition.", "Valeurs exactes lisibles."], cons: ["La tendance se lit moins vite.", "Prend plus de hauteur."],
      screens: [SC("p-tableau-1", "Tableau des cohortes", X("bar", "Corridors", "Corridors"), X("title", "Rétention à 30 jours", "30-day retention"), X("row", "Sept. · 1 240 inscrits · 41 %", "Sep. · 1,240 sign-ups · 41%"), X("row", "Août · 1 310 inscrits · 38 %", "Aug. · 1,310 sign-ups · 38%"), X("row", "Juil. · 1 105 inscrits · 44 %", "Jul. · 1,105 sign-ups · 44%"), X("input", "Filtrer par corridor", "Filter by corridor"))] },
  ] }),
};

const visualFor = (card: Card): VisualEvidence | undefined => {
  const all = { devices: ["mobile", "desktop"] as ShotKey["devices"], langs: ["fr", "en"] as ShotKey["langs"], themes: ["light", "dark"] as ShotKey["themes"] };
  if (card.task === "si-0139") return { head: "e41b7d0", keys: [
    { id: "k-entete", name: "En-tête, quota à 82 %", commit: "e41b7d0", capturedMin: 6, ...all,
      expected: "Le bandeau ambre apparaît sous la barre, affiche « 82 % » et le temps restant ; la pastille de quota passe en ambre ; le contenu descend d'une ligne sans saut.",
      before: SC("k-entete-b", "Avant", X("bar", "Mauricio", "Mauricio"), X("title", "Pour toi", "For you"), X("badge", "Quota 82 %", "Quota 82%", "neutral"), X("row", "2 cartes à trancher", "2 cards to decide")),
      after: SC("k-entete-a", "Après", X("bar", "Mauricio", "Mauricio"), X("banner", "Quota à 82 % : il reste 3 h 10.", "Quota at 82%: 3h10 left.", "warn"), X("title", "Pour toi", "For you"), X("badge", "Quota 82 %", "Quota 82%", "warn"), X("row", "2 cartes à trancher", "2 cards to decide")) },
    { id: "k-reglages", name: "Page Réglages > Quota", commit: "c09aa35", capturedMin: 13, ...all,
      expected: "La jauge de quota reflète la même valeur que l'en-tête et le lien « Détail de consommation » est présent.",
      before: SC("k-reglages-b", "Avant", X("bar", "Réglages", "Settings"), X("title", "Quota", "Quota"), X("chart", "Jauge de quota", "Quota gauge", "accent", "82 %")),
      after: SC("k-reglages-a", "Après", X("bar", "Réglages", "Settings"), X("title", "Quota", "Quota"), X("chart", "Jauge de quota", "Quota gauge", "warn", "82 %"), X("button", "Détail de consommation", "Usage details")) },
  ] };
  if (card.task === "si-0141") return { head: "7d2e5b8", keys: [
    { id: "k-menu", name: "Barre de menu, décalage v1", commit: "7d2e5b8", capturedMin: 3, devices: ["desktop"], langs: ["fr", "en"], themes: ["light", "dark"],
      expected: "Le message passe de la phrase longue à « v1 : −3 » et reste sur une ligne ; le détail s'affiche au survol.",
      before: SC("k-menu-b", "Avant", X("bar", "Debussy", "Debussy"), X("text", "Ta version v1 a 3 commits de retard sur le cœur, mets à jour dès que possible.", "Your v1 copy is 3 commits behind the core, update soon.", "warn")),
      after: SC("k-menu-a", "Après", X("bar", "Debussy", "Debussy"), X("text", "v1 : −3", "v1: −3", "warn"), X("button", "Détail", "Details")) },
  ] };
  if (card.task === "da-0020") return { head: "9c1e4a7", keys: [
    { id: "k-retention", name: "Dashboard corridors, bloc rétention", commit: "3b7f0d2", capturedMin: 25, devices: ["desktop"], langs: ["fr"], themes: ["light", "dark"],
      expected: "Le bloc « Rétention à 30 jours » affiche la courbe de la cohorte de septembre et la valeur J+30.",
      before: SC("k-retention-b", "Avant", X("bar", "Corridors", "Corridors"), X("title", "Revenu", "Revenue"), X("chart", "Revenu par corridor", "Revenue by corridor", "accent")),
      after: SC("k-retention-a", "Après", X("bar", "Corridors", "Corridors"), X("title", "Revenu", "Revenue"), X("chart", "Revenu par corridor", "Revenue by corridor", "accent"), X("title", "Rétention à 30 jours", "30-day retention"), X("chart", "Courbe de la cohorte", "Cohort curve", "ok", "41 %")) },
  ] };
  return undefined;
};

// Métriques déterministes : tirées du diff (lignes, fichiers, taille) ; lint, types, complexité, dépendances, couverture simulés par carte.
const SIM: Record<string, { cov: number; lint: number; types: number; cx: number; deps: number }> = {
  "si-0142": { cov: 0.4, lint: 0, types: 0, cx: 3, deps: 0 }, "si-0141": { cov: -0.6, lint: 2, types: 0, cx: 9, deps: 0 },
  "si-0137": { cov: 0.8, lint: 0, types: 0, cx: 8, deps: 0 }, "si-0133": { cov: 0.2, lint: 0, types: 0, cx: 4, deps: 0 }, "si-0139": { cov: -0.3, lint: 1, types: 0, cx: 7, deps: 0 },
};
const metricState = (v: number, ref: number, dir: Metric["direction"]): Metric["state"] => {
  if (dir === "lower") return v <= ref * 1.25 ? "ok" : v <= Math.max(ref * 2, ref + 2) ? "warn" : "bad";
  return v >= ref - Math.max(Math.abs(ref) * 0.2, 0.3) ? "ok" : v >= ref - Math.max(Math.abs(ref) * 0.5, 1.5) ? "warn" : "bad";
};
const metricsFor = (card: Card, diff: Diff | undefined): Metric[] | undefined => {
  if (!diff) return undefined;
  const seed = hash(card.task);
  const sim = SIM[card.task] ?? { cov: ((seed % 15) - 4) / 10, lint: seed % 4 === 0 ? 1 : 0, types: 0, cx: 4 + (seed % 7), deps: seed % 9 === 0 ? 1 : 0 };
  const isTest = (f: DiffFile) => /(^|\/)test\//.test(f.path) || /\.test\./.test(f.path);
  const add = diff.files.reduce((a, f) => a + f.add, 0), del = diff.files.reduce((a, f) => a + f.del, 0);
  const testAdd = diff.files.filter(isTest).reduce((a, f) => a + f.add, 0), codeAdd = add - testAdd;
  const ratio = codeAdd > 0 ? r2(testAdd / codeAdd) : 0;
  const bytes = diff.files.reduce((a, f) => a + f.hunks.reduce((b, h) => b + h.lines.reduce((c, l) => c + l.text.length + 2, 0), 0), 0);
  const kb = Math.round(bytes / 102.4) / 10;
  const m = (id: string, label: string, value: number, reference: number, direction: Metric["direction"], unit?: string, note?: string): Metric => {
    const state = metricState(value, reference, direction);
    return { id, label, value, reference, direction, state, ...(unit ? { unit } : {}), ...(note ? { note } : state !== "ok" ? { note: `${direction === "lower" ? "Au-dessus" : "Sous"} la médiane des 20 dernières cartes (${reference}).` } : {}) };
  };
  return [
    m("loc-add", "Lignes ajoutées", add, 38, "lower"), m("loc-del", "Lignes supprimées", del, 14, "lower"),
    m("files", "Fichiers modifiés", diff.files.length, 3, "lower"),
    m("test-ratio", "Ratio tests / code", ratio, 0.55, "higher", undefined, ratio < 0.44 ? "Peu de tests pour le code ajouté : la médiane des 20 dernières cartes est à 0,55." : undefined),
    m("coverage", "Couverture (variation)", sim.cov, 0.3, "higher", "pt"),
    m("lint", "Alertes de lint", sim.lint, 0, "lower"), m("types", "Erreurs de types", sim.types, 0, "lower"),
    m("complexity", "Complexité max d'une fonction", sim.cx, 7, "lower", undefined, sim.cx > 8 ? "Une fonction dépasse 8 : à découper avant la fusion." : undefined),
    m("deps", "Dépendances ajoutées", sim.deps, 0, "lower"), m("diff-size", "Taille du diff", kb, 2.4, "lower", "Ko"),
  ];
};

function lot4(card: Card, d: Base): CardDetail {
  const ps = PISTES[card.task]?.();
  const visual = visualFor(card);
  const metrics = metricsFor(card, d.diff);
  return { ...d, runs: runsFor(card), ...(ps ? { pistes: ps } : {}), ...(visual ? { visual } : {}), ...(metrics ? { metrics } : {}) };
}

const memo = new Map<string, CardDetail>();
export function detailFor(card: Card): CardDetail {
  const key = `${card.task}:${card.step}`;
  let d = memo.get(key);
  if (!d) {
    const h = HAND[card.task];
    let b: Base = h && h.step === card.step ? h.make() : generic(card);
    const pm = postmortemFor(card, b);
    if (pm) b = { ...b, postmortem: pm };
    d = lot4(card, b);
    memo.set(key, d);
  }
  return d;
}
