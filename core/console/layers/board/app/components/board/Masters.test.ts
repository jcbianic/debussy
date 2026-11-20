import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardMasterState } from "../../utils/boardMasters.ts";
import type { BoardRoutine, BoardView } from "../../utils/boards.ts";
import Masters from "./Masters.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const post = (agent: string) => ({ function: "f", agents: [{ agent, weight: 1, share: 100 }] });
const entry = (id: string, more: Partial<BoardMasterState> = {}) => ({
  id, kind: id === "watch" ? "task" : "stage", state: id === "watch" ? "" : id.slice(6), post: post("board-master"), brief: "", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 2, cards: [], next_card: 0, next_at: "", ...more,
}) as unknown as BoardMasterState;
const states = (...ids: string[]) => ids.map((id) => ({ id, label: id.toUpperCase() }));
const routine = (more = {}) => ({ routine: { id: "hygiene", label: "Hygiène d'architecture", every: 360, title: "T", type: "", brief: "", quota: "", places: 0 }, on: true, card: 0, last_at: "", next_at: "2026-11-19T10:12:00Z", held: "waiting", why: "", ...more }) as unknown as BoardRoutine;
const board = (more = {}) => ({ id: "flux", name: "Flux", problem: "", master: post("lead"), watch: { pool: 5, stalled: 15 }, ...more }) as unknown as BoardView;
const props = (more = {}) => ({ board: board(), master: null, persona: null, waiting: 0, masters: [entry("watch")], states: states("a", "b", "c"), routines: [], now: NOW, ...more });
const flat = (el: Element): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el); return out.filter(Boolean).join(" "); };
const text = (find: (s: string) => Element | null, s: string) => flat(find(s)!);
const order = (findAll: (s: string) => Element[]) => findAll("[data-test=board-masters] > [data-test]").map((e) => e.getAttribute("data-test"));

test("the band reads the Master, the task master, the stage masters' summary, then a separator and the routines", async () => {
  const { findAll } = await mount(Masters, props({ routines: [routine()] }));
  assert.deepEqual(order(findAll), ["board-master-pill", "board-masters-task", "board-masters-states", "board-masters-sep", "board-masters-routine-hygiene"]);
});

test("the task master says its cards in charge and its threshold, and its status is its dot", async () => {
  const { find, emitted } = await mount(Masters, props({ masters: [entry("watch", { in_charge: 3, status: "running", stalled: 15 })] }));
  assert.equal(text(find, "[data-test=board-masters-task]"), "Task master 3 cartes en charge · seuil 15 min 3");
  assert.equal(find("[data-test=board-masters-task] [data-status]")!.getAttribute("data-status"), "running");
  (find("[data-test=board-masters-task]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["watch"]]);
});

test("the summary says how many states are watched, lists them in its tooltip, and asks for the columns", async () => {
  const masters = [entry("watch"), entry("stage:a"), entry("stage:c")];
  const { find, emitted } = await mount(Masters, props({ masters }));
  const chip = find("[data-test=board-masters-states]") as HTMLElement;
  assert.match(text(find, "[data-test=board-masters-states]"), /2 états veillés sur 3/);
  assert.match(chip.getAttribute("title")!, /A, C/);
  assert.equal(chip.getAttribute("data-none"), null);
  chip.click();
  assert.equal(emitted.states!.length, 1);
});

test("with no state watched, the summary is dashed and says « aucun état veillé sur 7 », and still leads to the columns", async () => {
  const { find, emitted } = await mount(Masters, props({ states: states("a", "b", "c", "d", "e", "f", "g") }));
  const chip = find("[data-test=board-masters-states]") as HTMLElement;
  assert.match(text(find, "[data-test=board-masters-states]"), /aucun état veillé sur 7/);
  assert.equal(chip.getAttribute("data-none"), "true");
  chip.click();
  assert.equal(emitted.states!.length, 1);
});

test("a board without a [watch] but with a master shows a ghost chip that asks for a guard, and no task master", async () => {
  const { find, emitted } = await mount(Masters, props({ board: board({ watch: null }), masters: [] }));
  assert.equal(find("[data-test=board-masters-task]"), null);
  assert.match(text(find, "[data-test=board-masters-ghost]"), /Pas de task master Demander une garde au master/);
  (find("[data-test=board-masters-ghost]") as HTMLElement).click();
  assert.equal(emitted.ghost!.length, 1);
});

test("a board with a [watch] has no ghost chip, and a board without a master has neither the Master, nor the ghost", async () => {
  const { find, set } = await mount(Masters, props());
  assert.equal(find("[data-test=board-masters-ghost]"), null);
  await set({ board: board({ master: null, watch: null }), masters: [] });
  assert.equal(find("[data-test=board-master-pill]"), null);
  assert.equal(find("[data-test=board-masters-ghost]"), null);
  assert.ok(find("[data-test=board-masters-states]"));
});

test("a routine is a chip with its label, its interval and its next due, and its dot is struck out when it is switched off", async () => {
  const { find, set, emitted } = await mount(Masters, props({ routines: [routine()] }));
  const chip = "[data-test=board-masters-routine-hygiene]";
  assert.equal(text(find, chip), "Hygiène d'architecture toutes les 6 h · prochaine dans 12 min");
  assert.notEqual(find(`${chip} [data-status]`)!.getAttribute("data-status"), "off");
  (find(chip) as HTMLElement).click();
  assert.deepEqual(emitted.routine, [["hygiene"]]);
  await set({ routines: [routine({ on: false, held: "off", why: "coupée" })] });
  assert.equal(find(`${chip} [data-status]`)!.getAttribute("data-status"), "off");
});

test("without a routine, no separator and no chip", async () => {
  const { find } = await mount(Masters, props());
  assert.equal(find("[data-test=board-masters-sep]"), null);
});

test("on a definition that does not read, the band shows only the Master", async () => {
  const { findAll } = await mount(Masters, props({ board: board({ problem: "boom" }), masters: [], routines: [routine()] }));
  assert.deepEqual(order(findAll), ["board-master-pill"]);
});

test("the Master's pill asks for its panel", async () => {
  const { find, emitted } = await mount(Masters, props());
  (find("[data-test=board-master-pill]") as HTMLElement).click();
  assert.equal(emitted.master!.length, 1);
});

test("a task master switched off keeps its chip, struck, and says since when", async () => {
  const { find } = await mount(Masters, props({ masters: [entry("watch", { status: "off", off_since: "2026-11-19T09:05:00Z" } as Partial<BoardMasterState>)] }));
  assert.equal(find("[data-test=board-masters-task]")!.getAttribute("data-status"), "off");
  assert.match(text(find, "[data-test=board-masters-task]"), /suspendu depuis 09:05/);
});
