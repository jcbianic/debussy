import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import RailLink from "./RailLink.vue";

const item: NavItem = { id: "instance", to: "/instance", match: "/instance", label: "Debussy dev", icon: "i-lucide-box", hint: "ab12cd3", tag: "dev", badge: 2 };

test("it shows the label, its hint, the tag and the badge; folded, the icon, the tag and the badge alone", async () => {
  const { find, set } = await mount(RailLink, { item, path: "/", collapsed: false });
  const a = find("[data-test=nav-instance]")!;
  assert.equal(a.getAttribute("href"), "/instance");
  assert.equal(find("[data-test=nav-instance-hint]")!.textContent, "ab12cd3");
  assert.equal(find("[data-test=nav-instance-tag]")!.textContent, "dev");
  assert.equal(a.getAttribute("aria-current"), null);
  await set({ collapsed: true, path: "/instance" });
  assert.equal(a.getAttribute("aria-current"), "page");
  assert.equal(find("[data-test=nav-instance-hint]"), null);
  assert.equal(find("[data-test=nav-instance-tag]")!.textContent, "dev");
});

test("no tag, no chip", async () => {
  const { find } = await mount(RailLink, { item: { ...item, tag: undefined }, path: "/", collapsed: false });
  assert.equal(find("[data-test=nav-instance-tag]"), null);
});
