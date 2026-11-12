import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { AgentCosts, CostWindow } from "../utils/assignments.ts";
import { useAgentCosts } from "./useAgentCosts.ts";

startEach(import.meta.url);

const answer = (mean: number) => ({ agent: "lead", version: null, since: "2026-11-01", until: "2026-11-12", series: [], sessions: { count: 1, mean_usd: mean, median_usd: mean, p90_usd: mean, histogram: [] } }) as unknown as AgentCosts;

test("the costs are read when the tab is shown and again when its window changes, the window sent as days", async () => {
  gateway.on("GET /api/agents/lead/costs", () => answer(2));
  const window = ref<CostWindow>("30");
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentCosts(ref("lead"), window, shown));
  assert.equal(gateway.to("GET /api/agents/lead/costs").length, 0);   // hidden: nothing read
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/costs").length, 1);
  assert.deepEqual(gateway.to("GET /api/agents/lead/costs")[0]?.query, {});
  window.value = "all";
  await settle();
  assert.deepEqual(gateway.to("GET /api/agents/lead/costs")[1]?.query, { since: "" });
  assert.equal(result.data.value?.sessions.mean_usd, 2);
  await unmount();
});

test("an answer that says the same leaves the data as it is", async () => {
  gateway.on("GET /api/agents/lead/costs", () => answer(2));
  const window = ref<CostWindow>("7");
  const { result, unmount } = await mountComposable(() => useAgentCosts(ref("lead"), window, ref(true)));
  const before = result.data.value;
  window.value = "90";
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/costs").length, 2);
  assert.equal(result.data.value, before);
  await unmount();
});
