import { test } from "node:test";
import { h } from "vue";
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

// The test DOM has no layout: how wide the row is, how wide its chips, how far it is scrolled, and what is scrolled into view, is what a test says.
function layout(scrollWidth: number, clientWidth: number, scrollLeft = { value: 0 }) {
  const proto = HTMLElement.prototype as unknown as Record<string, unknown>;
  const into: { el: Element; arg: unknown }[] = [];
  const by: unknown[] = [];
  Object.defineProperty(proto, "scrollWidth", { configurable: true, get: () => scrollWidth });
  Object.defineProperty(proto, "clientWidth", { configurable: true, get: () => clientWidth });
  Object.defineProperty(proto, "scrollLeft", { configurable: true, get: () => scrollLeft.value, set: (v: number) => { scrollLeft.value = v; } });
  proto.scrollIntoView = function (this: Element, arg: unknown) { into.push({ el: this, arg }); };
  proto.scrollBy = (arg: unknown) => { by.push(arg); };
  return { into, by, undo: () => { for (const p of ["scrollWidth", "clientWidth", "scrollLeft", "scrollIntoView", "scrollBy"]) Reflect.deleteProperty(proto, p); } };
}
const thirty = { ...DEMO, awaited: false, versions: Array.from({ length: 30 }, (_, i) => ({ ...DEMO.versions[0]!, n: i + 1 })) };
const more = (find: (s: string) => Element | null, side: "newer" | "older") => find(`[data-test=card-version-${side}]`) as HTMLElement | null;
const settle = () => new Promise((r) => setTimeout(r));

test("thirty versions are thirty chips in the one row, the newest first", async () => {
  const l = layout(1900, 600);
  try {
    const { findAll } = await mount(VersionRow, { shelf: thirty, shown: 30 });
    assert.equal(findAll("[role=tablist]").length, 1);
    assert.deepEqual(chips(findAll).map((c) => c.getAttribute("data-test")).slice(0, 2), ["card-version-tab-30", "card-version-tab-29"]);
    assert.equal(chips(findAll).length, 30);
  } finally { l.undo(); }
});

test("the chevrons show only on the side where the row overflows, and none when all fits", async () => {
  const fits = layout(300, 400);
  try {
    const { find } = await mount(VersionRow, { shelf: three, shown: 3 });
    assert.equal(more(find, "newer"), null);
    assert.equal(more(find, "older"), null);
  } finally { fits.undo(); }
  const at = { value: 0 };
  const l = layout(1900, 600, at);
  try {
    const { find } = await mount(VersionRow, { shelf: thirty, shown: 30 });
    const row = find("[role=tablist]")!;
    assert.equal(more(find, "newer"), null);
    assert.equal(more(find, "older")!.getAttribute("aria-label"), "Versions plus anciennes");
    at.value = 400;
    row.dispatchEvent(new Event("scroll"));
    await settle();
    assert.equal(more(find, "newer")!.getAttribute("aria-label"), "Versions plus récentes");
    assert.ok(more(find, "older"));
    at.value = 1300;   // 1300 + 600 = 1900: the oldest is seen
    row.dispatchEvent(new Event("scroll"));
    await settle();
    assert.ok(more(find, "newer"));
    assert.equal(more(find, "older"), null);
  } finally { l.undo(); }
});

test("a chevron scrolls the row by its width and does not change the version shown", async () => {
  const l = layout(1900, 600);
  try {
    const { find, emitted } = await mount(VersionRow, { shelf: thirty, shown: 30 });
    more(find, "older")!.click();
    assert.deepEqual(l.by, [{ left: 600, behavior: "smooth" }]);
    assert.equal(emitted.show, undefined);
    assert.equal(find("[role=tablist]")!.contains(more(find, "older")), false, "the tablist holds only tabs");
  } finally { l.undo(); }
  const at = { value: 700 };
  const back = layout(1900, 600, at);
  try {
    const { find, emitted } = await mount(VersionRow, { shelf: thirty, shown: 30 });
    more(find, "newer")!.click();
    assert.deepEqual(back.by, [{ left: -600, behavior: "smooth" }]);
    assert.equal(emitted.show, undefined);
  } finally { back.undo(); }
});

test("the version shown is brought into view when the row opens, and when it changes, the nearest way", async () => {
  const l = layout(1900, 600);
  try {
    const { findAll, set } = await mount(VersionRow, { shelf: thirty, shown: 1 });
    const at = (n: number) => findAll(`[data-test=card-version-tab-${n}]`)[0]!;
    assert.equal(l.into.length, 1);
    assert.equal(l.into[0]!.el, at(1));
    assert.deepEqual(l.into[0]!.arg, { inline: "nearest", block: "nearest" });
    await set({ shown: 12 });
    await settle();
    assert.equal(l.into.length, 2);
    assert.equal(l.into[1]!.el, at(12));
    assert.deepEqual(l.into[1]!.arg, { inline: "nearest", block: "nearest" });
  } finally { l.undo(); }
});

test("what is said of the version is drawn to the right of the chips, out of the strip that scrolls, and the arrows still answer", async () => {
  const { find, findAll, emitted } = await mount(VersionRow, { shelf: three, shown: 2 }, { aside: () => h("span", { "data-test": "aside" }, "à droite") });
  const aside = find("[data-test=aside]")!;
  assert.ok(aside.closest("[data-test=card-version-row]") === null, "not in the strip that scrolls");
  assert.ok(aside.closest(".card-version-line")!.contains(find("[data-test=card-version-row]")), "but on the same line");
  key(findAll("[data-test=card-version-tab-2]")[0]!, "ArrowRight");
  assert.deepEqual(emitted.show, [[1]]);
  assert.ok((await mount(VersionRow, { shelf: three, shown: 2 })).find(".card-version-aside") === null, "no slot, no group");
});

test("415:C10 a version's chip counts its pending items, and its name says so", async () => {
  const { findAll } = await mount(VersionRow, { shelf: three, shown: 3, pending: { 2: 3 } });
  assert.deepEqual(chips(findAll).map((c) => c.querySelector(".card-version-chip__pending")?.textContent ?? null), [null, "3", null]);
  assert.match(chips(findAll)[1]!.getAttribute("aria-label")!, /, 3 en attente$/);
  assert.doesNotMatch(chips(findAll)[0]!.getAttribute("aria-label")!, /en attente/);
});
