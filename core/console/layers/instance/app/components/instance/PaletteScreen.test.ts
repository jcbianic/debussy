import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { PaletteOffer } from "../../utils/palettes.ts";
import PaletteScreen from "./PaletteScreen.vue";

const screen = {
  word: "brume", name: "Brume", source: "acme/looks", version: "abc1234", state: "to_pull",
  light: { ground: "#eef1fa", surface: "#fff", ink: "#0a0f2c", accent: "#5b3df5", docked: "#f8f9fe", line: "#ccc" },
  dark: { ground: "#04050d", surface: "#121", ink: "#eaf0ff", accent: "#3ee6ff", docked: "#151a38", line: "#333" },
} as unknown as PaletteOffer;

test("the screen of trust shows the colours the palette gives in each mode, and says that no CSS is pulled", async () => {
  const { find, findAll } = await mount(PaletteScreen, { screen, open: true });
  const body = find("[data-test=palette-screen]")!.textContent!;
  assert.match(body, /brume[\s\S]*acme\/looks[\s\S]*abc1234[\s\S]*Brume/);
  assert.equal(findAll("[data-test=palette-screen-mode]").length, 2);
  assert.match(body, /#eef1fa[\s\S]*#04050d/);
  assert.doesNotMatch(body, /#ccc/);
  assert.ok(find("[data-test=palette-screen-data]"));
});

test("pulling is asked of the page", async () => {
  const { find, emitted } = await mount(PaletteScreen, { screen, open: true });
  (find("form button[type=submit]") as HTMLButtonElement).click();
  assert.ok(emitted.pull);
});
