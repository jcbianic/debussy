import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDetail, BoardWatch } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const post = (function_: string, ...agents: string[]) => ({ function: function_, agents: agents.map((agent) => ({ agent, agent_name: agent, weight: 1, share: 100 })) });
const detail = (): BoardDetail => ({
  board: {
    id: "flux", name: "Flux", description: "", routines: [], presets: [], preset: "", modified: false, watch: null, created_at: "", updated_at: "2026-01-01T10:00:00Z", requester: "id-9", requester_name: "steward-flux", start: "todo",
    states: [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, steward: null, demandable: [] }], columns: [], types: [], issues: [],
    steward: post("board-steward", "lead"), activity: { first: "awaits", late: 0 }, repositories: [], migration: "", problem: "", icon: "kanban", color: "", is_self: false, group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
  },
  definition: "", clone: { path: "", present: false, designated: false }, steward: null, conversations: [], sessions: [], journal: [],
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

test("a late card is said, and a board that watches its cards no longer says who keeps them: the Veille does", async () => {
  const watched = detail();
  watched.board.watch = { steward: post("task-steward", "watcher"), pool: 5, stalled: 30, tries: 2 };
  watched.board.activity.late = 20;
  const { find } = await mount(Rail, { detail: watched });
  assert.match(find("[data-test=board-facts]")!.textContent!, /Retard\s*après 20 min/);
  assert.doesNotMatch(find("[data-test=board-facts]")!.textContent!, /Garde|watcher/);
  const plain = await mount(Rail, { detail: detail() });
  assert.doesNotMatch(plain.find("[data-test=board-facts]")!.textContent!, /Garde|Retard/);
});

const holder = (agent: string, posts: string[]) => ({ agent, agent_name: agent.toUpperCase(), posts, department: "", working: false, has_face: false, missions: 0, reliefs: 0 });

test("on its definition's page, the posts held are in a fold called Postes that starts folded, each holder leading to its page with the posts it holds", async () => {
  const recruits = [holder("lead", ["Board Steward", "Task Steward"]), holder("guest", []), holder("builder", ["Stage Steward todo"])];
  const { find, findAll } = await mount(Rail, { detail: detail(), here: true, recruits });
  const fold = find("[data-test=board-agents]")!.closest("section")!;
  assert.equal(fold.getAttribute("data-open"), null);   // folded
  assert.match(fold.textContent!, /Postes/);
  assert.doesNotMatch(fold.textContent!, /Agents du board/);
  assert.equal(fold.querySelector(".fold__head b")!.textContent, "2");   // the holders: a recruit with no post holds none
  assert.deepEqual(findAll("[data-test=board-agents] a").map((a) => a.getAttribute("href")), ["/organisation/lead", "/organisation/builder"]);
  const rows = findAll("[data-test=board-agents] li");
  assert.match(rows[0]!.textContent!, /LEAD[\s\S]*Board Steward, Task Steward/);   // the posts as the brick labels them, no « function »
  assert.doesNotMatch(find("[data-test=board-agents]")!.textContent!, /board-steward/);
  assert.equal(find("[data-test=board-recruit-add]"), null);   // a post is filled from Configurer, not from the Recrues fold
});

test("without a holder, the Postes fold is not drawn", async () => {
  const { find } = await mount(Rail, { detail: detail(), here: true, recruits: [holder("guest", [])] });
  assert.equal(find("[data-test=board-agents]"), null);
});

test("on the board's page the agents are its recruits, not a fold of the rail", async () => {
  const { find } = await mount(Rail, { detail: detail() });
  assert.equal(find("[data-test=board-agents]"), null);
});

const watching = (): BoardWatch => ({
  board: "flux", unsaid: [9],
  keepers: [
    { name: "task-flux-1", session: "id-1", status: "running", cost_usd: 0.4, last_said: "", last_card: 7, cards: [
      { id: 4, title: "Le tableau", state: "build", since: "2026-11-19T14:30:00Z", told_at: "2026-11-19T14:52:00Z", n: 1, tries: 2, asks: false },
      { id: 7, title: "La grille", state: "framing", since: "2026-11-19T13:00:00Z", told_at: "2026-11-19T14:10:00Z", n: 2, tries: 2, asks: true },
    ] },
    { name: "task-flux-2", session: "", status: "", cost_usd: 0, last_said: "", last_card: 0, cards: [] },
  ],
});

test("the Garde fold lists each task steward with its cards: link, state, try n of N, since when, and whether the Director is asked", async () => {
  const watched = detail();
  watched.board.watch = { steward: post("task-steward", "watcher"), pool: 5, stalled: 30, tries: 2 };
  const { find, findAll } = await mount(Rail, { detail: watched, watch: watching() });
  const keepers = findAll("[data-test=board-watch-keeper]");
  assert.deepEqual(keepers.map((k) => k.querySelector("b")!.textContent), ["task-flux-1", "task-flux-2"]);
  const cards = findAll("[data-test=board-watch-card]");
  assert.deepEqual(cards.map((c) => c.querySelector("a")!.getAttribute("href")), ["/cards/4", "/cards/7"]);
  assert.match(cards[0]!.textContent!, /Le tableau[\s\S]*build[\s\S]*essai 1\/2[\s\S]*signalée 19\/11 15:52/);   // the reader's zone: the test script pins Europe/Paris, so 14:52Z reads 15:52
  assert.match(cards[1]!.textContent!, /essai 2\/2[\s\S]*le Directeur est interrogé/);
  assert.match(keepers[1]!.textContent!, /ne garde aucune carte/);
  assert.match(find("[data-test=board-watch-unsaid]")!.textContent!, /1 carte arrêtée, pas encore signalée/);
});

test("a card kept before its round was written says it was not told yet; no watch read, no list", async () => {
  const watched = detail();
  watched.board.watch = { steward: post("task-steward", "watcher"), pool: 5, stalled: 30, tries: 2 };
  const w = watching();
  w.keepers[0]!.cards = [{ id: 4, title: "Le tableau", state: "build", since: "2026-11-19T14:30:00Z", told_at: "", n: 0, tries: 2, asks: false }];
  const { find } = await mount(Rail, { detail: watched, watch: w });
  assert.match(find("[data-test=board-watch-card]")!.textContent!, /pas encore signalée/);
  const plain = await mount(Rail, { detail: watched });
  assert.equal(plain.find("[data-test=board-watch]"), null);
  const unwatched = await mount(Rail, { detail: detail(), watch: watching() });   // the board declares no [watch]
  assert.equal(unwatched.find("[data-test=board-watch]"), null);
});
