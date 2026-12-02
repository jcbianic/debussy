import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Release from "./Release.vue";

const release = (state: string, progress: Record<string, number> = {}) =>
  ({ key: "release:2", name: "1.0", date: "2027-03-01", horizon: "next", state, features: [], delivered_at: "", delivered_by: "", delivered_by_name: "", progress: { total: 4, done: 4, failed: 0, working: 0, to_arm: 0, ...progress } });

test("a release says its name, its indicative date, its progress and its state, and no emitted key", async () => {
  const { find } = await mount(Release, { release: release("open", { done: 1, working: 3 }), viewer: "director" });
  const text = find("[data-test=plan-release]")!.textContent ?? "";
  assert.match(text, /1\.0/);
  assert.match(text, /2027-03-01/);
  assert.match(find("[data-test=plan-feature-progress]")!.textContent ?? "", /1\/4 finies, 3 en cours/);
  assert.match(find("[data-test=plan-release-state]")!.textContent ?? "", /En cours/);
  assert.doesNotMatch(text, /release:2/);
});

test("a ready release says so and offers « Marquer livrée » to the Director, anonymous or named", async () => {
  for (const viewer of ["director", "director:alice"]) {
    const { find } = await mount(Release, { release: release("ready"), viewer });
    assert.match(find("[data-test=plan-release-state]")!.textContent ?? "", /Prête/);
    assert.match(find("[data-test=plan-release-deliver]")!.textContent ?? "", /Marquer livrée/);
  }
});

test("a session never sees « Marquer livrée », nor does a release that is not ready", async () => {
  assert.equal((await mount(Release, { release: release("ready"), viewer: "session:s1" })).find("[data-test=plan-release-deliver]"), null);
  assert.equal((await mount(Release, { release: release("open"), viewer: "director" })).find("[data-test=plan-release-deliver]"), null);
});

test("a release reopened after its delivery says it, and cannot be delivered again", async () => {
  const { find } = await mount(Release, { release: release("reopened", { done: 3, working: 1 }), viewer: "director" });
  assert.match(find("[data-test=plan-release-state]")!.textContent ?? "", /Rouverte/);
  assert.equal(find("[data-test=plan-release-deliver]"), null);
});

test("delivering emits the release's key", async () => {
  const { find, emitted } = await mount(Release, { release: release("ready"), viewer: "director" });
  (find("[data-test=plan-release-deliver]") as HTMLElement).click();
  assert.deepEqual(emitted.deliver, [["release:2"]]);
});
