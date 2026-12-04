import { test } from "node:test";
import assert from "node:assert/strict";
import { shallowRef } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useBoardTuning } from "./useBoardTuning.ts";

startEach(import.meta.url);

const AT = "GET /api/cards/tuning";
const TUNED = {
  harness: "claude", harness_from: "agent", model: "opus", model_from: "agent", effort: "high", effort_from: "agent", cleared: [], unheld: [],
  harnesses: [{ harness: "claude", name: "Claude Code", default: true, models: true, why: "" }, { harness: "vibe", name: "Mistral Vibe", default: false, models: false, why: "" }],
};

test("353:C1 the defaults are read once for the board and the type, and nothing is asked until something is chosen", async () => {
  gateway.on(AT, TUNED);
  const { result, unmount } = await mountComposable(() => useBoardTuning(shallowRef("impromptu"), shallowRef("")));
  await settle();
  assert.deepEqual(gateway.to(AT).map((c) => c.query), [{ board: "impromptu" }]);
  assert.equal(result.shown.value?.model, "opus");
  assert.equal(result.request.value, undefined);
  await unmount();
});

test("353:C3 a choice shows in what is shown and in the request; 353:C4 Vibe locks, and Claude's choices come back", async () => {
  gateway.on(AT, TUNED);
  const { result, unmount } = await mountComposable(() => useBoardTuning(shallowRef("impromptu"), shallowRef("")));
  await settle();
  result.pickValue("model", "sonnet");
  assert.deepEqual([result.shown.value?.model, result.request.value], ["sonnet", { model: "sonnet" }]);
  result.pickHarness("vibe");
  assert.deepEqual([result.shown.value?.locked, result.request.value], [true, { harness: "vibe" }]);
  result.pickHarness("claude");
  assert.deepEqual(result.request.value, { model: "sonnet" });
  await unmount();
});

test("another type is another agent's defaults: they are read again and the draft starts over", async () => {
  gateway.on(AT, TUNED);
  const type = shallowRef("");
  const { result, unmount } = await mountComposable(() => useBoardTuning(shallowRef("impromptu"), type));
  await settle();
  result.pickValue("model", "sonnet");
  type.value = "quick";
  await settle();
  assert.equal(gateway.to(AT).length, 2);
  assert.equal(result.request.value, undefined);
  await unmount();
});

test("353:C4 choosing a harness reads what it does not hold of the agent, once; the default harness warns of nothing", async () => {
  const unheld = [{ kind: "pattern", name: "Bash(rm *)" }, { kind: "relief", name: "" }];
  gateway.on(AT, (call: { query?: Record<string, unknown> }) => (call.query?.harness === "vibe" ? { ...TUNED, harness: "vibe", harness_from: "asked", unheld } : TUNED));
  const { result, unmount } = await mountComposable(() => useBoardTuning(shallowRef("impromptu"), shallowRef("")));
  await settle();
  assert.deepEqual(result.unheld.value, []);
  result.pickHarness("vibe");
  await settle();
  assert.deepEqual(result.unheld.value, unheld);
  assert.deepEqual(gateway.to(AT).map((c) => c.query?.harness), [undefined, "vibe"]);
  result.pickHarness("claude");
  await settle();
  assert.deepEqual(result.unheld.value, []);
  await unmount();
});
