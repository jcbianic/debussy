import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import PrototypeProposal from "./PrototypeProposal.vue";

test("a proposal says what it would write, and asks to send it or to drop it: it writes nothing itself", async () => {
  const { find, emitted } = await mount(PrototypeProposal, { text: "Le prototype propose : réponse « B » à « Quelle variante ? »" });
  assert.match(find("[data-test=card-prototype-proposal]")!.textContent!, /réponse « B » à « Quelle variante \? »/);
  (find("[data-test=card-prototype-send]") as HTMLButtonElement).click();
  (find("[data-test=card-prototype-ignore]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.send?.length, emitted.ignore?.length], [1, 1]);
});
