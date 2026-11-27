import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { CHANGES, SOURCE } from "../../test/fixtures.ts";
import { CARD_DIFF_BY_STORE, useCardDiffReading } from "./useCardDiffReading.ts";

startEach(import.meta.url);

const FILES = CHANGES.map((c) => ({ ...c, nature: c.path.endsWith(".md") ? "docs" : "source" }) as typeof CHANGES[number]);
const reading = (card = () => "42", files = FILES) => mountComposable(() => useCardDiffReading(card, ref(files), ref([SOURCE]), ref([])));
const store = () => globalThis.localStorage;

test("the grouping is module by default, kept from one mount to the next, and an unknown value is module", async () => {
  store().removeItem(CARD_DIFF_BY_STORE);
  const first = await reading();
  assert.equal(first.result.by.value, "module");
  first.result.act({ by: "nature" });
  assert.equal(store().getItem(CARD_DIFF_BY_STORE), "nature");
  await first.unmount();
  const second = await reading();
  assert.equal(second.result.by.value, "nature");
  await second.unmount();
  store().setItem(CARD_DIFF_BY_STORE, "commit");
  const third = await reading();
  assert.equal(third.result.by.value, "module");
  await third.unmount();
  store().removeItem(CARD_DIFF_BY_STORE);
});

test("the grouping holds from a card to the next", async () => {
  const id = ref("42");
  const { result, unmount } = await reading(() => id.value);
  result.act({ by: "folder" });
  id.value = "43";
  await Promise.resolve();
  assert.equal(result.by.value, "folder");
  await unmount();
  store().removeItem(CARD_DIFF_BY_STORE);
});

test("the Diff opens on the first file of the order shown, and the open file stays open under a filter that hides it", async () => {
  const { result, unmount } = await reading(() => "42", [FILES[1]!, FILES[0]!]);
  assert.equal(result.selected.value?.path, "core/tri.py", "the module core comes before the root");
  result.select("notes.md");
  result.act({ filter: "tri" });
  assert.equal(result.selected.value?.path, "notes.md");
  assert.deepEqual(result.contents.value.order.map((e) => e.change.path), ["core/tri.py"]);
  result.act({ move: { file: -1 } });
  assert.equal(result.selected.value?.path, "core/tri.py", "from the hidden file the step reaches the next one shown");
  await unmount();
});

test("a fold turns a group over, and another card forgets them", async () => {
  const id = ref("42");
  const { result, unmount } = await reading(() => id.value);
  const fold = result.contents.value.sections[0]!.groups[0]!.fold;
  result.act({ fold });
  assert.equal(result.contents.value.sections[0]!.groups[0]!.folded, true);
  id.value = "43";
  await Promise.resolve();
  assert.equal(result.contents.value.sections[0]!.groups[0]!.folded, false);
  await unmount();
});
