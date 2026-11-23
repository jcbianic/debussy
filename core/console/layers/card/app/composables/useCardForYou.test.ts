import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { AWAITED, DEMO, FRAMING, PR, QUESTIONS, WAITING } from "../../test/fixtures.ts";
import type { CardDetail } from "../utils/cards.ts";
import { useCardForYou } from "./useCardForYou.ts";

startEach(import.meta.url);

const detail = (more: Partial<CardDetail> = {}) => ({
  course: [], groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, PR] }], awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING], handler: { name: "card-1", awaits: true }, ...more,
}) as never as CardDetail;
const news = () => ({ taken: ref(""), opened: ref(false), arrived: ref<string[]>([]), unread: ref(false), newPieces: ref<string[]>([]) });

test("the first render lists the brick's entries, with no watcher waited for: the server draws them, and the browser hydrates onto them", async () => {
  const { result, unmount } = await mountComposable(() => useCardForYou(() => "1", () => detail(), news()));
  assert.deepEqual(result.forYou.value.map((i) => i.kind), ["decision", "questions", "conversation", "conversation"]);
  assert.equal(result.forYou.value[2]!.label, "Le handler");
  await unmount();
});

test("the browser adds its own at the foot once it has read, and nothing of the brick's moves", async () => {
  const seen = news();
  const { result, unmount } = await mountComposable(() => useCardForYou(() => "1", () => detail(), seen));
  const before = result.forYou.value.map((i) => i.key);
  seen.arrived.value = ["framing"]; seen.newPieces.value = ["framing"]; seen.taken.value = "1";
  await tick(0);
  assert.deepEqual(result.forYou.value.map((i) => i.key), [...before, "piece:framing"]);
  await unmount();
});
