import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { CHANGES } from "../../test/fixtures.ts";
import { cardChangeKey } from "../utils/cards.ts";
import { useCardDiff } from "./useCardDiff.ts";

startEach(import.meta.url);

const read = (files: typeof CHANGES) => gateway.on("GET /api/cards/42/diff", { card: 42, branch: files.length ? "card-42" : "", files });
const keyOf = (i: number) => cardChangeKey(CHANGES[i]!);

test("the first file is open by default, a choice replaces it, and the steps stop at the ends", async () => {
  read(CHANGES);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.equal(result.selected.value?.path, "core/tri.py");
  result.step(-1);
  assert.equal(result.selected.value?.path, "core/tri.py");
  result.step(1);
  assert.equal(result.selected.value?.path, "notes.md");
  result.step(1);
  assert.equal(result.selected.value?.path, "notes.md");
  result.select(keyOf(0));
  assert.equal(result.selected.value?.path, "core/tri.py");
  await unmount();
});

test("the chosen file stays open when the diff is read again while it is there, else the first is", async () => {
  read(CHANGES);
  const moved = ref(0);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => moved.value));
  await tick(0);
  result.select(keyOf(1));
  moved.value = 1;
  await tick(0);
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 2);
  assert.equal(result.selected.value?.path, "notes.md");
  read([CHANGES[0]!]);
  moved.value = 2;
  await tick(0);
  assert.equal(result.selected.value?.path, "core/tri.py");
  await unmount();
});

test("nothing is chosen while nothing is read, and another card starts again from its first file", async () => {
  read(CHANGES);
  gateway.on("GET /api/cards/43/diff", { card: 43, branch: "card-43", files: [CHANGES[1]!, CHANGES[0]!] });
  const id = ref("42");
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => id.value, () => open.value, () => 0));
  await tick(0);
  const path = () => result.selected.value?.path;
  assert.equal(result.selected.value, null);
  assert.equal(gateway.calls.length, 0, "another tab is open");
  open.value = true;
  await tick(0);
  result.select(keyOf(1));
  id.value = "43";
  await tick(0);
  assert.equal(path(), "notes.md");  
  result.select(keyOf(0));
  id.value = "42";
  await tick(0);
  assert.equal(path(), "core/tri.py", "card 42 again: its first, not the choice made on 43");
  await unmount();
});

test("the branch read is kept, empty when the card has none", async () => {
  read([]);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.equal(result.branch.value, "");
  assert.deepEqual(result.files.value, []);
  await unmount();
});
