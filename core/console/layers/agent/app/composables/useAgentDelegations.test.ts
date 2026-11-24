import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { AgentAssignments } from "../utils/assignments.ts";
import { useAgentDelegations } from "./useAgentDelegations.ts";

startEach(import.meta.url);

const rows = (from: number, n: number) => Array.from({ length: n }, (_, i) => ({ id: from - i, name: `d-${from - i}` }));
const answer = (all: number) => (req: { query?: Record<string, string> }) => {
  const offset = Number(req.query?.offset ?? 0);
  const limit = Number(req.query?.limit ?? 50);
  return { assignments: rows(all - offset, Math.min(limit, all - offset)), total: all } as unknown as AgentAssignments;
};

test("both lists are read, 50 each, when the tab is first shown and a tab read is not read again", async () => {
  gateway.on("GET /api/agents/lead/assignments", ((req: { query?: Record<string, string> }) => answer(req.query?.among === "given" ? 120 : 3)(req)) as never);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/assignments").length, 0);   // hidden: nothing read
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/assignments").length, 2);
  assert.equal(result.data.value?.given.assignments.length, 50);
  assert.equal(result.data.value?.received.total, 3);
  shown.value = false;
  await settle();
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/assignments").length, 2);
  await unmount();
});

test("a tab that is the address's is read at once and `more` appends the next page of one list only", async () => {
  gateway.on("GET /api/agents/lead/assignments", ((req: { query?: Record<string, string> }) => answer(req.query?.among === "given" ? 120 : 3)(req)) as never);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), ref(true)));
  await settle();
  await result.more("given");
  const asked = gateway.to("GET /api/agents/lead/assignments").map((r) => r.query);
  assert.deepEqual(asked.at(-1), { among: "given", limit: 50, offset: 50 });
  assert.equal(result.data.value?.given.assignments.length, 100);
  assert.equal(result.data.value?.received.assignments.length, 3);
  assert.equal(result.busy.value, null);
  await unmount();
});

test("a page that cannot be read leaves the list as it is and says which list failed", async () => {
  let down = false;
  gateway.on("GET /api/agents/lead/assignments", ((req: { query?: Record<string, string> }) => { if (down) throw new Error("down"); return answer(120)(req); }) as never);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), ref(true)));
  await settle();
  down = true;
  await result.more("given");
  assert.equal(result.failed.value, "given");
  assert.equal(result.data.value?.given.assignments.length, 50);
  await unmount();
});

test("an unreadable tab says so, and reload reads it again from the first page when shown, else when next shown", async () => {
  let down = true;
  gateway.on("GET /api/agents/lead/assignments", ((req: { query?: Record<string, string> }) => { if (down) throw new Error("down"); return answer(2)(req); }) as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.ok(result.error.value);
  down = false;
  await result.reload();
  assert.equal(result.data.value?.given.total, 2);
  const before = gateway.to("GET /api/agents/lead/assignments").length;
  shown.value = false;
  await settle();
  await result.reload();   // hidden: nothing read yet
  assert.equal(gateway.to("GET /api/agents/lead/assignments").length, before);
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/assignments").length, before + 2);
  await unmount();
});
