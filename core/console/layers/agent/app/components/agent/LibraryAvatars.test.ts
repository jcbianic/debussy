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
  assert.equal(bach!.querySelector(".library-avatar__source")!.getAttribute("title"), "acme/s", "the whole source is the tooltip of its line");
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

const grouped = [
  { name: "bach.png", source: "acme/s", state: "pulled", version: "abc1234", update: "", collection: "musiciens" },
  { name: "liszt.png", source: "acme/s", state: "offered", version: "", update: "", collection: "musiciens" },
  { name: "chopin.png", source: "acme/s", state: "offered", version: "", update: "", collection: "musiciens" },
  { name: "r2.png", source: "acme/s", state: "pulled", version: "abc1234", update: "", collection: "robots" },
  { name: "logo.png", source: "acme/s", state: "offered", version: "", update: "", collection: "" },
] as AvatarView[];

test("avatars are grouped by collection under a title, those of none last under « Hors collection »", async () => {
  const { findAll } = await mount(LibraryAvatars, { avatars: grouped });
  const groups = findAll("[data-test=library-collection]");
  assert.equal(groups.length, 3);
  assert.match(groups[0]!.querySelector("[data-test=library-collection-title]")!.textContent!, /musiciens/);
  assert.equal(groups[0]!.querySelectorAll("[data-test=library-avatar]").length, 3);
  assert.match(groups[1]!.querySelector("[data-test=library-collection-title]")!.textContent!, /robots/);
  assert.match(groups[2]!.querySelector("[data-test=library-collection-title]")!.textContent!, /Hors collection/);
  assert.equal(groups[2]!.querySelector("[data-test=library-collection-pull]"), null, "no collection to pull outside any");
});

test("a collection is pulled whole by its name, the button counting what the instance lacks", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  const button = findAll("[data-test=library-collection-pull]")[0] as HTMLButtonElement;
  assert.match(button.textContent!, /Tirer la collection \(2\)/);
  button.click();
  assert.deepEqual(emitted["pull-collection"], [["musiciens"]]);
});

test("a collection already pulled disables its button and says why", async () => {
  const { findAll, find, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  const button = findAll("[data-test=library-collection-pull]")[1] as HTMLButtonElement;
  assert.equal(button.disabled, true);
  assert.match(button.textContent!, /Tirer la collection \(0\)/);
  assert.match(findAll("[data-test=library-collection]")[1]!.querySelector("[data-test=library-collection-why]")!.textContent!, /tous déjà tirés/);
  button.click();
  assert.equal(emitted["pull-collection"], undefined);
  assert.equal(find("[data-test=library-collection-why]")!.closest("[data-test=library-collection]"), findAll("[data-test=library-collection]")[1]);
});
