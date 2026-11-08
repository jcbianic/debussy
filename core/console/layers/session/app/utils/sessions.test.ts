import { test } from "node:test";
import assert from "node:assert/strict";
import {
  DEFAULT_SIZE, childrenQuery, emptyNewSession, flatRows, isFiltered, isOngoing, isRunning, isTree, motherOf, nextSort, parseTableState, statusTone, toListQuery,
  toRouteQuery, treeRows, type SessionStatus, type SessionView, type TableState,
} from "./sessions.ts";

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

const T = (o: Partial<TableState> = {}): TableState => ({ q: "", status: "all", archived: false, sort: "started", asc: false, page: 1, size: DEFAULT_SIZE, ...o });

test("the state of the table is read from the URL, tolerantly: anything odd falls back to the default", () => {
  assert.deepEqual(parseTableState({}), T());
  assert.deepEqual(parseTableState({ q: " alpha ", status: "ongoing", archived: "1", sort: "cost", asc: "1", page: "3", size: "50" }),
    T({ q: "alpha", status: "ongoing", archived: true, sort: "cost", asc: true, page: 3, size: 50 }));
  assert.deepEqual(parseTableState({ status: "sleeping", sort: "size", page: "-2", size: "7", archived: "no" }), T());
  assert.equal(parseTableState({ status: "failed" }).status, "failed");  // one status, as the rail filters
  assert.equal(parseTableState({ page: "abc" }).page, 1);
  assert.equal(parseTableState({ q: ["a", "b"] }).q, "a");  // a repeated parameter: the first
});

test("the URL keeps only what is not the default, so the plain list has a plain address", () => {
  assert.deepEqual(toRouteQuery(T()), {});
  assert.deepEqual(toRouteQuery(T({ q: "alpha", status: "ended", archived: true, sort: "name", asc: true, page: 2, size: 10 })),
    { q: "alpha", status: "ended", archived: "1", sort: "name", asc: "1", page: "2", size: "10" });
});

test("the gateway is asked for the page: the mothers alone while nothing narrows, the order when not the default", () => {
  assert.deepEqual(toListQuery(T({ size: 25 })), { top: true, limit: 25, offset: 0 });
  assert.deepEqual(toListQuery(T({ archived: true, sort: "cost", asc: true })), { all: true, top: true, sort: "cost", asc: true, limit: 25, offset: 0 });
  assert.deepEqual(toListQuery(T({ q: "x", status: "ongoing", archived: true, page: 3, size: 10 })), { q: "x", status: "ongoing", all: true, limit: 10, offset: 20 });
});

test("a tree while nothing narrows the list; a search or a status shows every session that matches, flat", () => {
  assert.equal(isTree(T({ archived: true, page: 3 })), true);
  assert.equal(isTree(T({ q: "a" })), false);
  assert.equal(isTree(T({ status: "held" })), false);
});

test("a column clicked again turns its order around; another column starts the natural way (a name from A)", () => {
  assert.deepEqual(nextSort(T(), "started"), { sort: "started", asc: true });
  assert.deepEqual(nextSort(T({ sort: "cost", asc: true }), "cost"), { sort: "cost", asc: false });
  assert.deepEqual(nextSort(T(), "cost"), { sort: "cost", asc: false });
  assert.deepEqual(nextSort(T(), "name"), { sort: "name", asc: true });
});

test("a session's children are asked by its id, in the table's order, archived ones as the table shows them", () => {
  assert.deepEqual(childrenQuery("id-1", T()), { owner: "session:id-1", limit: 200 });
  assert.deepEqual(childrenQuery("id-1", T({ archived: true, sort: "name", asc: true })), { owner: "session:id-1", all: true, sort: "name", asc: true, limit: 200 });
});

test("the list is « filtered » only when a search, a status or the archived restrict it", () => {
  assert.equal(isFiltered(T({ page: 4, size: 10 })), false);  // a page, an order are not filters
  assert.equal(isFiltered(T({ q: "  ", sort: "cost" })), false);
  assert.equal(isFiltered(T({ q: "a" })), true);
  assert.equal(isFiltered(T({ status: "ended" })), true);
  assert.equal(isFiltered(T({ archived: true })), true);
});

const v = (name: string, o: Partial<SessionView> = {}): SessionView => ({
  id: `id-${name}`, name, status: "done", started_at: "2026-11-08T15:00:04Z", ended_at: null, owner: "director", requester: "director", role: "", thread: "",
  cwd: "", model: "", effort: "", cost_usd: 0, runs: 1, pending: 0, children: 0, archived: false, archived_reason: "", ...o,
});

test("the tree: each mother, then the children of the open ones under it, one step further", () => {
  const top = [v("a", { children: 2 }), v("b", { children: 1 })];
  const children = { "id-a": [v("a1", { children: 1, owner: "session:a" }), v("a2", { owner: "session:a" })], "id-a1": [v("a1x", { owner: "session:a1" })], "id-b": [v("b1")] };
  const rows = (open: string[]) => treeRows(top, children, new Set(open)).map((r) => `${"  ".repeat(r.depth)}${r.session.name}${r.open ? " -" : ""}`);
  assert.deepEqual(rows([]), ["a", "b"]);
  assert.deepEqual(rows(["id-a", "id-a1"]), ["a -", "  a1 -", "    a1x", "  a2", "b"]);
  assert.deepEqual(rows(["id-a1"]), ["a", "b"]);  // a closed mother hides its open children
  assert.deepEqual(rows(["id-b", "id-z"]), ["a", "b -", "  b1"]);
  assert.deepEqual(treeRows([v("c", { children: 3 })], {}, new Set(["id-c"])).map((r) => [r.session.name, r.open]), [["c", true]]);  // children not read yet
});

test("flat, a child says which session created it", () => {
  assert.deepEqual(flatRows([v("a"), v("a1", { owner: "session:a" })]).map((r) => [r.session.name, r.depth, r.mother]), [["a", 0, ""], ["a1", 0, "a"]]);
  assert.equal(motherOf("session:alpha"), "alpha");
  assert.equal(motherOf("card:12"), "");
  assert.equal(motherOf("director"), "");
});
