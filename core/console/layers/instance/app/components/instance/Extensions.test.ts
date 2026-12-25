import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Extensions from "./Extensions.vue";

const extensions = [
  { name: "demo-ext", state: "loaded", why: "" },
  { name: "demo-late", state: "failed", why: "module « debussy_demo_late » introuvable" },
  { name: "demo-off", state: "off", why: "" },
];
const props = { extensions, talking: undefined, busy: false, failure: "", modelValue: "", files: [] };

test("each declared extension is a card: its state in words, and the cause of a fault or of an extension turned off", async () => {
  const { find, findAll } = await mount(Extensions, props);
  assert.equal(findAll("[data-test^=extension-][data-state]").length, 3);
  assert.equal(find("[data-test=extension-demo-ext-state]")!.textContent, "chargée");
  assert.equal(find("[data-test=extension-demo-ext-why]"), null);
  assert.equal(find("[data-test=extension-demo-late-state]")!.textContent, "en faute");
  assert.match(find("[data-test=extension-demo-late-why]")!.textContent!, /debussy_demo_late/);
  assert.match(find("[data-test=extension-demo-off-why]")!.textContent!, /enabled = false/);
  assert.equal(find("[data-test=extension-ask]"), null);
});

test("« Discuter » asks for a conversation on that extension; the general entry for none in particular", async () => {
  const { find, emitted } = await mount(Extensions, props);
  (find("[data-test=extension-demo-late-talk]") as HTMLElement).click();
  (find("[data-test=extensions-general-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["demo-late"], [null]]);
});

test("the composer opens under the extension chosen, with suggestions that fill it; « Fermer » closes it", async () => {
  const { find, findAll, emitted, set } = await mount(Extensions, { ...props, talking: "demo-ext" });
  assert.ok(find("[data-test=extension-demo-ext] [data-test=extension-ask]"));
  assert.equal(findAll("[data-test=extension-ask]").length, 1);
  assert.deepEqual(findAll("[data-test=extension-suggestion]").map((b) => b.textContent!.trim()), ["Éteins-la", "Que fait-elle ?"]);
  (find("[data-test=extension-close]") as HTMLElement).click();
  assert.equal(emitted.close!.length, 1);
  await set({ talking: null });
  assert.ok(find("[data-test=extensions-general] [data-test=extension-ask]"));
  assert.equal(find("[data-test=extension-demo-ext] [data-test=extension-ask]"), null);
});

test("an instance without extension says so, and still talks of them", async () => {
  const { find } = await mount(Extensions, { ...props, extensions: [] });
  assert.match(find("[data-test=extensions-none]")!.textContent!, /aucune extension/);
  assert.ok(find("[data-test=extensions-general-talk]"));
});

test("« Réglages » leads to the address an extension declares for them, and appears nowhere else", async () => {
  const { find, findAll } = await mount(Extensions, { ...props, settings: { "demo-ext": "/demo#reglages" } });
  const link = find("[data-test=extension-demo-ext-settings]") as HTMLAnchorElement;
  assert.equal(link.getAttribute("href"), "/demo#reglages");
  assert.match(link.textContent!, /Réglages/);
  assert.equal(findAll("[data-test$=-settings]").length, 1);
});

test("the extensions are not read yet: not said to be none", async () => {
  const { find } = await mount(Extensions, { ...props, extensions: undefined });
  assert.equal(find("[data-test=extensions-none]")!.textContent, "…");
});
