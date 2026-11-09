import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardMasters, BoardView } from "../../utils/boards.ts";
import MasterCard from "./MasterCard.vue";

const board = { id: "flux", name: "Le flux", icon: "rocket", color: "teal" } as BoardView;
const master = { id: "s1", name: "master-flux", status: "running", pending: 2 } as BoardMasters[string];

test("a master's card is the board's mark, its label, its status and what waits for it; a click asks to open the conversation", async () => {
  const { find, emitted } = await mount(MasterCard, { board, master, label: "Master" });
  const card = find("[data-test=board-master-flux]") as HTMLButtonElement;
  assert.equal(card.querySelector(".mark")!.getAttribute("data-tint"), "teal");
  assert.equal(card.querySelector("[data-icon=i-lucide-rocket]") !== null, true);
  assert.equal(card.querySelector(".master-card__label")!.textContent, "Master");
  assert.equal(card.querySelector("[data-test=status]")!.textContent, "running");
  assert.match(card.textContent!, /\+2/);
  assert.equal(card.getAttribute("aria-label"), "Parler au master du board Le flux (master-flux)");
  card.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("a board with no master yet says the first message starts it", async () => {
  const { find } = await mount(MasterCard, { board, master: null, label: "Le flux" });
  const card = find("[data-test=board-master-flux]")!;
  assert.equal(card.querySelector("[data-test=status]"), null);
  assert.match(card.textContent!, /Le flux\s*à démarrer/);
  assert.equal(card.getAttribute("title"), "Démarrer le master du board Le flux");
});
