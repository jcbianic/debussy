import { test } from "node:test";
import assert from "node:assert/strict";
import { emptyNewSession, filterSessions, isLive, isNarrowed, isRunning, statusTone, type SessionView } from "./sessions.ts";

test("statusTone groups the statuses by what they mean", () => {
  assert.equal(statusTone("running"), "active");
  assert.equal(statusTone("starting"), "active");
  assert.equal(statusTone("done"), "ok");
  assert.equal(statusTone("held"), "warn");
  assert.equal(statusTone("failed"), "bad");
  assert.equal(statusTone("lost"), "bad");
  assert.equal(statusTone("stopped"), "neutral");
});

test("an empty list is « narrowed » only when a filter restricts it", () => {
  assert.equal(isNarrowed([], {}), false);
  assert.equal(isNarrowed([], { query: "  " }), false);
  assert.equal(isNarrowed([], { query: "x" }), true);
  assert.equal(isNarrowed([], { status: "live" }), true);
  assert.equal(isNarrowed([], { showClosed: true }), false);
  assert.equal(isNarrowed([s({})], { showClosed: true }), true);
});

const s = (o: Partial<SessionView>): SessionView => ({
  id: "81b7ec4a-8b54-45e2-bd11-b6e005bd53a5", name: "alpha", status: "done", started_at: "2026-11-08T15:00:04Z", ended_at: null, cwd: "/work/inklyne",
  model: "sonnet", cost_usd: 0, owner: "director", thread: "", runs: 1, pending: 0, closed: false, closed_reason: "", effort: "", ...o,
});

test("a new-session form starts empty, and each call gives a fresh one", () => {
  const a = emptyNewSession();
  assert.deepEqual(a, { name: "", text: "", cwd: "", model: "", effort: "", thread: "" });
  a.name = "x";
  assert.equal(emptyNewSession().name, "");
});

test("isLive: held, starting and running", () => {
  assert.deepEqual(["held", "starting", "running", "done", "failed", "stopped", "lost"].map(isLive), [true, true, true, false, false, false, false]);
});

test("isRunning: only a session with a run going can be stopped", () => {
  assert.deepEqual(["held", "starting", "running", "done", "stopped"].map(isRunning), [false, true, true, false, false]);
});

const all = [
  s({ name: "alpha", thread: "fil-1" }),
  s({ id: "22222222-0000", name: "beta", status: "running", owner: "alpha", cwd: "/tmp" }),
  s({ id: "33333333-0000", name: "gamma", status: "held", thread: "fil-2" }),
  s({ id: "44444444-0000", name: "delta", status: "stopped", closed: true }),
];

test("closed sessions show only on demand", () => {
  assert.deepEqual(filterSessions(all, {}).map((x) => x.name), ["alpha", "beta", "gamma"]);
  assert.deepEqual(filterSessions(all, { showClosed: true }).map((x) => x.name), ["alpha", "beta", "gamma", "delta"]);
});

test("status groups: live is held, starting, running; ended is the rest", () => {
  assert.deepEqual(filterSessions(all, { status: "live" }).map((x) => x.name), ["beta", "gamma"]);
  assert.deepEqual(filterSessions(all, { status: "ended", showClosed: true }).map((x) => x.name), ["alpha", "delta"]);
  assert.equal(filterSessions(all, { status: "all" }).length, 3);
});

test("the search looks in name, id, owner, thread and folder, ignoring case and spaces around", () => {
  assert.deepEqual(filterSessions(all, { query: "  BETA " }).map((x) => x.name), ["beta"]);
  assert.deepEqual(filterSessions(all, { query: "22222222" }).map((x) => x.name), ["beta"]);
  assert.deepEqual(filterSessions(all, { query: "fil-2" }).map((x) => x.name), ["gamma"]);
  assert.deepEqual(filterSessions(all, { query: "alpha" }).map((x) => x.name), ["alpha", "beta"]);   // by name, and by owner
  assert.deepEqual(filterSessions(all, { query: "/tmp" }).map((x) => x.name), ["beta"]);
  assert.deepEqual(filterSessions(all, { query: "zzz" }), []);
});

test("the filters combine", () => {
  assert.deepEqual(filterSessions(all, { query: "alpha", status: "live" }).map((x) => x.name), ["beta"]);
});
