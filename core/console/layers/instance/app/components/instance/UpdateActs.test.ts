import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import UpdateActs from "./UpdateActs.vue";

const props = (o: Record<string, unknown> = {}) => ({ checking: false, updatable: true, applying: false, updating: false, versions: [], ...o });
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

test("nothing to update while one goes on, and nothing at all when Debussy runs bare", async () => {
  const { find, set } = await mount(UpdateActs, props({ updating: true }));
  assert.equal((find("[data-test=apply]") as HTMLButtonElement).disabled, true);
  await set({ updatable: false });
  assert.equal(find("[data-test=apply]"), null);
  assert.ok(find("[data-test=check]"));
});

test("an installed Debussy chooses the version: the last of its channel by default, and the confirmation names it", async () => {
  const { find, findAll, emitted } = await mount(UpdateActs, props({ versions: ["0.2.0", "0.3.0"] }));
  click(find("[data-test=apply]"));
  await Promise.resolve();
  const select = find("[data-test=apply-version]") as HTMLSelectElement;
  assert.deepEqual(findAll("[data-test=apply-version] option").map((o) => o.textContent), ["0.2.0", "0.3.0"]);
  assert.equal(select.value, "0.3.0");
  assert.match(find("[data-test=apply-confirm]")!.textContent!, /passer à 0\.3\.0/);
  select.value = "0.2.0";
  select.dispatchEvent(new Event("change"));
  await Promise.resolve();
  assert.match(find("[data-test=apply-confirm]")!.textContent!, /passer à 0\.2\.0/);
  click(find("[data-test=apply-confirm]"));
  assert.deepEqual(emitted.apply, [["0.2.0"]]);
});

test("a single version offered is named, not chosen", async () => {
  const { find, emitted } = await mount(UpdateActs, props({ versions: ["0.2.0"] }));
  click(find("[data-test=apply]"));
  await Promise.resolve();
  assert.equal(find("[data-test=apply-version]"), null);
  click(find("[data-test=apply-confirm]"));
  assert.deepEqual(emitted.apply, [["0.2.0"]]);
});
