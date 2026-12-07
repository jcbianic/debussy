import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsPosts from "./SettingsPosts.vue";

const post = (function_: string, agent: string, name = agent.toUpperCase()) => ({ function: function_, agent, agent_name: name });
const board = (more = {}) => ({
  steward: post("board-steward", "lead"), watch: { steward: post("task-steward", "watcher"), pool: 5, stalled: 30, tries: 2 },
  states: [{ id: "todo", label: "À faire", steward: null }, { id: "build", label: "Chantier", steward: post("stage-steward", "builder") }],
  types: [{ id: "m", label: "Mission", handler: post("handler", "maker") }, { id: "n", label: "Note", handler: null }], ...more,
});
const holder = (agent: string, posts: string[]) => ({ agent, agent_name: agent.toUpperCase(), posts });
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();

test("who holds each post: the Board Steward, a Stage Steward per state, the Task Steward and a Handler per type, each by its holder's name and a link to it", async () => {
  const { findAll } = await mount(SettingsPosts, { board: board(), recruits: [] });
  const rows = findAll("[data-test=board-post]");
  assert.deepEqual(rows.map((r) => text(r)), ["Board StewardLEAD", "Stage Steward ChantierBUILDER", "Task StewardWATCHER", "Handler MissionMAKER"]);
  assert.deepEqual(rows.map((r) => r.querySelector("a")!.getAttribute("href")), ["/agents/lead", "/agents/builder", "/agents/watcher", "/agents/maker"]);
});

test("the holder's name is the view's: it follows it", async () => {
  const { findAll, set } = await mount(SettingsPosts, { board: board(), recruits: [] });
  await set({ board: board({ steward: post("board-steward", "lead", "Chef") }) });
  assert.match(text(findAll("[data-test=board-post]")[0]!), /Chef/);
});

test("the team: each recruit that holds a post, with the posts it holds as the brick labels them", async () => {
  const { findAll } = await mount(SettingsPosts, { board: board(), recruits: [holder("lead", ["Board Steward", "Task Steward"]), holder("guest", []), holder("builder", ["Stage Steward build"])] });
  const team = findAll("[data-test=board-team] li");
  assert.deepEqual(team.map((r) => text(r)), ["LEADBoard Steward, Task Steward", "BUILDERStage Steward build"]);
  assert.deepEqual(team.map((r) => r.querySelector("a")!.getAttribute("href")), ["/agents/lead", "/agents/builder"]);
});

test("393:C4 the team says each recruit's title after its name, and nothing for one without", async () => {
  const { findAll } = await mount(SettingsPosts, { board: board(), recruits: [{ ...holder("lead", ["Board Steward"]), title: "Board Steward lead" }, holder("builder", ["Stage Steward build"])] });
  const team = findAll("[data-test=board-team] li");
  assert.equal(team[0]!.querySelector(".role")!.textContent!.trim(), "Board Steward lead");
  assert.equal(team[1]!.querySelector(".role"), null);
});

test("a board with no post at all says so, and without a steward the list does not name one", async () => {
  const { find, findAll } = await mount(SettingsPosts, { board: board({ steward: null, watch: null, states: [], types: [] }), recruits: [] });
  assert.equal(findAll("[data-test=board-post]").length, 0);
  assert.match(text(find("[data-test=board-settings-none]")!), /non déclaré.*Aucun poste/);
});
