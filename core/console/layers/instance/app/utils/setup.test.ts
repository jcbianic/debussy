// What the setup region says of the seven steps and what the next one asks, in French (the reference) and in English.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { setupAct, setupProduct, setupRows, setupSession, setupSteward } from "./setup.ts";

const ids = ["product", "library", "steward", "proposal", "board", "agents", "card"];
const made = (done: string[], more: Record<string, unknown> = {}) => {
  const next = ids.find((i) => !done.includes(i)) ?? "";
  return { steps: ids.map((id) => ({ id, done: done.includes(id), detail: id === "product" ? "acme/app" : id === "steward" ? "Satie" : "", session: id === "proposal" ? "s1" : "" })), next, open: true, count: done.length, ...more } as never;
};

test("each step is numbered, done, the next or to come, and a done step gives its proof", () => {
  const rows = setupRows(made(["product", "library"]), tongueOf("fr"));
  assert.deepEqual(rows.map((r) => [r.n, r.state]), [[1, "done"], [2, "done"], [3, "next"], [4, "todo"], [5, "todo"], [6, "todo"], [7, "todo"]]);
  assert.deepEqual([rows[0]!.label, rows[0]!.proof, rows[2]!.proof], ["Product déclaré", "acme/app", ""]);
});

test("in English the steps are in English", () => {
  assert.equal(setupRows(made([]), tongueOf("en"))[3]!.label, "Proposal asked of the steward");
});

test("the next step says what is asked: a command, the proposal, a library draw, a card", () => {
  const act = (done: string[]) => setupAct(made(done));
  assert.deepEqual([[], ["product"], ["product", "library"]].map(act), ["", "equip", "equip"]);
  assert.deepEqual([["product", "library", "steward"], ["product", "library", "steward", "proposal"], ids.slice(0, 5), ids.slice(0, 6), ids].map(act), ["propose", "board", "agents", "card", ""]);
});

test("the steward, the Product and the session of the proposal are read from the steps", () => {
  const s = made(["product", "library", "steward", "proposal"]);
  assert.deepEqual([setupSteward(s), setupProduct(s), setupSession(s)], ["Satie", "acme/app", "s1"]);
  assert.equal(setupSession(made(["product"])), "", "before the proposal, no session");
});
