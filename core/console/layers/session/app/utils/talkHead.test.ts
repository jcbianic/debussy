import { test } from "node:test";
import assert from "node:assert/strict";
import { sessionTalkHead, type TalkHeadRow } from "./talkHead.ts";

const row = (more: Partial<TalkHeadRow> = {}): TalkHeadRow => ({ title: "Titre de la ligne", current: null, cost_usd: 1.5, archived: false, outcome: "", working: false, due: false, ...more });

test("a conversation being begun, or none and no session, is new: no title, no cost", () => {
  const fresh = { kind: "new", title: "", cost: null, working: false, full: false };
  assert.deepEqual(sessionTalkHead(row(), { title: "s" }, true), fresh);
  assert.deepEqual(sessionTalkHead(null, null, false), fresh);
});

test("each end of a conversation is its own kind; an open one is live", () => {
  assert.equal(sessionTalkHead(row(), null, false).kind, "live");
  assert.equal(sessionTalkHead(row({ archived: true }), null, false).kind, "archived");
  assert.equal(sessionTalkHead(row({ archived: true, outcome: "done" }), null, false).kind, "done");
  assert.equal(sessionTalkHead(row({ archived: true, outcome: "dropped" }), null, false).kind, "dropped");
});

test("it works and is full as its row says, and costs what its row says", () => {
  const v = sessionTalkHead(row({ working: true, due: true }), null, false);
  assert.equal(v.working, true);
  assert.equal(v.full, true);
  assert.equal(v.cost, 1.5);
});

test("the title is its current session's, else its own", () => {
  assert.equal(sessionTalkHead(row({ current: { title: "De la session" } }), null, false).title, "De la session");
  assert.equal(sessionTalkHead(row({ current: { title: "" } }), null, false).title, "Titre de la ligne");
});

test("a session with no row gives its title and no cost", () => {
  const v = sessionTalkHead(null, { title: "Titre de la session" }, false);
  assert.deepEqual(v, { kind: "live", title: "Titre de la session", cost: null, working: false, full: false });
});
