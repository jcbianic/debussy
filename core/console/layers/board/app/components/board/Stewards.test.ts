import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import type { BoardRoutine, BoardView } from "../../utils/boards.ts";
import Stewards from "./Stewards.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const post = (agent: string) => ({ function: "f", agents: [{ agent, weight: 1, share: 100 }] });
const entry = (id: string, more: Partial<BoardStewardState> = {}) => ({
  id, kind: id === "watch" ? "task" : "stage", state: id === "watch" ? "" : id.slice(6), post: post("board-steward"), brief: "", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 2, cards: [], next_card: 0, next_at: "", ...more,
}) as unknown as BoardStewardState;
const states = (...ids: string[]) => ids.map((id) => ({ id, label: id.toUpperCase() }));
const routine = (more = {}) => ({ routine: { id: "hygiene", label: "Hygiène d'architecture", every: 360, title: "T", type: "", brief: "", quota: "", places: 0 }, on: true, card: 0, last_at: "", next_at: "2026-11-19T10:12:00Z", held: "waiting", why: "", ...more }) as unknown as BoardRoutine;
const board = (more = {}) => ({ id: "flux", name: "Flux", problem: "", steward: post("lead"), watch: { pool: 5, stalled: 15 }, ...more }) as unknown as BoardView;
const props = (more = {}) => ({ board: board(), steward: null, persona: null, waiting: 0, stewards: [entry("watch")], states: states("a", "b", "c"), routines: [], now: NOW, ...more });
const flat = (el: Element): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el); return out.filter(Boolean).join(" "); };
const text = (find: (s: string) => Element | null, s: string) => flat(find(s)!);
const order = (findAll: (s: string) => Element[]) => findAll("[data-test=board-stewards] > [data-test]").map((e) => e.getAttribute("data-test"));

test("the band reads the Steward, the task steward, the stage stewards' summary, then a separator and the routines", async () => {
  const { findAll } = await mount(Stewards, props({ routines: [routine()] }));
  assert.deepEqual(order(findAll), ["board-steward-pill", "board-stewards-task", "board-stewards-states", "board-stewards-sep", "board-stewards-routine-hygiene"]);
});

test("the task steward says its cards in charge and its threshold, and its status is its dot", async () => {
  const { find, emitted } = await mount(Stewards, props({ stewards: [entry("watch", { in_charge: 3, status: "running", stalled: 15 })] }));
  assert.equal(text(find, "[data-test=board-stewards-task]"), "Task Steward 3 cartes en charge · seuil 15 min 3");
  assert.equal(find("[data-test=board-stewards-task] [data-status]")!.getAttribute("data-status"), "running");
  (find("[data-test=board-stewards-task]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["watch"]]);
});

test("the summary says how many states are watched, lists them in its tooltip, and asks for the columns", async () => {
  const stewards = [entry("watch"), entry("stage:a"), entry("stage:c")];
  const { find, emitted } = await mount(Stewards, props({ stewards }));
  const chip = find("[data-test=board-stewards-states]") as HTMLElement;
  assert.match(text(find, "[data-test=board-stewards-states]"), /2 états veillés sur 3/);
  assert.match(chip.getAttribute("title")!, /A, C/);
  assert.equal(chip.getAttribute("data-none"), null);
  chip.click();
  assert.equal(emitted.states!.length, 1);
});

test("with no state watched, the summary is dashed and says « aucun état veillé sur 7 », and still leads to the columns", async () => {
  const { find, emitted } = await mount(Stewards, props({ states: states("a", "b", "c", "d", "e", "f", "g") }));
  const chip = find("[data-test=board-stewards-states]") as HTMLElement;
  assert.match(text(find, "[data-test=board-stewards-states]"), /aucun état veillé sur 7/);
  assert.equal(chip.getAttribute("data-none"), "true");
  chip.click();
  assert.equal(emitted.states!.length, 1);
});

test("a board without a [watch] but with a steward shows a ghost chip that asks for a guard, and no task steward", async () => {
  const { find, emitted } = await mount(Stewards, props({ board: board({ watch: null }), stewards: [] }));
  assert.equal(find("[data-test=board-stewards-task]"), null);
  assert.match(text(find, "[data-test=board-stewards-ghost]"), /Pas de task steward Demander une garde au steward/);
  (find("[data-test=board-stewards-ghost]") as HTMLElement).click();
  assert.equal(emitted.ghost!.length, 1);
});

test("a board with a [watch] has no ghost chip, and a board without a steward has neither the Steward, nor the ghost", async () => {
  const { find, set } = await mount(Stewards, props());
  assert.equal(find("[data-test=board-stewards-ghost]"), null);
  await set({ board: board({ steward: null, watch: null }), stewards: [] });
  assert.equal(find("[data-test=board-steward-pill]"), null);
  assert.equal(find("[data-test=board-stewards-ghost]"), null);
  assert.ok(find("[data-test=board-stewards-states]"));
});

test("a routine is a chip with its label, its interval and its next due, and its dot is struck out when it is switched off", async () => {
  const { find, set, emitted } = await mount(Stewards, props({ routines: [routine()] }));
  const chip = "[data-test=board-stewards-routine-hygiene]";
  assert.equal(text(find, chip), "Hygiène d'architecture toutes les 6 h · prochaine dans 12 min");
  assert.notEqual(find(`${chip} [data-status]`)!.getAttribute("data-status"), "off");
  (find(chip) as HTMLElement).click();
  assert.deepEqual(emitted.routine, [["hygiene"]]);
  await set({ routines: [routine({ on: false, held: "off", why: "coupée" })] });
  assert.equal(find(`${chip} [data-status]`)!.getAttribute("data-status"), "off");
});

test("without a routine, no separator and no chip", async () => {
  const { find } = await mount(Stewards, props());
  assert.equal(find("[data-test=board-stewards-sep]"), null);
});

test("on a definition that does not read, the band shows only the Steward", async () => {
  const { findAll } = await mount(Stewards, props({ board: board({ problem: "boom" }), stewards: [], routines: [routine()] }));
  assert.deepEqual(order(findAll), ["board-steward-pill"]);
});

test("the Steward's pill asks for its panel", async () => {
  const { find, emitted } = await mount(Stewards, props());
  (find("[data-test=board-steward-pill]") as HTMLElement).click();
  assert.equal(emitted.steward!.length, 1);
});

test("a task steward switched off keeps its chip, struck, and says since when", async () => {
  const { find } = await mount(Stewards, props({ stewards: [entry("watch", { status: "off", off_since: "2026-11-19T09:05:00Z" } as Partial<BoardStewardState>)] }));
  assert.equal(find("[data-test=board-stewards-task]")!.getAttribute("data-status"), "off");
  assert.match(text(find, "[data-test=board-stewards-task]"), /suspendu depuis 09:05/);
});
