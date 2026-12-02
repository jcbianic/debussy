import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Contract from "./Contract.vue";
import type { CardContract } from "../../utils/cards";

const cell = (proof: "test" | "capture" | "structure") => ({ proof, state: "promised" as const });
const CONTRACT: CardContract = {
  type: "framing", criteria: 3, promised: 4, tickets: 0, promise: null,
  rows: [
    { id: "C2", text: "La clé se lit au dépôt", cells: [cell("test"), cell("capture")], tickets: [] },
    { id: "C1", text: "Rien n'est écrit sur refus", cells: [cell("test")], tickets: [] },
    { id: "C3", text: "La structure tient", cells: [cell("structure")], tickets: [] },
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

test("with a plan the Ticket column names the tickets of each row, and the size of the promise stands beside the grid", async () => {  // 311:C12
  const planned: CardContract = {
    ...CONTRACT, tickets: 2, promise: { bricks: 3, edges: 1, interfaces: 0 },
    rows: CONTRACT.rows.map((r, i) => ({ ...r, tickets: i === 0 ? ["T1", "T2"] : i === 1 ? ["T1"] : [] })),
  };
  const { find, findAll } = await mount(Contract, { contract: planned });
  assert.equal(findAll("[data-test=card-contract-head]").at(-1)?.textContent?.trim(), "Ticket");
  const cells = findAll("[data-test=card-contract-row]").map((r) => r.querySelector("[data-test=card-contract-tickets]")!.textContent?.trim());
  assert.deepEqual(cells, ["T1, T2", "T1", "–"]);
  const size = find("[data-test=card-contract-promise]")!.textContent ?? "";
  assert.match(size, /3 briques/);
  assert.match(size, /1 arête/);
  assert.match(size, /0 interface/);
});

test("without a plan there is no Ticket column and no size", async () => {  // 311:C12
  const { find, findAll } = await mount(Contract, { contract: { ...CONTRACT, tickets: 0, promise: null, rows: CONTRACT.rows.map((r) => ({ ...r, tickets: [] })) } });
  assert.equal(find("[data-test=card-contract-tickets]"), null);
  assert.equal(find("[data-test=card-contract-promise]"), null);
  assert.deepEqual(findAll("[data-test=card-contract-head]").map((h) => h.textContent?.trim()), ["Test", "Capture", "Structure"]);
});
