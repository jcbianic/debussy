import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Team from "./Team.vue";

const recruit = (agent: string, o: Partial<{ on_duty: boolean; posts: string[]; assignments: number; has_face: boolean }> = {}) =>
  ({ agent, agent_name: agent.toUpperCase(), posts: ["Board Steward"], on_duty: false, has_face: false, assignments: 0, ...o });
const option = (agent: string, posts = ["Stage Steward todo"]) => ({ agent, agent_name: agent.toUpperCase(), has_face: false, posts });

test("the team lists every agent with its posts and its state, the Steward first and crowned, whatever the order it was given", async () => {
  const recruits = [recruit("satie", { posts: ["Stage Steward todo", "Stage Steward done"], on_duty: true }), recruit("ravel")];
  const { find, findAll } = await mount(Team, { recruits, head: "ravel", atWork: ["satie"] });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(find("[data-test=board-team]")!.getAttribute("aria-label"), "Équipe du board");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /RAVEL\s*Board Steward\s*silencieux/);   // the Steward heads the list
  assert.match(rows[1]!.textContent!, /SATIE\s*(en service)?\s*Stage Steward todo, Stage Steward done\s*au travail/);
  assert.ok(rows[0]!.querySelector("[data-head]"));
  assert.equal(rows[1]!.querySelector("[data-head]"), null);
  assert.equal(rows[0]!.querySelector("[data-test=board-recruit-duty]"), null);
  assert.ok(rows[1]!.querySelector("[data-test=board-recruit-duty]"));
  // every mark sits in the text block, beside the name: the side holds « Sa page » and the id alone, so no row grows a line
  assert.ok(rows[1]!.querySelector(".board-recruit__name [data-test=board-recruit-duty]"));
  assert.equal(rows[1]!.querySelector(".board-recruit__side [data-test=board-recruit-duty]"), null);
});

test("on an unreadable board the lines carry no state", async () => {
  const { find } = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: null });
  assert.equal(find("[data-test=board-recruit-state]"), null);
  assert.equal(find("[data-test=board-recruit-talk]")!.getAttribute("aria-label"), "Parler à RAVEL");
});

test("a recruit shows its face or its initial, and the number of its live assignments only when there is one", async () => {
  const { findAll } = await mount(Team, { recruits: [recruit("ravel", { has_face: true, assignments: 3 }), recruit("satie")], head: "ravel", atWork: [] });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(rows[0]!.querySelector("img")!.getAttribute("src"), "/api/agents/ravel/face");
  assert.equal(rows[0]!.querySelector("[data-test=board-recruit-assignments]")!.textContent, "3");
  assert.equal(rows[1]!.querySelector("img"), null);
  assert.equal(rows[1]!.querySelector(".persona__initial")!.textContent, "S");
  assert.equal(rows[1]!.querySelector("[data-test=board-recruit-assignments]"), null);
});

test("a line opens the conversation with its agent, and « Sa page » leads to its page", async () => {
  const { findAll, emitted } = await mount(Team, { recruits: [recruit("ravel"), recruit("lucie")], head: "ravel", atWork: [] });
  const rows = findAll("[data-test=board-recruit]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=board-recruit-page]")!.getAttribute("href")), ["/organisation/ravel", "/organisation/lucie"]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=board-recruit-page]")!.textContent), ["Sa page", "Sa page"]);
  (rows[1]!.querySelector("[data-test=board-recruit-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["lucie"]]);
});

test("« Recruter » asks to open the choice; it lists the agents available, or says there are none", async () => {
  const closed = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: [] });
  assert.equal(closed.find("[data-test=board-recruit-pick]"), null);
  assert.equal(closed.find("[data-test=board-recruit-add]")!.textContent!.trim(), "Recruter");
  (closed.find("[data-test=board-recruit-add]") as HTMLElement).click();
  assert.deepEqual(closed.emitted.toggle, [[]]);
  const open = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: [], adding: true, options: [option("dukas"), option("vivaldi")] });
  assert.match(open.find("[data-test=board-recruit-option-id]")!.textContent!, /dukas/);
  (open.findAll("[data-test=board-recruit-option]")[1] as HTMLElement).click();
  assert.equal((open.emitted.choose![0]![0] as { agent: string }).agent, "vivaldi");
  const none = await mount(Team, { recruits: [], head: undefined, atWork: [], adding: true, options: [] });
  assert.ok(none.find("[data-test=board-recruit-none]"));
});

test("an agent that fits two posts is asked which; back returns to the agents, and a failure is said", async () => {
  const step = option("vivaldi", ["Stage Steward todo", "Stage Steward done"]);
  const { find, findAll, emitted } = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: [], adding: true, step, failure: "Refusé", added: "ravel" });
  assert.match(find("[data-test=board-recruit-pick]")!.textContent!, /Quel poste pour VIVALDI/);
  assert.equal(find("[data-test=board-recruit-failure]")!.textContent, "Refusé");
  (findAll("[data-test=board-recruit-post]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.recruit![0]!.slice(1), ["Stage Steward done"]);
  (find("[data-test=board-recruit-back]") as HTMLElement).click();
  assert.deepEqual(emitted.back, [[]]);
  assert.equal(find("[data-test=board-recruit]")!.getAttribute("data-new"), "true");   // the one just recruited is marked
});
