import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import PersonaFace from "./PersonaFace.vue";

const ravel = { id: "lead", name: "Ravel", has_face: true, function: "orchestrator" };

test("a face is its image; small is the pill's size", async () => {
  const { find, set } = await mount(PersonaFace, { persona: ravel });
  assert.equal(find("img.persona__face")?.getAttribute("src"), "/api/agents/lead/face");
  assert.equal(find(".persona__face--s"), null);
  await set({ small: true });
  assert.notEqual(find("img.persona__face--s"), null);
});

test("without a face, or when its image does not load, the initial stands in", async () => {
  const none = await mount(PersonaFace, { persona: { ...ravel, has_face: false } });
  assert.equal(none.find("img"), null);
  assert.equal(none.find(".persona__initial")?.textContent?.trim(), "R");
  const broken = await mount(PersonaFace, { persona: ravel });
  broken.find("img")?.dispatchEvent(new Event("error"));
  await broken.set({});
  assert.equal(broken.find(".persona__initial")?.textContent?.trim(), "R");
});

test("without a persona, the provider's logo is drawn, its initial only if the logo does not load", async () => {
  const { find, set } = await mount(PersonaFace, { persona: null });
  assert.equal(find("img.persona__logo")?.getAttribute("src"), "/providers/claude.svg");
  find("img")?.dispatchEvent(new Event("error"));
  await set({});
  assert.equal(find("img"), null);
  assert.equal(find(".persona__initial")?.textContent?.trim(), "C");
});
