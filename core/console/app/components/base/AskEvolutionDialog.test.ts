import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import AskEvolutionDialog from "./AskEvolutionDialog.vue";

const props = { open: true, from: "agent:ab12cd", fromName: "Haydn", target: "Medicis", message: "Plus de tests", files: [], busy: false, failure: "" };

test("the dialog holds the request gesture, with the place it is asked from", async () => {
  const { find } = await mount(AskEvolutionDialog, props);
  assert.equal(find("[data-test=ask-evolution]")!.getAttribute("data-from"), "agent:ab12cd");
  assert.match(find("[data-test=ask-evolution-to]")!.textContent!, /Medicis/);
  assert.match(find("[data-test=ask-evolution-to]")!.textContent!, /Haydn/);
});

test("sending the draft emits asked", async () => {
  const { find, emitted } = await mount(AskEvolutionDialog, props);
  find("[data-test=ask-evolution-composer]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }));
  assert.equal(emitted.asked?.length, 1);
});

test("what a caller puts in the slot is drawn under the composer", async () => {
  const { find } = await mount(AskEvolutionDialog, props, { default: () => "Déjà ouvertes" });
  assert.match(find("[data-test=ask-evolution]")!.parentElement!.textContent!, /Déjà ouvertes$/);
});
