import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Pause from "./Pause.vue";

const props = { paused: false, reason: "", busy: false, failure: "" };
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

test("a paused card says « En pause », its reason on hover, and offers to resume, nothing else", async () => {
  const { find, set, emitted } = await mount(Pause, { ...props, paused: true, reason: "plus tard" });
  assert.equal(find("[data-test=card-paused]")!.textContent!.trim(), "En pause");
  assert.equal(find("[data-test=card-paused]")!.getAttribute("title"), "plus tard");
  assert.equal(button(find, "card-pause"), null);
  button(find, "card-resume")!.click();
  assert.deepEqual(emitted.resume, [[]]);
  await set({ failure: "carte 1 archivée" });
  assert.match(find("[data-test=card-pause-failure]")!.textContent!, /archivée/);
});

test("the pause button says « Pause » in a word the header can drop when it is narrow, and its name stays", async () => {
  const { find } = await mount(Pause, props);
  const pause = button(find, "card-pause")!;
  assert.equal(pause.getAttribute("aria-label"), "Mettre en pause");
  assert.equal(pause.querySelector(".card-head__label")!.textContent, "Pause");
});
