import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { NavItem } from "../../utils/nav.ts";
import Sidebar from "./Sidebar.vue";

const item = (id: string, more: Partial<NavItem> = {}): NavItem => ({ id, to: `/${id}`, label: id, icon: "i-lucide-kanban", match: `/${id}`, ...more });
const props = (items: NavItem[], collapsed = false) => ({ items, brand: { name: "Acme", logo: null, by: "par Debussy" }, path: "/", collapsed, narrow: false, open: false });

test("a group of entries has its heading, two unnamed groups a rule between them, and an entry its tag", async () => {
  const items = [item("a", { heading: "Inklyne" }), item("b"), item("c", { divider: true, tag: "self" })];
  const { find } = await mount(Sidebar, props(items));
  assert.equal(find("[data-test=nav-a-heading]")!.textContent, "Inklyne");
  assert.equal(find("[data-test=nav-b-heading]"), null);
  assert.ok(find("[data-test=nav-c-divider]"));
  assert.equal(find("[data-test=nav-c-tag]")!.textContent, "self");
});

test("folded, a heading gives way to a rule: its words have no room, the groups stay apart", async () => {
  const { find } = await mount(Sidebar, props([item("a", { heading: "Inklyne" })], true));
  assert.equal(find("[data-test=nav-a-heading]"), null);
  assert.ok(find("[data-test=nav-a-divider]"));
});
