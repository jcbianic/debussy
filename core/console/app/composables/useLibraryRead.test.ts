import { test } from "node:test";
import assert from "node:assert/strict";
import { libraryHeld, useLibraryRead } from "./useLibraryRead.ts";
import { gateway, nuxt, mountComposable, settle, shallowRef, startEach } from "../../test/composable.ts";

startEach(import.meta.url);

/** The layout's reads of two lists, `asked` in the order they are, on a view whose meta names `drawn`. */
const layout = (on: () => boolean, asked: string[]) => ["avatars", "skills"].map((key) => useLibraryRead({ key, fetch: async () => { asked.push(key); return key; } }, on));
const view = (...drawn: string[]) => { nuxt.route.meta = { reads: () => drawn.map((key) => ({ key })) }; };

test("the server reads the list the view draws, which its meta names; the browser the others, which its tabs count", async () => {
  view("skills");
  const { result, unmount } = await mountComposable(() => layout(() => true, []));
  assert.deepEqual([nuxt.options.get("skills")?.server, nuxt.options.get("avatars")?.server], [true, false]);
  assert.deepEqual(result.map((list) => list.data.value), ["avatars", "skills"]);
  await unmount();
  nuxt.route.meta = {};
  const other = await mountComposable(() => layout(() => true, []));
  assert.equal(nuxt.options.get("skills")?.server, false, "a view that names none is drawn without");
  await other.unmount();
});

test("the lists are read once on each arrival, the view's own first, and never when the route moves from one view to another", async () => {
  const on = shallowRef(false), asked: string[] = [];
  const { unmount } = await mountComposable(() => layout(() => on.value, asked));
  assert.deepEqual(asked, [], "elsewhere in the console, nothing is read");
  view("skills");
  on.value = true;
  await settle();
  assert.deepEqual(asked, ["skills", "avatars"]);
  view("avatars");
  await settle();
  assert.equal(asked.length, 2);
  on.value = false;
  await settle();
  on.value = true;
  await settle();
  assert.deepEqual(asked.slice(2), ["avatars", "skills"]);
  await unmount();
});

test("what a layer holds is read again together, and says why the first of its lists that does not read was refused", async () => {
  const asked: string[] = [];
  let refuses = true;
  const { result, unmount } = await mountComposable(() => libraryHeld(["avatars", "skills"].map((key) => useLibraryRead({ key, fetch: async () => {
    asked.push(key);
    if (refuses && key === "skills") throw gateway.failure(422, "library.toml ne se lit pas");
    return key;
  } }, () => true))));
  await settle();
  assert.equal((result.refused.value as { data: { detail: string } }).data.detail, "library.toml ne se lit pas");
  refuses = false;
  await result.refresh();
  assert.deepEqual([asked.length, result.refused.value], [4, undefined]);
  await unmount();
});
