import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import AskEvolution from "./AskEvolution.vue";

const base = { from: "board:rr0xwy", fromName: "Produit", target: "Medicis", message: "", files: [], busy: false, failure: "" };

test("it says where the message goes: a card of the instance's own board, and where it was asked from", async () => {
  const { find } = await mount(AskEvolution, base);
  assert.match(find("[data-test=ask-evolution-to]")!.textContent!, /Medicis/);
  assert.match(find("[data-test=ask-evolution-to]")!.textContent!, /Produit/);
  assert.equal(find("[data-test=ask-evolution]")!.getAttribute("data-from"), "board:rr0xwy");
});

test("sending asks, and the draft stays the page's", async () => {
  const { find, emitted } = await mount(AskEvolution, { ...base, message: "La colonne Revue : limite à 3" });
  const area = find("[data-test=ask-evolution-composer]") as HTMLTextAreaElement;
  assert.equal(area.value, "La colonne Revue : limite à 3");
  area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }));
  assert.equal(emitted.asked?.length, 1);
});

test("a failure is said above the field", async () => {
  const { find } = await mount(AskEvolution, { ...base, failure: "Le board de l'instance n'existe pas." });
  assert.match(find("[data-test=ask-evolution]")!.textContent!, /n'existe pas/);
});
