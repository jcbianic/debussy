import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import AvatarChange from "./AvatarChange.vue";

const props = { name: "bach.png", version: "bbbbbbb", busy: false };

test("the instance's image and the library's are side by side, each said, read again with the version", async () => {
  const { findAll } = await mount(AvatarChange, props);
  assert.deepEqual(findAll("img").map((i) => i.getAttribute("src")), ["/api/avatars/bach.png?v=bbbbbbb", "/api/avatars/bach.png/upstream?v=bbbbbbb"]);
  assert.deepEqual(findAll("figcaption").map((c) => c.textContent), ["Dans l'instance", "Dans la source"]);
});

test("replace and keep are two acts the Director chooses between, nothing before", async () => {
  const { find, emitted } = await mount(AvatarChange, props);
  assert.equal(emitted.replace?.length, undefined);
  (find("[data-test=avatar-replace]") as HTMLButtonElement).click();
  (find("[data-test=avatar-keep]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.replace?.length, emitted.keep?.length], [1, 1]);
});

test("while an act goes both buttons wait", async () => {
  const { find } = await mount(AvatarChange, { ...props, busy: true });
  assert.equal((find("[data-test=avatar-replace]") as HTMLButtonElement).disabled, true);
  assert.equal((find("[data-test=avatar-keep]") as HTMLButtonElement).disabled, true);
});
