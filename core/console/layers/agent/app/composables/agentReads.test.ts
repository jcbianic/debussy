import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { agentPageReads } from "./agentReads.ts";

startEach(import.meta.url);

test("the page of an agent asks ahead the agent and what the tab of its address shows, no other tab's", async () => {
  const { result: keys, unmount } = await mountComposable(() => (query: Record<string, string>) => agentPageReads("ravel", query).map((r) => r.key));
  assert.deepEqual(keys({}), ["agent-ravel", "agent-missions-ravel-1-50"]);
  assert.deepEqual(keys({ view: "skills" }), ["agent-ravel", "agent-skills-usage-ravel", "agent-skills-catalogue-ravel"]);
  assert.deepEqual(keys({ view: "documents" }), ["agent-ravel", "agent-documents-ravel"]);
  assert.deepEqual(keys({ view: "costs", window: "7" }), ["agent-ravel", "agent-costs-ravel-7"]);
  assert.deepEqual(keys({ view: "versions" }), ["agent-ravel"]);
  assert.deepEqual(keys({ view: "versions", version: "3" }), ["agent-ravel", "agent-missions-ravel-1-50-v3"]);
  assert.deepEqual(keys({ view: "instructions" }), ["agent-ravel"]);
  await unmount();
});
