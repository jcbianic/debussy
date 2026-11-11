import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentDecision } from "./useAgentDecision.ts";

startEach(import.meta.url);

test("a proposal accepted or refused goes to its route, and the agent is read again", async () => {
  gateway.on("POST /api/agents/lead/proposals/3/accept", () => ({ id: 3, decision: "accepted" }));
  gateway.on("POST /api/agents/lead/proposals/4/refuse", () => ({ id: 4, decision: "refused" }));
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentDecision(ref("lead"), async () => { read++; }));
  assert.equal(await result.decide(3, true), true);
  assert.equal(await result.decide(4, false), true);
  assert.equal(gateway.to("POST /api/agents/lead/proposals/3/accept").length, 1);
  assert.equal(gateway.to("POST /api/agents/lead/proposals/4/refuse").length, 1);
  assert.equal(read, 2);
  await unmount();
});

test("a decision the brick refuses says why, and reads nothing again", async () => {
  gateway.on("POST /api/agents/lead/proposals/3/accept", () => { throw gateway.failure(409, "agents/lead.toml a changé depuis la proposition"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentDecision(ref("lead"), async () => { read++; }));
  assert.equal(await result.decide(3, true), false);
  assert.match(result.failure.value, /a changé depuis la proposition/);
  assert.equal(read, 0);
  await unmount();
});
