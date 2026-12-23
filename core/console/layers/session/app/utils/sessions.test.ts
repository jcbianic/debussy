import { test } from "node:test";
import assert from "node:assert/strict";
import {
  DEFAULT_SIZE, emptyNewSession, flatRows, isFiltered, isOngoing, isRunning, isTree, nextSort, ownerSession, parseTableState, sessionPath, sessionStatusLabel, sessionTab, sessionTabQuery,
  SESSION_COMMANDS, SESSIONS_COMMANDS, sessionActs, sessionFileUrl, sessionPageActs, sessionTabs, statusTone, subSessionsQuery, toListQuery, toRouteQuery, treeRows, type SessionStatus, type SessionView, type TableState,
} from "./sessions.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("statusTone groups the statuses by what they mean", () => {
  assert.equal(statusTone("running"), "active");
  assert.equal(statusTone("starting"), "active");
  assert.equal(statusTone("done"), "ok");
  assert.equal(statusTone("held"), "warn");
  assert.equal(statusTone("failed"), "bad");
  assert.equal(statusTone("lost"), "bad");
  assert.equal(statusTone("stopped"), "neutral");
});

test("a session's page follows its id, never its name, which archiving frees", () => {
  assert.equal(sessionPath({ id: "0b6a-41" }), "/observability/sessions/0b6a-41");
  assert.equal(sessionPath({ id: "a b" }), "/observability/sessions/a%20b");
});

test("a new-session form starts empty, and each call gives a fresh one", () => {
  const a = emptyNewSession();
  assert.deepEqual(a, { name: "", text: "", cwd: "", model: "", effort: "", role: "", thread: "", files: [] });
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
  assert.equal(parseTableState({ status: "failed" }).status, "failed");
  assert.equal(parseTableState({ page: "abc" }).page, 1);
  assert.equal(parseTableState({ q: ["a", "b"] }).q, "a");
});

test("the URL keeps only what is not the default, so the plain list has a plain address", () => {
  assert.deepEqual(toRouteQuery(T()), {});
  assert.deepEqual(toRouteQuery(T({ q: "alpha", status: "ended", archived: true, sort: "name", asc: true, page: 2, size: 10 })),
    { q: "alpha", status: "ended", archived: "1", sort: "name", asc: "1", page: "2", size: "10" });
});

test("the gateway is asked for the page: the roots alone while nothing narrows, the order when not the default", () => {
  assert.deepEqual(toListQuery(T({ size: 25 })), { roots: true, limit: 25, offset: 0 });
  assert.deepEqual(toListQuery(T({ archived: true, sort: "cost", asc: true })), { all: true, roots: true, sort: "cost", asc: true, limit: 25, offset: 0 });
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

test("a session's sub-sessions are asked by its id, in the table's order, archived ones as the table shows them", () => {
  assert.deepEqual(subSessionsQuery("id-1", T()), { owner: "session:id-1", limit: 200 });
  assert.deepEqual(subSessionsQuery("id-1", T({ archived: true, sort: "name", asc: true })), { owner: "session:id-1", all: true, sort: "name", asc: true, limit: 200 });
});

test("the list is « filtered » only when a search, a status or the archived restrict it", () => {
  assert.equal(isFiltered(T({ page: 4, size: 10 })), false);
  assert.equal(isFiltered(T({ q: "  ", sort: "cost" })), false);
  assert.equal(isFiltered(T({ q: "a" })), true);
  assert.equal(isFiltered(T({ status: "ended" })), true);
  assert.equal(isFiltered(T({ archived: true })), true);
});

const v = (name: string, o: Partial<SessionView> = {}): SessionView => ({
  id: `id-${name}`, name, label: name, agent_name: "", for_name: "", place: "", place_name: "", status: "done", started_at: "2026-11-08T15:00:04Z", ended_at: null, owner: "director", owner_name: "director", requester: "director", requester_name: "director", role: "", thread: "",
  cwd: "", cut_at: "", model: "", effort: "", harness: "claude", runner: "", cost_usd: 0, runs: 1, pending: 0, awaits: false, pending_since: "", sub_sessions: 0, tree_active: 0, tree_pending: 0, tree_cost_usd: 0, archived: false, title: "", archived_reason: "", context: null, leaving: "", failure: "", heard: "", said: "", held: "", held_at: "", held_why: "", archived_at: null, ...o,
});

test("the tree: each root, then the sub-sessions of the open ones under it, one step further", () => {
  const roots = [v("a", { sub_sessions: 2 }), v("b", { sub_sessions: 1 })];
  const subs = { "id-a": [v("a1", { sub_sessions: 1, owner: "id-a", owner_name: "a" }), v("a2", { owner: "id-a", owner_name: "a" })], "id-a1": [v("a1x", { owner: "id-a1", owner_name: "a1" })], "id-b": [v("b1")] };
  const rows = (open: string[]) => treeRows(roots, subs, new Set(open)).map((r) => `${"  ".repeat(r.depth)}${r.session.name}${r.open ? " -" : ""}`);
  assert.deepEqual(rows([]), ["a", "b"]);
  assert.deepEqual(rows(["id-a", "id-a1"]), ["a -", "  a1 -", "    a1x", "  a2", "b"]);
  assert.deepEqual(rows(["id-a1"]), ["a", "b"]);
  assert.deepEqual(rows(["id-b", "id-z"]), ["a", "b -", "  b1"]);
  assert.deepEqual(treeRows([v("c", { sub_sessions: 3 })], {}, new Set(["id-c"])).map((r) => [r.session.name, r.open]), [["c", true]]);
});

test("flat, a sub-session says whose sub-session it is", () => {
  assert.deepEqual(flatRows([v("a"), v("a1", { owner: "id-a", owner_name: "a" })]).map((r) => [r.session.name, r.depth, r.ownerSession]), [["a", 0, ""], ["a1", 0, "a"]]);
  assert.equal(ownerSession({ owner: "id-alpha", owner_name: "alpha" }), "alpha");
  assert.equal(ownerSession({ owner: "ticket:12", owner_name: "ticket:12" }), "");
  assert.equal(ownerSession({ owner: "director", owner_name: "director" }), "");
});

test("a session's page opens on its conversation; `?view=tree` opens it on its tree, and only that goes into the URL", () => {
  assert.equal(sessionTab({}), "chat");
  assert.equal(sessionTab({ view: "tree" }), "tree");
  assert.equal(sessionTab({ view: ["tree"] }), "tree");
  assert.equal(sessionTab({ view: "dag" }), "chat");
  assert.deepEqual(sessionTabQuery("chat"), {});
  assert.deepEqual(sessionTabQuery("tree"), { view: "tree" });
});

test("the tree's tab is always offered, and counts the sessions once there are sub-sessions", () => {
  assert.deepEqual(sessionTabs(1, FR_TONGUE).map((t) => [t.id, t.label]), [["chat", "Conversation"], ["tree", "Arbre"]]);
  assert.deepEqual(sessionTabs(3, FR_TONGUE).map((t) => t.label), ["Conversation", "Arbre · 3"]);
});

test("a session's page declares a command per tab (c, a) and the links' steps (j, k); the steps act in the tree alone", () => {
  assert.deepEqual(SESSION_COMMANDS.list.map((c) => [c.id, c.keys]),
    [["session.chat", ["c"]], ["session.tree", ["a"]], ["session.link.next", ["j"]], ["session.link.previous", ["k"]]]);
  const did: unknown[] = [];
  const acts = sessionActs((t) => did.push(t), (by) => did.push(by));
  for (const id of ["session.tree", "session.chat", "session.link.next", "session.link.previous"] as const) acts[id]!();
  assert.deepEqual(did, ["tree", "chat", 1, -1]);
  const flat = sessionActs(() => undefined);
  assert.equal(flat["session.link.next"], undefined);
  assert.equal(flat["session.link.previous"], undefined);
});

test("the sessions' table declares the next page (n) and the previous one (p), each acting when there is one", () => {
  assert.deepEqual(SESSIONS_COMMANDS.list.map((c) => [c.id, c.keys]), [["sessions.page.next", ["n"]], ["sessions.page.previous", ["p"]], ["session.ceilings", undefined]]);
  const shown: number[] = [];
  const acting = (page: number, pages: number) => Object.entries(sessionPageActs(page, pages, (p) => shown.push(p))).filter(([, a]) => a).map(([id]) => id);
  assert.deepEqual(acting(1, 1), []);
  assert.deepEqual(acting(1, 3), ["sessions.page.next"]);
  assert.deepEqual(acting(3, 3), ["sessions.page.previous"]);
  const both = sessionPageActs(2, 3, (p) => shown.push(p));
  both["sessions.page.next"]!(); both["sessions.page.previous"]!();
  assert.deepEqual(shown, [3, 1]);
});

test("a session's file is served by its route, the name quoted", () => {
  assert.equal(sessionFileUrl("k", "x y.png"), "/api/sessions/k/files/x%20y.png");
});

test("a session's status is said in the reader's language, each its own word", () => {
  const said = (l: "fr" | "en") => (["running", "done", "failed", "stopped", "held", "starting", "lost"] as SessionStatus[]).map((s) => sessionStatusLabel(s, tongueOf(l)));
  assert.deepEqual(said("fr"), ["en cours", "terminée", "en échec", "arrêtée", "retenue", "démarre", "perdue"]);
  assert.deepEqual(said("en"), ["running", "done", "failed", "stopped", "held", "starting", "lost"]);
});
