import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import PersonaFace from "./PersonaFace.vue";

const ravel = { id: "lead", name: "Ravel", has_face: true, function: "handler" };

test("510:C6 a face is its image, its initial without one, and the image is removed from the DOM when it fails", async () => {
  const img = await mount(PersonaFace, { persona: ravel });
  assert.equal(img.find("img.persona__face")?.getAttribute("src"), "/api/agents/lead/face");
  const none = await mount(PersonaFace, { persona: { ...ravel, has_face: false } });
  assert.equal(none.find("img") === null, true);
  assert.equal(none.find("span.persona__face.persona__initial")?.textContent?.trim(), "R");
  img.find("img")?.dispatchEvent(new Event("error"));
  await img.set({});
  assert.equal(img.find("img") === null, true);
  assert.equal(img.find(".persona__initial")?.textContent?.trim(), "R");
});

test("an image that failed before the mount is an error too: decode() rejects", async () => {
  const create = document.createElement.bind(document);
  document.createElement = ((tag: string, ...rest: never[]) => {
    const el = create(tag, ...rest);
    if (tag === "img") {
      Object.defineProperty(el, "complete", { value: true });
      Object.defineProperty(el, "decode", { value: () => Promise.reject(new Error("broken")) });
    }
    return el;
  }) as typeof document.createElement;
  try {
    const { find, set } = await mount(PersonaFace, { persona: ravel });
    await new Promise((r) => setTimeout(r, 5));
    await set({});
    assert.equal(find("img") === null, true);
    assert.equal(find(".persona__initial")?.textContent?.trim(), "R");
  } finally {
    document.createElement = create;
  }
});

test("voice wins over persona, and size is the class --{size}, l by default", async () => {
  const { find, set } = await mount(PersonaFace, { persona: ravel, voice: { name: "Directeur", face: "/api/director/avatar" } });
  assert.equal(find("img")?.getAttribute("src"), "/api/director/avatar");
  assert.equal(find(".persona__face--l") !== null, true);
  await set({ size: "xs" });
  assert.equal(find("img.persona__face--xs") !== null, true);
  const bare = await mount(PersonaFace, { voice: { name: "Élodie", face: null }, size: "m" });
  assert.equal(bare.find("span.persona__face--m")?.textContent?.trim(), "É");
});

test("without a persona nor a voice, the provider's logo is drawn, its initial only if the logo does not load", async () => {
  const { find, set } = await mount(PersonaFace, { persona: null });
  assert.equal(find("img.persona__logo")?.getAttribute("src"), "/providers/claude.svg");
  find("img")?.dispatchEvent(new Event("error"));
  await set({});
  assert.equal(find("img") === null, true);
  assert.equal(find(".persona__initial")?.textContent?.trim(), "C");
});
