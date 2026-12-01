import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Capture from "./Capture.vue";

const type = (el: Element, text: string) => { (el as HTMLInputElement).value = text; el.dispatchEvent(new Event("input", { bubbles: true })); };

test("an idea needs a title: with none, the form cannot be sent", async () => {
  const { find, emitted } = await mount(Capture, { open: true, busy: false, failure: "" });
  (find("[data-test=plan-capture-submit]") as HTMLButtonElement)?.click();
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.submit, undefined);
});

test("a title and a brief are sent as an idea, and the form is emptied when it closes", async () => {
  const { find, emitted, set } = await mount(Capture, { open: true, busy: false, failure: "" });
  type(find("[data-test=plan-capture-title]")!, "  Un diagramme  ");
  type(find("[data-test=plan-capture-brief]")!, "Pour voir les horizons");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[{ title: "Un diagramme", brief: "Pour voir les horizons" }]]);
  await set({ open: false });
  await set({ open: true });
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.submit!.length, 1);   // the title was emptied with the form: nothing more is sent
});

test("the gateway's refusal is told in the form", async () => {
  const { find } = await mount(Capture, { open: true, busy: false, failure: "un titre est requis" });
  assert.match(find("[role=alert]")!.textContent ?? "", /un titre est requis/);
});
