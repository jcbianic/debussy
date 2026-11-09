import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardMaster, BoardView } from "../../utils/boards.ts";
import MasterPill from "./MasterPill.vue";

const board = { id: "flux", name: "Le flux" } as BoardView;
const master = { id: "s1", name: "master-flux", status: "running", pending: 2 } as BoardMaster;

test("a master's pill is its word, its status and what waits for it; a click asks to open the conversation", async () => {
  const { find, emitted } = await mount(MasterPill, { board, master });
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
  const { find } = await mount(MasterPill, { board, master: null });
  const pill = find("[data-test=board-master-pill]")!;
  assert.equal(pill.querySelector("[data-test=status]"), null);
  assert.match(pill.textContent!, /Master\s*à démarrer/);
  assert.equal(pill.getAttribute("title"), "Démarrer le master du board Le flux");
});
