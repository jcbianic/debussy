import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Title from "./Title.vue";

const props = (more = {}) => ({ title: "avant", busy: false, failure: "", ...more });
const edit = async (find: (s: string) => Element | null) => {
  (find("[data-test=title-edit]") as HTMLButtonElement).click();
  await nextTick();
  return find("[data-test=title-input]") as HTMLInputElement;
};

test("the title's input holds at most what the gateway says", async () => {
  const { find } = await mount(Title, props({ max: 120 }));
  assert.equal((await edit(find)).getAttribute("maxlength"), "120");
});

test("with no limit known, the input holds anything and the gateway refuses", async () => {
  const { find } = await mount(Title, props());
  assert.equal((await edit(find)).getAttribute("maxlength"), null);
});

test("by default the title is a text and a labelled pencil; compact, the text itself opens the editing and the pencil is an icon", async () => {
  const plain = await mount(Title, props());
  assert.equal(plain.find("[data-test=title-text]")!.tagName, "SPAN");
  assert.equal(plain.find("[data-test=title-edit]")!.textContent, "Modifier");
  const compact = await mount(Title, props({ compact: true }));
  assert.equal(compact.find("[data-test=title-edit]")!.textContent, "");
  assert.equal(compact.find("[data-test=title-edit]")!.getAttribute("aria-label"), "Modifier");
  (compact.find("[data-test=title-text]") as HTMLButtonElement).click();
  await nextTick();
  assert.ok(compact.find("[data-test=title-input]"));
});

test("the failure is drawn in the title, under it when compact", async () => {
  const { find } = await mount(Title, props({ compact: true, failure: "Refusé" }));
  assert.equal(find(".sess-title__failure")!.textContent, "Refusé");
});
