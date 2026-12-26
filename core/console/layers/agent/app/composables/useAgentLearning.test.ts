import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, ledOnceGone, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useAgentLearning } from "./useAgentLearning.ts";

startEach(import.meta.url);

test("344:C3 a learning requested sends the Director's choice, closes the dialog, empties it and leads to what it opened", async () => {
  gateway.on("POST /api/agents/lead/learn", () => ({ id: 12, learns: "lead", learns_name: "Ravel" }));
  const { result, unmount } = await mountComposable(() => useAgentLearning(ref("lead")));
  result.open.value = true;
  result.form.value = { among: "last", last: 3 };
  assert.equal(await result.submit(), true);
  assert.deepEqual(gateway.to("POST /api/agents/lead/learn")[0]?.body, { among: "last", last: 3 });
  assert.equal(result.open.value, false);
  assert.deepEqual(result.form.value, { among: "version", last: 5 });
  assert.deepEqual(nuxt.navigations.map(String).map((to) => to.replace(/^.*\/12/, "")), ["?vue=echange"]);
  result.form.value = { among: "all", last: 3 };
  await result.submit();
  assert.deepEqual(gateway.to("POST /api/agents/lead/learn")[1]?.body, { among: "all" });
  await unmount();
});

test("who left while the learning was asked stays where they went", async () => {
  const { result, unmount } = await mountComposable(() => useAgentLearning(ref("lead")));
  assert.deepEqual(await ledOnceGone("POST /api/agents/lead/learn", { id: 12, learns: "lead", learns_name: "Ravel" }, result.submit), []);
  await unmount();
});

test("a learning the brick refuses keeps the dialog open, which says why, and leads nowhere", async () => {
  gateway.on("POST /api/agents/lead/learn", () => { throw gateway.failure(409, "un apprentissage de cet agent est ouvert : le suivi 4"); });
  const { result, unmount } = await mountComposable(() => useAgentLearning(ref("lead")));
  result.open.value = true;
  assert.equal(await result.submit(), false);
  assert.match(result.failure.value, /ouvert/);
  assert.equal(result.open.value, true);
  assert.deepEqual(nuxt.navigations, []);
  await unmount();
});
