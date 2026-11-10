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
