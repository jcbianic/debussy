import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Link from "./Link.vue";

test("it leads to the account's page, marked current there, an icon alone when the sidebar is folded", async () => {
  const { find, set } = await mount(Link, { current: false, collapsed: false });
  const a = find("[data-test=account-link]")!;
  assert.equal(a.getAttribute("href"), "/account");
  assert.equal(a.getAttribute("aria-current"), null);
  assert.equal(a.textContent, "Comptes");
  assert.equal(a.getAttribute("aria-label"), null, "its visible text names it (UX 100)");
  await set({ current: true, collapsed: true });
  assert.equal(a.getAttribute("aria-current"), "page");
  assert.equal(a.textContent, "");
  assert.equal(a.getAttribute("aria-label"), "Comptes");
});
