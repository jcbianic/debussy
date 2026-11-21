import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Pause from "./Pause.vue";

const button = (find: (s: string) => Element | null) => find("[data-test=queue-pause]") as HTMLButtonElement;

test("a running line offers to be paused, with no confirmation", async () => {
  const { find, emitted } = await mount(Pause, { pausedAt: null, busy: false });
  assert.match(button(find).textContent ?? "", /Mettre la file en pause/);
  button(find).click();
  assert.deepEqual(emitted.pause, [[]]);
  assert.equal(emitted.resume, undefined);
});

test("a paused line offers to be started again", async () => {
  const { find, emitted } = await mount(Pause, { pausedAt: "2026-11-21T10:00:00Z", busy: false });
  assert.match(button(find).textContent ?? "", /Relancer la file/);
  button(find).click();
  assert.deepEqual(emitted.resume, [[]]);
  assert.equal(emitted.pause, undefined);
});

test("while the gateway answers, the switch cannot be pressed twice", async () => {
  const { find, emitted } = await mount(Pause, { pausedAt: null, busy: true });
  button(find).click();
  assert.equal(emitted.pause, undefined);
});
