import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import LibraryBar from "./LibraryBar.vue";

const tabs = [{ to: "/library/skills", label: "Skills" }, { to: "/library/boards", label: "Boards" }, { to: "/library/sources", label: "Sources", apart: true }];

test("the bar is one link per view, in the order given, under a navigation the Library names", async () => {
  const { find, findAll } = await mount(LibraryBar, { tabs });
  assert.equal(find("nav")!.getAttribute("aria-label"), "Vues de la Bibliothèque");
  assert.deepEqual(findAll("a").map((a) => [a.getAttribute("href"), a.textContent]), [["/library/skills", "Skills"], ["/library/boards", "Boards"], ["/library/sources", "Sources"]]);
  assert.deepEqual(findAll("a").map((a) => a.hasAttribute("data-apart")), [false, false, true]);
});

const sources = [{ source: "acme/s", n: 4 }, { source: "acme/t", n: 1 }];
const choice = (find: (s: string) => Element | null) => find('[data-test="library-source-select"]') as HTMLSelectElement;

test("the band to find is apart from the tabs, and none while the bar is given no sources", async () => {
  const bare = await mount(LibraryBar, { tabs });
  assert.equal(bare.find(".library-bar__find"), null);
  const filled = await mount(LibraryBar, { tabs, sources });
  assert.ok(filled.find(".library-bar > nav + .library-bar__find[role='search'] select"));
});

test("the selector offers every source, each with what the shelves hold from it, after the choice of all; the one chosen is selected", async () => {
  const { find, findAll } = await mount(LibraryBar, { tabs, sources, source: "acme/t" });
  assert.deepEqual(findAll("option").map((o) => [o.getAttribute("value"), o.textContent]), [["", "Toutes les sources"], ["acme/s", "acme/s (4)"], ["acme/t", "acme/t (1)"]]);
  assert.equal(choice(find).value, "acme/t");
  assert.equal(choice(find).getAttribute("aria-label"), "Source");
});

test("choosing a source emits it, and all of them emits none", async () => {
  const { find, emitted } = await mount(LibraryBar, { tabs, sources });
  const select = choice(find);
  select.value = "acme/s";
  select.dispatchEvent(new Event("change"));
  select.value = "";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.source, [["acme/s"], [""]]);
});

test("the face of the selector says the source chosen, or all, and is marked once one is chosen", async () => {
  const all = await mount(LibraryBar, { tabs, sources });
  assert.equal(all.find(".library-source__face")!.textContent, "Toutes les sources");
  assert.equal(all.find(".library-source")!.hasAttribute("data-on"), false);
  const one = await mount(LibraryBar, { tabs, sources, source: "acme/s" });
  assert.equal(one.find(".library-source__face")!.textContent, "acme/s");
  assert.equal(one.find(".library-source")!.hasAttribute("data-on"), true);
});

test("each tab wears what its view holds, a dash while it is not read", async () => {
  const { find } = await mount(LibraryBar, { tabs, counts: { Skills: 12, Boards: null } });
  assert.equal(find('[data-test="tab-count-Skills"]')!.textContent, "12");
  assert.equal(find('[data-test="tab-count-Boards"]')!.textContent, "–");
  assert.equal(find('[data-test="tab-count-Sources"]'), null);
});
