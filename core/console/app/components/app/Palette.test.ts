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

test("a press on a row leaves the focus in the search, so that the list does not move before the release; a press in the search places its caret", async () => {
  const { find } = await mount(Palette, { commands: COMMANDS, open: true });
  const pressed = (selector: string) => !find(selector)!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
  assert.equal(pressed("[data-item='go.sessions']"), true);
  assert.equal(pressed("[data-search]"), false);
});

const FOUND = [
  { id: 99, title: "La palette cherche", board: "self", board_name: "Self", state: "draft", state_label: "Brouillon", archived: false },
  { id: 12, title: "Vieille carte", board: "old", board_name: "Ancien", state: "done", state_label: "Fini", archived: true },
];

test("with no card, it lists what it always listed, with no « Cartes » group", async () => {
  const { findAll } = await mount(Palette, { commands: COMMANDS, cards: [], open: true });
  assert.deepEqual(findAll("[data-group]").map((g) => g.getAttribute("data-group")), ["Cette page", "Aller à", "Console"]);
});

test("the cards found come as a last group, under the commands, whose shortcuts stay; the cards are not filtered again by the palette", async () => {
  const { findAll, find } = await mount(Palette, { commands: COMMANDS, cards: FOUND, open: true });
  assert.deepEqual(findAll("[data-group]").map((g) => g.getAttribute("data-group")), ["Cette page", "Aller à", "Console", "Cartes"]);
  assert.equal(find("[data-item='go.sessions']")!.getAttribute("data-kbds"), "G S");
  assert.ok(find("[data-group='Cartes']")!.hasAttribute("data-ignore-filter"));
  assert.deepEqual(findAll("[data-group='Cartes'] [data-item]").map((i) => [i.getAttribute("data-prefix"), i.textContent, i.getAttribute("data-suffix")]),
    [["#99", "La palette cherche", "Self · Brouillon"], ["#12", "Vieille carte", "Ancien · Fini · archivée"]]);
});

test("choosing a card emits `open` with its number and closes the palette", async () => {
  const { find, emitted } = await mount(Palette, { commands: COMMANDS, cards: FOUND, open: true });
  (find("[data-item='card:99']") as HTMLElement).click();
  assert.deepEqual(emitted.open, [[99]]);
  assert.deepEqual(emitted["update:open"], [[false]]);
  assert.equal(emitted.run, undefined);
});

test("what is typed goes up as `search-term`", async () => {
  const { find, emitted } = await mount(Palette, { commands: COMMANDS, open: true, searchTerm: "" });
  const input = find("[data-search]") as HTMLInputElement;
  input.value = "99";
  input.dispatchEvent(new Event("input"));
  assert.deepEqual(emitted["update:searchTerm"], [["99"]]);
});

test("nothing found: the empty message names the commands alone, then the cards too once a search has answered", async () => {
  const { find, set } = await mount(Palette, { commands: [], cards: [], answered: false, open: true });
  assert.equal(find("[data-empty]")!.textContent, "Aucune commande de ce nom.");
  await set({ answered: true });
  assert.equal(find("[data-empty]")!.textContent, "Aucune commande ni carte de ce nom.");
});
