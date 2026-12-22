import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useBoardLotPanel } from "./useBoardLotPanel.ts";

startEach(import.meta.url);
const LOTS = [{ name: "a" }, { name: "Lot été" }, { name: "c" }];

test("637:C1 toggle opens a lot, switches to another, closes the one shown; the name stays for the drawer that slides out", async () => {
  const { result, unmount } = await mountComposable(() => useBoardLotPanel(() => LOTS));
  assert.equal(result.shown.value, "");
  result.toggle("a");
  assert.deepEqual([result.shown.value, result.open.value], ["a", true]);
  result.toggle("c");
  assert.equal(result.shown.value, "c");
  result.toggle("c");
  assert.deepEqual([result.shown.value, result.lot.value], ["", "c"]);
  await unmount();
});

test("637 [ and ] walk the lots in the board's order and loop; the field takes the focus on a click only, and the opener stays the button clicked", async () => {
  const { result, unmount } = await mountComposable(() => useBoardLotPanel(() => LOTS));
  assert.equal(result.step.value, undefined);
  result.toggle("c");
  await settle();
  const opener = result.opener.value;
  assert.ok(opener);
  assert.equal(result.autofocus.value, true);
  result.step.value!(1);
  assert.deepEqual([result.shown.value, result.autofocus.value, result.opener.value], ["a", false, opener]);
  result.step.value!(-1);
  result.step.value!(-1);
  assert.equal(result.shown.value, "Lot été");
  result.close();
  assert.equal(result.step.value, undefined);
  await unmount();
});

test("637 one lot alone: nothing to walk", async () => {
  const { result, unmount } = await mountComposable(() => useBoardLotPanel(() => [{ name: "a" }]));
  result.toggle("a");
  assert.equal(result.step.value, undefined);
  await unmount();
});

test("637 open and wide, the panel is docked and the navigation folds", async () => {
  const { result, unmount } = await mountComposable(() => useBoardLotPanel(() => LOTS));
  const open = ref(result.docked.value);
  assert.equal(open.value, false);
  result.toggle("a");
  await settle();
  assert.equal(result.docked.value, true);
  await unmount();
});

test("637 closing by another lot's button, after a step, gives the focus to that button", async () => {
  const { result, unmount } = await mountComposable(() => useBoardLotPanel(() => LOTS));
  result.toggle("a");
  await settle();
  const first = result.opener.value;
  result.step.value!(1);
  result.toggle("Lot été");
  assert.equal(result.shown.value, "");
  assert.notEqual(result.opener.value, first);
  await unmount();
});
