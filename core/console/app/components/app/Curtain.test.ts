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

test("down: `starting` says a start in place of the restart, for whoever draws it", async () => {
  const { find } = await mount(Curtain, { state: "down", starting: true });
  assert.equal(find("[data-test=curtain] .curtain__status")!.textContent, "Debussy démarre…");
});

// --- the kept curtain (card 317, T3) ---
const KEPT_SCENE = '<svg class="curtain__layer" viewBox="0 0 480 300" style="--sk-x:0;--sk-y:0;--sk-w:480;--sk-h:300" aria-hidden="true"><path class="curtain__moon" d="M1 1h4"/></svg>\n';
const kept = (scene: string | null) => ({ v: 1 as const, scene, name: "Medicis", version: "1.0", language: "fr" });

test("a kept scene is drawn in the world, in place of the lake", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: kept(KEPT_SCENE) });
  const world = find(".curtain__world")!;
  assert.ok(world.querySelector(".curtain__moon"));
  assert.ok(!world.innerHTML.includes("curtain-dhaze-1"));
});

test("kept null, or a kept lake, draws the lake", async () => {
  for (const k of [null, kept(null)]) {
    const { find } = await mount(Curtain, { state: "down", kept: k });
    assert.ok(find(".curtain__world")!.innerHTML.includes("curtain-dhaze-1"));
  }
});

test("a kept scene that is not wholly of the language is never drawn", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: kept("<script>alert(1)</script>") });
  assert.equal(find("script"), null);
  assert.ok(find(".curtain__world")!.innerHTML.includes("curtain-dhaze-1"));
});

const KEPT = { v: 1, scene: null, name: "Medicis", version: "0.4.2", language: "fr" };

test("a kept instance: the status names it, the word is its name, and the mention sits under the rule", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: KEPT });
  assert.equal(find("[data-test=curtain] .curtain__status")!.textContent, "Medicis redémarre…");
  assert.equal(find("[data-test=curtain] [role=status]")!.textContent, "Medicis redémarre…");
  assert.ok(find("[data-test=curtain] .curtain__word path"));
  assert.equal(find("[data-test=curtain] .curtain__word use"), null);
  assert.match(find("[data-test=curtain] .curtain__by")!.textContent!, /propulsé par Debussy v0\.4\.2/);
});

test("a kept instance, starting: « Medicis démarre… »", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: KEPT, starting: true });
  assert.equal(find("[data-test=curtain] [role=status]")!.textContent, "Medicis démarre…");
});

test("no instance: Debussy in the status, the word « debussy », neither mention nor name", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: null });
  assert.equal(find("[role=status]")!.textContent, "Debussy redémarre…");
  assert.ok(find(".curtain__word use"));
  assert.equal(find(".curtain__by"), null);
  assert.equal(find(".curtain__name"), null);
});

test("a name too long for pixels is text, escaped, by the Vue drawing too", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: { ...KEPT, name: "<i>a-very-long-instance-name" } });
  assert.equal(find(".curtain__name")!.textContent, "<i>a-very-long-instance-name");
  assert.equal(find(".curtain__name i"), null);
});

test("failed: the alert and the failed cartouche name the instance, with the mention", async () => {
  const { find } = await mount(Curtain, { state: "failed", kept: KEPT });
  const failed = find("[data-test=curtain-failed]")!;
  assert.match(failed.querySelector("[role=alert]")!.textContent!, /^Medicis ne répond pas\.$/);
  assert.ok(failed.querySelector(".curtain__word path"));
  assert.match(failed.querySelector(".curtain__by")!.textContent!, /propulsé par Debussy v0\.4\.2/);
});
