// A region (ADR 0104 D3) under test: mounted with an identifier on the fake gateway, it reads, draws, acts and reads again through
// its layer's composable, which the loader (vue-hooks.mjs) gives it as it refuses it a presenter.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../mount.ts";
import { gateway, settle, startEach } from "../composable.ts";
import ThingRegion from "./ThingRegion.vue";

startEach(import.meta.url);

test("a region reads from its identifier, draws the answer, acts and reads again", async () => {
  let pings = 0;
  gateway.on("GET /x/a", () => ({ label: `pings: ${pings}` }));
  gateway.on("POST /x/a/ping", () => { pings += 1; return {}; });
  const { find, unmount } = await mount(ThingRegion, { id: "a" });
  await settle();
  assert.equal(find("[data-test=label]")!.textContent, "pings: 0");
  (find("button") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("POST /x/a/ping").length, 1);
  assert.equal(gateway.to("GET /x/a").length, 2);
  assert.equal(find("[data-test=label]")!.textContent, "pings: 1");
  unmount();
});
