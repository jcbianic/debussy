import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import Persona from "./Persona.vue";

const ravel = { id: "lead", name: "Ravel", has_face: true, function: "orchestrator" };
const body = { default: () => h("p", { "data-test": "said" }, "Voilà."), meta: () => h("span", { "data-test": "when" }, "14:31") };

test("an agent with a face is drawn by it, its name and function above what it says, beside its own slot", async () => {
  const { find } = await mount(Persona, { persona: ravel }, body);
  assert.equal(find("img.persona__face")?.getAttribute("src"), "/api/agents/lead/face");
  assert.match(find(".persona__head")?.textContent ?? "", /Ravel\s*·\s*orchestrator.*14:31/);
  assert.equal(find(".persona__body [data-test=said]")?.textContent, "Voilà.");
});

test("without a face, or when its image does not load, the initial of its name stands in", async () => {
  const none = await mount(Persona, { persona: { ...ravel, has_face: false } }, body);
  assert.equal(none.find("img"), null);
  assert.equal(none.find(".persona__face")?.textContent?.trim(), "R");
  const broken = await mount(Persona, { persona: ravel }, body);
  broken.find("img")?.dispatchEvent(new Event("error"));
  await broken.set({});
  assert.equal(broken.find("img"), null);
  assert.equal(broken.find(".persona__face")?.textContent?.trim(), "R");
});

test("no function leaves no orphan separator", async () => {
  const { find } = await mount(Persona, { persona: { ...ravel, function: "" } }, body);
  assert.doesNotMatch(find(".persona__head")?.textContent ?? "", /·/);
  assert.match(find(".persona__head")?.textContent ?? "", /^\s*Ravel/);
});

test("nobody known is drawn as a generic agent", async () => {
  const { find } = await mount(Persona, { persona: null }, body);
  assert.match(find(".persona__head")?.textContent ?? "", /Agent/);
  assert.equal(find("img"), null);
  assert.equal(find(".persona__face")?.textContent?.trim(), "A");
  assert.equal(find(".persona__body [data-test=said]")?.textContent, "Voilà.");
});

test("a voice that is not an agent's (the Director's) is drawn by its image or initial, and the right side puts the face at the right", async () => {
  const { find, set } = await mount(Persona, { persona: null, voice: { name: "jc", face: "/api/director/avatar", function: "" }, side: "right" }, body);
  assert.equal(find(".persona")?.getAttribute("data-side"), "right");
  assert.equal(find("img.persona__face")?.getAttribute("src"), "/api/director/avatar");
  assert.match(find(".persona__head")?.textContent ?? "", /^\s*jc/);
  await set({ voice: { name: "jc", face: null, function: "" } });
  assert.equal(find("img"), null);
  assert.equal(find(".persona__face")?.textContent?.trim(), "J");
});
