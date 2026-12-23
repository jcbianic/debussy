import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import ThreadClose from "./ThreadClose.vue";

const click = (el: Element | null) => (el as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true }));

test("the row says « Clore : », offers « Terminer » and « Abandonner » with their titles, and emits the outcome chosen", async () => {
  const m = await mount(ThreadClose, { busy: false });
  assert.match(m.find("[role=group]")!.textContent!, /Clore :/);
  assert.equal(m.find("[role=group]")!.getAttribute("aria-label"), "Clore la conversation");
  const done = m.find("[data-act=close-done]")!;
  const dropped = m.find("[data-act=close-dropped]")!;
  assert.match(done.textContent!, /Terminer/);
  assert.match(dropped.textContent!, /Abandonner/);
  assert.equal(done.getAttribute("title"), "Clore la conversation : faite");
  assert.equal(dropped.getAttribute("title"), "Clore la conversation : abandonnée");
  click(done);
  click(dropped);
  assert.deepEqual(m.emitted.close, [["done"], ["dropped"]]);
});

test("busy, both buttons are disabled", async () => {
  const m = await mount(ThreadClose, { busy: true });
  assert.equal((m.find("[data-act=close-done]") as HTMLButtonElement).disabled, true);
  assert.equal((m.find("[data-act=close-dropped]") as HTMLButtonElement).disabled, true);
});

test("631:C16 on a row the two buttons are marks alone, each naming its conversation", async () => {
  const m = await mount(ThreadClose, { busy: false, about: "Découper" });
  assert.equal(m.find("[role=group]")!.getAttribute("aria-label"), "Clore « Découper »");
  const done = m.find("[data-act=close-done]")!;
  assert.equal(done.textContent!.trim(), "");
  assert.equal(done.getAttribute("aria-label"), "Terminer « Découper »");
  assert.equal(done.getAttribute("title"), "Terminer");
  assert.equal(m.find("[data-act=close-dropped]")!.getAttribute("aria-label"), "Abandonner « Découper »");
  click(done);
  assert.deepEqual(m.emitted.close, [["done"]]);
});
