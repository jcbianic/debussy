import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardFile } from "./boards.ts";
import { boardFamilyOf, boardHealth, boardLine, boardSettings } from "./boardSettings.ts";

const file = (status: BoardFile["status"], problem = ""): BoardFile => ({ path: "/i/boards/b.toml", status, problem, text: "" });
const board = (more = {}) => ({ problem: "", migration: "", former: [], ...more });
const health = (f: BoardFile | null, more = {}, dirty = false, refused = "") => boardHealth({ file: f, board: board(more), dirty, refused });

test("a file that reads and a definition alike are healthy, with nothing to say", () => {
  assert.deepEqual(health(file("same")), { tone: "ok", status: "same", problem: "", refused: "", draft: false, migration: "", former: [] });
});

test("a file read but not adopted yet, or missing, asks for attention; an invalid one is bad, and says why", () => {
  assert.equal(health(file("changed")).tone, "warn");
  assert.equal(health(file("missing")).tone, "warn");
  const bad = health(file("invalid", "states[1].from : inconnu"));
  assert.equal(bad.tone, "bad");
  assert.equal(bad.status, "invalid");
  assert.equal(bad.problem, "states[1].from : inconnu");
});

test("an active definition that no longer reads is bad, whatever the file says", () => {
  const h = health(file("same"), { problem: "decisions : se déclare dans un type de carte" });
  assert.equal(h.tone, "bad");
  assert.equal(h.problem, "decisions : se déclare dans un type de carte");
});

test("a draft waiting for a save warns, the view still showing the active definition", () => {
  const h = health(file("same"), {}, true);
  assert.equal(h.tone, "warn");
  assert.equal(h.draft, true);
});

test("a migration or a former form warns and is carried to the banner", () => {
  const former = [{ place: "types[0].legacy", now: "handler" }];
  const h = health(file("same"), { migration: "[[repositories]]", former });
  assert.equal(h.tone, "warn");
  assert.equal(h.migration, "[[repositories]]");
  assert.deepEqual(h.former, former);
});

test("an active definition whose check was refused warns and says why; an unreadable one has no check to refuse", () => {
  const h = health(file("same"), {}, false, "agent : « zz » n'est plus déclaré");
  assert.equal(h.tone, "warn");
  assert.equal(h.refused, "agent : « zz » n'est plus déclaré");
  const bad = health(file("same"), { problem: "x" }, false, "x");
  assert.equal(bad.tone, "bad");
  assert.equal(bad.refused, "");
  assert.equal(health(file("same")).refused, "");
});

test("a file not read yet is not an alarm", () => {
  assert.equal(health(null).tone, "ok");
});

// The families of the page: one per table of the file, and the two read across (the posts held, the groups of issues).
const detail = (more = {}, board = {}) => ({
  board: { post: false, problem: "", migration: "", former: [], states: [{ id: "todo" }], columns: [], types: [], repositories: [], recipes: [], routines: [], presets: [], issues: [], watch: null, ...board },
  clones: [],
  ...more,
}) as unknown as Parameters<typeof boardSettings>[0];
const fam = (list: ReturnType<typeof boardSettings>, id: string) => list.find((f) => f.id === id)!;

test("the family of a place is read in one function, whatever the form of the place", () => {
  const of = boardFamilyOf;
  assert.equal(of("board"), "board");
  assert.equal(of("board.name"), "board");
  assert.equal(of("states[2]"), "states");
  assert.equal(of("states[2].sort.by"), "states");
  assert.equal(of("types[0].artifacts[1]"), "types");
  assert.equal(of("types[0].legacy"), "types");
  assert.equal(of("routines[0].when"), "routines");
  assert.equal(of("presets[1].states.build"), "presets");
  assert.equal(of("targets.stay.landing"), "targets");
  assert.equal(of("test[0]"), "test");
  assert.equal(of("watch.pool"), "watch");
  assert.equal(of("split.parent"), "split");
  assert.equal(of("nothing.here"), null);
});

test("the line of a setting is the one of its place, 0 when the file does not declare it", () => {
  assert.equal(boardLine({ "watch.pool": 12 }, "watch.pool"), 12);
  assert.equal(boardLine({ "watch.pool": 12 }, "watch.tries"), 0);
  assert.equal(boardLine(null, "watch.pool"), 0);
});

test("the families come in the order of the file, then the two read across", () => {
  assert.deepEqual(boardSettings(detail(), {}, [], []).map((f) => f.id), ["board", "repositories", "recipes", "states", "columns", "types", "activity", "watch", "split", "targets", "routines", "presets", "test", "posts", "groups"]);
});

test("a table with a place is set, with its entries counted from the places; the others are by default", () => {
  const list = boardSettings(detail(), { board: 1, "board.name": 2, "states[0]": 4, "states[1]": 8, "test[0]": 20, "test[1]": 25, "watch": 30, "watch.pool": 31 }, [], []);
  assert.deepEqual([fam(list, "states").status, fam(list, "states").count, fam(list, "states").entries, fam(list, "states").line], ["set", 2, [4, 8], 4]);
  assert.deepEqual([fam(list, "test").status, fam(list, "test").count, fam(list, "test").entries], ["set", 2, [20, 25]]);
  assert.deepEqual([fam(list, "watch").status, fam(list, "watch").count, fam(list, "watch").line], ["set", 1, 30]);
  assert.deepEqual([fam(list, "targets").status, fam(list, "targets").count, fam(list, "targets").line], ["default", 0, 0]);
});

test("a migration, a former form, an absent clone or a held routine is a warning on its family", () => {
  const former = [{ place: "types[0].legacy", now: "handler" }];
  const list = boardSettings(detail({ clones: [{ repository: "r", path: "/x", present: false, designated: true }] }, { migration: "[[repositories]]", former }), { "types[0]": 3, "repositories[0]": 9 }, [], [{ held: "paused" }] as never);
  assert.equal(fam(list, "types").status, "warn");
  assert.deepEqual(fam(list, "types").alerts.map((a) => a.kind), ["former"]);
  assert.equal(fam(list, "repositories").status, "warn");
  assert.deepEqual(fam(list, "repositories").alerts.map((a) => a.kind), ["migration", "clone"]);
  assert.equal(fam(list, "routines").status, "warn");
  assert.equal(fam(list, "states").status, "default");
});

test("a routine that only waits or runs is not held back", () => {
  const list = boardSettings(detail(), { "routines[0]": 3 }, [], [{ held: "waiting" }, { held: "running" }] as never);
  assert.equal(fam(list, "routines").status, "set");
});

test("the posts are set when someone holds one, the groups when there is one", () => {
  const some = boardSettings(detail({}, { issues: [{}] }), {}, [{ posts: ["handler"] }] as never, []);
  assert.deepEqual([fam(some, "posts").status, fam(some, "posts").count, fam(some, "groups").status, fam(some, "groups").count], ["set", 1, "set", 1]);
  const none = boardSettings(detail(), {}, [{ posts: [] }] as never, []);
  assert.deepEqual([fam(none, "posts").status, fam(none, "groups").status], ["default", "default"]);
});

test("a definition that does not read marks the families of the file bad, and leaves the two read across", () => {
  const list = boardSettings(detail({}, { problem: "x" }), null, [], []);
  assert.ok(list.filter((f) => f.id !== "posts" && f.id !== "groups").every((f) => f.status === "bad"));
  assert.equal(fam(list, "groups").status, "default");
});

test("a post's board shows its identity alone: no other family, whatever its file says", () => {
  const list = boardSettings(detail({}, { post: true, issues: [{}] }), {}, [{ posts: ["handler"] }] as never, []);
  assert.deepEqual(list.map((f) => [f.id, f.status]), [["board", "set"]]);
});

test("an unreadable definition keeps what the ledger knows: its groups are counted and set, its file's families are bad", () => {
  const list = boardSettings(detail({}, { problem: "x", issues: [{}, {}] }), null, [], []);
  assert.deepEqual([fam(list, "groups").status, fam(list, "groups").count], ["set", 2]);
  assert.ok(list.filter((f) => f.id !== "posts" && f.id !== "groups").every((f) => f.status === "bad"));
});

test("a definition that reads but whose check was refused keeps its values and wears no pastille of set or default", () => {
  const list = boardSettings(detail({}, { states: [{}, {}], routines: [{}], issues: [{}] }), null, [], []);
  assert.deepEqual([fam(list, "states").status, fam(list, "states").count], ["unchecked", 2]);
  assert.deepEqual([fam(list, "watch").status, fam(list, "targets").status], ["unchecked", "unchecked"]);
  assert.equal(fam(list, "groups").status, "set");   // this machine's, not the file's
});

test("without places, a list is counted from the view", () => {
  const list = boardSettings(detail({}, { states: [{}, {}], routines: [{}] }), null, [], []);
  assert.deepEqual([fam(list, "states").count, fam(list, "routines").count], [2, 1]);
});
