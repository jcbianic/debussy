import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardMaster, BoardView } from "../../utils/boards.ts";
import MasterPill from "./MasterPill.vue";

const board = { id: "flux", name: "Le flux" } as BoardView;
const master = { id: "s1", name: "master-flux", status: "running", pending: 2 } as BoardMaster;

test("a master's pill is its word, its status and what waits for it; a click asks to open the conversation", async () => {
  const { find, emitted } = await mount(MasterPill, { board, master, waiting: 0 });
  const pill = find("[data-test=board-master-pill]") as HTMLButtonElement;
  assert.equal(pill.querySelector(".master-pill__label")!.textContent, "Master");
  assert.equal(pill.querySelector("[data-icon=i-lucide-crown]") !== null, true);
  assert.equal(pill.querySelector("[data-test=status]")!.textContent, "running");
  assert.match(pill.textContent!, /\+2/);
  assert.equal(pill.getAttribute("aria-label"), "Parler au master du board Le flux (master-flux)");
  pill.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("a board with no master yet says the first message starts it", async () => {
  const { find } = await mount(MasterPill, { board, master: null, waiting: 0 });
  const pill = find("[data-test=board-master-pill]")!;
  assert.equal(pill.querySelector("[data-test=status]"), null);
  assert.match(pill.textContent!, /Master\s*à démarrer/);
  assert.equal(pill.getAttribute("title"), "Démarrer le master du board Le flux");
});

test("the pill says how many conversations wait for the master, and nothing when none does", async () => {
  const none = await mount(MasterPill, { board, master, waiting: 0 });
  assert.equal(none.find("[data-test=board-master-waiting]"), null);
  const one = await mount(MasterPill, { board, master, waiting: 1 });
  assert.equal(one.find("[data-test=board-master-waiting]")!.textContent, "1 attend");
  const two = await mount(MasterPill, { board, master, waiting: 2 });
  assert.equal(two.find("[data-test=board-master-waiting]")!.textContent, "2 attendent");
});

const ravel = { id: "lead", name: "Ravel", has_face: true, function: "orchestrator" };

test("a persona's face and name replace the word « Master »; the crown, the status and the click stay; its function is not shown", async () => {
  const { find, emitted } = await mount(MasterPill, { board, master, persona: ravel });
  const pill = find("[data-test=board-master-pill]") as HTMLButtonElement;
  assert.equal(pill.querySelector("[data-test=board-master-name]")!.textContent, "Ravel");
  assert.equal(pill.querySelector("img.persona__face--s")!.getAttribute("src"), "/api/agents/lead/face");
  assert.doesNotMatch(pill.textContent!, /Master|orchestrator/);
  assert.equal(pill.querySelector("[data-icon=i-lucide-crown]") !== null, true);
  assert.equal(pill.querySelector("[data-test=status]")!.textContent, "running");
  pill.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("a persona with no face shows its initial, and a board with no master yet still says it starts", async () => {
  const { find } = await mount(MasterPill, { board, master: null, persona: { ...ravel, has_face: false } });
  const pill = find("[data-test=board-master-pill]")!;
  assert.equal(pill.querySelector(".persona__initial")!.textContent!.trim(), "R");
  assert.match(pill.textContent!, /Ravel\s*à démarrer/);
});
