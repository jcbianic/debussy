import { test } from "node:test";
import assert from "node:assert/strict";
import { laneLandsText, laneLineText, lanePath, lanesPath } from "./lanes.ts";

test("a lane's page is under its board's, by its id, encoded", () => {
  assert.equal(lanesPath("le flux"), "/boards/le%20flux/lanes");
  assert.equal(lanePath({ board: "flux", id: "1.8.0" }), "/boards/flux/lanes/1.8.0");
  assert.equal(lanePath({ board: "flux", id: "a/b" }), "/boards/flux/lanes/a%2Fb");
});

test("where a lane lands is said in words: the trunk, or another lane", () => {
  assert.equal(laneLandsText({ destination: "" }), "le tronc");
  assert.equal(laneLandsText({ destination: "1.8.0" }), "la lane 1.8.0");
});

test("a line of the journal is told in words; a kind the console does not know is shown as it is", () => {
  const line = (kind: string, text: string) => ({ id: 1, at: "2026-11-10T09:00:00Z", actor: "director", actor_name: "director", kind, text });
  assert.equal(laneLineText(line("opened", "La 1.8.0")), "a ouvert la lane « La 1.8.0 »");
  assert.equal(laneLineText(line("merge", "la carte 4")), "merge : la carte 4");
});
