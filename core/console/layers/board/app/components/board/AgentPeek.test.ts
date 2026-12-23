import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit, BoardAgentWork } from "../../utils/boardTeam.ts";
import AgentPeek from "./AgentPeek.vue";

const recruit = (o: Partial<BoardRecruit> = {}) =>
  ({ agent: "ravel", agent_name: "Ravel", posts: [{ function: "board-steward", post: "" }], working: true, has_face: false, cards: 2, reliefs: 0, title: "Product Owner", ...o }) as BoardRecruit;
const card = (id: number) => ({ id, title: `Titre ${id}`, state: "todo", state_label: "À faire", working: id === 1 });
const work = (n = 2, sessions: BoardAgentWork["sessions"] = []): BoardAgentWork => ({ board: "flux", agent: "ravel", cards: Array.from({ length: n }, (_, i) => card(i + 1)), sessions, elsewhere: 0 });
const post = { session: "s1", kind: "post", card: 0, what: "Stage Steward todo", state_label: "", delegated: false, working: true, awaits: false, since: "", said: "" } as const;

test("the peek shows the cards the agent serves: number, title and state", async () => {
  const { find, findAll } = await mount(AgentPeek, { recruit: recruit(), presence: "working", work: work(2) });
  assert.equal(find("[data-test=role]")!.textContent, "Product Owner");
  const rows = findAll("[data-test=peek-card]");
  assert.deepEqual(rows.map((r) => [...r.children].map((c) => c.textContent)), [["#1", "Titre 1", "À faire"], ["#2", "Titre 2", "À faire"]]);
  assert.equal(find("[data-test=peek-more]"), null);
});

test("beyond five cards it says how many others", async () => {
  const { find, findAll } = await mount(AgentPeek, { recruit: recruit(), work: work(7) });
  assert.equal(findAll("[data-test=peek-card]").length, 5);
  assert.equal(find("[data-test=peek-more]")!.textContent!.trim(), "et 2 autres");
});

test("the live reliefs are the sessions of kind post, and « vous attend » marks an agent a conversation waits on", async () => {
  const w = work(0, [post, { ...post, session: "s2", kind: "talk", what: "" }]);
  const { find, findAll, set } = await mount(AgentPeek, { recruit: recruit(), work: w });
  assert.deepEqual(findAll("[data-test=peek-post]").map((r) => r.textContent!.trim()), ["Stage Steward todo"]);
  assert.equal(find("[data-test=peek-awaits]"), null);
  await set({ recruit: recruit({ awaits: true }) });
  assert.ok(find("[data-test=peek-awaits]"));
});

test("« Sa page » links the agent's page and « Converser » emits talk; no read yet draws the head alone", async () => {
  const { find, emitted } = await mount(AgentPeek, { recruit: recruit(), work: null });
  assert.equal(find("[data-test=peek-page]")!.getAttribute("href"), "/agents/ravel");
  assert.equal(find("[data-test=peek-card]"), null);
  (find("[data-test=peek-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.talk, [["ravel"]]);
});
