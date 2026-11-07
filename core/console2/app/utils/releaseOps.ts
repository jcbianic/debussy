// Les gestes sur une release : chacun modifie l'état reçu. Séparés des écrans pour se tester sans Nuxt (node --test).
// Dans la démo sans cœur, ces gestes sont la seule source de vérité ; sur un cœur, ils deviendront des commandes de la passerelle.
import { LATER, type Finding, type GrillOption, type GrillQuestion, type Incident, type Release, type ReleaseState, type Verdict } from "./releases.ts";

export const toggleTicket = (s: ReleaseState, n: number) => { const t = s.scope.tickets.find((x) => x.n === n); if (t && !s.scope.frozen) t.in = !t.in; };
export function moveObjective(s: ReleaseState, id: string, delta: -1 | 1) {
  const o = s.scope.objectives, i = o.findIndex((x) => x.id === id), j = i + delta;
  if (s.scope.frozen || i < 0 || j < 0 || j >= o.length) return;
  [o[i], o[j]] = [o[j]!, o[i]!];
}
export const addObjective = (s: ReleaseState, label: string, id: string) => { const l = label.trim(); if (l && !s.scope.frozen) s.scope.objectives.push({ id, label: l }); };
export const bumpBudget = (r: Release, delta: number) => { r.budget.usd = Math.max(1, r.budget.usd + delta); };

// Grill : une réponse qui est déjà la bonne, et qui ne vient pas d'une suggestion, se retire d'un second clic.
export function answerQuestion(q: GrillQuestion, value: string, fromSuggestion = false) {
  q.answer = q.answer === value && !fromSuggestion ? null : value;
}
export const acceptSuggestions = (s: ReleaseState) => s.grill.forEach((q) => { if (!q.answer && q.rec) q.answer = q.rec.label; });
export function sayInGrill(q: GrillQuestion, text: string) {
  q.thread.push({ me: true, text });
  const next = q.pool.shift() ?? { reply: "Je n'ai rien de plus à ajouter. Les options restent ouvertes." };
  return next; // la réponse est ajoutée par l'écran après un court délai
}
export function adoptOption(q: GrillQuestion, option: GrillOption) {
  if (!q.options.some((o) => o.label === option.label)) q.options.push({ ...option, proposed: true });
  q.answer = option.label;
}
export const isLater = (q: GrillQuestion) => q.answer === LATER;

// Revue : choisir une correction fixe le verdict (corriger ici, ou suivi si la suggestion n'a pas de patch).
export function chooseSuggestion(f: Finding, id: string) {
  const sg = f.suggestions.find((x) => x.id === id);
  if (!sg) return;
  f.chosen = id;
  f.verdict = sg.patch.length ? "fix" : "issue";
}
// Revue en direct : la réponse à un constat, telle que la passerelle la sert (`review-answer` = /api/review/answer de la v1). `issue` = « Issue de suivi ».
export const reviewAnswerCommand = (releaseId: string, finding: string, verdict: Verdict, note = "") =>
  ({ kind: "review-answer" as const, id: releaseId, finding, verdict, ...(note.trim() ? { note: note.trim() } : {}) });
export const setVerdict = (f: Finding, v: Verdict) => { f.verdict = f.verdict === v ? null : v; };

export const fixCheck = (s: ReleaseState, id: string) => { const c = s.checks.find((x) => x.id === id); if (c) c.ok = true; };
export const fixAllChecks = (s: ReleaseState) => s.checks.forEach((c) => { c.ok = true; });
export const setBullet = (s: ReleaseState, id: string, v: "ok" | "no") => { const b = s.bullets.find((x) => x.id === id); if (b) b.verdict = b.verdict === v ? null : v; };

// CI finale : un tour de plus, selon le scénario de la démo. Un tour rouge ouvre un incident.
export function runCi(s: ReleaseState, at: string): Incident | null {
  if (s.ci.rounds.length >= s.ci.max) return null;
  const result = s.ci.script[Math.min(s.ci.rounds.length, s.ci.script.length - 1)]!;
  s.ci.rounds.push(result === "green"
    ? { result, head: "7f3e1b0", duration: "11 min 04" }
    : { result, head: "c02d9aa", duration: "9 min 31", issue: "notes-panel : ordre des notes" });
  if (result === "green") return null;
  const inc: Incident = { id: `i${s.incidents.length + 1}`, at, gate: "ci", sev: "major", title: `CI rouge au tour ${s.ci.rounds.length} : notes-panel`, cause: "Ordre non déterministe des notes.", response: "", open: true, minutes: 9 };
  s.incidents.push(inc);
  return inc;
}

export const mergeRelease = (s: ReleaseState) => { s.merged = true; };
// Publication : les étapes passent une à une de « à faire » à « en cours » puis « fait ».
export function publishTick(s: ReleaseState, i: number): boolean {
  const p = s.publish, steps = p.steps;
  if (i === 0) { p.running = true; steps.forEach((x) => { x.state = "todo"; }); }
  if (i > 0) steps[i - 1]!.state = "done";
  if (i < steps.length) { steps[i]!.state = "run"; return true; }
  p.running = false; p.done = true;
  return false;
}
export const toggleIncident = (s: ReleaseState, id: string) => { const x = s.incidents.find((y) => y.id === id); if (x) x.open = !x.open; };
export const addIncident = (s: ReleaseState, title: string, at: string, id: string) => { const t = title.trim(); if (t) s.incidents.push({ id, at, gate: "postmortem", sev: "minor", title: t, cause: "", response: "", open: true, minutes: 0 }); };
export const depositLesson = (s: ReleaseState, id: string) => { s.postmortem.lessons[id] = true; };
export const closePostmortem = (s: ReleaseState) => { if (s.publish.done) s.postmortem.closed = true; };

// Démos : amener la release d'un état à l'autre sans cliquer partout.
export function deliverAll(s: ReleaseState) { s.cards.forEach((c) => { c.step = "delivered"; c.needsYou = false; c.blocker = undefined; c.session = undefined; c.pr ??= 2490; }); }
export function greenToMain(s: ReleaseState) {
  deliverAll(s);
  s.findings.forEach((f) => { f.verdict ??= "fix"; });
  s.checks.forEach((c) => { c.ok = true; });
  s.ci.rounds = [{ result: "green", head: "7f3e1b0", duration: "11 min 04" }];
  s.bullets.forEach((b) => { b.pr ??= 2486; b.verdict = "ok"; });
}
