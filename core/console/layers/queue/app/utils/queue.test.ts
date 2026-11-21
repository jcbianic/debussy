import { test } from "node:test";
import assert from "node:assert/strict";
import { queueBusy, queueEnded, queueGio, queueMinutes, queuePeak, queueRecent, queueRemaining, queueSince, queueSourceWords, queueStateWords, queueTone, queueWaiting, queueWorking, type QueueJob } from "./queue.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", command: "pnpm e2e", cwd: "/w", state: "queued", requested_at: "2026-11-11T10:00:00Z", started_at: null, ended_at: null,
  pid: null, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: 1, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ...over,
});
const at = (iso: string) => Date.parse(iso);

test("queueStateWords says each state of a job in French", () => {
  assert.equal(queueStateWords("queued", FR_TONGUE), "en attente");
  assert.equal(queueStateWords("running", FR_TONGUE), "en cours");
  assert.equal(queueStateWords("done", FR_TONGUE), "terminé");
  assert.equal(queueStateWords("cancelled", FR_TONGUE), "annulé");
  assert.equal(queueStateWords("expired", FR_TONGUE), "délai dépassé");
});

test("what runs, what waits in line and what ended are told apart, the latest ended first", () => {
  const jobs = [job({ id: 1, state: "done", returncode: 0 }), job({ id: 2, state: "running" }), job({ id: 3, place: 2 }), job({ id: 4, place: 1 }), job({ id: 5, state: "cancelled" })];
  assert.deepEqual(queueWorking(jobs).map((j) => j.id), [2]);
  assert.deepEqual(queueWaiting(jobs).map((j) => j.id), [4, 3]);  // by place in line
  assert.deepEqual(queueRecent(jobs).map((j) => j.id), [5, 1]);
  assert.equal(queueBusy(jobs), true);
  assert.equal(queueBusy([job({ state: "done", returncode: 0 })]), false);
  assert.equal(queueBusy([]), false);
});

test("a running job says since when it runs and what time it has left, a late one says it is past", () => {
  const running = job({ state: "running", started_at: "2026-11-11T10:00:00Z", timeout_s: 1800 });
  assert.equal(queueSince(running, at("2026-11-11T10:05:00Z"), FR_TONGUE), "5 min 00 s");
  assert.equal(queueRemaining(running, at("2026-11-11T10:05:00Z"), FR_TONGUE), "reste 25 min");
  assert.equal(queueRemaining(running, at("2026-11-11T10:31:00Z"), FR_TONGUE), "délai dépassé");
  assert.equal(queueRemaining(job(), at("2026-11-11T10:05:00Z"), FR_TONGUE), "");  // a job that waits has no clock yet
});

test("an ended job says how it ended: its return code, past its timeout, cancelled, or lost", () => {
  assert.equal(queueEnded(job({ state: "done", returncode: 0 }), FR_TONGUE), "terminé, code 0");
  assert.equal(queueEnded(job({ state: "done", returncode: 2 }), FR_TONGUE), "échoué, code 2");
  assert.equal(queueEnded(job({ state: "done", returncode: null, lost: true }), FR_TONGUE), "perdu : son processus a disparu");
  assert.equal(queueEnded(job({ state: "expired" }), FR_TONGUE), "délai dépassé, arrêté");
  assert.equal(queueEnded(job({ state: "cancelled" }), FR_TONGUE), "annulé");
});

test("a job's tone: running is active, waiting is neutral, a failure is bad, past its timeout warns", () => {
  const tones = (j: Partial<QueueJob>) => queueTone(job(j));
  assert.deepEqual(
    [tones({ state: "running" }), tones({}), tones({ state: "done", returncode: 0 }), tones({ state: "done", returncode: 1 }), tones({ state: "done", lost: true }), tones({ state: "expired" }), tones({ state: "cancelled" })],
    ["active", "neutral", "ok", "bad", "bad", "warn", "neutral"],
  );
});

test("where a ceiling comes from, and a timeout in the minutes the field takes", () => {
  assert.deepEqual((["ledger", "env", "default"] as const).map((s) => queueSourceWords(s, FR_TONGUE)), ["réglé ici", "valeur de l'environnement", "valeur par défaut"]);
  assert.equal(queueMinutes(1800), 30);
  assert.equal(queueMinutes(90), 2);
});

test("a job the queue killed for its memory says so, with what it weighed and its limit, and is bad whatever its code", () => {
  const killed = job({ state: "done", returncode: 137, stopped_by: "memory", peak_mib: 12595, mem_limit_mib: 12288 });
  assert.equal(queueEnded(killed, FR_TONGUE), "tué par la file : mémoire 12,3 Gio au-delà de 12 Gio");
  assert.equal(queueTone(killed), "bad");
  assert.equal(queueTone({ ...killed, returncode: 0 }), "bad");
  assert.equal(queueEnded({ ...killed, peak_mib: null }, FR_TONGUE), "tué par la file : mémoire au-delà de 12 Gio");
  assert.equal(queueEnded(job({ state: "done", returncode: 137 }), FR_TONGUE), "échoué, code 137");  // killed by another hand
});

test("a peak is a size in Gio, and a dash for a job that was never measured", () => {
  assert.equal(queuePeak(job({ peak_mib: 1434 }), FR_TONGUE), "1,4 Gio");
  assert.equal(queuePeak(job({ peak_mib: 2048 }), FR_TONGUE), "2 Gio");
  assert.equal(queuePeak(job({ peak_mib: null }), FR_TONGUE), "—");
  assert.equal(queuePeak(job({ peak_mib: 0 }), FR_TONGUE), "0 Gio");
  assert.equal(queueGio(512, FR_TONGUE), "0,5 Gio");
  assert.equal(queueGio(8192, FR_TONGUE), "8 Gio");
});
