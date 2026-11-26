import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureSeen from "./CaptureSeen.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const rows = [
  { pos: 0, key: "board", keyLabel: "Le board", where: "mobile · dark", state: { mark: "conform", pending: true, note: false } },
  { pos: 1, key: "card", keyLabel: "La carte", where: "sans axe", state: { pending: false, note: false } },
];
const tally = { conform: 1, adjust: 0, none: 1, pending: 1 };
const props = { rows, tally, count: 1, to: "Vivaldi", busy: false, failure: "" };

test("« Tout vu » lists each config with its state, « En attente » when it waits, and a « Revoir » that goes back to it", async () => {
  const { find, emitted } = await mount(CaptureSeen, props);
  assert.match(find("[data-test=card-seen]")!.textContent!, /Tout vu · 2 configs/);
  assert.match(find("[data-test=card-seen-row-0]")!.textContent!, /Le board · mobile · dark\s*conforme\s*En attente/);
  assert.match(find("[data-test=card-seen-row-1]")!.textContent!, /La carte · sans axe\s*sans avis/);
  assert.equal(find("[data-test=card-seen-row-0]")!.getAttribute("data-open"), null);
  assert.equal(find("[data-test=card-seen-row-1]")!.getAttribute("data-open"), "true");
  click(find("[data-test=card-seen-review-1]"));
  assert.deepEqual(emitted.go, [[1]]);
});

test("it sums up, and warns of the configs that leave with no mark", async () => {
  const { find } = await mount(CaptureSeen, props);
  assert.match(find("[data-test=card-seen-lead]")!.textContent!, /1 conforme · 0 à ajuster · 1 sans avis/);
  assert.match(find("[data-test=card-seen-lead]")!.textContent!, /sans appréciation/);
});

test("the summary field and « Envoyer la revue » send through the same `send(summary)`; nothing waiting, nothing to send", async () => {
  const { find, emitted, set } = await mount(CaptureSeen, props);
  const field = find("[data-test=card-seen-summary]") as HTMLTextAreaElement;
  field.value = " Un mot ";
  field.dispatchEvent(new Event("input"));
  await Promise.resolve();
  assert.match(find("[data-test=card-seen-send]")!.textContent!, /Envoyer la revue\s*1/);
  find("[data-test=card-seen-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [["Un mot"]]);
  await set({ count: 0 });
  assert.equal(find("[data-test=card-seen-form]"), null);
  assert.match(find("[data-test=card-seen]")!.textContent!, /Rien en attente/);
});

test("it counts the zones that wait in its lead, beside the marks", async () => {
  const { find, set } = await mount(CaptureSeen, props);
  assert.doesNotMatch(find("[data-test=card-seen-lead]")!.textContent!, /zone/);
  await set({ zones: 2 });
  assert.match(find("[data-test=card-seen-lead]")!.textContent!, /1 conforme · 0 à ajuster · 1 sans avis · 2 zones en attente/);
});
