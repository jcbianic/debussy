import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useInstanceDraft } from "./useInstanceDraft.ts";

startEach(import.meta.url);

const waiting = (o: Record<string, unknown> = {}) => ({ armed: true, subjects: [], count: 0, asked: false, outcome: null, ...o });
const open = () => mountComposable(() => useInstanceDraft());

test("331:C11 a draft with one write waiting is read, and its publication asked by a click", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["agent skill update kjm604"], count: 1 }));
  const { result, unmount } = await open();
  assert.equal(result.draft.value?.count, 1);

  gateway.on("POST /api/instance/draft/publish", waiting({ subjects: ["agent skill update kjm604"], count: 1, asked: true }));
  assert.equal(await result.publish(), true);
  assert.equal(result.draft.value?.asked, true, "what the ask answers is shown at once, before the next read");
  await unmount();
});

test("331:C11 the draft is read again and again, the moment the engine takes the ask included", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1, asked: true }));
  const { result, unmount } = await open();
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1, outcome: { state: "publishing" } }));
  await tick(2000);
  assert.equal(result.draft.value?.outcome?.state, "publishing");
  await unmount();
});

test("331:C11 a refused ask says why and keeps what was read", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1 }));
  gateway.on("POST /api/instance/draft/publish", () => { throw gateway.failure(409, "rien à publier", "NOTHING_TO_PUBLISH"); });
  const { result, unmount } = await open();
  assert.equal(await result.publish(), false);
  assert.ok(result.failure.value);
  assert.equal(result.draft.value?.count, 1);
  await unmount();
});
