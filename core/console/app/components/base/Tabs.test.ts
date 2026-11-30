import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Tabs from "./Tabs.vue";

test("a link per tab, in their order, under a named navigation", async () => {
  const { find, findAll } = await mount(Tabs, { tabs: [{ to: "/observability/host", label: "Machine" }, { to: "/observability/account", label: "Compte" }], label: "Observabilité" });
  assert.equal(find("nav")!.getAttribute("aria-label"), "Observabilité");
  assert.deepEqual(findAll("a").map((a) => [a.getAttribute("href"), a.textContent]), [["/observability/host", "Machine"], ["/observability/account", "Compte"]]);
});

test("a badge on the tabs that have a count, none on the others", async () => {
  const { find } = await mount(Tabs, { tabs: [{ to: "/a", label: "Cartes" }, { to: "/b", label: "Machine" }], label: "Observabilité", counts: { Cartes: 0 } });
  assert.equal(find("[data-test=tab-count-Cartes]")!.textContent, "0");
  assert.equal(find("[data-test=tab-count-Machine]"), null);
});

test("a count not read yet is a badge all the same, so the tabs do not jump", async () => {
  const { find } = await mount(Tabs, { tabs: [{ to: "/a", label: "Cartes" }], label: "Observabilité", counts: { Cartes: null } });
  assert.equal(find("[data-test=tab-count-Cartes]")!.textContent, "–");
});

test("a tab with no count (undefined) has no badge, as one that is not in the counts", async () => {
  const { find } = await mount(Tabs, { tabs: [{ to: "/a", label: "Sessions" }, { to: "/b", label: "Cartes" }], label: "Observabilité", counts: { Sessions: undefined, Cartes: 3 } });
  assert.equal(find("[data-test=tab-count-Sessions]"), null);
  assert.equal(find("[data-test=tab-count-Cartes]")!.textContent, "3");
});

test("a mark alone is the pause icon, named for screen readers, with no number", async () => {
  const { find } = await mount(Tabs, { tabs: [{ to: "/a", label: "File" }], label: "Observabilité", counts: { File: { mark: "file en pause" } } });
  const badge = find("[data-test=tab-count-File]")!;
  assert.equal(badge.textContent, "");
  assert.equal(find("[data-test=tab-mark-File]")!.getAttribute("aria-label"), "file en pause");
  assert.equal(find("[data-test=tab-mark-File]")!.getAttribute("title"), "file en pause");
});

test("a count with a mark says the number and shows the icon", async () => {
  const { find } = await mount(Tabs, { tabs: [{ to: "/a", label: "File" }], label: "Observabilité", counts: { File: { count: 2, mark: "file en pause" } } });
  assert.equal(find("[data-test=tab-count-File]")!.textContent, "2");
  assert.equal(find("[data-test=tab-mark-File]")!.getAttribute("aria-label"), "file en pause");
});

// The test DOM has no layout: how wide the row is, how wide its tabs, and how far it is scrolled, is what a test says.
function layout(scrollWidth: number, clientWidth: number, scrollLeft = { value: 0 }) {
  const proto = HTMLElement.prototype;
  Object.defineProperty(proto, "scrollWidth", { configurable: true, get: () => scrollWidth });
  Object.defineProperty(proto, "clientWidth", { configurable: true, get: () => clientWidth });
  Object.defineProperty(proto, "scrollLeft", { configurable: true, get: () => scrollLeft.value, set: (v: number) => { scrollLeft.value = v; } });
  return () => { for (const p of ["scrollWidth", "clientWidth", "scrollLeft"]) Reflect.deleteProperty(proto, p); };
}
const props = { tabs: [{ to: "/a", label: "Sessions" }, { to: "/b", label: "File" }], label: "Observabilité" };

test("a row that fits has no fade", async () => {
  const undo = layout(300, 400);
  try {
    const { find } = await mount(Tabs, props);
    assert.equal(find("nav")!.getAttribute("data-fade"), null);
  } finally { undo(); }
});

test("a row cut at its end fades there; scrolled, it fades at both ends, then only at its start once at the end", async () => {
  const at = { value: 0 };
  const undo = layout(600, 400, at);
  try {
    const { find } = await mount(Tabs, props);
    const nav = find("nav")!;
    assert.equal(nav.getAttribute("data-fade"), "end");
    at.value = 100;
    nav.dispatchEvent(new Event("scroll"));
    await new Promise((r) => setTimeout(r));
    assert.equal(nav.getAttribute("data-fade"), "both");
    at.value = 200;   // 200 + 400 = 600: the last tab is seen
    nav.dispatchEvent(new Event("scroll"));
    await new Promise((r) => setTimeout(r));
    assert.equal(nav.getAttribute("data-fade"), "start");
  } finally { undo(); }
});

test("the fade follows the tabs: one more tab than the row holds makes one", async () => {
  const undo = layout(300, 400);
  try {
    const { find, set } = await mount(Tabs, props);
    assert.equal(find("nav")!.getAttribute("data-fade"), null);
    undo();
    const again = layout(500, 400);
    try {
      await set({ tabs: [...props.tabs, { to: "/c", label: "Quota" }] });
      await new Promise((r) => setTimeout(r));
      assert.equal(find("nav")!.getAttribute("data-fade"), "end");
    } finally { again(); }
  } finally { undo(); }
});

test("a tab apart (Sources, Updates) is marked, for the rule before it; the others are not", async () => {
  const { findAll } = await mount(Tabs, { tabs: [{ to: "/a", label: "Skills" }, { to: "/b", label: "Sources", apart: true }], label: "Bibliothèque" });
  assert.deepEqual(findAll("a").map((a) => a.hasAttribute("data-apart")), [false, true]);
});

test("a query that follows in a tab's link does not make the link again: the tab is the same element", async () => {
  const { find, set } = await mount(Tabs, { tabs: [{ to: "/library/skills", label: "Skills" }], label: "Vues" });
  const before = find("a")!;
  await set({ tabs: [{ to: "/library/skills?source=acme%2Fs", label: "Skills" }] });
  assert.ok(find("a") === before);
  assert.equal(find("a")!.getAttribute("href"), "/library/skills?source=acme%2Fs");
});
