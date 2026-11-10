import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CAPTURES } from "../../../test/fixtures.ts";
import Captures from "./Captures.vue";

const props = { shelf: CAPTURES, card: 16, busy: false, failure: "" };
const click = (el: Element | null) => (el as HTMLButtonElement).click();

test("the first key is open with what to expect, its configs, its two sides under their refs, and what is paired", async () => {
  const { find, findAll } = await mount(Captures, props);
  assert.match(find("[data-test=card-expect]")!.textContent!, /À attendre : La colonne Activité tient sans déborder\./);
  assert.deepEqual(findAll(".card-key").map((k) => k.textContent!.replace(/\s+/g, " ").trim()), ["Le board 1/2", "La page d'une carte 0/1"]);
  assert.deepEqual(findAll(".card-config").map((c) => c.textContent), ["mobile · dark", "desktop · light"]);
  assert.match(find("[data-test=card-band-before]")!.textContent!, /Avant\s*v5/);
  assert.match(find("[data-test=card-band-after]")!.textContent!, /Après\s*card-8/);
  assert.equal(find("[data-test=card-shot-before] img")!.getAttribute("src"), "/api/cards/16/artifacts/21");
  assert.equal(find("[data-test=card-shot-before]")!.getAttribute("data-side"), "before");
});

test("a key, a config and the arrows change what is shown; a missing side says so", async () => {
  const { find, findAll } = await mount(Captures, props);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  assert.equal(find("[data-test=card-shot-before]")!.getAttribute("data-missing"), "true");
  assert.match(find("[data-test=card-band-before]")!.textContent!, /manque/);
  assert.match(find("[data-test=card-shot-before]")!.textContent!, /pas encore déposée/);
  click(find("[data-test=card-key-card]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /Le bandeau de verdict/);
  click(find("[data-test=card-key-next]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /La colonne Activité/);
  find("[data-test=card-captures]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /Le bandeau de verdict/);
});

test("the sides are shown side by side, or stacked under both bands with the after blended, shown alone or hidden", async () => {
  const { find, findAll } = await mount(Captures, props);
  assert.equal(find("[data-test=card-overlay]"), null);
  click(findAll(".segmented button").find((b) => b.textContent === "Superposition") ?? null);
  await Promise.resolve();
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mode"), "overlay");
  assert.equal(findAll("[data-test=card-overlay] img").length, 2);
  assert.match(find("[data-test=card-band-before]")!.textContent!, /v5/);
  assert.match(find("[data-test=card-band-after]")!.textContent!, /card-8/);
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mix"), "blend");
  click(findAll(".segmented button").find((b) => b.textContent === "Avant") ?? null);
  await Promise.resolve();
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mix"), "before");
});

test("zoom steps in and out with the buttons and the keys, and goes back to 100 %", async () => {
  const { find } = await mount(Captures, props);
  const level = () => find("[data-test=viewer-zoom-level]")!.textContent;
  assert.equal(level(), "100 %");
  click(find("[data-test=viewer-zoom-in]"));
  click(find("[data-test=viewer-zoom-in]"));
  await Promise.resolve();
  assert.equal(level(), "200 %");
  assert.equal(find("[data-test=card-captures]")!.getAttribute("data-zoom"), "200");
  find("[data-test=card-captures]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "-", bubbles: true }));
  await Promise.resolve();
  assert.equal(level(), "150 %");
  click(find("[data-test=viewer-zoom-level]"));
  await Promise.resolve();
  assert.equal(level(), "100 %");
});

test("a capture is commented, with its comments shown; a blank comment is not sent", async () => {
  const { find, emitted } = await mount(Captures, props);
  assert.match(find("[data-test=card-comments-after]")!.textContent!, /director · .* — Le bandeau déborde\./);
  const send = find("[data-test=card-comment-send-before]") as HTMLButtonElement;
  assert.equal(send.disabled, true);
  const note = find("[data-test=card-comment-before]") as HTMLTextAreaElement;
  note.value = " Trop sombre. ";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  click(find("[data-test=card-comment-send-before]"));
  assert.deepEqual(emitted.comment, [[{ artifact: 21, text: "Trop sombre." }]]);
});

test("with no plan deposited it says so, and a refusal is shown", async () => {
  const { find } = await mount(Captures, { ...props, shelf: { ...CAPTURES, versions: [] }, failure: "pas de capture" });
  assert.match(find("[data-test=card-captures]")!.textContent!, /Aucun plan de preuves/);
  const withPlan = await mount(Captures, { ...props, failure: "pas de capture" });
  assert.match(withPlan.find("[data-test=card-captures]")!.textContent!, /pas de capture/);
});

test("the captures go full screen, from the button or the f key, and say so; the browser's own exit is followed", async () => {
  const { find } = await mount(Captures, props);
  const root = find("[data-test=card-captures]") as HTMLElement;
  let asked = 0;
  root.requestFullscreen = () => { asked++; return Promise.resolve(); };
  click(find("[data-test=viewer-full]"));
  root.dispatchEvent(new KeyboardEvent("keydown", { key: "f", bubbles: true }));
  assert.equal(asked, 2);
  Object.defineProperty(document, "fullscreenElement", { value: root, configurable: true });
  document.dispatchEvent(new Event("fullscreenchange"));
  await Promise.resolve();
  assert.equal(root.getAttribute("data-full"), "true");
  assert.equal(find("[data-test=viewer-full]")!.textContent!.trim(), "Quitter le plein écran");
  let left = 0;
  document.exitFullscreen = () => { left++; return Promise.resolve(); };
  click(find("[data-test=viewer-full]"));
  assert.equal(left, 1);
  Object.defineProperty(document, "fullscreenElement", { value: null, configurable: true });
  document.dispatchEvent(new Event("fullscreenchange"));
  await Promise.resolve();
  assert.equal(root.getAttribute("data-full"), null);
});
