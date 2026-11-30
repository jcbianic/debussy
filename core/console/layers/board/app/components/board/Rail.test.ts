import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDetail } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const post = (function_: string, agent: string) => ({ function: function_, agent, agent_name: agent });
const detail = (): BoardDetail => ({
  board: {
    id: "flux", name: "Flux", description: "", routines: [], presets: [], preset: "", modified: false, watch: null, created_at: "", updated_at: "2026-01-01T10:00:00Z", requester: "id-9", requester_name: "steward-flux", start: "todo",
    states: [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, steward: null, demandable: [] }], columns: [], types: [], issues: [],
    steward: post("board-steward", "lead"), recipes: [], activity: { first: "awaits", late: 0 }, repositories: [], migration: "", problem: "", icon: "kanban", color: "", is_self: false, group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
  },
  definition: "", clones: [], clone: { path: "", present: false, designated: false }, steward: null, conversations: [], sessions: [], journal: [],
} as unknown as BoardDetail);

test("the rail leads to the board's definition, and no longer repeats its id, its birth, its author, its states or its sessions", async () => {
  const { find } = await mount(Rail, { detail: detail() });
  assert.equal(find("[data-test=board-definition-link]")!.getAttribute("href"), "/instance/boards/flux");
  assert.match(find("[data-test=board-facts]")!.textContent!, /Définition/);
  assert.doesNotMatch(find("[data-test=board-facts]")!.textContent!, /Naissance|Créé par|Id/);
  assert.equal(find("[data-test=board-rules]"), null);
  assert.equal(find("[data-test=board-sessions]"), null);
});

test("on the definition's own page, the rail does not lead to itself", async () => {
  const { find } = await mount(Rail, { detail: detail(), here: true });
  assert.equal(find("[data-test=board-definition-link]"), null);
});

test("a late card is said, and the rail no longer says who keeps the cards: the Veille does", async () => {
  const watched = detail();
  watched.board.watch = { steward: post("task-steward", "watcher"), pool: 5, stalled: 30, tries: 2 };
  watched.board.activity.late = 20;
  const { find } = await mount(Rail, { detail: watched });
  assert.match(find("[data-test=board-facts]")!.textContent!, /Retard\s*après 20 min/);
  assert.doesNotMatch(find("[data-test=board-facts]")!.textContent!, /Garde|watcher/);
  const plain = await mount(Rail, { detail: detail() });
  assert.doesNotMatch(plain.find("[data-test=board-facts]")!.textContent!, /Garde|Retard/);
});

test("the posts held are the Postes section's, no longer a fold of the rail: it takes no recruits and draws none", async () => {
  const { find } = await mount(Rail, { detail: detail(), here: true });
  assert.equal(find("[data-test=board-agents]"), null);
  assert.equal(find("[data-name=board-rail-posts]"), null);
});

test("the rail has a fold Recettes with its count only when the board names recipes", async () => {
  const none = await mount(Rail, { detail: detail() });
  assert.equal(none.find("[data-test=board-recipes]"), null);
  const named = detail();
  named.board.recipes = [{ id: "p", label: "Parcours", argv: ["pnpm", "e2e"], cwd: "", repository: "", ready: 0, skill: "", cited_by: [] }];
  const { find } = await mount(Rail, { detail: named });
  const fold = find("[data-test=board-recipes]")!.closest("section")!;
  assert.match(fold.textContent!, /Recettes/);
  assert.match(fold.textContent!, /Parcours/);
});

test("a board that has a repository leads to its clone's page; one that has none shows no fold", async () => {
  const { find } = await mount(Rail, { detail: detail() });
  assert.equal(find("[data-test=board-clone-link]"), null);
  const cloned = detail();
  cloned.clones = [{ path: "/w/flux", designated: true, present: true, repository: "app" }];
  const withClone = await mount(Rail, { detail: cloned });
  assert.equal(withClone.find("[data-test=board-clone-link]")!.getAttribute("href"), "/boards/flux/clone");
});

test("on the definition's own page, how late a card waits is the section Activité's, not the rail's", async () => {
  const late = detail();
  late.board.activity.late = 20;
  const { find } = await mount(Rail, { detail: late, here: true });
  assert.doesNotMatch(find("[data-test=board-facts]")!.textContent!, /Retard/);
});
