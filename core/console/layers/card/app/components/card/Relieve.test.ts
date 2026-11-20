import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Relieve from "./Relieve.vue";

const props = { busy: false, failure: "" };
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;
const tick = () => new Promise((r) => setTimeout(r));

test("relieving the orchestrator is asked in two steps, with its reason, and cancelling forgets it", async () => {
  const { find, set, emitted } = await mount(Relieve, props);
  assert.equal(button(find, "card-relieve-confirm"), null);
  button(find, "card-relieve")!.click();
  await set({});
  const why = () => find("[data-test=card-relieve-reason]") as HTMLInputElement;
  why().value = "nouvelle version de l'agent";
  why().dispatchEvent(new Event("input"));
  await tick();
  button(find, "card-relieve-cancel")!.click();
  await set({});
  assert.deepEqual(emitted.relieve ?? [], []);
  button(find, "card-relieve")!.click();
  await set({});
  assert.equal(why().value, "", "forgotten");
  assert.ok(button(find, "card-relieve-confirm")!.disabled, "a reason is asked: none, no relief");
  why().value = "nouvelle version de l'agent";
  why().dispatchEvent(new Event("input"));
  await tick();
  button(find, "card-relieve-confirm")!.click();
  assert.deepEqual(emitted.relieve, [["nouvelle version de l'agent"]]);
  await set({});
  assert.ok(button(find, "card-relieve"), "back to the button once sent");
});

test("a refusal is shown with its why", async () => {
  const { find } = await mount(Relieve, { ...props, failure: "son orchestrateur travaille" });
  assert.match(find("[data-test=card-relieve-failure]")!.textContent!, /travaille/);
});
