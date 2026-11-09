import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ShortcutsPanel from "./ShortcutsPanel.vue";

test("it says what the instance chooses, in a line, and leads to their page", async () => {
  const { find, set } = await mount(ShortcutsPanel, { shortcuts: { chosen: { "go.instance": ["g d"] }, problem: "" } });
  assert.equal(find("[data-test=instance-shortcuts-said]")!.textContent, "1 commande aux touches choisies par l'instance");
  assert.equal(find("[data-test=instance-shortcuts-link]")!.getAttribute("href"), "/instance/shortcuts");
  await set({ shortcuts: { chosen: {}, problem: "debussy.toml : shortcuts.palette : 'cmd+k' ne se lit pas" } });
  assert.match(find("[data-test=instance-shortcuts-said]")!.textContent!, /ne se lisent pas : la console garde ses touches/);
});
