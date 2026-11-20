import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useCardLecture } from "./useCardLecture.ts";

startEach(import.meta.url);

test("the view and the centre are read from the address, and a centre that is not a name counts for none", async () => {
  nuxt.route.query = { vue: "echange", lecture: "relations", centre: "t3-42" };
  const { result, unmount } = await mountComposable(() => useCardLecture());
  assert.equal(result.lecture.value, "relations");
  assert.equal(result.centre.value, "t3-42");
  nuxt.route.query = { centre: ["a", "b"] };
  assert.equal(result.centre.value, "");
  nuxt.route.query = {};
  assert.equal(result.lecture.value, "chat");
  await unmount();
});

test("the centre is written in the address next to the rest of it, and removed when it is the orchestrator", async () => {
  nuxt.route.query = { vue: "echange", lecture: "relations" };
  const { result, unmount } = await mountComposable(() => useCardLecture());
  result.centre.value = "t3-42";
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "echange", lecture: "relations", centre: "t3-42" } });
  result.centre.value = "";
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "echange", lecture: "relations", centre: undefined } });
  await unmount();
});

test("leaving the Relations view drops the centre from the address; entering it leaves it", async () => {
  nuxt.route.query = { vue: "echange", lecture: "relations", centre: "t3-42" };
  const { result, unmount } = await mountComposable(() => useCardLecture());
  result.lecture.value = "tree";
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "echange", lecture: "tree", centre: undefined } });
  result.lecture.value = "relations";
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "echange", lecture: "relations", centre: "t3-42" } });
  await unmount();
});
