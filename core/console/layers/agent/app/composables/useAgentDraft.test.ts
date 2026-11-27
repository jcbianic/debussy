import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentDraft } from "./useAgentDraft.ts";

startEach(import.meta.url);

test("a draft begins from a text, is changed once it differs from it, and is dropped whole", async () => {
  const { result, unmount } = await mountComposable(() => useAgentDraft());
  assert.deepEqual([result.editing.value, result.dirty.value], [false, false]);
  result.begin("Tu mènes.");
  assert.deepEqual([result.editing.value, result.draft.value, result.dirty.value], [true, "Tu mènes.", false]);
  result.draft.value = "Tu tranches.";
  assert.equal(result.dirty.value, true);
  result.draft.value = "Tu mènes.";
  assert.equal(result.dirty.value, false);   // written back as it was: nothing to lose
  result.draft.value = "x";
  result.stop();
  assert.deepEqual([result.editing.value, result.draft.value, result.dirty.value], [false, "", false]);
  await unmount();
});
