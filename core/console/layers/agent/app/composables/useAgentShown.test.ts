import { test } from "node:test";
import assert from "node:assert/strict";
import { nuxt, mountComposable, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import { useAgentShown } from "./useAgentShown.ts";

startEach(import.meta.url);

test("what a tab shows is read once it is shown, by the server when the address opens it; an answer that says the same draws nothing again", async () => {
  const shown = shallowRef(false), of = shallowRef("ravel"), asked: string[] = [];
  const { result, unmount } = await mountComposable(() => useAgentShown(() => shown.value, () => ({ key: `skills-${of.value}`, fetch: async () => { asked.push(of.value); return { skills: ["tdd"] }; } })));
  assert.deepEqual([asked, result.data.value, nuxt.options.get("skills-ravel")?.server], [[], null, false]);
  shown.value = true;
  await settle();
  const drawn = result.data.value;
  assert.deepEqual([asked, drawn], [["ravel"], { skills: ["tdd"] }]);
  of.value = "satie";
  await settle();
  assert.deepEqual(asked, ["ravel", "satie"]);
  assert.equal(result.data.value, drawn);
  shown.value = false;
  await settle();
  assert.deepEqual([asked.length, result.data.value], [2, drawn], "a tab left keeps what it showed, and asks nothing");
  await unmount();
  const open = await mountComposable(() => useAgentShown(() => true, () => ({ key: "documents-ravel", fetch: async () => [] })));
  assert.equal(nuxt.options.get("documents-ravel")?.server, true);
  await open.unmount();
});
