import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { DAG_NODES } from "../../test/fixtures.ts";
import { useCardDagSeen } from "./useCardDagSeen.ts";

startEach(import.meta.url);

const later = [...DAG_NODES, { ...DAG_NODES[4]!, id: "alerte", label: "Alerte", needs: ["rythme"], unblocks: [] }];

test("a dag read for the first time marks nothing; one that grew since is marked once: new for a box that was not there, refined for a dashed one filled", async () => {
  localStorage.clear();
  const nodes = ref<readonly (typeof DAG_NODES)[number][]>(DAG_NODES);
  const { result, unmount } = await mountComposable(() => useCardDagSeen(() => "7:plan", () => nodes.value));
  assert.deepEqual(result.fresh.value, {});
  nodes.value = later.map((n) => (n.id === "rythme" ? { ...n, questions: DAG_NODES[1]!.questions } : n));
  await tick(0);
  assert.deepEqual(result.fresh.value, { rythme: "refined", alerte: "new" });
  result.read("alerte");   // entered: no more mark on it
  assert.deepEqual(result.fresh.value, { rythme: "refined" });
  await unmount();
});

test("what was seen is kept per card and type: the page read again shows nothing that was already marked", async () => {
  localStorage.clear();
  localStorage.setItem("debussy:dag-seen:7:plan", JSON.stringify({ perimetre: true }));
  const first = await mountComposable(() => useCardDagSeen(() => "7:plan", () => DAG_NODES));
  assert.equal(Object.keys(first.result.fresh.value).length, 4);
  await first.unmount();
  const again = await mountComposable(() => useCardDagSeen(() => "7:plan", () => DAG_NODES));
  assert.deepEqual(again.result.fresh.value, {});
  await again.unmount();
});
