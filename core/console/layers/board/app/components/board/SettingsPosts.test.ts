import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit } from "../../utils/boardTeam.ts";
import SettingsPosts from "./SettingsPosts.vue";

const post = (function_: string, agent: string, name = agent.toUpperCase()) => ({ function: function_, agent, agent_name: name });
const board = (more = {}) => ({
  steward: post("board-steward", "lead"), watch: { steward: post("task-steward", "watcher"), pool: 5, stalled: 30, tries: 2 },
  states: [{ id: "todo", label: "À faire", steward: null }, { id: "build", label: "Chantier", steward: post("stage-steward", "builder") }],
  types: [{ id: "m", label: "Mission", handler: post("handler", "maker") }, { id: "n", label: "Note", handler: null }], ...more,
});
const holder = (agent: string, posts: BoardRecruit["posts"] = []) => ({ agent, agent_name: agent.toUpperCase(), posts, has_face: false });
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();

const POST = { function: "handler", post: "x" };
const team = [holder("lead", [POST]), holder("guest"), holder("builder", [POST]), holder("watcher", [POST]), holder("maker", [POST])];

test("534:C3 one card per agent that holds a post, in the order of the recruits, each name leading to its page", async () => {
  const { findAll } = await mount(SettingsPosts, { board: board(), recruits: team });
  const cards = findAll("[data-test=board-post-holder]");
  assert.deepEqual(cards.map((c) => c.querySelector("a")!.getAttribute("href")), ["/agents/lead", "/agents/builder", "/agents/watcher", "/agents/maker"]);
});

test("534:C4 the agent that holds the Board Steward and the watch bears two pastilles, `board` and `30m`, the second titled Task Steward", async () => {
  const { findAll } = await mount(SettingsPosts, { board: board({ watch: { steward: post("task-steward", "lead"), pool: 5, stalled: 30, tries: 2 } }), recruits: team });
  const chips = findAll("[data-test=board-post-holder]")[0]!.querySelectorAll("[data-test=board-post-chip]");
  assert.deepEqual([...chips].map((c) => c.getAttribute("data-kind")), ["board", "task"]);
  assert.match(text(chips[0]!), /board/);
  assert.match(text(chips[1]!), /30m/);
  assert.equal(chips[1]!.getAttribute("title"), "Task Steward");
  assert.equal(chips[1]!.querySelector(".sr-only")!.textContent, "Task Steward");
});

test("534:C5 the list by post is gone", async () => {
  const { findAll } = await mount(SettingsPosts, { board: board(), recruits: team });
  assert.equal(findAll("[data-test=board-post]").length, 0);
});

test("534:C2 the legend counts each kind, and says no Task Steward without a watch", async () => {
  const { find } = await mount(SettingsPosts, { board: board(), recruits: team });
  assert.match(text(find("[data-test=board-posts-legend]")!), /1 Task Steward/);
  const without = await mount(SettingsPosts, { board: board({ watch: null }), recruits: team });
  assert.equal(without.findAll("[data-test=board-posts-legend] li").length, 3);
  assert.doesNotMatch(text(without.find("[data-test=board-posts-legend]")!), /Task Steward/);
});

test("393:C4 the card says each recruit's title after its name, and nothing for one without", async () => {
  const { findAll } = await mount(SettingsPosts, { board: board(), recruits: [{ ...holder("lead", [POST]), title: "Board Steward lead" }, holder("builder", [POST])] });
  const cards = findAll("[data-test=board-post-holder]");
  assert.equal(cards[0]!.querySelector(".role")!.textContent!.trim(), "Board Steward lead");
  assert.equal(cards[1]!.querySelector(".role"), null);
});

test("534:C6 a board with no post at all says so", async () => {
  const { find, findAll } = await mount(SettingsPosts, { board: board({ steward: null, watch: null, states: [], types: [] }), recruits: [] });
  assert.equal(findAll("[data-test=board-post-holder]").length, 0);
  assert.match(text(find("[data-test=board-settings-none]")!), /non déclaré.*Aucun poste/);
});
