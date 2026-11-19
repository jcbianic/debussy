import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardSteward, BoardView } from "../../utils/boards.ts";
import StewardPill from "./StewardPill.vue";

const board = { id: "flux", name: "Le flux" } as BoardView;
const steward = { id: "s1", name: "steward-flux", status: "running", pending: 2 } as BoardSteward;

test("a steward's pill is its word, its status and what waits for it; a click asks to open the conversation", async () => {
  const { find, emitted } = await mount(StewardPill, { board, steward, waiting: 0 });
  const pill = find("[data-test=board-steward-pill]") as HTMLButtonElement;
  assert.equal(pill.querySelector(".steward-pill__label")!.textContent, "Steward");
  assert.equal(pill.querySelector("[data-icon=i-lucide-crown]") !== null, true);
  assert.equal(pill.querySelector("[data-test=status]")!.textContent, "running");
  assert.match(pill.textContent!, /\+2/);
  assert.equal(pill.getAttribute("aria-label"), "Parler au Steward du board Le flux (steward-flux)");
  pill.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("a board with no steward yet says the first message starts it", async () => {
  const { find } = await mount(StewardPill, { board, steward: null, waiting: 0 });
  const pill = find("[data-test=board-steward-pill]")!;
  assert.equal(pill.querySelector("[data-test=status]"), null);
  assert.match(pill.textContent!, /Steward\s*à démarrer/);
  assert.equal(pill.getAttribute("title"), "Démarrer le Steward du board Le flux");
});

test("the pill says how many conversations wait for the steward, and nothing when none does", async () => {
  const none = await mount(StewardPill, { board, steward, waiting: 0 });
  assert.equal(none.find("[data-test=board-steward-waiting]"), null);
  const one = await mount(StewardPill, { board, steward, waiting: 1 });
  assert.equal(one.find("[data-test=board-steward-waiting]")!.textContent, "1 attend");
  const two = await mount(StewardPill, { board, steward, waiting: 2 });
  assert.equal(two.find("[data-test=board-steward-waiting]")!.textContent, "2 attendent");
});

const ravel = { id: "lead", name: "Ravel", has_face: true, function: "handler" };

test("a persona's face and name replace the word « Steward »; the crown, the status and the click stay; its function is not shown", async () => {
  const { find, emitted } = await mount(StewardPill, { board, steward, persona: ravel });
  const pill = find("[data-test=board-steward-pill]") as HTMLButtonElement;
  assert.equal(pill.querySelector("[data-test=board-steward-name]")!.textContent, "Ravel");
  assert.equal(pill.querySelector("img.persona__face--s")!.getAttribute("src"), "/api/agents/lead/face");
  assert.doesNotMatch(pill.textContent!, /Steward|handler/);
  assert.equal(pill.querySelector("[data-icon=i-lucide-crown]") !== null, true);
  assert.equal(pill.querySelector("[data-test=status]")!.textContent, "running");
  pill.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("a persona with no face shows its initial, and a board with no steward yet still says it starts", async () => {
  const { find } = await mount(StewardPill, { board, steward: null, persona: { ...ravel, has_face: false } });
  const pill = find("[data-test=board-steward-pill]")!;
  assert.equal(pill.querySelector(".persona__initial")!.textContent!.trim(), "R");
  assert.match(pill.textContent!, /Ravel\s*à démarrer/);
});
