import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Cancel from "./Cancel.vue";

test("cancelling is asked in two steps, and the first step can be given up", async () => {
  const { find, emitted } = await mount(Cancel, { busy: false });
  (find("[data-test=queue-cancel]") as HTMLElement).click();
  await nextTick();
  assert.ok(!find("[data-test=queue-cancel]"));
  (find("[data-test=queue-cancel-keep]") as HTMLElement).click();
  await nextTick();
  assert.ok(find("[data-test=queue-cancel]"));
  assert.equal(emitted.cancel, undefined);
});

test("only the confirmation emits the cancelling", async () => {
  const { find, emitted } = await mount(Cancel, { busy: false });
  (find("[data-test=queue-cancel]") as HTMLElement).click();
  await nextTick();
  (find("[data-test=queue-cancel-confirm]") as HTMLElement).click();
  assert.deepEqual(emitted.cancel, [[]]);
});
