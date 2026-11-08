import { test } from "node:test";
import assert from "node:assert/strict";
import { emptyNewSession, filterSessions, isNarrowed, isOngoing, isRunning, statusTone, type SessionStatus, type SessionView } from "./sessions.ts";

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
  assert.equal(isNarrowed([], { status: "ongoing" }), true);
  assert.equal(isNarrowed([], { showArchived: true }), false);
  assert.equal(isNarrowed([s({})], { showArchived: true }), true);
});

const s = (o: Partial<SessionView>): SessionView => ({
  id: "81b7ec4a-8b54-45e2-bd11-b6e005bd53a5", name: "alpha", status: "done", started_at: "2026-11-08T15:00:04Z", ended_at: null, cwd: "/work/inklyne",
  model: "sonnet", cost_usd: 0, owner: "director", requester: "director", role: "", title: "", thread: "", runs: 1, pending: 0, archived: false,
  archived_reason: "", effort: "", ...o,
});

test("a new-session form starts empty, and each call gives a fresh one", () => {
  const a = emptyNewSession();
  assert.deepEqual(a, { name: "", text: "", cwd: "", model: "", effort: "", role: "", thread: "" });
  a.name = "x";
  assert.equal(emptyNewSession().name, "");
});

const ALL: SessionStatus[] = ["held", "starting", "running", "done", "failed", "stopped", "lost"];

test("isOngoing: held, starting and running", () => {
  assert.deepEqual(ALL.map(isOngoing), [true, true, true, false, false, false, false]);
});

test("isRunning: only a session with a run going can be stopped", () => {
  assert.deepEqual(ALL.map(isRunning), [false, true, true, false, false, false, false]);
});

const all = [
  s({ name: "alpha", thread: "fil-1" }),
  s({ id: "22222222-0000", name: "beta", status: "running", owner: "session:alpha", cwd: "/tmp" }),
  s({ id: "33333333-0000", name: "gamma", status: "held", thread: "fil-2", role: "reviewer" }),
  s({ id: "44444444-0000", name: "delta", status: "stopped", archived: true }),
];

test("archived sessions show only on demand", () => {
  assert.deepEqual(filterSessions(all, {}).map((x) => x.name), ["alpha", "beta", "gamma"]);
  assert.deepEqual(filterSessions(all, { showArchived: true }).map((x) => x.name), ["alpha", "beta", "gamma", "delta"]);
});

test("status groups: ongoing is held, starting, running; ended is the rest", () => {
  assert.deepEqual(filterSessions(all, { status: "ongoing" }).map((x) => x.name), ["beta", "gamma"]);
  assert.deepEqual(filterSessions(all, { status: "ended", showArchived: true }).map((x) => x.name), ["alpha", "delta"]);
  assert.equal(filterSessions(all, { status: "all" }).length, 3);
});

test("the search looks in name, id, owner, role, thread and folder, ignoring case and spaces around", () => {
  assert.deepEqual(filterSessions(all, { query: "  BETA " }).map((x) => x.name), ["beta"]);
  assert.deepEqual(filterSessions(all, { query: "22222222" }).map((x) => x.name), ["beta"]);
  assert.deepEqual(filterSessions(all, { query: "fil-2" }).map((x) => x.name), ["gamma"]);
  assert.deepEqual(filterSessions(all, { query: "alpha" }).map((x) => x.name), ["alpha", "beta"]);   // by name, and by owner
  assert.deepEqual(filterSessions(all, { query: "/tmp" }).map((x) => x.name), ["beta"]);
  assert.deepEqual(filterSessions(all, { query: "review" }).map((x) => x.name), ["gamma"]);
  assert.deepEqual(filterSessions(all, { query: "zzz" }), []);
});

test("the filters combine", () => {
  assert.deepEqual(filterSessions(all, { query: "alpha", status: "ongoing" }).map((x) => x.name), ["beta"]);
});
