import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardFile } from "./boards.ts";
import { boardHealth } from "./boardSettings.ts";

const file = (status: BoardFile["status"], problem = ""): BoardFile => ({ path: "/i/boards/b.toml", status, problem, text: "" });
const board = (more = {}) => ({ problem: "", migration: "", former: [], ...more });
const health = (f: BoardFile | null, more = {}, dirty = false) => boardHealth({ file: f, board: board(more), dirty });

test("a file that reads and a definition alike are healthy, with nothing to say", () => {
  assert.deepEqual(health(file("same")), { tone: "ok", status: "same", problem: "", draft: false, migration: "", former: [] });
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
  const former = [{ place: "types[0].orchestrator", now: "handler" }];
  const h = health(file("same"), { migration: "[[repositories]]", former });
  assert.equal(h.tone, "warn");
  assert.equal(h.migration, "[[repositories]]");
  assert.deepEqual(h.former, former);
});

test("a file not read yet is not an alarm", () => {
  assert.equal(health(null).tone, "ok");
});
