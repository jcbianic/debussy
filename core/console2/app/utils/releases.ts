// Les releases du produit : types, versions, cadence, budget et portes. Fonctions pures, l'instant est passé en argument.
// Fichier sans dépendance Nuxt : importable par les tests (node --test).
import type { ReleaseDetailView } from "../../contract-guildery/releases.ts";
import { L } from "./labels.ts";
// Une release suit huit portes (L5, « Release gates ») : Scope, Grill, Build, Revue, puis trois contrôles (mise au carré, CI finale,
// notes), la fusion dans main, la publication de l'image et le post-mortem.

export type RelType = "patch" | "minor" | "major";
export type GateId = "scope" | "grill" | "build" | "review" | "straighten" | "ci" | "notes" | "ship" | "publish" | "postmortem";
export type GateStatus = "done" | "active" | "you" | "bad" | "locked";
export type Size = "S" | "M" | "L";
export type CardStep = "framing" | "awaiting-verdict" | "building" | "review" | "landing" | "delivered";

export const SIZE_COST: Record<Size, number> = { S: 1.5, M: 3.5, L: 7 };
export const GATE_ORDER: GateId[] = ["scope", "grill", "build", "review", "straighten", "ci", "notes", "ship", "publish", "postmortem"];
// Colonnes du parcours : les trois contrôles sont empilés dans une seule porte.
export const GATE_COLUMNS: GateId[][] = [["scope"], ["grill"], ["build"], ["review"], ["straighten", "ci", "notes"], ["ship"], ["publish"], ["postmortem"]];

export type Objective = { id: string; label: string };
export type Ticket = { n: number; title: string; dept: string; obj: string; size: Size; src: string; in: boolean };
export type Scope = { frozen: boolean; frozenAt?: string; direction: string; objectives: Objective[]; tickets: Ticket[] };

export type Diff = { kind: "hunk" | "ctx" | "add" | "del" | "flag"; text: string };
export type GrillOption = { label: string; effect: string; proposed?: boolean; key?: string };   // key : lue au cœur, celle que `grill-answer` envoie
export type GrillMessage = { me?: boolean; text: string; option?: GrillOption };
export type GrillQuestion = {
  id: string; text: string; high: boolean; why: string; tickets: { n: number; title: string }[];
  options: GrillOption[]; rec?: { label: string; by: string; why: string; key?: string };
  answer: string | null; answerKey?: string; thread: GrillMessage[]; pool: { reply: string; option?: GrillOption }[];
};
export const LATER = "Plus tard";

export type Verdict = "fix" | "issue" | "accept" | "dig";   // les choix de la v1 ; « follow-up » est lu comme « issue »
export type Finding = {
  id: string; sev: "blocker" | "major" | "minor"; title: string; context: string[]; file: string; diff: Diff[];
  proof?: { kind: "counter" | "dup" | "label" | "test"; caption: string }; evidence?: string[];
  suggestions: { id: string; label: string; effect: string; patch: Diff[] }[];
  verdict: Verdict | null; chosen: string | null;
};
export type Check = { id: string; title: string; detail: string; ok: boolean; fix?: string };
export type CiRound = { result: "green" | "red"; head: string; duration: string; issue?: string };
export type Bullet = { id: string; text: string; pr: number | null; verdict: "ok" | "no" | null };
export type PublishStep = { label: string; state: "todo" | "run" | "done" };
export type Incident = { id: string; at: string; gate: string; sev: "major" | "minor"; title: string; cause: string; response: string; open: boolean; minutes: number };
export type ReleaseCard = { id: string; title: string; dept: string; step: CardStep; pr: number | null; issue?: number; url?: string; sinceMin: number; session?: string; needsYou?: boolean; blocker?: string };

export type ReleaseState = {
  scope: Scope; cards: ReleaseCard[]; grill: GrillQuestion[]; grillAt: number;
  findings: Finding[]; findingAt: number; checks: Check[]; ci: { rounds: CiRound[]; max: number; script: ("red" | "green")[] };
  bullets: Bullet[]; merged: boolean; publish: { running: boolean; done: boolean; steps: PublishStep[] };
  postmortem: { closed: boolean; lessons: Record<string, boolean> }; incidents: Incident[];
};
export type Release = {
  id: string; type: RelType; title: string; budget: { usd: number; days: number }; spent: number;
  merged?: boolean; version?: string; startedAt?: string; state: ReleaseState;
  provisional?: boolean; live?: LiveInfo;
};
// Une release lue au cœur (et non simulée) : lecture seule, portes calculées par la passerelle, détail brut gardé pour ce que le modèle
// local n'exprime pas (contrôles de la Livraison, notes). `kind` : un lot (auto, deps) n'a pas de portes. `budget` à 0 : non fixé.
export type LiveInfo = { kind: "release" | "auto" | "deps"; gates: Gate[]; waiting: number; unavailable: string[]; detail?: ReleaseDetailView };

// ───────── Versions et cadence ─────────

// La version d'une release dépend de l'ordre et du type : patch +1, mineure +1.0, majeure +1.0.0. Une release fusionnée garde la sienne.
export function releaseVersions(releases: Release[], base: string): Record<string, string> {
  const out: Record<string, string> = {};
  let cur = base.split(".").map(Number) as [number, number, number];
  for (const r of releases) {
    if (r.version && (r.merged || r.live)) { out[r.id] = r.version; if (!r.provisional) cur = r.version.split(".").map(Number) as [number, number, number]; continue; }
    cur = r.type === "major" ? [cur[0] + 1, 0, 0] : r.type === "minor" ? [cur[0], cur[1] + 1, 0] : [cur[0], cur[1], cur[2] + 1];
    out[r.id] = cur.join(".");
  }
  return out;
}

const DAY = 86_400_000;
// Une release sans budget de jours (lue au cœur, plan vide) prend cette durée pour la frise : rien ne la fixe, c'est une aide de lecture.
export const DEFAULT_DAYS = 14;
const addDays = (d: Date, n: number) => new Date(d.getTime() + n * DAY);
export const isRunning = (r: Release) => !r.merged && !!r.startedAt;
export const isPlanned = (r: Release) => !r.merged && !r.startedAt;
// Les lignes de la liste des releases : sans recherche, les non fusionnées (plus les fusionnées si `withMerged`) ; une recherche non vide
// porte sur toutes, fusionnées comprises, par version, titre et libellé du type. L'ordre reste celui reçu.
export function listed(releases: Release[], versions: Record<string, string>, typeLabel: Record<string, string>, query: string, withMerged: boolean): Release[] {
  const q = query.trim().toLowerCase();
  if (!q) return withMerged ? releases : releases.filter((r) => !r.merged);
  return releases.filter((r) => `${versions[r.id]} ${r.title} ${typeLabel[r.type]}`.toLowerCase().includes(q));
}

// Début et fin visés de chaque release non fusionnée : la release en route démarre à sa date, les suivantes s'enchaînent.
export function scheduleOf(releases: Release[], now: Date): Record<string, { start: Date; end: Date }> {
  const out: Record<string, { start: Date; end: Date }> = {};
  let tail: Date | null = null;
  for (const r of releases) {
    if (r.merged) continue;
    const start = r.startedAt ? new Date(r.startedAt) : tail && tail > now ? tail : now;
    const end = addDays(start, r.budget.days || DEFAULT_DAYS);
    out[r.id] = { start, end };
    tail = end;
  }
  return out;
}
export const daysSince = (iso: string, now: Date) => Math.max(0, Math.round((now.getTime() - Date.parse(iso)) / DAY));

// Réordonner les releases planifiées : les fusionnées et la release en route restent épinglées en tête.
export function reorderPlanned(releases: Release[], ids: string[]): Release[] {
  const pinned = releases.filter((r) => !isPlanned(r));
  const byId = new Map(releases.map((r) => [r.id, r]));
  return [...pinned, ...ids.map((id) => byId.get(id)).filter((r): r is Release => !!r)];
}
export function movePlanned(releases: Release[], id: string, delta: -1 | 1): Release[] {
  const ids = releases.filter(isPlanned).map((r) => r.id);
  const i = ids.indexOf(id), j = i + delta;
  if (i < 0 || j < 0 || j >= ids.length) return releases;
  [ids[i], ids[j]] = [ids[j]!, ids[i]!];
  return reorderPlanned(releases, ids);
}
export function dropPlanned(releases: Release[], dragId: string, overId: string): Release[] {
  const ids = releases.filter(isPlanned).map((r) => r.id);
  const a = ids.indexOf(dragId), b = ids.indexOf(overId);
  if (a < 0 || b < 0 || a === b) return releases;
  ids.splice(b, 0, ids.splice(a, 1)[0]!);
  return reorderPlanned(releases, ids);
}

// ───────── Budget ─────────

export const estCost = (s: ReleaseState) => s.scope.tickets.filter((t) => t.in).reduce((n, t) => n + SIZE_COST[t.size], 0);
export const estDays = (cost: number) => Math.round(cost * 0.9);
export type BudgetTone = "ok" | "warn" | "bad";
export const budgetTone = (pct: number): BudgetTone => (pct > 100 ? "bad" : pct > 85 ? "warn" : "ok");

// Tickets du scope dans l'ordre des priorités, avec le cumul des tickets retenus et la première ligne qui dépasse le budget.
export function scopeRows(scope: Scope, budgetUsd: number): { ticket: Ticket; cum: number | null; over: boolean; cutBefore: boolean }[] {
  const rank = new Map(scope.objectives.map((o, i) => [o.id, i]));
  const sorted = [...scope.tickets].sort((a, b) => (rank.get(a.obj) ?? 99) - (rank.get(b.obj) ?? 99));
  let cum = 0, over = false;
  return sorted.map((ticket) => {
    if (!ticket.in) return { ticket, cum: null, over: false, cutBefore: false };
    cum += SIZE_COST[ticket.size];
    const cutBefore = cum > budgetUsd && !over;
    if (cutBefore) over = true;
    return { ticket, cum, over, cutBefore };
  });
}

// Geler le périmètre : les tickets retenus deviennent des cartes au cadrage.
export function freezeScope(s: ReleaseState, label: string): void {
  s.scope.frozen = true;
  s.scope.frozenAt = label;
  s.cards = s.scope.tickets.filter((t) => t.in).map((t) => ({ id: String(t.n), title: t.title, dept: t.dept, step: "framing" as const, pr: null, issue: t.n, sinceMin: 0 }));
  s.grillAt = 0;
}

// ───────── Portes ─────────

export const isSettled = (q: GrillQuestion) => !!q.answer && q.answer !== LATER;
export const grillHigh = (s: ReleaseState) => s.grill.filter((q) => q.high);
export const grillDone = (s: ReleaseState) => s.scope.frozen && grillHigh(s).every(isSettled);
export const deliveredCount = (s: ReleaseState) => s.cards.filter((c) => c.step === "delivered").length;
export const buildDone = (s: ReleaseState) => s.scope.frozen && s.cards.length > 0 && deliveredCount(s) === s.cards.length;
export const findingsOpen = (s: ReleaseState) => s.findings.filter((f) => !f.verdict).length;
export const reviewDone = (s: ReleaseState) => buildDone(s) && s.findings.every((f) => !!f.verdict);
export const checksDone = (s: ReleaseState) => s.checks.length > 0 && s.checks.every((c) => c.ok);
export const ciRed = (s: ReleaseState) => s.ci.rounds.filter((r) => r.result === "red").length;
export const ciDone = (s: ReleaseState) => s.ci.rounds.at(-1)?.result === "green";
export const notesDone = (s: ReleaseState) => s.bullets.length > 0 && s.bullets.every((b) => b.verdict === "ok");
export const readyToShip = (s: ReleaseState) => s.scope.frozen && grillDone(s) && buildDone(s) && reviewDone(s) && checksDone(s) && ciDone(s) && notesDone(s);
export const needsYouCards = (s: ReleaseState) => s.cards.filter((c) => c.step === "awaiting-verdict");

// Les faits d'une porte, sans texte : `a` et `b` sont des compteurs que l'écran met en phrase (« 3/12 livrées »).
export type Gate = { id: GateId; status: GateStatus; progress: number; a: number; b: number; waiting?: number; reason?: string; live?: boolean };
export function gatesOf(s: ReleaseState): Gate[] {
  const fz = s.scope.frozen;
  const high = grillHigh(s), highOpen = high.filter((q) => !isSettled(q)).length;
  const waiting = needsYouCards(s).length;
  const rl = !buildDone(s), sl = !reviewDone(s), cl = !(reviewDone(s) && checksDone(s)), nl = !buildDone(s);
  const checksOk = s.checks.filter((c) => c.ok).length, bulletsOk = s.bullets.filter((b) => b.verdict === "ok").length;
  const pd = s.publish.steps.filter((x) => x.state === "done").length;
  const ready = readyToShip(s);
  const g = (id: GateId, status: GateStatus, progress: number, a = 0, b = 0, w?: number): Gate => ({ id, status, progress, a, b, ...(w !== undefined ? { waiting: w } : {}) });
  return [
    g("scope", fz ? "done" : "you", fz ? 1 : s.scope.tickets.some((t) => t.in) ? 0.5 : 0, s.scope.tickets.filter((t) => t.in).length, s.cards.length),
    g("grill", !fz ? "locked" : highOpen ? "you" : "done", high.length ? (high.length - highOpen) / high.length : 0, highOpen, high.length),
    g("build", !fz ? "locked" : buildDone(s) ? "done" : waiting ? "you" : "active", s.cards.length ? deliveredCount(s) / s.cards.length : 0, deliveredCount(s), s.cards.length, waiting),
    g("review", rl ? "locked" : reviewDone(s) ? "done" : "you", s.findings.length ? s.findings.filter((f) => f.verdict).length / s.findings.length : 0, findingsOpen(s), s.findings.length),
    g("straighten", sl ? "locked" : checksDone(s) ? "done" : "active", s.checks.length ? checksOk / s.checks.length : 0, checksOk, s.checks.length),
    g("ci", cl ? "locked" : ciDone(s) ? "done" : ciRed(s) >= s.ci.max ? "bad" : "active", ciDone(s) ? 1 : s.ci.rounds.length ? 0.5 : 0, s.ci.rounds.length, ciRed(s)),
    g("notes", nl ? "locked" : notesDone(s) ? "done" : "active", s.bullets.length ? bulletsOk / s.bullets.length : 0, bulletsOk, s.bullets.length),
    g("ship", s.merged ? "done" : ready ? "you" : "locked", s.merged ? 1 : [fz, grillDone(s), buildDone(s), reviewDone(s), checksDone(s), ciDone(s), notesDone(s)].filter(Boolean).length / 7),
    g("publish", !s.merged ? "locked" : s.publish.done ? "done" : s.publish.running ? "active" : "you", pd / s.publish.steps.length, pd, s.publish.steps.length),
    g("postmortem", s.postmortem.closed ? "done" : s.publish.done ? "you" : "active", s.postmortem.closed ? 1 : s.publish.done ? 0.7 : 0.3, s.incidents.length),
  ];
}
// La porte à ouvrir en premier pour une release : la première qui attend le Directeur, sinon la première en cours.
export function firstGate(s: ReleaseState): GateId {
  const g = gatesOf(s);
  return (g.find((x) => x.status === "you") ?? g.find((x) => x.status === "active") ?? g[g.length - 1]!).id;
}

// Ce qui attend le Directeur dans une release, toutes portes confondues.
export type Waiting = { gate: GateId; kind: "scope" | "grill" | "card" | "review" | "ship" | "publish" | "postmortem" | "gate"; ref?: string; n?: number; reason?: string };
export function waitingOf(s: ReleaseState): Waiting[] {
  const out: Waiting[] = [];
  if (!s.scope.frozen) out.push({ gate: "scope", kind: "scope" });
  if (s.scope.frozen) s.grill.forEach((q, i) => { if (q.high && !isSettled(q)) out.push({ gate: "grill", kind: "grill", ref: q.id, n: i }); });
  needsYouCards(s).forEach((c) => out.push({ gate: "build", kind: "card", ref: c.id }));
  if (buildDone(s) && findingsOpen(s)) out.push({ gate: "review", kind: "review", n: findingsOpen(s) });
  if (readyToShip(s) && !s.merged) out.push({ gate: "ship", kind: "ship" });
  if (s.merged && !s.publish.done && !s.publish.running) out.push({ gate: "publish", kind: "publish" });
  if (s.publish.done && !s.postmortem.closed) out.push({ gate: "postmortem", kind: "postmortem" });
  return out;
}

// ───────── Post-mortem : rapidité par porte ─────────

export type Phase = { gate: GateId; days: number | null; median: number; ongoing: boolean };
// Médianes des trois dernières releases (jours) ; une porte terminée sans mesure reprend sa médiane (démo : le cœur mesurera).
export const PHASE_MEDIANS: Partial<Record<GateId, number>> = { scope: 1.5, grill: 1, build: 10, review: 2, straighten: 0.5, ci: 0.5, notes: 1.5, ship: 0.2, publish: 0.2 };
export function phasesOf(s: ReleaseState, elapsedDays: number, measured: Partial<Record<GateId, number>> = {}): Phase[] {
  const gates = gatesOf(s);
  return (Object.keys(PHASE_MEDIANS) as GateId[]).map((id) => {
    const g = gates.find((x) => x.id === id)!;
    const median = PHASE_MEDIANS[id]!;
    const m = measured[id];
    if (g.status === "done") return { gate: id, days: m ?? median, median, ongoing: false };
    if (id === "build" && s.scope.frozen) return { gate: id, days: Math.max(0, m ?? elapsedDays - 2.5), median, ongoing: true };
    return { gate: id, days: null, median, ongoing: false };
  });
}

// Budget d'une release : pour une release en route, ce qui est dépensé et écoulé ; pour une planifiée, l'estimation du scope.
export type BudgetView = { cost: number; days: number; pu: number; pd: number; estimated: boolean; tone: BudgetTone; toneDays: BudgetTone; late: boolean };
export function budgetOf(r: Release, now: Date): BudgetView {
  const real = !!r.merged || isRunning(r);
  const est = estCost(r.state);
  const cost = real ? r.spent : est;
  const days = r.merged ? r.budget.days : isRunning(r) ? daysSince(r.startedAt!, now) : estDays(est);
  const pu = r.budget.usd > 0 ? (cost / r.budget.usd) * 100 : 0, pd = r.budget.days > 0 ? (days / r.budget.days) * 100 : 0;
  return { cost, days, pu, pd, estimated: !real, tone: budgetTone(pu), toneDays: budgetTone(pd), late: isRunning(r) && pu > pd + 5 };
}

// La porte est fermée : pour une release lue au cœur, c'est ce que dit la passerelle ; sinon `fallback`, le calcul local.
export const gateLocked = (r: Release, id: GateId, fallback: boolean): boolean => (r.live ? r.live.gates.find((g) => g.id === id)?.status === "locked" : fallback);
export const hasBudget = (r: Release) => r.budget.usd > 0 && r.budget.days > 0;
// Les portes et ce qui attend le Directeur d'une release, lues au cœur quand elle en vient, calculées sur l'état local sinon.
export const gatesFor = (r: Release): Gate[] => r.live?.gates ?? (r.live ? [] : gatesOf(r.state));
export function waitingFor(r: Release): Waiting[] {
  if (!r.live) return waitingOf(r.state);
  return r.live.gates.filter((g) => g.status === "you").map((g) => ({ gate: g.id, kind: "gate" as const, n: g.waiting ?? 0, ...(g.reason ? { reason: g.reason } : {}) }));
}

// La mini-ligne de la barre sous Releases : les cartes des releases en cours (lots compris), additionnées par étape, livrées exclues,
// au format de pipeline() (useBoardColumns). Une release dont le détail n'est pas chargé n'a pas de cartes : elle ne compte pas.
const PIPE_STEPS: CardStep[] = ["framing", "awaiting-verdict", "building", "review", "landing"];
export function releasePipeline(releases: Release[]): { id: CardStep; label: string; n: number }[] {
  const cards = releases.filter(isRunning).flatMap((r) => r.state.cards);
  return PIPE_STEPS.map((s) => ({ id: s, label: L.releases.build.steps[s] ?? s, n: cards.filter((c) => c.step === s).length }));
}
