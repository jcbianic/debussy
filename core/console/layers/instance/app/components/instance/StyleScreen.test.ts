import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { StyleOffer } from "../../utils/styles.ts";
import StyleScreen from "./StyleScreen.vue";

const screen = {
  word: "sobre", name: "Sobre", source: "acme/looks", version: "abc1234", state: "to_pull", base: "partition", values: { radius: 4, elevation: "flat" },
} as unknown as StyleOffer;

test("the screen of trust shows the style's base and each value it sets, and says that no CSS is pulled", async () => {
  const { find, findAll } = await mount(StyleScreen, { screen, open: true });
  const body = find("[data-test=style-screen]")!.textContent!;
  assert.match(body, /sobre[\s\S]*acme\/looks[\s\S]*abc1234[\s\S]*Sobre/);
  assert.deepEqual(findAll("[data-test=style-screen-setting]").map((e) => e.textContent), ["base", "elevation", "radius"]);
  assert.match(body, /partition[\s\S]*flat[\s\S]*4/);
  assert.ok(find("[data-test=style-screen-data]"));
});

test("pulling is asked of the page", async () => {
  const { find, emitted } = await mount(StyleScreen, { screen, open: true });
  (find("form button[type=submit]") as HTMLButtonElement).click();
  assert.ok(emitted.pull);
});
