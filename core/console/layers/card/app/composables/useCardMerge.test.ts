import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { useCardMerge } from "./useCardMerge.ts";

startEach(import.meta.url);

const run = () => ({ card: 1, artifact: 5, number: 18, url: "u", outcome: "merged", code: 0, state: "merged", tail: "", seconds: 1, forge: "merged" });

test("the act merges the pull request of that deposit, then the diff is read again", async () => {
  gateway.on("POST /api/cards/1/pulls/5/merge", () => run());
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardMerge(() => "1", async () => { reads++; }));
  await result.merge(5);
  await settle();
  assert.equal(gateway.to("POST /api/cards/1/pulls/5/merge").length, 1);
  assert.equal(reads, 1);
  assert.equal(result.merging.value, false);
  await unmount();
});

test("633:C5 a refusal of the domain (409) is a toast that says the merge failed, the why under it, and the diff is read again", async () => {
  gateway.on("POST /api/cards/1/pulls/5/merge", () => { throw gateway.failure(409, "Un agent travaille sur la carte", "WORKING"); });
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardMerge(() => "1", async () => { reads++; }));
  await result.merge(5);
  await settle();
  const [t] = nuxt.toasts;
  assert.deepEqual([t!.title, t!.description, t!.color], ["Fusion en échec", "Un agent travaille sur la carte", "error"]);
  assert.equal(reads, 1);
  await unmount();
});

test("a network error, or a relay that gave up, shows no failure: the diff is read again and the server's state speaks", async () => {
  gateway.on("POST /api/cards/1/pulls/5/merge", () => { throw new Error("fetch failed"); });
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardMerge(() => "1", async () => { reads++; }));
  await result.merge(5);
  await settle();
  assert.equal(nuxt.toasts.length, 0);
  assert.equal(reads, 1);
  await unmount();
});
