import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Contract from "./Contract.vue";
import type { CardContract } from "../../utils/cards";

const cell = (proof: "test" | "capture" | "structure") => ({ proof, state: "promised" as const });
const CONTRACT: CardContract = {
  type: "framing", criteria: 3, promised: 4,
  rows: [
    { id: "C2", text: "La clé se lit au dépôt", cells: [cell("test"), cell("capture")] },
    { id: "C1", text: "Rien n'est écrit sur refus", cells: [cell("test")] },
    { id: "C3", text: "La structure tient", cells: [cell("structure")] },
  ],
};

test("a row per criterion, in the order of the view, with its identifier and its title", async () => {
  const { findAll } = await mount(Contract, { contract: CONTRACT });
  const rows = findAll("[data-test=card-contract-row]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-criterion")), ["C2", "C1", "C3"]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=card-contract-text]")!.textContent?.trim()), ["La clé se lit au dépôt", "Rien n'est écrit sur refus", "La structure tient"]);
});

test("the columns are Test, Capture and Structure", async () => {
  const { findAll } = await mount(Contract, { contract: CONTRACT });
  assert.deepEqual(findAll("[data-test=card-contract-head]").map((h) => h.textContent?.trim()), ["Test", "Capture", "Structure"]);
});

test("a promised proof is an empty cell with an icon and the word « promis »; one not promised is a dash with no word", async () => {
  const { find } = await mount(Contract, { contract: CONTRACT });
  const row = find("[data-criterion=C2]")!;
  const promised = (p: string) => row.querySelector(`[data-test=card-contract-cell-${p}]`)!;
  assert.equal(promised("test").getAttribute("data-state"), "promised");
  assert.match(promised("test").textContent ?? "", /promis/);
  assert.ok(promised("test").querySelector("svg, [class*=i-lucide], .iconify, span[class]"), "an icon");
  assert.equal(promised("capture").getAttribute("data-state"), "promised");
  const none = promised("structure");
  assert.equal(none.getAttribute("data-state"), "none");
  assert.equal(none.textContent?.trim(), "–");
  assert.doesNotMatch(none.textContent ?? "", /promis/);
});

test("it draws the view it is given and nothing else: another view, another grid", async () => {
  const { findAll } = await mount(Contract, { contract: { ...CONTRACT, criteria: 1, promised: 1, rows: [CONTRACT.rows[2]!] } });
  assert.deepEqual(findAll("[data-test=card-contract-row]").map((r) => r.getAttribute("data-criterion")), ["C3"]);
});
