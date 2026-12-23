import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h } from "vue";
import { mount } from "./mount.ts";

const Nested = defineComponent({ emits: ["button", "around"], setup: (_, { emit }) => () => h("p", { onClick: () => emit("around") }, h("button", { onClick: () => emit("button") })) });

test("a click in the millisecond of the mount reaches every handler on its way", async (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: 1 });   // the clock stands still
  const { emitted, find } = await mount(Nested);
  (find("button") as HTMLElement).click();
  assert.deepEqual(emitted, { button: [[]], around: [[]] });
});

test("a component mounts under a clock mocked whole, which nobody moves", async (t) => {
  t.mock.timers.enable();
  const { find } = await mount(Nested);
  assert.ok(find("button"));
});
