// Ce que la démo mock fait d'une fiche, en fonctions pures : répondre à une question, demander une précision, faire avancer un run, relancer, envoyer des
// retours. Sans Vue, sans horloge (l'instant est un paramètre), sans état : des listes en entrée, des listes en sortie. Les adaptateurs de démo
// (composables/card-detail/*) les posent sur l'état partagé et sur le fil de la tâche ; un vrai cœur n'en passe jamais par ici.
import { deriveRun } from "../data/detail.ts";
import type { ArtifactComment, CardQuestion, DiffComment, PisteSet, TestRun, VisualEvidence } from "../data/types.ts";

// ─── Questions ───────────────────────────────────────────────────────────────────────────────────
export type AnswerInput = { optionId?: string; text?: string };

// Une réponse à une question ouverte : elle se ferme, l'option et le texte dits sont gardés avec un tour de plus. Rien si la question n'est pas ouverte ou si rien n'est dit.
export function applyAnswer(qs: CardQuestion[], qid: string, a: AnswerInput): { questions: CardQuestion[]; question: CardQuestion; said: string } | undefined {
  const question = qs.find((x) => x.id === qid && x.status === "open");
  if (!question) return undefined;
  const label = a.optionId ? question.options.find((o) => o.id === a.optionId)?.label : undefined;
  const note = a.text?.trim();
  const said = [label, note].filter(Boolean).join(" : ");
  if (!said) return undefined;
  const answer: NonNullable<CardQuestion["answer"]> = { atMin: 0 };
  if (a.optionId) answer.optionId = a.optionId;
  if (note) answer.text = note;
  const questions = qs.map((x) => (x.id === qid ? { ...x, status: "answered" as const, answer, turns: [...(x.turns ?? []), { from: "human" as const, text: said, atMin: 0 }] } : x));
  return { questions, question, said };
}

// Une demande de précision : la question reste ouverte, un tour de plus.
export function applyClarification(qs: CardQuestion[], qid: string, text: string): CardQuestion[] | undefined {
  const msg = text.trim();
  if (!msg || !qs.some((x) => x.id === qid && x.status === "open")) return undefined;
  return qs.map((x) => (x.id === qid ? { ...x, turns: [...(x.turns ?? []), { from: "human" as const, text: msg, atMin: 0 }] } : x));
}

// La réponse simulée de l'agent : le prochain `followup` de la question, ou une réponse par défaut.
export function applyAgentReply(qs: CardQuestion[], qid: string): CardQuestion[] | undefined {
  const cur = qs.find((x) => x.id === qid);
  if (!cur) return undefined;
  const n = (cur.turns ?? []).filter((t) => t.from === "agent").length;
  const reply = cur.followups?.[n] ?? "Je précise dans le cadrage : la réponse figurera dans la prochaine version.";
  return qs.map((x) => (x.id === qid ? { ...x, turns: [...(x.turns ?? []), { from: "agent" as const, text: reply, atMin: 0 }] } : x));
}

// ─── Runs ────────────────────────────────────────────────────────────────────────────────────────
export const hasRunning = (m: Record<string, TestRun[]>): boolean => Object.values(m).some((l) => l.some((r) => r.state === "running"));
export const finishRun = (r: TestRun): TestRun => ({ ...deriveRun(r, r.total), state: r.outcome ?? "pass", durationSec: Math.max(8, Math.round(r.total * 0.9)) });
// Un pas : un run en cours avance de 1 à 4 tests (`rnd` : l'aléa), et se termine quand tout est passé.
export function stepRun(r: TestRun, rnd: () => number = Math.random): TestRun {
  if (r.state !== "running") return r;
  const done = Math.min(r.total, r.done + 1 + Math.floor(rnd() * 4));
  return done >= r.total ? finishRun(r) : { ...r, done };
}
// Un run en cours n'expose que les échecs déjà révélés ; un run terminé est rendu tel quel.
export const revealedRuns = (runs: TestRun[]): TestRun[] => runs.map((r) => (r.state === "running" ? deriveRun(r, r.done) : r));
// La relance d'un run : un nouveau run « en cours », qui se terminera au vert.
export function rerunOf(src: TestRun, now: number): TestRun {
  return {
    id: `${src.id}-rr${now}`, label: `${src.label} (relance)`, commit: src.commit, trigger: "manuel", state: "running", outcome: "pass", startedMin: 0,
    total: src.total, done: 0, passed: 0, failed: 0, skipped: 0, suites: src.suites.map((s) => ({ name: s.name, total: s.total, done: 0, failed: 0 })), failures: [], log: ["$ relance de la suite…"],
  };
}

// ─── Retours en brouillon, puis envoyés ──────────────────────────────────────────────────────────
export const draftsOf = <T extends { status: string }>(l: T[]): T[] => l.filter((c) => c.status === "draft");
export const markSent = <T extends { status: string }>(l: T[]): T[] => l.map((c) => (c.status === "draft" ? { ...c, status: "sent" as const } : c));
const plural = (n: number, s: string) => `${n} ${s}${n > 1 ? "s" : ""}`;

export function newDiffComment(existing: DiffComment[], file: string, hunk: number, line: number, text: string, now: number): DiffComment | undefined {
  const msg = text.trim();
  return msg ? { id: `dc${now}${existing.length}`, file, hunk, line, text: msg, atMin: 0, status: "draft" } : undefined;
}
// Le message au fil de la tâche, et la ligne du journal, quand les retours sur le diff partent.
export const diffFeedbackMessage = (drafts: DiffComment[]): string => `Retours sur le diff (${drafts.length}) :\n${drafts.map((c) => `${c.file}:${c.line + 1} — ${c.text}`).join("\n")}`;
export const diffFeedbackJournal = (n: number): string => `${plural(n, "retour")} sur le diff envoyé${n > 1 ? "s" : ""}`;

export function newArtComment(existing: ArtifactComment[], scope: ArtifactComment["scope"], target: string, text: string, now: number): ArtifactComment | undefined {
  const msg = text.trim();
  return msg ? { id: `ac${now}${existing.length}`, scope, target, text: msg, atMin: 0, status: "draft" } : undefined;
}
// Le nom de ce sur quoi porte un retour : la piste, l'écran d'une piste, l'écran clé.
export function artLabel(c: ArtifactComment, pistes: PisteSet | undefined, visual: VisualEvidence | undefined): string {
  const name = c.scope === "piste" ? pistes?.pistes.find((p) => p.id === c.target)?.title : pistes?.pistes.flatMap((p) => p.screens).find((s) => s.id === c.target)?.name ?? visual?.keys.find((k) => k.id === c.target)?.name;
  return name ?? c.target;
}
export const artFeedbackMessage = (drafts: ArtifactComment[], label: (c: ArtifactComment) => string): string =>
  `Retours sur les artefacts (${drafts.length}) :\n${drafts.map((c) => `${c.scope === "piste" ? "Piste" : "Écran"} ${label(c)} — ${c.text}`).join("\n")}`;
export const artFeedbackJournal = (n: number): string => `${plural(n, "retour")} sur les artefacts envoyé${n > 1 ? "s" : ""}`;

// ─── Écrans : captures régénérées et revues ──────────────────────────────────────────────────────
export type Shots = Record<string, { commit: string; capturedMin: number }>;
export type ShotReviews = Record<string, "ok" | "retry">;

// Régénérer une capture la met au commit courant ; sa revue tombe (la revue ne vaut que pour une capture à jour).
export function regenerateShot(visual: VisualEvidence | undefined, shots: Shots, reviews: ShotReviews, keyId: string): { shots: Shots; reviews: ShotReviews } | undefined {
  if (!visual?.head || !visual.keys.some((k) => k.id === keyId)) return undefined;
  const { [keyId]: _drop, ...rest } = reviews;
  return { shots: { ...shots, [keyId]: { commit: visual.head, capturedMin: 0 } }, reviews: rest };
}
// La revue d'une capture : « ok » ne vaut que pour une capture à jour (`visual` : les captures déjà régénérées) ; rien si la clé n'existe pas.
export function reviewShot(visual: VisualEvidence | undefined, reviews: ShotReviews, keyId: string, v: "ok" | "retry" | undefined): ShotReviews | undefined {
  const key = visual?.keys.find((k) => k.id === keyId);
  if (!key) return undefined;
  if (v === "ok" && key.commit !== visual?.head) return undefined;
  const next = { ...reviews };
  if (v) next[keyId] = v; else delete next[keyId];
  return next;
}
// Le visuel de base avec les captures régénérées.
export const withShots = (visual: VisualEvidence | undefined, shots: Shots | undefined): VisualEvidence | undefined =>
  visual && shots ? { ...visual, keys: visual.keys.map((k) => (shots[k.id] ? { ...k, ...shots[k.id] } : k)) } : visual;
