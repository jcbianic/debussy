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
  assert.deepEqual(findAll("option").map((o) => [o.getAttribute("value"), o.textContent]), [["", "Toutes les sources"], ["acme/s", "acme/s · 4 éléments"], ["acme/t", "acme/t · 1 élément"]]);
  assert.equal(choice(find).value, "acme/t");
  assert.equal(choice(find).getAttribute("aria-label"), "Source");
  assert.equal((await mount(LibraryBar, { tabs, sources: [{ source: "acme/s", n: null }] })).findAll("option")[1]!.textContent, "acme/s", "not counted yet: never « 0 élément »");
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

const field = (find: (s: string) => Element | null) => find('[data-test="library-search"]') as HTMLInputElement;
const key = (el: Element, k: string) => el.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));

test("the band holds a search field beside the selector, named for screen readers and for the « / » key", async () => {
  const { find } = await mount(LibraryBar, { tabs, sources, term: "" });
  assert.ok(find(".library-bar__find [data-search]") || find(".library-bar__find [data-test='library-search']"));
  assert.equal(field(find).getAttribute("aria-label"), "Chercher partout");
  assert.equal(field(find).hasAttribute("data-search"), true);
});

test("typing emits the term, and the field says the term given", async () => {
  const { find, emitted, set } = await mount(LibraryBar, { tabs, sources, term: "" });
  field(find).value = "justesse";
  field(find).dispatchEvent(new Event("input"));
  assert.deepEqual(emitted.term, [["justesse"]]);
  await set({ term: "tdd" });
  assert.equal(field(find).value, "tdd");
});

test("Escape emits an empty term, and the cross too, which is there only while there is a term", async () => {
  const { find, emitted, set } = await mount(LibraryBar, { tabs, sources, term: "" });
  assert.equal(find('[data-test="library-search-clear"]'), null);
  await set({ term: "tdd" });
  key(field(find), "Escape");
  (find('[data-test="library-search-clear"]') as HTMLElement).click();
  assert.deepEqual(emitted.term, [[""], [""]]);
});

test("Enter emits `enter`, to open the first view that answers", async () => {
  const { find, emitted } = await mount(LibraryBar, { tabs, sources, term: "tdd" });
  key(field(find), "Enter");
  assert.deepEqual(emitted.enter, [[]]);
});

test("a live region says how many answer while a term is typed, and nothing otherwise", async () => {
  const { find, set } = await mount(LibraryBar, { tabs, sources, term: "", found: 0 });
  assert.equal(find('[data-test="library-live"]')!.getAttribute("aria-live"), "polite");
  assert.equal(find('[data-test="library-live"]')!.textContent, "");
  await set({ term: "tdd", found: 3 });
  assert.equal(find('[data-test="library-live"]')!.textContent, "3 éléments répondent");
  await set({ found: 1 });
  assert.equal(find('[data-test="library-live"]')!.textContent, "1 élément répond");
  await set({ found: 0 });
  assert.equal(find('[data-test="library-live"]')!.textContent, "Rien ne répond");
  await set({ found: null });
  assert.equal(find('[data-test="library-live"]')!.textContent, "", "a list that is not read yet may answer");
});

test("the bar, which every view draws, says why a list of the Library was refused", async () => {
  const { find, set } = await mount(LibraryBar, { tabs, sources });
  assert.equal(!!find('[data-test="library-refused"]'), false);
  await set({ failure: "library.toml ne se lit pas" });
  assert.equal(find('[data-test="library-refused"]')!.textContent!.trim(), "library.toml ne se lit pas");
});
