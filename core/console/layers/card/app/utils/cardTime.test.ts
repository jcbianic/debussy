import { test } from "node:test";
import assert from "node:assert/strict";
import { cardTimeAbsent, cardTimeCounts, cardTimeSplit } from "./cardTime.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");
const EN_TONGUE = tongueOf("en");

const lead = { work_s: 3600, job_run_s: 300, job_queued_s: 120, jobs_s: 420, wait_s: 600, system_s: 0, total_s: 4620 };

test("the delay in four parts: work, jobs (execution and queue), the Director's wait, the system; the parts at zero are left out", () => {
  const s = cardTimeSplit(lead, FR_TONGUE)!;
  assert.deepEqual(s.parts.map((p) => [p.part, p.label, p.seconds, p.value]), [
    ["work", "Travail", 3600, "1 h 00"], ["jobs", "Jobs", 420, "7 min"], ["wait", "Attente du Directeur", 600, "10 min"],
  ]);
  assert.equal(s.total, "1 h 17");
});

test("the seconds of the parts add up to the delay of the brick, which the console does not recompute", () => {
  const s = cardTimeSplit(lead, FR_TONGUE)!;
  assert.equal(s.parts.reduce((n, p) => n + p.seconds, 0), lead.total_s);
  // a contradicting total is shown as the brick says it
  assert.equal(cardTimeSplit({ ...lead, total_s: 7200 }, FR_TONGUE)!.total, "2 h 00");
});

test("no delay (a card that failed): no split, and the brick's reason is worded, never a hole or a 0", () => {
  assert.equal(cardTimeSplit(null, FR_TONGUE), null);
  assert.equal(cardTimeAbsent("failed", FR_TONGUE), "absent · la carte a échoué");
  assert.equal(cardTimeAbsent("failed", EN_TONGUE), "absent · the card failed");
});

test("a delay of zero seconds is still a delay the brick gave: a split with no part, not an absence", () => {
  const s = cardTimeSplit({ work_s: 0, job_run_s: 0, job_queued_s: 0, jobs_s: 0, wait_s: 0, system_s: 0, total_s: 0 }, FR_TONGUE)!;
  assert.equal(s.parts.length, 0);
});

test("the bar's label names its parts, in French and in English", () => {
  assert.equal(cardTimeSplit(lead, FR_TONGUE)!.aria, "Travail 1 h 00, Jobs 7 min, Attente du Directeur 10 min");
  assert.equal(cardTimeSplit(lead, EN_TONGUE)!.aria, "Work 1 h 00, Jobs 7 min, Director's wait 10 min");
});

test("the timeline's runs, sessions and interventions stay beside the delay, as the brick tells them", () => {
  const facts = cardTimeCounts({ runs: 4, sessions: 2, interventions: 0 } as never, FR_TONGUE);
  assert.deepEqual(facts.map((f) => f.value), ["4", "2", "0"]);
  assert.deepEqual(facts.map((f) => f.label), ["Runs", "Sessions", "Interventions du Directeur"]);
});
