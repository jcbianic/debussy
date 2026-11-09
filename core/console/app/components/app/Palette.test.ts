import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { keymap, type Command } from "../../utils/keys.ts";
import Palette from "./Palette.vue";

const command = (id: string, label: string, group: Command["group"], keys?: string[]): Command => ({ id, label, group, keys, icon: `i-${id}`, run: () => undefined });
const COMMANDS = keymap([
  command("session.tree", "Arbre", "page", ["a"]),
  command("go.sessions", "Sessions", "go", ["g s"]),
  command("go.account", "Compte", "go"),
  command("palette", "Palette", "console", ["meta+k", "?"]),
]);

test("it lists the commands by group, this page's first, each with its first shortcut", async () => {
  const { findAll, find } = await mount(Palette, { commands: COMMANDS, open: true });
  assert.deepEqual(findAll("[data-group]").map((g) => g.getAttribute("data-group")), ["Cette page", "Aller à", "Console"]);
  assert.deepEqual(findAll("[data-item]").map((i) => [i.textContent, i.getAttribute("data-kbds")]),
    [["Arbre", "A"], ["Sessions", "G S"], ["Compte", ""], ["Palette", "meta K"]]);
  assert.equal(find("[data-item='go.sessions']")!.getAttribute("data-icon"), "i-go.sessions");
});

test("choosing a command closes the palette and emits it; its close button closes it", async () => {
  const { find, emitted } = await mount(Palette, { commands: COMMANDS, open: true });
  (find("[data-item='go.sessions']") as HTMLElement).click();
  assert.deepEqual(emitted.run, [["go.sessions"]]);
  assert.deepEqual(emitted["update:open"], [[false]]);
  (find("[data-close]") as HTMLElement).click();
  assert.deepEqual(emitted["update:open"], [[false], [false]]);
});
