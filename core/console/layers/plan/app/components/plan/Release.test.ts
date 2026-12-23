import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../../../test/i18n.ts";
import { mount } from "../../../../../test/mount.ts";
import Release from "./Release.vue";

const clock = () => Date.parse("2026-12-14T09:00:00Z");
const release = (state: string, progress: Record<string, number> = {}) =>
  ({ key: "release:2", name: "1.0", date: "2027-03-01", horizon: "next", state, features: ["feature:1"], delivered_at: "", delivered_by: "", delivered_by_name: "", progress: { total: 4, done: 4, failed: 0, working: 0, to_arm: 0, ...progress } });

test("a release says its name, its indicative date, its progress and its state, and no emitted key", async () => {
  const { find } = await mount(Release, { release: release("open", { done: 1, working: 3 }), clock, viewer: "director" });
  const text = find("[data-test=plan-release]")!.textContent ?? "";
  assert.match(text, /1\.0/);
  assert.match(text, /lun\. 1 mars · dans 77 j/);
  assert.match(find("[data-test=plan-feature-progress]")!.textContent ?? "", /1\/4 finies, 3 en cours/);
  assert.match(find("[data-test=plan-release-state]")!.textContent ?? "", /Ouverte/);
  assert.doesNotMatch(text, /release:2/);
});

test("a ready release says so and offers « Marquer livrée » to the Director, anonymous or named", async () => {
  for (const viewer of ["director", "director:alice"]) {
    const { find } = await mount(Release, { release: release("ready"), clock, viewer });
    assert.match(find("[data-test=plan-release-state]")!.textContent ?? "", /Prête/);
    assert.match(find("[data-test=plan-release-deliver]")!.textContent ?? "", /Marquer livrée/);
  }
});

test("a session never sees « Marquer livrée », nor does a release that is not ready", async () => {
  assert.equal((await mount(Release, { release: release("ready"), clock, viewer: "session:s1" })).find("[data-test=plan-release-deliver]"), null);
  assert.equal((await mount(Release, { release: release("open"), clock, viewer: "director" })).find("[data-test=plan-release-deliver]"), null);
});

test("a release reopened after its delivery says it, and cannot be delivered again", async () => {
  const { find } = await mount(Release, { release: release("reopened", { done: 3, working: 1 }), clock, viewer: "director" });
  assert.match(find("[data-test=plan-release-state]")!.textContent ?? "", /Rouverte/);
  assert.equal(find("[data-test=plan-release-deliver]"), null);
});

test("delivering emits the release's key", async () => {
  const { find, emitted } = await mount(Release, { release: release("ready"), clock, viewer: "director" });
  (find("[data-test=plan-release-deliver]") as HTMLElement).click();
  assert.deepEqual(emitted.deliver, [["release:2"]]);
});

test("the date is said in the reader's language with how far it is, from the clock it is given", async () => {
  const said = async (date: string) => (await mount(Release, { release: { ...release("open"), date }, clock, viewer: "director" })).find("[data-test=plan-release-date-shown]")?.textContent;
  assert.deepEqual([await said("2026-12-18"), await said("2026-12-12"), await said("2026-12-14"), await said("")], ["ven. 18 déc. · dans 4 j", "sam. 12 déc. · dépassée de 2 j", "lun. 14 déc. · aujourd'hui", undefined]);
  await inLanguage("en", async () => assert.deepEqual([await said("2026-12-18"), await said("2026-12-12")], ["Fri, Dec 18 · in 4 d", "Sat, Dec 12 · 2 d past"]));
});

test("a release with nothing filed in it says how to fill it, in the tone of a warning under seven days of its date", async () => {
  const bare = async (date: string) => (await mount(Release, { release: { ...release("open", { total: 0, done: 0 }), date, features: [] }, clock, viewer: "director" })).find("[data-test=plan-release-bare]")!;
  const near = await bare("2026-12-18");
  assert.equal(near.textContent, "Aucune feature rangée : glissez-en une dans sa colonne");
  assert.deepEqual([near, await bare("2026-12-20"), await bare("2026-12-21"), await bare("2026-12-12"), await bare("")].map((e) => e.getAttribute("data-tone")), ["warn", "warn", null, "warn", null]);
});

test("a release whose features hold no intake yet is not said to have no feature", async () => {
  const { find } = await mount(Release, { release: release("open", { total: 0, done: 0 }), clock, viewer: "director" });
  assert.equal(find("[data-test=plan-release-bare]"), null);
  assert.match(find("[data-test=plan-feature-progress]")!.textContent ?? "", /Aucune entrée/);
});
