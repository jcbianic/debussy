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
  assert.match(bach!.textContent!, /bach[\s\S]*tiré/);
  assert.doesNotMatch(bach!.textContent!, /\.png/, "a name has no extension");
  assert.match(liszt!.textContent!, /liszt/);
  assert.doesNotMatch(liszt!.textContent!, /À tirer/, "the button says it, not a pill");
  assert.equal(liszt!.querySelector("[data-test=library-avatar-name]")!.getAttribute("title"), "liszt.jpg · acme/s", "the whole name and its source are in the tooltip");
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

const grouped = [
  { name: "bach.png", source: "acme/s", state: "pulled", version: "abc1234", update: "", collection: "musiciens" },
  { name: "liszt.png", source: "acme/s", state: "offered", version: "", update: "", collection: "musiciens" },
  { name: "chopin.png", source: "acme/s", state: "offered", version: "", update: "", collection: "musiciens" },
  { name: "r2.png", source: "acme/s", state: "pulled", version: "abc1234", update: "", collection: "robots" },
  { name: "logo.png", source: "acme/s", state: "offered", version: "", update: "", collection: "" },
] as AvatarView[];

test("each collection is a group open on the spot: its name, its count and « Tirer la collection » in its title, its avatars under it; the loose ones are a group of their own", async () => {
  const { findAll } = await mount(LibraryAvatars, { avatars: grouped });
  const groups = findAll("[data-test=library-group]");
  assert.equal(groups.length, 3);
  assert.match(groups[0]!.textContent!, /musiciens[\s\S]*3 avatars/);
  assert.ok(groups[0]!.querySelector(".fold__bar [data-test=library-collection-pull]"), "the button is in the title's bar");
  assert.equal(groups[0]!.querySelectorAll("[data-test=library-avatar]").length, 3, "open without a click");
  assert.equal(groups[1]!.querySelectorAll("[data-test=library-avatar]").length, 1);
  assert.match(groups[2]!.textContent!, /Hors collection/);
  assert.equal(groups[2]!.querySelector("[data-test=library-collection-pull]"), null, "the loose ones are no collection");
});

test("with no collection, the loose avatars have no title and no group head", async () => {
  const { find } = await mount(LibraryAvatars, { avatars });
  assert.equal(find("[data-test=library-group]"), null);
  assert.equal(find("[data-test=library-loose]")!.querySelectorAll("[data-test=library-avatar]").length, 3);
});

test("a collection is pulled whole from its title, the button counting what the instance lacks", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  const button = findAll("[data-test=library-collection-pull]")[0] as HTMLButtonElement;
  assert.match(button.textContent!, /Tirer la collection \(2\)/);
  button.click();
  assert.deepEqual(emitted["pull-collection"], [["musiciens"]]);
});

test("the collection's count is that of the whole collection, the filter showing only some of its avatars", async () => {
  const { findAll } = await mount(LibraryAvatars, { avatars: grouped.slice(0, 1), whole: grouped });
  const group = findAll("[data-test=library-group]")[0]!;
  assert.match(group.textContent!, /3 avatars/);
  assert.match(group.querySelector("[data-test=library-collection-pull]")!.textContent!, /\(2\)/);
});

test("a collection already pulled disables its button", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  const button = findAll("[data-test=library-group]")[1]!.querySelector("[data-test=library-collection-pull]") as HTMLButtonElement;
  assert.equal(button.disabled, true);
  assert.match(button.textContent!, /Tirer la collection \(0\)/);
  button.click();
  assert.equal(emitted["pull-collection"], undefined);
});

test("an avatar of a collection is pulled one by one, by its name", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  (findAll("[data-test=library-avatar-pull]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.pull, [["liszt.png"]]);
});

test("a tile has no source button: the source is in the tooltip and the Library's bar filters by it", async () => {
  const { findAll } = await mount(LibraryAvatars, { avatars });
  assert.equal(findAll("[data-test=library-by]").length, 0);
});

test("a tile's button is the last child of its tile, a pulled one holds its place with a mark", async () => {
  const { findAll } = await mount(LibraryAvatars, { avatars });
  const [bach, liszt] = findAll("[data-test=library-avatar]");
  assert.ok(liszt!.lastElementChild!.matches("[data-test=library-avatar-pull]"));
  assert.ok(bach!.lastElementChild!.matches("[data-test=library-avatar-state]"));
});
