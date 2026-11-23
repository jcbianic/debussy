import { test } from "node:test";
import assert from "node:assert/strict";
import { queueBusy, queueEnded, queueGio, queuePauseLabel, queuePausedSince, queueMinutes, queuePeak, queuePlacePath, queueRecent, queueRan, queueRemaining, queueWaited, queueMatches, queueWindow, queueRawUrl, queueSourceWords, queueStateWords, queueTone, queueWaiting, queueWorking, type QueueJob } from "./queue.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", owner_where: [], command: "pnpm e2e", cwd: "/w", state: "queued", requested_at: "2026-11-11T10:00:00Z", started_at: null, ended_at: null,
  pid: null, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: 1, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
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
  assert.equal(queueBusy([job({ state: "done", returncode: 0, ending: "ok" })]), false);
  assert.equal(queueBusy([]), false);
});

test("a running job says what time it has left, a late one says it is past", () => {
  const running = job({ state: "running", started_at: "2026-11-11T10:00:00Z", timeout_s: 1800 });
  assert.equal(queueRemaining(running, at("2026-11-11T10:05:00Z"), FR_TONGUE), "reste 25 min");
  assert.equal(queueRemaining(running, at("2026-11-11T10:31:00Z"), FR_TONGUE), "délai dépassé");
  assert.equal(queueRemaining(job(), at("2026-11-11T10:05:00Z"), FR_TONGUE), "");  // a job that waits has no clock yet
});

test("an ended job says how it ended: its return code, past its timeout, cancelled, or lost", () => {
  assert.equal(queueEnded(job({ state: "done", returncode: 0, ending: "ok" }), FR_TONGUE), "terminé, code 0");
  assert.equal(queueEnded(job({ state: "done", returncode: 2, ending: "failed" }), FR_TONGUE), "échoué, code 2");
  assert.equal(queueEnded(job({ state: "done", returncode: null, lost: true, ending: "lost" }), FR_TONGUE), "perdu : son processus a disparu");
  assert.equal(queueEnded(job({ state: "expired", ending: "expired" }), FR_TONGUE), "délai dépassé, arrêté");
  assert.equal(queueEnded(job({ state: "cancelled", ending: "cancelled" }), FR_TONGUE), "annulé");
});

test("a job's tone: running is active, waiting is neutral, a failure is bad, past its timeout warns", () => {
  const tones = (j: Partial<QueueJob>) => queueTone(job(j));
  assert.deepEqual(
    [tones({ state: "running" }), tones({}), tones({ state: "done", returncode: 0, ending: "ok" }), tones({ state: "done", returncode: 1, ending: "failed" }), tones({ state: "done", lost: true, ending: "lost" }), tones({ state: "expired", ending: "expired" }), tones({ state: "cancelled", ending: "cancelled" })],
    ["active", "neutral", "ok", "bad", "bad", "warn", "neutral"],
  );
});

test("where a ceiling comes from, and a timeout in the minutes the field takes", () => {
  assert.deepEqual((["ledger", "env", "default"] as const).map((s) => queueSourceWords(s, FR_TONGUE)), ["réglé ici", "valeur de l'environnement", "valeur par défaut"]);
  assert.equal(queueMinutes(1800), 30);
  assert.equal(queueMinutes(90), 2);
});

test("a job the queue killed for its memory says so, with what it weighed and its limit, and is bad whatever its code", () => {
  const killed = job({ state: "done", returncode: 137, stopped_by: "memory", ending: "memory", peak_mib: 12595, mem_limit_mib: 12288 });
  assert.equal(queueEnded(killed, FR_TONGUE), "tué par la file : mémoire 12,3 Gio au-delà de 12 Gio");
  assert.equal(queueTone(killed), "bad");
  assert.equal(queueTone({ ...killed, returncode: 0 }), "bad");
  assert.equal(queueEnded({ ...killed, peak_mib: null }, FR_TONGUE), "tué par la file : mémoire au-delà de 12 Gio");
  assert.equal(queueEnded(job({ state: "done", returncode: 137, ending: "failed" }), FR_TONGUE), "échoué, code 137");  // killed by another hand
});

test("a peak is a size in Gio, and a dash for a job that was never measured", () => {
  assert.equal(queuePeak(job({ peak_mib: 1434 }), FR_TONGUE), "1,4 Gio");
  assert.equal(queuePeak(job({ peak_mib: 2048 }), FR_TONGUE), "2 Gio");
  assert.equal(queuePeak(job({ peak_mib: null }), FR_TONGUE), "—");
  assert.equal(queuePeak(job({ peak_mib: 0 }), FR_TONGUE), "0 Gio");
  assert.equal(queuePeak(job({ peak_mib: 38 }), FR_TONGUE), "38 Mio");
  assert.equal(queuePeak(job({ peak_mib: 0.4 }), FR_TONGUE), "0 Mio");
  assert.equal(queuePeak(job({ peak_mib: 102.4 }), FR_TONGUE), "0,1 Gio");
  assert.equal(queueGio(512, FR_TONGUE), "0,5 Gio");
  assert.equal(queueGio(8192, FR_TONGUE), "8 Gio");
});

test("the pause is worded for the switch and for the notice, in the reader's zone; nothing when the line runs", () => {
  assert.equal(queuePauseLabel(null, FR_TONGUE), "Mettre la file en pause");
  assert.equal(queuePauseLabel("2026-11-21T10:00:00Z", FR_TONGUE), "Relancer la file");
  assert.equal(queuePausedSince(null, "Europe/Paris", FR_TONGUE), "");
  assert.equal(queuePausedSince("2026-11-21T10:05:00Z", "Europe/Paris", FR_TONGUE), "File en pause depuis 11:05 : aucun job ne démarre");
});

test("a job that waits has an Attente that moves with the clock and no Exécution", () => {
  const waiting = job({ requested_at: "2026-11-11T10:00:00Z" });
  assert.equal(queueWaited(waiting, at("2026-11-11T10:03:00Z"), FR_TONGUE), "3 min 00 s");
  assert.equal(queueRan(waiting, at("2026-11-11T10:03:00Z"), FR_TONGUE), "");
});

test("a job that runs has its wait fixed at its start and an Exécution that moves", () => {
  const running = job({ state: "running", started_at: "2026-11-11T10:01:00Z" });
  assert.equal(queueWaited(running, at("2026-11-11T10:09:00Z"), FR_TONGUE), "1 min 00 s");
  assert.equal(queueRan(running, at("2026-11-11T10:09:00Z"), FR_TONGUE), "8 min 00 s");
});

test("an ended job keeps both durations whatever the clock says", () => {
  const done = job({ state: "done", returncode: 0, started_at: "2026-11-11T10:00:30Z", ended_at: "2026-11-11T10:03:30Z" });
  assert.equal(queueWaited(done, at("2026-11-11T12:00:00Z"), FR_TONGUE), "30 s");
  assert.equal(queueRan(done, at("2026-11-11T12:00:00Z"), FR_TONGUE), "3 min 00 s");
});

test("a job cancelled while it waited waited until its cancelling and never ran", () => {
  const cancelled = job({ state: "cancelled", ended_at: "2026-11-11T10:02:00Z" });
  assert.equal(queueWaited(cancelled, at("2026-11-11T12:00:00Z"), FR_TONGUE), "2 min 00 s");
  assert.equal(queueRan(cancelled, at("2026-11-11T12:00:00Z"), FR_TONGUE), "");
});

test("an unreadable stamp gives a dash", () => {
  assert.equal(queueWaited(job({ requested_at: "nope" }), at("2026-11-11T10:00:00Z"), FR_TONGUE), "—");
  assert.equal(queueRan(job({ state: "running", started_at: "nope" }), at("2026-11-11T10:00:00Z"), FR_TONGUE), "—");
});

const agentPage = (id: string) => `/agents/${encodeURIComponent(id)}`;   // the Agent layer's `agentPath`, which this layer does not import
test("queuePlacePath leads a place of a job to its page by the kind of its key, and none to a kind it does not know", () => {
  assert.equal(queuePlacePath("agent:ravel", agentPage), "/agents/ravel");
  assert.equal(queuePlacePath("card:12", agentPage), "/cards/12");
  assert.equal(queuePlacePath("board:alpha", agentPage), "/boards/alpha");
  assert.equal(queuePlacePath("agent:a b", agentPage), "/agents/a%20b");
  assert.equal(queuePlacePath("ticket:7", agentPage), null);
  assert.equal(queuePlacePath("director", agentPage), null);
});

test("a window under its bound cuts nothing, and what is added follows what was there", () => {
  assert.deepEqual(queueWindow("one\n", "two\n", 100), { text: "one\ntwo\n", cut: false });
});

test("a window over its bound drops its head, on a line", () => {
  assert.deepEqual(queueWindow("aaaa\nbbbb\n", "cccc\n", 12), { text: "bbbb\ncccc\n", cut: true });
  assert.deepEqual(queueWindow("aaaa\nbbbb\n", "cccc\n", 8), { text: "cccc\n", cut: true });  // the cut falls inside a line: the line goes whole
  assert.deepEqual(queueWindow("aaaa\n", "bbbb\n", 5), { text: "bbbb\n", cut: true });  // the cut falls on a line's start: it stays
});

test("a single line longer than the window is kept by its end, since no line boundary is left", () => {
  assert.deepEqual(queueWindow("", "x".repeat(50), 10), { text: "x".repeat(10), cut: true });
});

test("a window once cut stays said to be cut, however little is added after", () => {
  assert.equal(queueWindow("a", "b", 100, true).cut, true);
  assert.equal(queueWindow("a", "b", 100).cut, false);
});

test("the raw file of a job is a link of the gateway, never a path", () => {
  assert.equal(queueRawUrl(7), "/api/queue/jobs/7/output/raw");
});

test("a search marks every occurrence, whatever the case, and says how many", () => {
  const found = queueMatches("Error: boom\nerror again\nERROR", "error");
  assert.equal(found.count, 3);
  assert.deepEqual(found.segments.filter((s) => s.match).map((s) => s.text), ["Error", "error", "ERROR"]);
  assert.equal(found.segments.map((s) => s.text).join(""), "Error: boom\nerror again\nERROR");
});

test("an empty query marks nothing and leaves the text whole", () => {
  assert.deepEqual(queueMatches("abc", ""), { segments: [{ text: "abc", match: false }], count: 0 });
  assert.deepEqual(queueMatches("", "x"), { segments: [], count: 0 });
});

test("the characters of a regex are taken literally", () => {
  const found = queueMatches("a.c abc a+c (x) [y]", ".");
  assert.equal(found.count, 1);
  assert.equal(queueMatches("a+c a+c", "a+c").count, 2);
  assert.equal(queueMatches("(x) [y]", "(x)").count, 1);
  assert.equal(queueMatches("(x) [y]", "[y]").count, 1);
  assert.equal(queueMatches("aaa", "aa").count, 1);  // occurrences do not overlap
});

test("past 1 000 occurrences the count stays exact and the rest is not marked", () => {
  const found = queueMatches("x".repeat(1500), "x");
  assert.equal(found.count, 1500);
  assert.equal(found.segments.filter((s) => s.match).length, 1000);
  assert.equal(found.segments.map((s) => s.text).join(""), "x".repeat(1500));
});
