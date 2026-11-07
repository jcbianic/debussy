// Modèle pur du board : regroupement par sujet et activité « vivante » des cartes. Aucune horloge, aucun Nuxt.
//
// Sujet : le thème que le cœur pose sur la carte quand il le connaît (capacité `themes`) ; à défaut, un sujet déduit
// du titre par des règles ordonnées (la première qui correspond gagne). Un sujet déduit se reconnaît à `inferred`.
// Vivant : une carte est vivante quand elle consomme du quota maintenant, c'est-à-dire qu'une session tourne pour elle.

import { stepLabel } from "./cards.ts";
import { L } from "./labels.ts";

export type SubjectCard = { task: string; title: string; theme?: string };
export type Subject = { name: string; inferred: boolean };

export const NO_SUBJECT = "Autres";
// Guildery sert « À classer » pour une carte sans thème (le mot de sa v1) : comme « Autres », il ferme la marche.
const LAST = new Set([NO_SUBJECT, "À classer"]);

// Ordre = priorité : « Fermer une carte » est une affaire de fermeture avant d'être une affaire de board.
const RULES: { name: string; test: RegExp }[] = [
  { name: "Fermeture", test: /\bferm(er|é|ée|eture)\b|\bclose\b|« ?fermer ?»/i },
  { name: "Livraison", test: /\blivr(é|ée|aison)\b|publication|atterri|atterrissage|\bsync\b/i },
  { name: "Board & cartes", test: /\bboard\b|carte repli|colonne|swimlane|\bcard ?tile\b|densité/i },
  { name: "Fiche de carte", test: /\bfiche\b|page de détail|détail d'une/i },
  { name: "Quota & compte", test: /quota|compte claude|\bcompte\b/i },
  { name: "Sessions", test: /\bsessions?\b|cadrage|framing|reprise/i },
  { name: "Console & instance", test: /console|favicon|branding|\brail\b|bandeau|\bheader\b|instance|version|icône|icone/i },
];

export function subjectOf(card: SubjectCard): Subject {
  if (card.theme) return { name: card.theme, inferred: false };
  const hit = RULES.find((r) => r.test.test(card.title));
  return { name: hit?.name ?? NO_SUBJECT, inferred: true };
}

export type Lane<T> = { subject: string; inferred: boolean; cards: T[] };

// Les sujets, du plus actif au moins actif : d'abord ceux qui ont des cartes vivantes, puis ceux qui ont des cartes
// non terminées, puis le nombre de cartes. « Autres » ferme toujours la marche.
export function lanesOf<T extends SubjectCard & { step: string }>(cards: T[], isLive: (c: T) => boolean, isTerminal: (c: T) => boolean): Lane<T>[] {
  const by = new Map<string, Lane<T>>();
  for (const c of cards) {
    const s = subjectOf(c);
    const lane = by.get(s.name) ?? { subject: s.name, inferred: s.inferred, cards: [] };
    lane.cards.push(c);
    by.set(s.name, lane);
  }
  const rank = (l: Lane<T>) => [l.cards.filter(isLive).length, l.cards.filter((c) => !isTerminal(c)).length, l.cards.length];
  return [...by.values()].sort((a, b) => {
    if (LAST.has(a.subject) !== LAST.has(b.subject)) return LAST.has(a.subject) ? 1 : -1;
    const [ra, rb] = [rank(a), rank(b)];
    return rb[0]! - ra[0]! || rb[1]! - ra[1]! || rb[2]! - ra[2]! || a.subject.localeCompare(b.subject);
  });
}

// Les `n` dernières cartes (sinceMin croissant : la plus récente d'abord), à plat ; les autres, dans leur ordre d'origine, pour l'archive.
export function splitRecent<T extends { sinceMin: number }>(cards: T[], n = 12): { recent: T[]; archive: T[] } {
  const recent = [...cards].sort((a, b) => a.sinceMin - b.sinceMin).slice(0, n);
  const kept = new Set(recent);
  return { recent, archive: cards.filter((c) => !kept.has(c)) };
}

// Ce qu'une carte consomme en ce moment. `where` : sur cette machine ou dans le nuage (ce qui pèse sur la machine).
export type Live = { id: string; role: string; minutes: number; costUsd?: number; budgetUsd?: number; where?: "local" | "cloud"; waitingHuman?: boolean };

// Une durée en minutes, dite en min, h ou j.
export const shortMinutes = (min: number) => (min < 60 ? `${Math.max(1, Math.round(min))} min` : min < 1440 ? `${Math.floor(min / 60)} h` : `${Math.floor(min / 1440)} j`);

// Le rôle d'une session d'orchestration, tel que sessions.ts (liveRoleLabel) le nomme : le seul que l'étape de la carte remplace.
const ORCHESTRATION = "Orchestration";

// La durée d'une session vivante. Une session d'orchestration que l'étape remplace (stage) dit le temps de la carte dans son étape
// (`sinceMin`), pas l'âge de la session, relancée à chaque réveil du tick ; les autres rôles gardent leurs minutes.
export type LiveStage = { step: string; phase?: string; sinceMin?: number };
export const liveMinutes = (l: Live, stage?: LiveStage): number => (stage && l.role === ORCHESTRATION ? stage.sinceMin ?? l.minutes : l.minutes);

// La ligne « ce que la carte consomme » : rôle · durée, sessions en plus, agents au travail sous l'orchestrateur, coût.
// Avec `stage` (l'étape de la carte), une session d'orchestration dit l'étape (stageVerb) au lieu d'« Orchestration » ; les autres rôles restent.
export function liveLine(live: Live[], agents?: number, stage?: LiveStage): string {
  const l = live[0];
  if (!l) return "";
  const role = stage && l.role === ORCHESTRATION ? stageVerb(stage.step, stage.phase) : l.role;
  const cost = live.reduce((n, x) => n + (x.costUsd ?? 0), 0);
  return `${role} · ${shortMinutes(liveMinutes(l, stage))}${live.length > 1 ? ` +${live.length - 1}` : ""}${agents && agents > 0 ? ` · ${L.tile.agents(agents)}` : ""}${cost > 0 ? ` · ${cost.toFixed(2)} $` : ""}`;
}

// La phase du journal d'une carte orchestrée (texte libre), rangée par préfixe de mot-clé, sans accents ni casse.
export type PhaseKey = "conception" | "plan" | "implementation" | "review" | "preuve";
const PHASE_PREFIXES: [string, PhaseKey][] = [["conception", "conception"], ["plan", "plan"], ["implementation", "implementation"], ["build", "implementation"], ["revue", "review"], ["review", "review"], ["relecture", "review"], ["preuve", "preuve"]];
export function phaseKey(phase?: string): PhaseKey | undefined {
  const p = (phase ?? "").normalize("NFD").replace(/\p{M}/gu, "").trim().toLowerCase();
  return p ? PHASE_PREFIXES.find(([prefix]) => p.startsWith(prefix))?.[1] : undefined;
}

// Les cartes en construction groupées par phase, dans un ordre fixe (jamais selon l'activité) ; les groupes vides
// n'apparaissent pas, et les cartes sans phase connue ferment la marche.
const PHASE_ORDER: PhaseKey[] = ["conception", "plan", "implementation", "review", "preuve"];
export function phaseLanesOf<T extends { orchestrated?: { phase?: string } }>(cards: T[]): Lane<T>[] {
  const by = new Map<PhaseKey | undefined, T[]>();
  for (const c of cards) {
    const k = phaseKey(c.orchestrated?.phase);
    by.set(k, [...(by.get(k) ?? []), c]);
  }
  const lanes: Lane<T>[] = PHASE_ORDER.map((k) => ({ subject: L.board.phaseGroup[k], inferred: false, cards: by.get(k) ?? [] }));
  lanes.push({ subject: L.board.noPhase, inferred: false, cards: by.get(undefined) ?? [] });
  return lanes.filter((l) => l.cards.length > 0);
}

// Le nom de l'étape pour la ligne « en cours » : le cadrage l'emporte sur la phase ; sinon la phase du journal (phaseKey), sinon l'étape.
export function stageVerb(step: string, phase?: string): string {
  if (step === "framing") return L.tile.stageFraming;
  const k = phaseKey(phase);
  return (k && L.tile.stage[k]) || stepLabel(step);
}

// Tâche → ses sessions vivantes, la plus ancienne d'abord. Une carte peut en avoir plusieurs (build + review).
export function liveByTask<S extends { task: string }>(sessions: S[], toLive: (s: S) => Live | null): Map<string, Live[]> {
  const out = new Map<string, Live[]>();
  for (const s of sessions) {
    const l = toLive(s);
    if (l) out.set(s.task, [...(out.get(s.task) ?? []), l]);
  }
  for (const l of out.values()) l.sort((a, b) => b.minutes - a.minutes);
  return out;
}

export type Burn = { sessions: number; costUsd: number; cards: number };
export const burnOf = (live: Map<string, Live[]>): Burn => {
  const all = [...live.values()].flat();
  return { sessions: all.length, costUsd: all.reduce((n, l) => n + (l.costUsd ?? 0), 0), cards: live.size };
};

// `go-sent` (Go transmis, propre à Guildery : le Go est donné, aucune session ne tourne) s'empile au-dessus de `building`.
// Colonnes empilées (bloc `board.columns` du workflow, commit 01f3168) : chaque colonne du board porte une ou plusieurs
// étapes, empilées verticalement. Les étapes que la configuration oublie gardent leur propre colonne, à la fin.
export type Stack = string[];
export const DEFAULT_STACKS: Stack[] = [["framing", "awaiting-verdict"], ["go-sent", "building", "validation", "review"], ["landing", "delivered", "closed", "rejected"]];
// Le board d'auto-amélioration (proposition 2026-11-03-d13) : la 3e colonne s'ouvre sur ce qui attend le Director (« À valider »), puis ce
// qui atterrit sans lui (« En atterrissage » : branche prête, bin/land), puis l'historique. Les boards de production gardent DEFAULT_STACKS.
export const SELF_STACKS: Stack[] = [["framing", "awaiting-verdict"], ["go-sent", "building", "review"], ["validation", "landing", "delivered", "closed", "rejected"]];
export const stacksFor = (kind: "self" | "production", stepIds: string[]): Stack[] => stacksOf(stepIds, kind === "self" ? SELF_STACKS : DEFAULT_STACKS);
export function stacksOf(stepIds: string[], config: Stack[] = DEFAULT_STACKS): Stack[] {
  const known = new Set(stepIds);
  const stacks = config.map((s) => s.filter((id) => known.has(id))).filter((s) => s.length);
  const placed = new Set(stacks.flat());
  return [...stacks, ...stepIds.filter((id) => !placed.has(id)).map((id) => [id])];
}

// Ce que fait une carte, en cinq états qu'on ne confond pas : elle attend l'humain, elle atterrit (bin/land, en file ou en
// cours : ce n'est pas une session), elle va atterrir (`landing-soon` : étape atterrissage d'une carte self, sans marqueur
// bin/land ni session : le tick l'atterrit à son prochain passage, elle n'est pas à l'arrêt), elle tourne (une session
// consomme du quota), elle attend de démarrer (`pending` : étape active sans session depuis moins de PENDING_MIN, le Go vient
// d'être donné), ou elle est à l'arrêt (étape active sans session depuis plus longtemps). `known: false` = le cœur ne dit pas
// ses sessions : jamais « en attente » ni « à l'arrêt ». Le cœur dit « atterrissage » de lui-même (`landing`) : une preuve
// positive, valable même quand ses sessions sont inconnues.
export type Activity = "needs-you" | "landing" | "landing-soon" | "live" | "pending" | "idle" | "done" | "unknown";
// Le délai (en minutes, 30 s) laissé à une carte pour recevoir sa session avant d'être dite à l'arrêt.
export const PENDING_MIN = 0.5;
export function activityOf(card: { step: string; blocker?: string; landing?: { phase: "queued" | "running" }; context?: string; sinceMin?: number; waitingDirector?: unknown; orchestrated?: { awaiting?: boolean | null; held?: true } }, live: boolean, known: boolean, isTerminal: (step: string) => boolean): Activity {
  if (isTerminal(card.step)) return "done";
  // Une carte orchestrée qui attend le Director (SUP-5, ou orchestrated.awaiting servi par la passerelle) est à toi, même si sa session tourne encore.
  if (card.step === "awaiting-verdict" || card.step === "validation" || card.blocker || card.waitingDirector || card.orchestrated?.awaiting) return "needs-you";
  if (card.landing) return "landing";
  if (live) return "live";
  if (card.orchestrated?.held) return "pending";   // Go en réserve (Mode présence) : le cœur le dit, la carte attend exprès, quel que soit son âge
  if (card.step === "landing" && (card.context ?? "self") === "self") return "landing-soon";
  return !known ? "unknown" : (card.step !== "landing" && (card.sinceMin ?? Infinity) < PENDING_MIN) ? "pending" : "idle";
}
