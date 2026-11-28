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
  assert.equal(bach!.querySelector(".library-avatar__source")!.getAttribute("title"), "Filtrer par acme/s", "the whole source is in the tooltip of its button");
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

test("the first level is one tile per collection: its name, its count and a preview of its first portraits; the loose ones follow as avatars under « Hors collection »", async () => {
  const { findAll, find } = await mount(LibraryAvatars, { avatars: grouped });
  const tiles = findAll("[data-test=library-collection]");
  assert.equal(tiles.length, 2);
  assert.match(tiles[0]!.querySelector("[data-test=library-collection-title]")!.textContent!, /musiciens/);
  assert.match(tiles[0]!.querySelector("[data-test=library-collection-count]")!.textContent!, /3 avatars/);
  assert.match(tiles[1]!.querySelector("[data-test=library-collection-count]")!.textContent!, /1 avatar\b(?!s)/);
  assert.deepEqual([...tiles[0]!.querySelectorAll("[data-test=library-collection-preview] img")].map((i) => i.getAttribute("src")), ["/api/avatars/bach.png", "/api/avatars/liszt.png/upstream", "/api/avatars/chopin.png/upstream"]);
  assert.match(find("[data-test=library-loose-title]")!.textContent!, /Hors collection/);
  assert.equal(findAll("[data-test=library-avatar]").length, 1, "only the loose one is an avatar tile at this level");
});

test("the preview holds the first four portraits at most", async () => {
  const many = Array.from({ length: 6 }, (_, n) => ({ name: `a${n}.png`, source: "s", state: "pulled", version: "v", update: "", collection: "c" })) as AvatarView[];
  const { findAll, find } = await mount(LibraryAvatars, { avatars: many });
  assert.equal(findAll("[data-test=library-collection-preview] img").length, 4);
  assert.match(find("[data-test=library-collection-count]")!.textContent!, /6 avatars/);
});

test("with no collection, the loose avatars have no title", async () => {
  const { find } = await mount(LibraryAvatars, { avatars });
  assert.equal(find("[data-test=library-loose-title]"), null);
});

test("a collection is pulled whole from its tile, the button counting what the instance lacks", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  const button = findAll("[data-test=library-collection-pull]")[0] as HTMLButtonElement;
  assert.match(button.textContent!, /Tirer la collection \(2\)/);
  button.click();
  assert.deepEqual(emitted["pull-collection"], [["musiciens"]]);
});

test("a collection already pulled disables its button and says why", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  const tile = findAll("[data-test=library-collection]")[1]!;
  const button = tile.querySelector("[data-test=library-collection-pull]") as HTMLButtonElement;
  assert.equal(button.disabled, true);
  assert.match(button.textContent!, /Tirer la collection \(0\)/);
  assert.match(tile.querySelector("[data-test=library-collection-why]")!.textContent!, /tous déjà tirés/);
  button.click();
  assert.equal(emitted["pull-collection"], undefined);
});

test("entering a collection lists its avatars, pulled one by one or whole, and the way back leads to the collections", async () => {
  const { findAll, find, emitted } = await mount(LibraryAvatars, { avatars: grouped });
  (findAll("[data-test=library-collection-enter]")[0] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(find("[data-test=library-collection]"), null);
  assert.match(find("[data-test=library-collection-open] [data-test=library-collection-title]")!.textContent!, /musiciens/);
  assert.equal(findAll("[data-test=library-avatar]").length, 3);
  assert.equal(find("[data-test=library-loose-title]"), null, "the loose ones are the first level's");
  assert.match(find("[data-test=library-collection-pull]")!.textContent!, /Tirer la collection \(2\)/);
  (findAll("[data-test=library-avatar-pull]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.pull, [["liszt.png"]]);
  (find("[data-test=library-collection-back]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(findAll("[data-test=library-collection]").length, 2);
  assert.equal(find("[data-test=library-collection-open]"), null);
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibraryAvatars, { avatars });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/s"]]);
});
