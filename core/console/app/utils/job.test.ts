import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import type { CardJob } from "./job.ts";
import { jobLong, jobPath, jobSpan, jobTimes } from "./job.ts";
const FR = tongueOf("fr");
const EN = tongueOf("en");

const at = (clock: string) => Date.parse(`2026-11-09T${clock}Z`);
/** A job asked at 11:00 (long in line from 11:20), in line unless `started_at` says it went. */
const job = (more: Partial<CardJob> = {}): CardJob => ({
  id: 12, command: "debussy test --detach", running: false, place: 1, requested_at: "2026-11-09T11:00:00Z", started_at: "", long_at: "2026-11-09T11:20:00Z", ...more,
});
const went = (started_at: string) => job({ running: true, place: 0, started_at });

test("a job opens in the queue's panel, on its number", () => {
  assert.equal(jobPath(12), "/observability/queue?job=12");
});

test("a job in line says how long it waits; a job that went says its wait, frozen when it started, then how long it runs", () => {
  assert.equal(jobTimes(job(), at("11:03:10"), FR), "en file 3 min");
  assert.equal(jobTimes(went("2026-11-09T11:03:00Z"), at("11:05:30"), FR), "3 min en file · en cours 2 min");
  assert.equal(jobTimes(went("2026-11-09T11:03:00Z"), at("11:30:00"), FR), "3 min en file · en cours 27 min");   // the wait does not grow once it runs
  assert.equal(jobTimes(job(), at("11:03:10"), EN), "queued 3 min");
  assert.equal(jobTimes(went("2026-11-09T11:03:00Z"), at("11:05:30"), EN), "3 min queued · running 2 min");
});

test("the two durations are never added", () => {
  const text = jobTimes(went("2026-11-09T11:03:00Z"), at("11:05:30"), FR);
  assert.doesNotMatch(text, /5 min/);   // 3 + 2
  assert.doesNotMatch(text, /\b6 min/);   // nor the time since it was asked
});

test("the phase now is the wait while it is in line and the run once it goes, as one length, never their sum", () => {
  assert.equal(jobSpan(job(), at("11:03:10"), FR), "3 min");
  assert.equal(jobSpan(went("2026-11-09T11:03:00Z"), at("11:05:30"), FR), "2 min");
});

test("a wait in line is long from 20 minutes, in line or not", () => {
  assert.equal(jobLong(job(), at("11:19:00")), false);
  assert.equal(jobLong(job(), at("11:20:00")), true);
  assert.equal(jobLong(went("2026-11-09T11:25:00Z"), at("11:26:00")), true);   // it waited 25 min before it went, whatever the clock says
  assert.equal(jobLong(went("2026-11-09T11:05:00Z"), at("13:00:00")), false);   // it waited 5 min: the clock no longer matters
});
