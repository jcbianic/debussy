import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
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

test("failed: the cartouche is drawn by Vue, with the word, the alert and the button", async () => {
  const { find } = await mount(Curtain, { state: "failed" });
  const failed = find("[data-test=curtain-failed]")!;
  assert.ok(failed.classList.contains("curtain__cartouche"));
  assert.ok(failed.querySelector('use[href="#curtain-word"]'));
  assert.ok(failed.querySelector("[role=alert]"));
  assert.ok(failed.querySelector("[data-test=curtain-retry].curtain__retry"));
});

test("failed: the button has the focus, on mount and when the wait turns into a failure", async () => {
  const first = await mount(Curtain, { state: "failed" });
  assert.ok(document.activeElement === first.find("[data-test=curtain-retry]"), "focus on Réessayer at mount");
  first.unmount();
  const later = await mount(Curtain, { state: "down" });
  assert.notEqual(document.activeElement?.getAttribute("data-test"), "curtain-retry");
  await later.set({ state: "failed" });
  assert.ok(document.activeElement === later.find("[data-test=curtain-retry]"), "focus on Réessayer after the failure");
  later.unmount();
});

test("up: the scene runs and the slot is drawn in the door's cartouche, with no failure and no button of its own", async () => {
  const { find } = await mount(Curtain, { state: "up" }, { default: () => h("input", { "data-test": "in" }) });
  assert.equal(find(".curtain-host")!.getAttribute("data-state"), "up");
  assert.ok(find("[data-test=curtain] .curtain__world"));
  assert.ok(find(".curtain__cartouche.curtain-door [data-test=in]"));
  assert.equal(find(".curtain-failed"), null);
  assert.equal(find("[data-test=curtain-failed]"), null);
  assert.equal(find("button"), null);
});

test("down and failed: no door cartouche", async () => {
  for (const state of ["down", "failed"] as const) {
    const { find, unmount } = await mount(Curtain, { state });
    assert.equal(find(".curtain-door"), null);
    unmount();
  }
});

test("down: a status of its own replaces the restart's, for whoever draws it", async () => {
  const { find } = await mount(Curtain, { state: "down", status: "Debussy démarre…" });
  assert.equal(find("[data-test=curtain] .curtain__status")!.textContent, "Debussy démarre…");
});
