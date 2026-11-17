import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Extensions from "./Extensions.vue";

const extensions = [
  { name: "voice", state: "loaded", why: "" },
  { name: "schedule", state: "failed", why: "module « debussy_schedule » introuvable" },
  { name: "vpn", state: "off", why: "" },
];
const props = { extensions, talking: undefined, busy: false, failure: "", modelValue: "" };

test("each declared extension is a card: its state in words, and the cause of a fault or of an extension turned off", async () => {
  const { find, findAll } = await mount(Extensions, props);
  assert.equal(findAll("[data-test^=extension-][data-state]").length, 3);
  assert.equal(find("[data-test=extension-voice-state]")!.textContent, "chargée");
  assert.equal(find("[data-test=extension-voice-why]"), null);
  assert.equal(find("[data-test=extension-schedule-state]")!.textContent, "en faute");
  assert.match(find("[data-test=extension-schedule-why]")!.textContent!, /debussy_schedule/);
  assert.match(find("[data-test=extension-vpn-why]")!.textContent!, /enabled = false/);
  assert.equal(find("[data-test=extension-ask]"), null);   // no composer until one is asked for
});

test("« Discuter » asks for a conversation on that extension; the general entry for none in particular", async () => {
  const { find, emitted } = await mount(Extensions, props);
  (find("[data-test=extension-schedule-talk]") as HTMLElement).click();
  (find("[data-test=extensions-general-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["schedule"], [null]]);
});

test("the composer opens under the extension chosen, with suggestions that fill it; « Fermer » closes it", async () => {
  const { find, findAll, emitted, set } = await mount(Extensions, { ...props, talking: "voice" });
  assert.ok(find("[data-test=extension-voice] [data-test=extension-ask]"));
  assert.equal(findAll("[data-test=extension-ask]").length, 1);
  assert.deepEqual(findAll("[data-test=extension-suggestion]").map((b) => b.textContent!.trim()), ["Éteins-la", "Que fait-elle ?"]);
  (find("[data-test=extension-close]") as HTMLElement).click();
  assert.equal(emitted.close!.length, 1);
  await set({ talking: null });   // in general: the composer is the general entry's
  assert.ok(find("[data-test=extensions-general] [data-test=extension-ask]"));
  assert.equal(find("[data-test=extension-voice] [data-test=extension-ask]"), null);
});

test("an instance without extension says so, and still talks of them", async () => {
  const { find } = await mount(Extensions, { ...props, extensions: [] });
  assert.match(find("[data-test=extensions-none]")!.textContent!, /aucune extension/);
  assert.ok(find("[data-test=extensions-general-talk]"));
});
