import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { AgentComparisons } from "../utils/assignments.ts";
import { useAgentComparisons } from "./useAgentComparisons.ts";

startEach(import.meta.url);

const answer = { posts: [{ scope: "desk:1", scope_name: "Le guichet", post: "Handler", function: "", agents: [] }] } as unknown as AgentComparisons;

test("the comparison is read when its tab is first shown and a tab read is not read again", async () => {
  gateway.on("GET /api/agents/lead/comparisons", () => answer);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentComparisons(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/comparisons").length, 0);   // hidden: nothing read
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/comparisons").length, 1);
  shown.value = false;
  await settle();
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/comparisons").length, 1);
  assert.equal(result.data.value?.posts.length, 1);
  await unmount();
});

test("a comparison that cannot be read says so", async () => {
  gateway.on("GET /api/agents/lead/comparisons", () => { throw new Error("down"); });
  const { result, unmount } = await mountComposable(() => useAgentComparisons(ref("lead"), ref(true)));
  await settle();
  assert.ok(result.error.value);
  assert.equal(result.data.value ?? null, null);
  await unmount();
});
