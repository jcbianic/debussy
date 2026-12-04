import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { useSessionChoice } from "./useSessionChoice.ts";

startEach(import.meta.url);

const talk = (name: string, archived = false) => ({ name, archived, current: `s-${name}` });
const list = () => [talk("new"), talk("old"), talk("gone", true)];

test("346:C7 without a default, the newest conversation not archived is shown", async () => {
  const { result, unmount } = await mountComposable(() => useSessionChoice(() => [talk("gone", true), ...list()]));
  assert.equal(result.selected.value, "new");
  assert.equal(result.session.value, "s-new");
  assert.deepEqual(result.target.value, {});
  await unmount();
});

test("346:C7 a given default is shown, and a pick aims at the conversation", async () => {
  const { result, unmount } = await mountComposable(() => useSessionChoice(list, () => talk("old")));
  assert.equal(result.selected.value, "old");
  result.pick("new");
  assert.equal(result.selected.value, "new");
  assert.equal(result.session.value, "s-new");
  assert.deepEqual(result.target.value, { conversation: "new" });
  await unmount();
});

test("346:C7 begin aims at a new conversation and shows no session", async () => {
  const { result, unmount } = await mountComposable(() => useSessionChoice(list));
  result.begin();
  assert.equal(result.fresh.value, true);
  assert.equal(result.session.value, null);
  assert.equal(result.selected.value, "");
  assert.deepEqual(result.target.value, { new: true });
  await unmount();
});

test("346:C7 born shows the conversation just born and leaves fresh", async () => {
  const { result, unmount } = await mountComposable(() => useSessionChoice(list));
  result.pick("old");
  result.begin();
  result.born();
  assert.equal(result.fresh.value, false);
  assert.equal(result.selected.value, "new");
  result.pick("old");
  result.born();   // nothing begun: left alone
  assert.equal(result.selected.value, "old");
  await unmount();
});

test("346:C7 reset goes back to the default", async () => {
  const { result, unmount } = await mountComposable(() => useSessionChoice(list));
  result.pick("old");
  result.reset();
  assert.equal(result.selected.value, "new");
  result.begin();
  result.reset();
  assert.equal(result.fresh.value, false);
  await unmount();
});
