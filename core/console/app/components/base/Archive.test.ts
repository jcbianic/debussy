import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Archive from "./Archive.vue";

const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;
const tick = () => new Promise((r) => setTimeout(r));

test("archiving is asked in two steps: a button, then its confirmation, which can be cancelled", async () => {
  const { find, set, emitted } = await mount(Archive, { busy: false });
  assert.equal(button(find, "archive-confirm"), null);
  button(find, "archive")!.click();
  await set({});
  assert.equal(button(find, "archive"), null);
  button(find, "archive-cancel")!.click();
  await set({});
  assert.equal(button(find, "archive-confirm"), null);
  assert.deepEqual(emitted.archive ?? [], []);
  button(find, "archive")!.click();
  await set({});
  button(find, "archive-confirm")!.click();
  assert.deepEqual(emitted.archive, [[""]]);
});

test("a reason is asked only when the caller gives its placeholder; it goes with the archiving, and cancelling forgets it", async () => {
  const { find, set, emitted } = await mount(Archive, { busy: false });
  button(find, "archive")!.click();
  await set({});
  assert.equal(find("[data-test=archive-reason]"), null);   // not asked: the archiving has none to give
  await set({ askReason: "Pourquoi ? (facultatif)" });
  const why = () => find("[data-test=archive-reason]") as HTMLInputElement;
  assert.equal(why().getAttribute("placeholder"), "Pourquoi ? (facultatif)");
  why().value = "abandonnée";
  why().dispatchEvent(new Event("input"));
  await tick();
  button(find, "archive-cancel")!.click();
  await set({});
  button(find, "archive")!.click();
  await set({});
  assert.equal(why().value, "");   // forgotten
  why().value = "finie";
  why().dispatchEvent(new Event("input"));
  await tick();
  button(find, "archive-confirm")!.click();
  assert.deepEqual(emitted.archive, [["finie"]]);
});

test("the confirmation shows that it is busy", async () => {
  const { find, set } = await mount(Archive, { busy: false });
  button(find, "archive")!.click();
  await set({});
  assert.equal(button(find, "archive-confirm")!.disabled, false);
  await set({ busy: true });
  assert.equal(button(find, "archive-confirm")!.disabled, true);
});
