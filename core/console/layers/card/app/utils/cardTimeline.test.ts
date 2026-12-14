import { test } from "node:test";
import assert from "node:assert/strict";
import { cardFrictionChips, cardJobCells, cardPhaseLabel, cardPhaseUnfolded, cardPhaseWidth, cardPhaseWindow, cardRowIcon, cardRowText, cardSplitPct, cardTimelineSummary, cardWaitHint } from "./cardTimeline.ts";
import type { CardPhase, CardRow, CardTimelineView } from "./cardTimeline.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const row = (o: Partial<CardRow>): CardRow => ({
  at: "2026-11-09T10:00:00Z", kind: "note", text: "", label: "", actor: "", actor_name: "", session: "", session_name: "", run: 0, status: "", seconds: 0,
  cost_usd: null, open: false, friction: false, job: 0, code: null, queued_s: 0, long_queue: false, detached: true, ...o,
});

const phase = (o: Partial<CardPhase>): CardPhase => ({
  state: "build", label: "Construction", start: "2026-11-09T10:00:00Z", end: "2026-11-09T10:41:00Z", open: false, by: "director", by_name: "director",
  total_s: 2460, after: false, split: { work_s: 600, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 60 }, cost_usd: 1.2, rows: [], ...o,
});

const timeline = (o: Partial<CardTimelineView>): CardTimelineView => ({
  card: 1, lead: null, lead_why: "", start: "", end: "", live: true, runs: 0, sessions: 0, interventions: 0, after_s: 0, total_s: 3600, split: { work_s: 1500, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 300 }, cost_usd: 1.7, waiting_s: 0,
  friction: [], phases: [], ...o,
});

test("the five parts in whole percents add up to 100, the largest remainders rounding up; none without time", () => {
  const split = (work_s: number, job_run_s: number, job_queued_s: number, wait_s: number, system_s: number) => ({ work_s, job_run_s, job_queued_s, wait_s, system_s });
  assert.deepEqual(cardSplitPct(split(1, 1, 1, 1, 1)), split(20, 20, 20, 20, 20));
  assert.deepEqual(cardSplitPct(split(1, 1, 1, 0, 0)), split(34, 33, 33, 0, 0));
  assert.deepEqual(cardSplitPct(split(1500, 300, 120, 1800, 300)), { work_s: 37, job_run_s: 8, job_queued_s: 3, wait_s: 45, system_s: 7 });
  assert.deepEqual(cardSplitPct(split(0, 0, 0, 0, 0)), split(0, 0, 0, 0, 0));
  for (const x of [split(7, 11, 13, 17, 19), split(1, 2, 3, 4, 5), split(1, 0, 0, 0, 2)]) assert.equal(Object.values(cardSplitPct(x)).reduce((a, n) => a + n, 0), 100);
});

test("a phase's bar reads in time, never under 2 % so as to be seen", () => {
  assert.deepEqual([cardPhaseWidth(2460, 2460), cardPhaseWidth(1140, 2460), cardPhaseWidth(1, 2460), cardPhaseWidth(0, 2460), cardPhaseWidth(5, 0)], [100, 46, 2, 0, 0]);
});

test("the first sentence says how long, what it cost, and how long the Director has been awaited", () => {
  const said = (t: CardTimelineView, outcome = "") => cardTimelineSummary(t, outcome, FR_TONGUE).map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");
  assert.equal(said(timeline({})), "En cours depuis *1 h 00*, *$1.70*.");
  assert.equal(said(timeline({ waiting_s: 720, cost_usd: 0 })), "En cours depuis *1 h 00*. Elle t'attend depuis *12 min*.");
  assert.equal(said(timeline({ live: false, split: { work_s: 0, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 0 } })), "Archivée après *1 h 00*, *$1.70*.");
});

test("a card that is over says how it ended and how its time was shared, leaving out the parts at zero", () => {
  const said = (t: CardTimelineView, outcome = "") => cardTimelineSummary(t, outcome, FR_TONGUE).map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");
  assert.equal(said(timeline({}), "success"), "Livrée en *1 h 00*, *$1.70*. Elle a travaillé *25 min* (42 %), attendu ta réponse *30 min* (50 %) et attendu le système *5 min* (8 %).");
  const five = { work_s: 1500, job_run_s: 300, job_queued_s: 120, wait_s: 1500, system_s: 180 };
  assert.equal(said(timeline({ split: five }), "success"), "Livrée en *1 h 00*, *$1.70*. Elle a travaillé *25 min* (42 %), exécuté ses jobs *5 min* (8 %), attendu la file des jobs *2 min* (3 %), attendu ta réponse *25 min* (42 %) et attendu le système *3 min* (5 %).");
  assert.equal(said(timeline({ split: { work_s: 600, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 600 } }), "failure"), "Fermée après *1 h 00*, *$1.70*. Elle a travaillé *10 min* (50 %) et attendu le système *10 min* (50 %).");
  assert.equal(said(timeline({ live: false })).startsWith("Archivée après"), true);
});

test("513:C3 the first sentence says the time after the end apart, once the card has one", () => {
  const said = (t: CardTimelineView, outcome = "") => cardTimelineSummary(t, outcome, FR_TONGUE).map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");
  assert.equal(said(timeline({ after_s: 13200 }), "success").startsWith("Livrée en *1 h 00*, *$1.70*. Puis *3 h 40* après livraison. Elle a travaillé"), true);
  assert.equal(said(timeline({ after_s: 600 }), "failure").startsWith("Fermée après *1 h 00*, *$1.70*. Puis *10 min* après fermeture. Elle"), true);
  assert.equal(said(timeline({ after_s: 0 }), "success").includes("Puis"), false);
});

test("the Director's wait hint counts the waits of the rows and names the longest; none when he was never awaited", () => {
  assert.equal(cardWaitHint(timeline({}), FR_TONGUE), "");
  const waits = [phase({ rows: [row({ kind: "wait", seconds: 1800 }), row({ kind: "wait", seconds: 120 })] }), phase({ rows: [row({ kind: "run", seconds: 9000 })] })];
  assert.equal(cardWaitHint(timeline({ phases: waits }), FR_TONGUE), "2 attentes, la plus longue 30 min");
  assert.equal(cardWaitHint(timeline({ phases: [phase({ rows: [row({ kind: "wait", seconds: 60 })] })] }), FR_TONGUE), "1 attente, la plus longue 1 min");
});

test("friction is a chip per kind, toned and counted", () => {
  const chips = cardFrictionChips(timeline({ friction: [{ kind: "failed", count: 2 }, { kind: "long_wait", count: 1 }, { kind: "not_green", count: 3 }] }), FR_TONGUE);
  assert.deepEqual(chips.map((c) => [c.text, c.tone]), [["2 runs en échec", "bad"], ["Attente du Directeur > 20 min", "warn"], ["3 décisions pas vertes", "warn"]]);
});

test("a job's friction is two chips: the jobs that failed (bad) and the jobs that waited over 20 minutes (warn)", () => {
  const chips = cardFrictionChips(timeline({ friction: [{ kind: "job_failed", count: 2 }, { kind: "long_queue", count: 1 }] }), FR_TONGUE);
  assert.deepEqual(chips.map((c) => [c.text, c.tone]), [["2 jobs en échec", "bad"], ["Job > 20 min en file", "warn"]]);
  assert.deepEqual(cardFrictionChips(timeline({ friction: [{ kind: "job_failed", count: 1 }, { kind: "long_queue", count: 3 }] }), FR_TONGUE).map((c) => c.text), ["1 job en échec", "3 jobs > 20 min en file"]);
});

test("a job row says its number, its command and how it ended, in the words of the queue's tab, and a job is a cog (a cross when it failed)", () => {
  const job = (o: Partial<CardRow>) => row({ kind: "job", job: 12, text: "pytest -q", ...o });
  const said = (status: string, extra: Partial<CardRow> = {}) => cardRowText(job({ status, ...extra }), FR_TONGUE);
  assert.deepEqual(
    [said("queued"), said("running"), said("ok", { code: 0 }), said("failed", { code: 1 }), said("expired"), said("memory"), said("lost"), said("cancelled")],
    [
      "Job 12 pytest -q · en file", "Job 12 pytest -q · en cours", "Job 12 pytest -q · terminé", "Job 12 pytest -q · échoué (code 1)",
      "Job 12 pytest -q · délai dépassé", "Job 12 pytest -q · tué : mémoire", "Job 12 pytest -q · perdu", "Job 12 pytest -q · annulé",
    ],
  );
  assert.equal(cardRowText(job({ status: "failed", code: 1 }), tongueOf("en")), "Job 12 pytest -q · failed (code 1)");
  assert.deepEqual([job({}), job({ friction: true })].map(cardRowIcon), ["i-lucide-cog", "i-lucide-circle-x"]);
});

test("a job row has two cells, its wait in line and its execution, never added; the execution is empty until it starts, the wait orange when long", () => {
  const job = (o: Partial<CardRow>) => row({ kind: "job", job: 12, ...o });
  assert.deepEqual(cardJobCells(job({ status: "failed", queued_s: 180, seconds: 240 }), FR_TONGUE), { queued: "3 min", ran: "4 min", long: false });
  assert.deepEqual(cardJobCells(job({ status: "queued", queued_s: 45 }), FR_TONGUE), { queued: "1 min", ran: "", long: false });
  assert.deepEqual(cardJobCells(job({ status: "ok", queued_s: 1500, seconds: 60, long_queue: true }), FR_TONGUE), { queued: "25 min", ran: "1 min", long: true });
});

test("a phase says its state, its window, and unfolds when it is the card's last or it met friction", () => {
  assert.equal(cardPhaseLabel(phase({}), FR_TONGUE), "Construction");
  assert.equal(cardPhaseLabel(phase({ state: "", label: "" }), FR_TONGUE), "Avant son premier état");
  assert.equal(cardPhaseWindow(phase({}), "UTC", FR_TONGUE), "09/11 10:00 → 10:41");
  assert.equal(cardPhaseWindow(phase({ end: "2026-11-10T09:00:00Z" }), "UTC", FR_TONGUE), "09/11 10:00 → 10/11 09:00");
  assert.equal(cardPhaseWindow(phase({ open: true }), "UTC", FR_TONGUE), "09/11 10:00 → maintenant");
  assert.equal(cardPhaseWindow(phase({}), "Europe/Paris", FR_TONGUE), "09/11 11:00 → 11:41", "the zone passed is the one used");
  assert.equal(cardPhaseWindow(phase({ start: "2026-11-09T22:30:00Z", end: "2026-11-09T23:30:00Z" }), "Europe/Paris", FR_TONGUE), "09/11 23:30 → 10/11 00:30", "the day is the zone's, not the stamp's");
  assert.equal(cardPhaseUnfolded(phase({}), false), false);
  assert.equal(cardPhaseUnfolded(phase({}), true), true);
  assert.equal(cardPhaseUnfolded(phase({ rows: [row({ friction: true })] }), false), true);
  assert.equal(cardPhaseUnfolded(phase({ rows: [row({ kind: "job", long_queue: true })] }), false), true, "a job that waited too long unfolds its phase as a failure does");
});

test("a row says a line after who signed it, a run of a session, or a Director's wait, with its icon", () => {
  assert.equal(cardRowText(row({ kind: "decision", actor_name: "director", text: "Verdict : Go" }), FR_TONGUE), "director a décidé : Verdict : Go");
  assert.equal(cardRowText(row({ kind: "question", label: "Question", actor_name: "card-1", text: "Quel tri ?" }), FR_TONGUE), "card-1 Question : Quel tri ?");
  assert.equal(cardRowText(row({ kind: "run", session_name: "card-1", run: 2, status: "running" }), FR_TONGUE), "card-1 · run 2 en cours");
  assert.equal(cardRowText(row({ kind: "run", session_name: "sub", run: 1, status: "odd" }), FR_TONGUE), "sub · run 1 odd");
  assert.equal(cardRowText(row({ kind: "wait", text: "Validation", open: true }), FR_TONGUE), "Attente du Directeur : Validation (en cours)");
  assert.equal(cardRowText(row({ kind: "wait", text: "Validation" }), FR_TONGUE), "Attente du Directeur : Validation");
  assert.deepEqual(
    [row({ kind: "run" }), row({ kind: "run", friction: true }), row({ kind: "wait" }), row({ kind: "decision" }), row({ kind: "question" })].map(cardRowIcon),
    ["i-lucide-terminal", "i-lucide-circle-x", "i-lucide-hourglass", "i-lucide-gavel", "i-lucide-dot"],   // a kind its type declares has the journal's dot
  );
});
