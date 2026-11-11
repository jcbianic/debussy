import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDetail } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const post = (function_: string, ...agents: string[]) => ({ function: function_, agents: agents.map((agent) => ({ agent, weight: 1, share: 100 })) });
const detail = (): BoardDetail => ({
  board: {
    id: "flux", name: "Flux", description: "", routines: [], watch: null, created_at: "", updated_at: "2026-01-01T10:00:00Z", requester: "id-9", requester_name: "author-flux", start: "todo",
    states: [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, master: null }], columns: [], types: [], issues: [],
    master: post("board-master", "lead"), activity: { first: "awaits", late: 0 }, repository: "", product: false, problem: "", icon: "kanban", color: "", capacity: 0, state_capacity: {}, state_pause: {}, paused: false,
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

test("the agents that hold a post of the board are in a fold that starts folded, each leading to its page in the organisation", async () => {
  const { find, findAll } = await mount(Rail, { detail: detail() });
  const fold = find("[data-test=board-agents]")!.closest("section")!;
  assert.equal(fold.getAttribute("data-open"), null);   // folded
  const links = findAll("[data-test=board-agents] a");
  assert.deepEqual(links.map((a) => a.getAttribute("href")), ["/organisation/lead"]);
  assert.match(find("[data-test=board-agents]")!.textContent!, /lead[\s\S]*board-master/);
});

test("an agent that plays the master is shown above its session, with its function; without one, the rail is as it was", async () => {
  const master = session("m1", "master-flux");
  const ravel = { id: "lead", name: "Ravel", has_face: false, function: "orchestrator" };
  const withOne = await mount(Rail, { detail: detail(master, [master]), busy: false, failure: "", message: "", persona: ravel });
  assert.match(withOne.find(".persona__head")!.textContent!, /Ravel\s*·\s*orchestrator/);
  assert.equal(withOne.find(".persona__body [data-test=board-master] a")!.getAttribute("href"), "/sessions/m1");
  const without = await mount(Rail, { detail: detail(master, [master]), busy: false, failure: "", message: "", persona: null });
  assert.equal(without.find("[data-test=persona]"), null);
  assert.equal(without.find("[data-test=board-master] a")!.textContent, "master-flux");
});
