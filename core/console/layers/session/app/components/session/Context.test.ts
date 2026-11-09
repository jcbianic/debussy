import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Context from "./Context.vue";

test("the ring draws the brick's share and level, never its own", async () => {
  const { find } = await mount(Context, { context: { used: 300_000, window: 200_000, model: "", share: 1, level: "bad" } });
  assert.equal(find(".gauge")!.getAttribute("data-tone"), "bad");
  assert.equal(find(".gauge__center b")!.textContent, "100 %");
  assert.match(find("[data-test=context]")!.textContent ?? "", /Reste\s*0/);
});
