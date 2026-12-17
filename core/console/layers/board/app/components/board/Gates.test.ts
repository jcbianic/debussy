import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardGates } from "../../utils/boardGates.ts";
import Gates from "./Gates.vue";

const GATES: BoardGates = {
  total: 4,
  ok: [533, 544],
  tally: [{ kind: "missing", n: 1 }, { kind: "talk", n: 1 }],
  rows: [
    { id: 535, title: "Mesures", kinds: ["missing"], talk: false, hands: ["handler"], you: false },
    { id: 536, title: "Rail", kinds: ["talk", "question"], talk: true, hands: ["handler", "director"], you: true },
  ],
};
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

test("544:C1 the tally counts the receivable cards first, then a pill per kind in the fixed order, each a number of cards", async () => {
  const { find, findAll } = await mount(Gates, { gates: GATES });
  assert.equal(text(find("[data-test=board-gates-ok]")), "2cartes recevables");   // the figure, then the hidden words
  assert.deepEqual(findAll("[data-test=board-gates-tally] > span").map((c) => c.getAttribute("data-kind")), ["ok", "missing", "talk"]);
});

test("544:C9 a row per held card: its pills without figure, « au travail » for a discussion, and whose hand it is; the last row lists the receivable ones", async () => {
  const { find, findAll } = await mount(Gates, { gates: GATES });
  const rows = findAll("[data-test=board-gates-row]");
  assert.equal(rows.length, 2);
  assert.equal(rows[0]!.querySelector("[data-test=board-gates-work]"), null);
  assert.equal(text(rows[1]!.querySelector("[data-test=board-gates-work]")), "au travail");
  assert.match(text(rows[1]!), /main : handler, toi/);
  assert.equal(rows[1]!.querySelector(".board-gates__hand")!.hasAttribute("data-you"), true);
  assert.match(text(find("[data-test=board-gates-ok-row]")), /#533 · #544/);
});

test("544:C1 a click on a row opens the card", async () => {
  const { findAll, emitted } = await mount(Gates, { gates: GATES });
  (findAll("[data-test=board-gates-row] button")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.open?.at(-1), [536]);
});
