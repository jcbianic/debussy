import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardPhase, CardRow, CardTimelineView } from "../../utils/cardTimeline.ts";
import Timeline from "./Timeline.vue";

const row = (o: Partial<CardRow>): CardRow => ({
  at: "2026-11-09T10:00:00Z", kind: "created", text: "Un tableau", label: "", actor: "director", actor_name: "director", session: "", session_name: "", run: 0,
  status: "", seconds: 0, cost_usd: null, open: false, friction: false, job: 0, code: null, queued_s: 0, long_queue: false, detached: true, ...o,
});
const phase = (o: Partial<CardPhase>): CardPhase => ({
  state: "framing", label: "Cadrage", start: "2026-11-09T10:00:00Z", end: "2026-11-09T10:41:00Z", open: false, after: false, by: "director", by_name: "director",
  total_s: 2460, split: { work_s: 600, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 60 }, cost_usd: 1.2, rows: [], ...o,
});
const FRAMING = phase({
  rows: [
    row({}),
    row({ kind: "run", session_name: "card-1", run: 1, status: "done", seconds: 720, cost_usd: 1.2 }),
    row({ at: "2026-11-09T10:10:00Z", kind: "wait", text: "Verdict de cadrage", seconds: 1800, friction: true }),
  ],
});
const BUILD = phase({
  state: "build", label: "Construction", start: "2026-11-09T10:41:00Z", end: "2026-11-09T11:00:00Z", by_name: "card-1", total_s: 1140,
  split: { work_s: 900, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 240 }, cost_usd: 0,
  rows: [row({ at: "2026-11-09T10:50:00Z", kind: "question", label: "Question", actor_name: "card-1", text: "Quel tri ?" })],
});
const BEFORE = phase({ state: "draft", label: "Brouillon", rows: [row({ kind: "note", text: "x" })], split: { work_s: 0, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 2460 } });
const timeline = (o: Partial<CardTimelineView> = {}): CardTimelineView => ({
  card: 1, lead: null, lead_why: "", start: "2026-11-09T10:00:00Z", end: "2026-11-09T11:00:00Z", live: true, runs: 0, sessions: 0, interventions: 0, after_s: 0, total_s: 3600, split: { work_s: 1500, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 300 },
  cost_usd: 1.7, waiting_s: 0, friction: [{ kind: "long_wait", count: 1 }], phases: [FRAMING, { ...BUILD, open: true }], ...o,
});

test("where the time went: a sentence, a bar in five parts, each part's length and share, the friction", async () => {
  const { find, findAll } = await mount(Timeline, { timeline: timeline() });
  assert.equal(find("[data-test=card-timeline-summary]")!.textContent, "En cours depuis 1 h 00, $1.70.");
  assert.deepEqual(findAll(".timeline__bar--tall i").map((i) => i.getAttribute("data-part")), ["wait_s", "work_s", "system_s"]);
  assert.match(find("[data-test=card-timeline-wait_s]")!.textContent!, /Attente du Directeur\s*30 min\s*50 %/);
  assert.match(find("[data-test=card-friction]")!.textContent!, /Attente du Directeur > 20 min/);
  assert.match(find("[data-test=card-timeline-wait_s]")!.textContent!, /1 attente, la plus longue 30 min/);
});

test("the two parts of the jobs sit side by side, each with its own figure", async () => {
  const split = { work_s: 1500, job_run_s: 420, job_queued_s: 180, wait_s: 1200, system_s: 300 };
  const { find, findAll } = await mount(Timeline, { timeline: timeline({ split }) });
  assert.deepEqual(findAll(".timeline__bar--tall i").map((i) => i.getAttribute("data-part")), ["wait_s", "work_s", "job_run_s", "job_queued_s", "system_s"]);
  assert.match(find("[data-test=card-timeline-job_run_s]")!.textContent!, /Exécution des jobs\s*7 min\s*12 %/);
  assert.match(find("[data-test=card-timeline-job_queued_s]")!.textContent!, /File des jobs\s*3 min\s*5 %/);
});

test("a job row asked in the foreground says so, a detached one does not", async () => {
  const jobs = [row({ kind: "job", job: 1, text: "debussy test", status: "ok", detached: false }), row({ kind: "job", job: 2, text: "sleep", status: "ok", detached: true })];
  const { findAll } = await mount(Timeline, { timeline: timeline({ phases: [{ ...FRAMING, rows: jobs }] }) });
  const rows = findAll("[data-test=card-row]");
  assert.match(rows[0]!.textContent!, /au premier plan/);
  assert.doesNotMatch(rows[1]!.textContent!, /au premier plan/);
});

test("a card that is over says how it ended, and each phase says the length of its parts under its bar", async () => {
  const { find, findAll } = await mount(Timeline, { timeline: timeline({ live: false }), outcome: "success" });
  assert.match(find("[data-test=card-timeline-summary]")!.textContent!, /^Livrée en 1 h 00, \$1\.70\. Elle a travaillé 25 min \(42 %\), attendu ta réponse 30 min \(50 %\)/);
  assert.equal(findAll("[data-test=card-phase-split]")[0]!.textContent, "Attente du Directeur 30 minTravail 10 minSystème 1 min");
});

test("the frieze: a phase per state, as long as its time, unfolded when it is the card's last or it met friction", async () => {
  const { findAll } = await mount(Timeline, { timeline: timeline() });
  const phases = findAll("[data-test=card-phase]");
  assert.match(phases[0]!.querySelector(".timeline__head")!.textContent!, /Cadrage\s*41 min\s*09\/11 11:00 → 11:41\s*\$1\.20\s*par director/);
  assert.equal((phases[0]!.querySelector(".timeline__bar") as HTMLElement).style.width, "100%");
  assert.equal((phases[1]!.querySelector(".timeline__bar") as HTMLElement).style.width, "46%");
  assert.match(phases[1]!.querySelector(".timeline__head")!.textContent!, /→ maintenant/);
  const rows = phases[0]!.querySelectorAll("[data-test=card-row]");
  assert.deepEqual([...rows].map((r) => r.querySelector(".timeline__text")!.textContent), [
    "director a créé la carte « Un tableau »", "card-1 · run 1 terminé", "Attente du Directeur : Verdict de cadrage",
  ]);
  assert.match(rows[1]!.textContent!, /12 min\s*\$1\.20/);
  assert.notEqual(rows[2]!.getAttribute("data-friction"), null);
  assert.match(phases[1]!.textContent!, /card-1 Question : Quel tri \?/); // the phase the card is in
});

test("a phase without friction that the card left is folded, and a click unfolds it", async () => {
  const { findAll } = await mount(Timeline, { timeline: timeline({ phases: [BEFORE, BUILD], friction: [] }) });
  const [before] = findAll("[data-test=card-phase]");
  assert.equal(before!.querySelectorAll("[data-test=card-row]").length, 0);
  const more = before!.querySelector(".timeline__more") as HTMLButtonElement;
  assert.match(more.textContent!, /1 ligne/);
  more.click();
  await new Promise((r) => setTimeout(r));
  assert.equal(before!.querySelectorAll("[data-test=card-row]").length, 1);
  (before!.querySelector(".timeline__head") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(before!.querySelectorAll("[data-test=card-row]").length, 0);
});

test("a job is a row of its phase: its number as a link to its panel, its command, how it ended, then its wait in line and its execution in two cells", async () => {
  const jobs = phase({
    state: "build", label: "Construction", open: true,
    rows: [
      row({ at: "2026-11-09T10:20:00Z", kind: "job", job: 12, text: "pytest -q", status: "failed", code: 1, queued_s: 300, seconds: 240, friction: true }),
      row({ at: "2026-11-09T10:30:00Z", kind: "job", job: 13, text: "make e2e", status: "queued", queued_s: 1500, open: true, long_queue: true }),
    ],
  });
  const { findAll, find } = await mount(Timeline, { timeline: timeline({ phases: [jobs], friction: [{ kind: "job_failed", count: 1 }, { kind: "long_queue", count: 1 }] }) });
  const [failed, queued] = findAll("[data-test=card-row]");
  assert.equal(failed!.querySelector("[data-test=card-job-link]")!.getAttribute("href"), "/observability/queue?job=12");
  assert.equal(failed!.querySelector("[data-test=card-job-link]")!.textContent, "Job 12");
  assert.equal(failed!.querySelector("code")!.textContent, "pytest -q");
  assert.equal(failed!.querySelector("[data-test=card-job-word]")!.textContent, "échoué (code 1)");
  assert.equal(failed!.querySelector("[data-test=card-job-queued]")!.textContent, "5 min");
  assert.equal(failed!.querySelector("[data-test=card-job-ran]")!.textContent, "4 min");
  assert.notEqual(failed!.getAttribute("data-friction"), null);
  assert.equal(failed!.querySelector("[data-test=card-job-queued]")!.getAttribute("data-long"), null);
  assert.equal(queued!.querySelector("[data-test=card-job-word]")!.textContent, "en file");
  assert.equal(queued!.querySelector("[data-test=card-job-ran]")!.textContent, "");
  assert.notEqual(queued!.querySelector("[data-test=card-job-queued]")!.getAttribute("data-long"), null);
  assert.deepEqual([...find("[data-test=card-friction]")!.querySelectorAll("li")].map((c) => [c.textContent, c.getAttribute("data-tone")]), [["1 job en échec", "bad"], ["Job > 20 min en file", "warn"]]);
});

test("513:C3 the phases after the end sit under their own heading and do not set the width of the bars", async () => {
  const done = phase({ state: "done", label: "Livrée", start: "2026-11-09T11:00:00Z", end: "2026-11-10T11:00:00Z", total_s: 86400, after: true, by: "", by_name: "", rows: [], split: { work_s: 0, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 86400 } });
  const { find, findAll } = await mount(Timeline, { timeline: timeline({ live: false, after_s: 86400, phases: [FRAMING, BUILD, done] }), outcome: "success" });
  assert.equal(findAll("[data-test=card-after-title]").length, 1);
  assert.match(find("[data-test=card-after-title]")!.textContent!, /Après livraison/);
  const widths = findAll("[data-test=card-phase] .timeline__bar").map((b) => (b as HTMLElement).style.width);
  assert.equal(widths[0], "100%"); // the longest of the phases before the end: 41 min, not the day after
  assert.equal(widths[1], "46%");
  assert.equal(widths[2], "100%"); // a phase after the end is capped like the others: a full bar, it sets no scale
});

test("513:C3 a card closed in failure titles what follows 'after closing', not 'after delivery'", async () => {
  const dropped = phase({ state: "dropped", label: "Abandonnée", start: "2026-11-09T11:00:00Z", end: "2026-11-10T11:00:00Z", total_s: 86400, after: true, by: "", by_name: "", rows: [], split: { work_s: 0, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 86400 } });
  const { find } = await mount(Timeline, { timeline: timeline({ live: false, after_s: 86400, phases: [FRAMING, BUILD, dropped] }), outcome: "failure" });
  assert.match(find("[data-test=card-after-title]")!.textContent!, /Après fermeture/);
});
