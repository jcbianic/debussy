import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../../core/console/test/mount.ts";
import DictationButton from "./DictationButton.vue";

const place = { top: "10px", left: "20px" };
const props = (state: string, message = "") => ({ state, message, place });

test("a field takes a microphone that asks to dictate", async () => {
  const { find, emitted } = await mount(DictationButton, props("ready"));
  const mic = find("[data-test=voice-mic]") as HTMLButtonElement;
  assert.equal(mic.getAttribute("aria-label"), "Dicter");
  mic.click();
  assert.deepEqual(emitted.toggle, [[]]);
  assert.equal(find("[data-test=voice-note]"), null);
});

test("listening is said and the same button stops it; transcribing says so and cannot be pressed", async () => {
  const { find, set } = await mount(DictationButton, props("listening"));
  assert.equal((find("[data-test=voice-mic]") as HTMLElement).getAttribute("aria-label"), "Arrêter la dictée");
  assert.match(find("[data-test=voice-note]")!.textContent!, /J'écoute/);
  await set({ state: "transcribing" });
  assert.equal((find("[data-test=voice-mic]") as HTMLButtonElement).disabled, true);
  assert.match(find("[data-test=voice-note]")!.textContent!, /Transcription/);
});

test("a missing engine says so and has no microphone; a missing model offers its download", async () => {
  const { find, set, emitted } = await mount(DictationButton, props("no-engine"));
  assert.equal(find("[data-test=voice-mic]"), null);
  assert.match(find("[data-test=voice-note]")!.textContent!, /moteur de reconnaissance/);
  assert.equal(find("[data-test=voice-download]"), null);
  await set({ state: "no-model" });
  assert.equal(find("[data-test=voice-mic]"), null);
  (find("[data-test=voice-download]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.download, [[]]);
});

test("a refusal says the server's words, and the microphone stays to try again", async () => {
  const { find, set } = await mount(DictationButton, props("busy", "une transcription est déjà en cours"));
  assert.equal(find("[data-test=voice-note]")!.textContent!.trim(), "une transcription est déjà en cours");
  assert.notEqual(find("[data-test=voice-mic]"), null);
  await set({ state: "denied", message: "" });
  assert.match(find("[data-test=voice-note]")!.textContent!, /Micro refusé/);
});

test("nothing is drawn when the layer is off, not read yet, or no field is active", async () => {
  for (const state of ["off", "unknown"]) assert.equal((await mount(DictationButton, props(state))).find("[data-test=voice]"), null);
  assert.equal((await mount(DictationButton, { state: "ready", message: "" })).find("[data-test=voice]"), null);
});
