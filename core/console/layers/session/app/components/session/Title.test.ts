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
