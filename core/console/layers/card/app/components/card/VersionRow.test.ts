import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING } from "../../../test/fixtures.ts";
import VersionRow from "./VersionRow.vue";

const three = { ...FRAMING, awaited: true, versions: [...FRAMING.versions, { ...FRAMING.versions[1]!, n: 3, decision: null }] };
const chips = (findAll: (s: string) => Element[]) => findAll("[role=tab]");
const key = (el: Element, k: string) => el.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));

test("the row is a tablist of chips, the newest on the left, each with its number and the newest told so", async () => {
  const { find, findAll } = await mount(VersionRow, { shelf: three, shown: 3 });
  assert.equal(find("[role=tablist]")!.getAttribute("aria-label"), "Versions");
  assert.deepEqual(chips(findAll).map((c) => c.getAttribute("data-test")), ["card-version-tab-3", "card-version-tab-2", "card-version-tab-1"]);
  assert.match(chips(findAll)[0]!.textContent!, /v3.*dernière/);
  assert.doesNotMatch(chips(findAll)[1]!.textContent!, /dernière/);
});

test("a chip's dot says the state of its version, and its name says it too", async () => {
  const { findAll } = await mount(VersionRow, { shelf: three, shown: 3 });
  assert.deepEqual(chips(findAll).map((c) => c.querySelector(".card-version-chip__dot")?.getAttribute("data-state")), ["awaited", "ok", "bad"]);
  assert.match(chips(findAll)[0]!.getAttribute("aria-label")!, /^Version 3, .*, décision attendue$/);
  assert.match(chips(findAll)[1]!.getAttribute("aria-label")!, /^Version 2, .*, validée$/);
  assert.match(chips(findAll)[2]!.getAttribute("aria-label")!, /^Version 1, .*, refusée$/);
  const plain = await mount(VersionRow, { shelf: { ...DEMO, awaited: false }, shown: 1 });
  assert.ok(plain.find(".card-version-chip__dot") === null);
  assert.match(chips(plain.findAll)[0]!.getAttribute("aria-label")!, /^Version 1, [^,]*$/);
});

test("with one version the row has one chip", async () => {
  const { findAll } = await mount(VersionRow, { shelf: DEMO, shown: 1 });
  assert.equal(chips(findAll).length, 1);
});

test("the shown chip is selected and alone in the tab order", async () => {
  const { findAll, set } = await mount(VersionRow, { shelf: three, shown: 2 });
  assert.deepEqual(chips(findAll).map((c) => [c.getAttribute("aria-selected"), c.getAttribute("tabindex")]), [["false", "-1"], ["true", "0"], ["false", "-1"]]);
  await set({ shown: 3 });
  assert.deepEqual(chips(findAll).map((c) => c.getAttribute("tabindex")), ["0", "-1", "-1"]);
});

test("a click shows the version", async () => {
  const { findAll, emitted } = await mount(VersionRow, { shelf: three, shown: 3 });
  (chips(findAll)[2] as HTMLElement).click();
  assert.deepEqual(emitted.show, [[1]]);
});

test("→ goes to the older neighbour and ← to the newer, Home to the newest and End to the oldest, and the focus follows", async () => {
  const { findAll, emitted } = await mount(VersionRow, { shelf: three, shown: 2 });
  const at = (n: number) => findAll(`[data-test=card-version-tab-${n}]`)[0] as HTMLElement;
  key(at(2), "ArrowRight");
  key(at(2), "ArrowLeft");
  key(at(2), "Home");
  key(at(2), "End");
  assert.deepEqual(emitted.show, [[1], [3], [3], [1]]);
  assert.equal(document.activeElement, at(1), "the last key moved the focus to the chip it shows");
});

test("the arrows stop at the ends and do not wrap", async () => {
  const { findAll, emitted } = await mount(VersionRow, { shelf: three, shown: 3 });
  const at = (n: number) => findAll(`[data-test=card-version-tab-${n}]`)[0]!;
  key(at(3), "ArrowLeft");
  key(at(1), "ArrowRight");
  assert.equal(emitted.show, undefined);
});

test("a version that arrived while reading says « nouvelle », and the newest says « dernière » only when it is not new", async () => {
  const { findAll, set } = await mount(VersionRow, { shelf: three, shown: 2, fresh: [3] });
  assert.match(chips(findAll)[0]!.textContent!, /v3.*nouvelle/);
  assert.doesNotMatch(chips(findAll)[0]!.textContent!, /dernière/);
  assert.equal(chips(findAll)[0]!.querySelector(".card-version-chip__new")?.textContent, "nouvelle");
  assert.doesNotMatch(chips(findAll)[1]!.textContent!, /nouvelle|dernière/);
  await set({ fresh: [] });
  assert.match(chips(findAll)[0]!.textContent!, /dernière/);
});
