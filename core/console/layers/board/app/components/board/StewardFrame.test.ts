// The frame of a conversation beside the board (card 637 adds `opener`): docked, a column; else a drawer.
import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, nextTick, ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import StewardFrame from "./StewardFrame.vue";

const frame = async (opener?: string) => {
  const open = ref(true);
  const host = defineComponent({ render: () => h("div", [h("button", { id: "say" }), h(StewardFrame, { open: open.value, "onUpdate:open": (v: boolean) => (open.value = v), title: "T", docked: true, opener }, { default: ({ close }: { close: () => void }) => h("button", { id: "shut", onClick: close }) })]) });
  const m = await mount(host);
  return { ...m, shut: async () => { (m.find("#shut") as HTMLButtonElement).focus(); (m.find("#shut") as HTMLButtonElement).click(); await nextTick(); await nextTick(); } };
};

test("637 docked, closing gives the focus back to the button that opened it", async () => {
  const { find, shut } = await frame("say");
  await shut();
  assert.ok(document.activeElement === find("#say"), "the focus is on the opener");
});

test("637 with no opener (the Board Steward), the focus is left alone", async () => {
  const { find, shut } = await frame();
  await shut();
  assert.ok(document.activeElement !== find("#say"));
});
