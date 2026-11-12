import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Sidebar from "./Sidebar.vue";

const props = (brand: Brand, o: Record<string, unknown> = {}) => ({ items: [], brand, path: "/", collapsed: false, narrow: false, open: false, ...o });

test("the brand is whom the console runs for: its name, its logo, the word under it", async () => {
  const { find } = await mount(Sidebar, props({ name: "Démo", logo: "/api/instance/icon?v=1", by: "Debussy" }));
  assert.equal(find("[data-test=brand-name]")!.textContent, "Démo");
  assert.equal(find("[data-test=brand]")!.getAttribute("aria-label"), "Démo, accueil");
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/api/instance/icon?v=1");
  assert.equal(find(".rail__who small")!.textContent, "Debussy");
});

test("Debussy's logo stands for a missing icon, and for one that does not load until another is given", async () => {
  const { find, set } = await mount(Sidebar, props({ name: "Debussy", logo: null, by: "console" }));
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/debussy.svg");
  await set({ brand: { name: "Démo", logo: "/api/instance/icon?v=1", by: "Debussy" } });
  find("[data-test=brand-logo]")!.dispatchEvent(new Event("error"));
  await set({});
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/debussy.svg");
  await set({ brand: { name: "Démo", logo: "/api/instance/icon?v=2", by: "Debussy" } });
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/api/instance/icon?v=2");
});

test("folded, the logo alone, with its tag", async () => {
  const { find } = await mount(Sidebar, props({ name: "Démo", logo: null, by: "Debussy" }, { collapsed: true, tag: "dev" }));
  assert.equal(find("[data-test=brand-name]"), null);
  assert.equal(find("[data-test=brand-tag]")!.textContent, "dev");
});

test("the fold's tooltip says the shortcut the keymap binds to it", async () => {
  const { find } = await mount(Sidebar, props({ name: "Démo", logo: null, by: "Debussy" }, { foldKeys: ["meta", "b"] }));
  assert.equal(find(".rail__brand [data-kbds]")!.getAttribute("data-kbds"), "meta b");
});

const entry = (id: string, more: Record<string, unknown> = {}) => ({ id, to: `/${id}`, label: id, icon: "i-lucide-kanban", match: `/${id}`, ...more });
const brand = { name: "Démo", logo: null, by: "Debussy" };

test("a group of entries has its heading, two unnamed groups a rule between them, and an entry its tag", async () => {
  const items = [entry("a", { heading: "Inklyne" }), entry("b"), entry("c", { divider: true, tag: "self" })];
  const { find } = await mount(Sidebar, props(brand, { items }));
  assert.equal(find("[data-test=nav-a-heading]")!.textContent, "Inklyne");
  assert.equal(find("[data-test=nav-b-heading]"), null);
  assert.ok(find("[data-test=nav-c-divider]"));
  assert.equal(find("[data-test=nav-c-tag]")!.textContent, "self");
});

test("folded, a heading gives way to a rule: its words have no room, the groups stay apart", async () => {
  const { find } = await mount(Sidebar, props(brand, { items: [entry("a", { heading: "Inklyne" })], collapsed: true }));
  assert.equal(find("[data-test=nav-a-heading]"), null);
  assert.ok(find("[data-test=nav-a-divider]"));
});
