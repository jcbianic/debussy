import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardSeen } from "./useCardSeen.ts";

startEach(import.meta.url);

test("an orchestrator that ran since the talk was last open is unread; opening the talk reads it, and the page's opening stays as it was", async () => {
  localStorage.clear();
  const runs = ref<number | undefined>(undefined);
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardSeen(() => "7", () => runs.value, () => open.value));
  assert.equal(result.opened.value, false, "the card is not read yet");
  runs.value = 2;
  await tick(0);
  assert.equal(result.opened.value, true);
  assert.equal(result.unread.value, true);
  open.value = true;
  await tick(0);
  assert.equal(result.unread.value, false);
  assert.equal(localStorage.getItem("debussy:card-seen:7"), "2");
  assert.equal(result.opened.value, true, "fixed when the page opened");
  runs.value = 3;
  await tick(0);
  assert.equal(result.unread.value, false, "the talk is open: what comes is read");
  await unmount();
});

test("what was read is remembered by card: a card whose runs are all seen opens on no talk, another one's reading is not its own", async () => {
  localStorage.setItem("debussy:card-seen:8", "4");
  const first = await mountComposable(() => useCardSeen(() => "8", () => 4, () => false));
  assert.equal(first.result.opened.value, false);
  assert.equal(first.result.unread.value, false);
  await first.unmount();
  const other = await mountComposable(() => useCardSeen(() => "9", () => 4, () => false));
  assert.equal(other.result.opened.value, true);
  await other.unmount();
});
