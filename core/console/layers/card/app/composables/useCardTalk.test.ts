import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, start, stop, tick } from "../../../../test/composable.ts";
import { useCardTalk } from "./useCardTalk.ts";

beforeEach(start);
afterEach(stop);

const session = (status: string) => ({ session: { id: "s1", name: "card-42", status }, runs: [], messages: [], steps: [] });

test("the orchestrator's conversation is read only while the talk tab is open, and once the card has one", async () => {
  gateway.on("GET /api/sessions/s1", session("done"));
  const id = ref("");
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardTalk(() => id.value, () => open.value));
  id.value = "s1";
  await tick(0);
  assert.equal(result.chat.value, null);
  assert.equal(gateway.calls.length, 0, "another tab is open");
  open.value = true;
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.notEqual(result.chat.value, null);
  await unmount();
});

test("a card with no orchestrator reads nothing; its trace is read while a run goes, and the conversation again on demand", async () => {
  gateway.on("GET /api/sessions/s1", session("running"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const id = ref("");
  const { result, unmount } = await mountComposable(() => useCardTalk(() => id.value, () => true));
  await tick(0);
  assert.equal(gateway.calls.length, 0);
  id.value = "s1";
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);
  await result.refresh();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 2);
  await unmount();
});
