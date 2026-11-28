import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import LibraryBar from "./LibraryBar.vue";

const tabs = [{ to: "/library/skills", label: "Skills" }, { to: "/library/boards", label: "Boards" }, { to: "/library/sources", label: "Sources", apart: true }];

test("the bar is one link per view, in the order given, under a navigation the Library names", async () => {
  const { find, findAll } = await mount(LibraryBar, { tabs });
  assert.equal(find("nav")!.getAttribute("aria-label"), "Vues de la Bibliothèque");
  assert.deepEqual(findAll("a").map((a) => [a.getAttribute("href"), a.textContent]), [["/library/skills", "Skills"], ["/library/boards", "Boards"], ["/library/sources", "Sources"]]);
  assert.deepEqual(findAll("a").map((a) => a.hasAttribute("data-apart")), [false, false, true]);
});

test("the second band, the tools to find in the views, has its place apart from the tabs, and none while no page fills it", async () => {
  const bare = await mount(LibraryBar, { tabs });
  assert.equal(bare.find(".library-bar__find"), null);
  const filled = await mount(LibraryBar, { tabs }, { find: () => h("input") });
  assert.ok(filled.find(".library-bar > nav + .library-bar__find input"));
});

test("each tab wears what its view holds, a dash while it is not read", async () => {
  const { find } = await mount(LibraryBar, { tabs, counts: { Skills: 12, Boards: null } });
  assert.equal(find('[data-test="tab-count-Skills"]')!.textContent, "12");
  assert.equal(find('[data-test="tab-count-Boards"]')!.textContent, "–");
  assert.equal(find('[data-test="tab-count-Sources"]'), null);
});
