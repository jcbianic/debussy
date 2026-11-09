import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import UpdateActs from "./UpdateActs.vue";

const props = (o: Record<string, unknown> = {}) => ({ checking: false, updatable: true, applying: false, updating: false, ...o });
const click = (el: Element | null) => (el as HTMLButtonElement).click();

test("check now; update in two steps, or cancel", async () => {
  const { find, emitted } = await mount(UpdateActs, props());
  click(find("[data-test=check]"));
  assert.deepEqual(emitted.check, [[]]);
  click(find("[data-test=apply]"));
  await Promise.resolve();
  click(find("[data-test=apply-cancel]"));
  await Promise.resolve();
  assert.equal(emitted.apply, undefined);
  click(find("[data-test=apply]"));
  await Promise.resolve();
  click(find("[data-test=apply-confirm]"));
  assert.deepEqual(emitted.apply, [[]]);
});

test("nothing to update while one goes on, and nothing at all for an installed Debussy", async () => {
  const { find, set } = await mount(UpdateActs, props({ updating: true }));
  assert.equal((find("[data-test=apply]") as HTMLButtonElement).disabled, true);
  await set({ updatable: false });
  assert.equal(find("[data-test=apply]"), null);
  assert.ok(find("[data-test=check]"));
});
