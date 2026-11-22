import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AvatarView } from "../../utils/library.ts";
import LibraryAvatars from "./LibraryAvatars.vue";

const avatars = [
  { name: "bach.png", source: "acme/s", state: "pulled", version: "abc1234", update: "" },
  { name: "liszt.jpg", source: "acme/s", state: "offered", version: "", update: "" },
  { name: "chopin.png", source: "acme/s", state: "pulled", version: "abc1234", update: "def5678" },
] as AvatarView[];

test("each avatar is shown by its image, the instance's when pulled and the source's while offered, with its state and its source", async () => {
  const { findAll } = await mount(LibraryAvatars, { avatars });
  const [bach, liszt, chopin] = findAll("[data-test=library-avatar]");
  assert.equal(bach!.querySelector("img")!.getAttribute("src"), "/api/avatars/bach.png");
  assert.equal(liszt!.querySelector("img")!.getAttribute("src"), "/api/avatars/liszt.jpg/upstream");
  assert.match(bach!.textContent!, /bach\.png[\s\S]*Tiré[\s\S]*acme\/s/);
  assert.match(liszt!.textContent!, /liszt\.jpg[\s\S]*À tirer[\s\S]*acme\/s/);
  assert.ok(chopin!.querySelector("[data-test=library-avatar-update]"), "a changed image says so, the choice being in the updates");
  assert.equal(bach!.querySelector("[data-test=library-avatar-update]"), null);
});

test("only an offered avatar is pulled, from here, by its name", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars });
  assert.equal(findAll("[data-test=library-avatar-pull]").length, 1);
  (findAll("[data-test=library-avatar-pull]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.pull, [["liszt.jpg"]]);
});

test("no avatar says how to get some", async () => {
  const { find } = await mount(LibraryAvatars, { avatars: [] });
  assert.match(find("[data-test=library-avatars]")!.textContent!, /Aucun avatar/);
});
