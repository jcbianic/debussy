import { test } from "node:test";
import assert from "node:assert/strict";
import { canOpenLane, emptyNewLane, laneLandsText, laneLineText, lanePath, lanesPath, toLaneRequest } from "./lanes.ts";

test("a lane's page is under its board's, by its id, encoded", () => {
  assert.equal(lanesPath("le flux"), "/boards/le%20flux/lanes");
  assert.equal(lanePath({ board: "flux", id: "1.8.0" }), "/boards/flux/lanes/1.8.0");
  assert.equal(lanePath({ board: "flux", id: "a/b" }), "/boards/flux/lanes/a%2Fb");
});

test("a lane can be opened once it has an id and a title; its shape is the brick's to judge", () => {
  assert.equal(canOpenLane(emptyNewLane()), false);
  assert.equal(canOpenLane({ ...emptyNewLane(), id: "1.8.0", title: "  " }), false);
  assert.equal(canOpenLane({ ...emptyNewLane(), id: "  ", title: "La 1.8.0" }), false);
  assert.equal(canOpenLane({ ...emptyNewLane(), id: "1..8", title: "La 1.8.0" }), true);
});

test("the gateway receives the fields trimmed, on the board of the page, with the type and the destination chosen (empty: the brick's defaults)", () => {
  const form = { id: " 1.8.0 ", title: " La 1.8.0 ", brief: " Le scope. ", type: "", destination: "" };
  const sent = { id: "1.8.0", board: "flux", title: "La 1.8.0", brief: "Le scope." };
  assert.deepEqual(toLaneRequest("flux", form), { ...sent, type: "", destination: "" });
  assert.deepEqual(toLaneRequest("flux", { ...form, type: "feature", destination: "1.8.0" }), { ...sent, type: "feature", destination: "1.8.0" });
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
