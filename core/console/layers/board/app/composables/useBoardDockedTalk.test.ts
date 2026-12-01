import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useBoardDockedTalk } from "./useBoardDockedTalk.ts";

startEach(import.meta.url);
const state = <T>(key: string, fallback: T) => {
  if (!nuxt.states.has(key)) nuxt.states.set(key, ref(fallback) as never);
  return nuxt.states.get(key) as unknown as { value: T };
};

test("the conversation open on a wide screen is docked: the rail folds into its gutter and the navigation into its icons, for the page's room alone", async () => {
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useBoardDockedTalk(open));
  const [aside, sidebar] = [state("aside-squeezed", false), state("sidebar-squeezed", false)];
  assert.equal(result.docked.value, false);
  open.value = true;
  await Promise.resolve();
  assert.deepEqual([result.docked.value, aside.value, sidebar.value], [true, true, true]);
  open.value = false;
  await Promise.resolve();
  assert.deepEqual([result.docked.value, aside.value, sidebar.value], [false, false, false]);
  await unmount();
});

test("what the page had folded for its room stays folded once the conversation closes; the preference of the rail is never written", async () => {
  const [aside, sidebar, folded] = [state("aside-squeezed", true), state("sidebar-squeezed", false), state("aside-folded", false)];
  const open = ref(true);
  const { unmount } = await mountComposable(() => useBoardDockedTalk(open));
  await Promise.resolve();
  open.value = false;
  await Promise.resolve();
  assert.deepEqual([aside.value, sidebar.value, folded.value], [true, false, false]);
  await unmount();
});

test("under 1100 px it is the panel as before: never docked, nothing folded", async () => {
  state("aside-narrow", true).value = true;
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardDockedTalk(open));
  await Promise.resolve();
  assert.deepEqual([result.docked.value, state("aside-squeezed", false).value], [false, false]);
  await unmount();
});

test("closing the page gives the room back", async () => {
  const open = ref(true);
  const { unmount } = await mountComposable(() => useBoardDockedTalk(open));
  await Promise.resolve();
  assert.equal(state("sidebar-squeezed", false).value, true);
  await unmount();
  assert.equal(state("sidebar-squeezed", false).value, false);
});
