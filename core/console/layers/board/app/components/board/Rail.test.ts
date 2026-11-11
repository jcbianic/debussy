import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDetail } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const session = (id: string, name: string, archived = false) =>
  ({ id, name, status: "done", role: "", archived } as unknown as BoardDetail["sessions"][number]);
const detail = (master: BoardDetail["master"], sessions: BoardDetail["sessions"], problem = ""): BoardDetail => ({
  board: {
    id: "flux", name: "Flux", description: "", routines: [], watch: null, created_at: "", updated_at: "", requester: "id-9", requester_name: "author-flux", start: problem ? "" : "todo",
    states: problem ? [] : [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, master: null, demandable: [] }], columns: [], types: [], issues: [],
    master: { function: "board-master", agents: [{ agent: "board-master", weight: 1, share: 100 }] }, activity: { first: "awaits", late: 0 }, repository: "", product: false, problem, icon: "kanban", color: "", is_self: false, group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "",
  },
  definition: "", clone: { path: "", present: false, designated: false }, master, conversations: [], sessions, journal: [],
});

test("its master and the other sessions it owns lead to their pages by their ids, and read by their names", async () => {
  const master = session("m1", "master-flux");
  const { find, findAll } = await mount(Rail, { detail: detail(master, [master, session("a1", "author-flux", true)]), busy: false, failure: "", message: "" });
  assert.equal(find("[data-test=board-master] a")!.getAttribute("href"), "/sessions/m1");
  assert.equal(find("[data-test=board-master] a")!.textContent, "master-flux");
  const others = findAll("[data-test=board-sessions] li");
  assert.deepEqual(others.map((li) => li.querySelector("a")!.getAttribute("href")), ["/sessions/a1"]); // the master is not listed twice
  assert.match(others[0]!.textContent!, /author-flux[\s\S]*archivée/);
  assert.match(find("[data-test=board-facts]")!.textContent!, /author-flux/); // who asked for it, by its name
});

test("without a master, the first message makes it born, an agent of the board", async () => {
  const { find } = await mount(Rail, { detail: detail(null, []), busy: false, failure: "", message: "" });
  assert.match(find(".board-none")!.textContent!, /premier message le fait naître, une affectation du board/);
  assert.equal(find("[data-test=board-sessions]"), null);
});

test("a board's rail shows its states, and its master is told from it", async () => {
  const { find, emitted } = await mount(Rail, { detail: detail(null, []), busy: false, failure: "", message: "Où en est-on ?" });
  assert.match(find("[data-test=board-rules]")!.textContent!, /À faire\s*todo/);
  assert.equal(find("[data-test=board-rules-unreadable]"), null);
  assert.equal(find("[data-test=board-tell]")!.getAttribute("placeholder"), "Où en est le board ?");
  find("[data-test=board-tell]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});

test("a board whose definition no longer reads has no state to show, and its master is asked to help repair it", async () => {
  const { find } = await mount(Rail, { detail: detail(null, [], "decisions : se déclare dans un type de carte"), busy: false, failure: "", message: "" });
  assert.equal(find("[data-test=board-rules]"), null);
  assert.equal(find("[data-test=board-rules-unreadable]")!.textContent, "Aucun : sa définition ne se lit plus.");
  assert.equal(find("[data-test=board-tell]")!.getAttribute("placeholder"), "Aide-moi à réparer sa définition.");
});

test("a board that watches its cards says who keeps them, how many each, and after how long a card is stalled", async () => {
  const watched = detail(null, []);
  watched.board.watch = { master: { function: "task-master", agents: [{ agent: "watcher", weight: 1, share: 100 }] }, pool: 5, stalled: 30 };
  const { find } = await mount(Rail, { detail: watched, busy: false, failure: "", message: "" });
  assert.match(find("[data-test=board-facts]")!.textContent!, /Garde\s*watcher : 5 cartes chacun, arrêtée après 30 min/);
  watched.board.watch.pool = 1;
  const one = await mount(Rail, { detail: watched, busy: false, failure: "", message: "" });
  assert.match(one.find("[data-test=board-facts]")!.textContent!, /1 carte chacun,/);   // not « 1 cartes »
  const plain = await mount(Rail, { detail: detail(null, []), busy: false, failure: "", message: "" });
  assert.doesNotMatch(plain.find("[data-test=board-facts]")!.textContent!, /Garde/);
});

test("a board without a master, a post's, has no Master section to speak in", async () => {
  const d = detail(null, []);
  const { find } = await mount(Rail, { detail: { ...d, board: { ...d.board, master: null, model: "poste" } }, busy: false, failure: "", message: "" });
  assert.equal(find("[data-test=board-tell]"), null);
  assert.equal(find(".board-none"), null);
  assert.match(find("[data-test=board-rules]")!.textContent!, /À faire\s*todo/);   // its states are shown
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
