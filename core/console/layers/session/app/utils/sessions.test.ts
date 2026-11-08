import { test } from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_SIZE, emptyNewSession, isFiltered, isOngoing, isRunning, parseTableState, statusTone, toListQuery, toRouteQuery, type SessionStatus } from "./sessions.ts";

test("statusTone groups the statuses by what they mean", () => {
  assert.equal(statusTone("running"), "active");
  assert.equal(statusTone("starting"), "active");
  assert.equal(statusTone("done"), "ok");
  assert.equal(statusTone("held"), "warn");
  assert.equal(statusTone("failed"), "bad");
  assert.equal(statusTone("lost"), "bad");
  assert.equal(statusTone("stopped"), "neutral");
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

test("the state of the table is read from the URL, tolerantly: anything odd falls back to the default", () => {
  assert.deepEqual(parseTableState({}), { q: "", status: "all", archived: false, page: 1, size: DEFAULT_SIZE });
  assert.deepEqual(parseTableState({ q: " alpha ", status: "ongoing", archived: "1", page: "3", size: "50" }), { q: "alpha", status: "ongoing", archived: true, page: 3, size: 50 });
  assert.deepEqual(parseTableState({ status: "sleeping", page: "-2", size: "7", archived: "no" }), { q: "", status: "all", archived: false, page: 1, size: DEFAULT_SIZE });
  assert.equal(parseTableState({ page: "abc" }).page, 1);
  assert.equal(parseTableState({ q: ["a", "b"] }).q, "a");  // a repeated parameter: the first
});

test("the URL keeps only what is not the default, so the plain list has a plain address", () => {
  assert.deepEqual(toRouteQuery({ q: "", status: "all", archived: false, page: 1, size: DEFAULT_SIZE }), {});
  assert.deepEqual(toRouteQuery({ q: "alpha", status: "ended", archived: true, page: 2, size: 10 }), { q: "alpha", status: "ended", archived: "1", page: "2", size: "10" });
});

test("the gateway is asked for the page: offset from the page and size, the archived on demand, no status when all", () => {
  assert.deepEqual(toListQuery({ q: "", status: "all", archived: false, page: 1, size: 25 }), { limit: 25, offset: 0 });
  assert.deepEqual(toListQuery({ q: "x", status: "ongoing", archived: true, page: 3, size: 10 }), { q: "x", status: "ongoing", all: true, limit: 10, offset: 20 });
});

test("the list is « filtered » only when a search, a status or the archived restrict it", () => {
  assert.equal(isFiltered({ q: "", status: "all", archived: false, page: 4, size: 10 }), false);  // a page is not a filter
  assert.equal(isFiltered({ q: "  ", status: "all", archived: false, page: 1, size: 10 }), false);
  assert.equal(isFiltered({ q: "a", status: "all", archived: false, page: 1, size: 10 }), true);
  assert.equal(isFiltered({ q: "", status: "ended", archived: false, page: 1, size: 10 }), true);
  assert.equal(isFiltered({ q: "", status: "all", archived: true, page: 1, size: 10 }), true);
});
