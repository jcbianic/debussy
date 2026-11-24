import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Pause from "./Pause.vue";

const props = { paused: false, reason: "", since: "", busy: false, failure: "" };
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;
const tick = () => new Promise((r) => setTimeout(r));

test("putting a card aside is asked in two steps, with an optional reason, and cancelling forgets it", async () => {
  const { find, set, emitted } = await mount(Pause, props);
  assert.equal(button(find, "card-pause-confirm"), null);
  button(find, "card-pause")!.click();
  await set({});
  const why = () => find("[data-test=card-pause-reason]") as HTMLInputElement;
  why().value = "trop tôt";
  why().dispatchEvent(new Event("input"));
  await tick();
  button(find, "card-pause-cancel")!.click();
  await set({});
  assert.deepEqual(emitted.pause ?? [], []);
  button(find, "card-pause")!.click();
  await set({});
  assert.equal(why().value, "", "forgotten");
  why().value = "le temps de réfléchir";
  why().dispatchEvent(new Event("input"));
  await tick();
  button(find, "card-pause-confirm")!.click();
  assert.deepEqual(emitted.pause, [["le temps de réfléchir"]]);
  await set({});
  assert.ok(button(find, "card-pause"), "back to the button once sent");
});

test("a frozen card says « Gelée », since when and why on hover, and offers to unfreeze, nothing else", async () => {
  const { find, set, emitted } = await mount(Pause, { ...props, paused: true, reason: "plus tard", since: "il y a 2 h" });
  assert.equal(find("[data-test=card-paused]")!.textContent!.trim(), "Gelée");
  assert.equal(find("[data-test=card-paused]")!.getAttribute("title"), "depuis il y a 2 h · plus tard");
  assert.equal(button(find, "card-pause"), null);
  button(find, "card-resume")!.click();
  assert.deepEqual(emitted.resume, [[]]);
  await set({ failure: "carte 1 archivée" });
  assert.match(find("[data-test=card-pause-failure]")!.textContent!, /archivée/);
});

test("the pause button says « Geler » in a word the header can drop when it is narrow, and its name stays", async () => {
  const { find } = await mount(Pause, props);
  const pause = button(find, "card-pause")!;
  assert.equal(pause.getAttribute("aria-label"), "Geler la carte");
  assert.equal(pause.querySelector(".card-head__label")!.textContent, "Geler");
});

test("a frozen card with no reason says only since when", async () => {
  const { find } = await mount(Pause, { ...props, paused: true, since: "il y a 2 h" });
  assert.equal(find("[data-test=card-paused]")!.getAttribute("title"), "depuis il y a 2 h");
});
