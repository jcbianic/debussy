import { test } from "node:test";
import assert from "node:assert/strict";
import { agentMentions, cardMentions, mentionAt, mentioned } from "./mentions.ts";

test("a sign at the start of a word opens a mention, and its query is what follows", () => {
  assert.deepEqual(mentionAt("dis à @re", 9), { trigger: "@", query: "re", start: 6 });
  assert.deepEqual(mentionAt("#", 1), { trigger: "#", query: "", start: 0 });
  assert.deepEqual(mentionAt("vois #7", 7), { trigger: "#", query: "7", start: 5 });
});

test("a sign inside a word, or with the caret past a space, opens nothing", () => {
  assert.equal(mentionAt("jc@bianic", 9), null);
  assert.equal(mentionAt("@re ok", 6), null);
  assert.equal(mentionAt("sans signe", 5), null);
});

test("choosing replaces the sign and its query with the id, and moves the caret after it", () => {
  assert.deepEqual(mentioned("dis à @re", 6, 9, "card-5"), { text: "dis à card-5 ", caret: 13 });
  assert.deepEqual(mentioned("a @r fin", 2, 4, "card-5"), { text: "a card-5 fin", caret: 9 });
});

test("agents match by id or name and read by their name alone, never their id, and give « agent Name (id: id) »; cards read « Title · carte n » and give « carte Title (id: n) »", () => {
  const agents = [{ id: "card-5", name: "Recrues" }, { id: "hr", name: "" }];
  assert.deepEqual(agentMentions(agents, "recr"), [{ id: "card-5", label: "Recrues", insert: "agent Recrues (id: card-5)" }]);
  assert.deepEqual(agentMentions(agents, "h"), [{ id: "hr", label: "agent sans nom", insert: "agent hr" }]);
  assert.deepEqual(cardMentions([{ id: 7, title: "Surface" }]), [{ id: "7", label: "Surface · carte 7", insert: "carte Surface (id: 7)" }]);
});
