import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { demandBoards, demandChoices, demandKind, demandReady, emptyDemand } from "./demand.ts";
const FR_TONGUE = tongueOf("fr");

const work = { id: "site", name: "Site", steward: { id: "steward" } };
const own = { id: "own", name: "Self", is_self: true, steward: { id: "steward" } };
const post = { id: "post", name: "Poste", model: "poste", steward: null };
const bare = { id: "bare", name: "Sans steward", steward: null };

test("a demand to a board's steward goes to a working board that has one: not the own board, not a post's, not one with no steward", () => {
  assert.deepEqual(demandBoards([work, own, post, bare]).map((b) => b.id), ["site"]);
});

test("the three choices say why one is off: no board with a steward, no instance", () => {
  const all = demandChoices({ boards: [work], instance: true, agents: 3 }, FR_TONGUE);
  assert.deepEqual(all.map((c) => [c.id, !!c.disabled]), [["board", false], ["instance", false], ["learn", false]]);
  const none = demandChoices({ boards: [post], instance: false, agents: 0 }, FR_TONGUE);
  assert.deepEqual(none.map((c) => [c.id, !!c.disabled]), [["board", true], ["instance", true], ["learn", true]]);
  assert.match(none[1]!.hint!, /instance/);
});

test("the form opens on the first choice that is on, and none when all are off", () => {
  assert.equal(demandKind(demandChoices({ boards: [post], instance: true, agents: 2 }, FR_TONGUE)), "instance");
  assert.equal(demandKind(demandChoices({ boards: [work], instance: true, agents: 2 }, FR_TONGUE)), "board");
  assert.equal(demandKind(demandChoices({ boards: [], instance: false, agents: 0 }, FR_TONGUE)), "");
});

test("each choice is valid with what it needs: a board and a text, a text, an agent and a count that counts", () => {
  const f = emptyDemand();
  assert.equal(demandReady({ ...f, kind: "board", board: "site", text: "  " }), false, "an empty text asks nothing");
  assert.equal(demandReady({ ...f, kind: "board", board: "", text: "change" }), false);
  assert.equal(demandReady({ ...f, kind: "board", board: "site", text: "change" }), true);
  assert.equal(demandReady({ ...f, kind: "instance", text: "un board" }), true);
  assert.equal(demandReady({ ...f, kind: "learn", agent: "", among: "version" }), false);
  assert.equal(demandReady({ ...f, kind: "learn", agent: "ab12cd", among: "version" }), true, "a learning needs no text");
  assert.equal(demandReady({ ...f, kind: "learn", agent: "ab12cd", among: "last", last: 0 }), false);
  assert.equal(demandReady({ ...f, kind: "", text: "x" }), false);
});
