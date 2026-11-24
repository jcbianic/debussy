import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Curtain from "./Curtain.vue";

test("down: the drawing, the word and the status; no button, nothing to do but wait", async () => {
  const { find } = await mount(Curtain, { state: "down" });
  assert.ok(find("[data-test=curtain] .curtain__world[aria-hidden=true]"));
  assert.equal(find("[data-test=curtain] .curtain__status")!.textContent, "Debussy redémarre…");
  assert.equal(find("button"), null);
  assert.equal(find("[data-test=curtain-failed]"), null);
  assert.equal(find(".curtain-host")!.getAttribute("data-state"), "down");
});

test("failed: it says so, and offers to try again", async () => {
  const { find, emitted } = await mount(Curtain, { state: "failed" });
  assert.equal(find(".curtain-host")!.getAttribute("data-state"), "failed");
  assert.match(find("[data-test=curtain-failed]")!.textContent!, /Debussy ne répond pas\./);
  (find("[data-test=curtain-retry]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.retry, [[]]);
});
