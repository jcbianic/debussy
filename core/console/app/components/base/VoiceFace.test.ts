import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import VoiceFace from "./VoiceFace.vue";

test("a voice with an image is drawn as that image, and the face is decorative", async () => {
  const { find } = await mount(VoiceFace, { voice: { name: "bob", face: "/api/director/avatar" } });
  assert.equal(find("img")!.getAttribute("src"), "/api/director/avatar");
  assert.equal(find("img")!.getAttribute("alt"), "");
});

test("a voice without an image is drawn as the initial of its name, in capital", async () => {
  const { find } = await mount(VoiceFace, { voice: { name: "alice", face: null } });
  assert.equal(find("img"), null);
  assert.equal(find(".voice__initial")!.textContent, "A");
});
