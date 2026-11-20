import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDetail } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const post = (function_: string, ...agents: string[]) => ({ function: function_, agents: agents.map((agent) => ({ agent, weight: 1, share: 100 })) });
const detail = (): BoardDetail => ({
  board: {
    id: "flux", name: "Flux", description: "", routines: [], presets: [], preset: "", modified: false, watch: null, created_at: "", updated_at: "2026-01-01T10:00:00Z", requester: "id-9", requester_name: "master-flux", start: "todo",
    states: [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, master: null, demandable: [] }], columns: [], types: [], issues: [],
    master: post("board-master", "lead"), activity: { first: "awaits", late: 0 }, repositories: [], migration: "", problem: "", icon: "kanban", color: "", is_self: false, group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
  },
  definition: "", clone: { path: "", present: false, designated: false }, master: null, conversations: [], sessions: [], journal: [],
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

test("a board that watches its cards says who keeps them, how many each, and after how long a card is stalled; a late card is said too", async () => {
  const watched = detail();
  watched.board.watch = { master: post("task-master", "watcher"), pool: 5, stalled: 30 };
  watched.board.activity.late = 20;
  const { find } = await mount(Rail, { detail: watched });
  assert.match(find("[data-test=board-facts]")!.textContent!, /Garde\s*watcher : 5 cartes chacun, arrêtée après 30 min/);
  assert.match(find("[data-test=board-facts]")!.textContent!, /Retard\s*après 20 min/);
  watched.board.watch.pool = 1;
  const one = await mount(Rail, { detail: watched });
  assert.match(one.find("[data-test=board-facts]")!.textContent!, /1 carte chacun,/);   // not « 1 cartes »
  const plain = await mount(Rail, { detail: detail() });
  assert.doesNotMatch(plain.find("[data-test=board-facts]")!.textContent!, /Garde|Retard/);
});

const holder = (agent: string, posts: string[]) => ({ agent, agent_name: agent.toUpperCase(), posts, department: "", working: false, has_face: false, missions: 0, reliefs: 0 });

test("on its definition's page, the posts held are in a fold called Postes that starts folded, each holder leading to its page with the posts it holds", async () => {
  const recruits = [holder("lead", ["Board Master", "Task Master"]), holder("guest", []), holder("builder", ["Stage Master todo"])];
  const { find, findAll } = await mount(Rail, { detail: detail(), here: true, recruits });
  const fold = find("[data-test=board-agents]")!.closest("section")!;
  assert.equal(fold.getAttribute("data-open"), null);   // folded
  assert.match(fold.textContent!, /Postes/);
  assert.doesNotMatch(fold.textContent!, /Agents du board/);
  assert.equal(fold.querySelector(".fold__head b")!.textContent, "2");   // the holders: a recruit with no post holds none
  assert.deepEqual(findAll("[data-test=board-agents] a").map((a) => a.getAttribute("href")), ["/organisation/lead", "/organisation/builder"]);
  const rows = findAll("[data-test=board-agents] li");
  assert.match(rows[0]!.textContent!, /LEAD[\s\S]*Board Master, Task Master/);   // the posts as the brick labels them, no « function »
  assert.doesNotMatch(find("[data-test=board-agents]")!.textContent!, /board-master/);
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
