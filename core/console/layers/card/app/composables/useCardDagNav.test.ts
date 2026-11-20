import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { DAG_NODES } from "../../test/fixtures.ts";
import { useCardDagNav } from "./useCardDagNav.ts";

startEach(import.meta.url);

test("in navigation the arrows follow the links from the box chosen and Enter enters it; in a box they give no act", async () => {
  localStorage.clear();
  const box = ref("");
  const { result, unmount } = await mountComposable(() => useCardDagNav(() => DAG_NODES, () => "7:plan", box));
  const act = (id: string) => (result.acts() as Record<string, (() => void) | undefined>)[id];
  assert.equal(act("card.dag.enter"), undefined, "nothing chosen yet: nothing to enter");
  act("card.dag.unblock")!();   // none chosen: the first box
  assert.equal(result.last.value, "perimetre");
  act("card.dag.unblock")!();
  assert.equal(result.last.value, "donnees");
  act("card.dag.after")!();
  assert.equal(result.last.value, "canal");
  act("card.dag.need")!();
  assert.equal(result.last.value, "perimetre");
  act("card.dag.enter")!();
  assert.equal(box.value, "perimetre");
  await tick(0);
  assert.deepEqual(result.acts(), {}, "a box is open: the keys are left to it");
  await unmount();
});

test("entering a box, however it is done, takes its mark off", async () => {
  localStorage.clear();
  localStorage.setItem("debussy:dag-seen:7:plan", JSON.stringify({ perimetre: true }));
  const box = ref("");
  const { result, unmount } = await mountComposable(() => useCardDagNav(() => DAG_NODES, () => "7:plan", box));
  assert.equal("canal" in result.fresh.value, true);
  box.value = "canal";
  await tick(0);
  assert.equal("canal" in result.fresh.value, false);
  assert.equal(result.last.value, "canal");
  await unmount();
});
