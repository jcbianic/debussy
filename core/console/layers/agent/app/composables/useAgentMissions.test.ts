import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { AgentAssignments } from "../utils/assignments.ts";
import { useAgentMissions } from "./useAgentMissions.ts";

startEach(import.meta.url);

const rows = (from: number, n: number) => Array.from({ length: n }, (_, i) => ({ id: from - i, name: `m-${from - i}` }));
const answer = (all: number) => (req: { query?: Record<string, string> }) => {
  const offset = Number(req.query?.offset ?? 0);
  const limit = Number(req.query?.limit ?? 50);
  return { assignments: rows(all - offset, Math.min(limit, all - offset)), total: all } as unknown as AgentAssignments;
};
const route = "GET /api/agents/lead/assignments";

test("the newest 50 are read, among its own, when the tab is first shown, and a tab read is not read again", async () => {
  gateway.on(route, answer(120) as never);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentMissions(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to(route).length, 0);   // hidden: nothing read
  shown.value = true;
  await settle();
  assert.deepEqual(gateway.to(route).map((r) => r.query), [{ among: "own", limit: 50, offset: 0 }]);
  assert.equal(result.data.value?.assignments.length, 50);
  assert.equal(result.data.value?.total, 120);
  shown.value = false;
  await settle();
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, 1);
  await unmount();
});

test("`more` appends the next page, and a page that cannot be read leaves the list as it is and says so", async () => {
  let down = false;
  gateway.on(route, ((req: { query?: Record<string, string> }) => { if (down) throw new Error("down"); return answer(120)(req); }) as never);
  const { result, unmount } = await mountComposable(() => useAgentMissions(ref("lead"), ref(true)));
  await settle();
  await result.more();
  assert.deepEqual(gateway.to(route).map((r) => r.query).at(-1), { among: "own", limit: 50, offset: 50 });
  assert.equal(result.data.value?.assignments.length, 100);
  down = true;
  await result.more();
  assert.equal(result.failed.value, true);
  assert.equal(result.data.value?.assignments.length, 100);
  assert.equal(result.busy.value, false);
  await unmount();
});

test("an unreadable tab says so, and reload reads the first page again when shown, else when next shown", async () => {
  let down = true;
  gateway.on(route, ((req: { query?: Record<string, string> }) => { if (down) throw new Error("down"); return answer(2)(req); }) as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentMissions(ref("lead"), shown));
  await settle();
  assert.ok(result.error.value);
  down = false;
  await result.reload();
  assert.equal(result.data.value?.total, 2);
  const before = gateway.to(route).length;
  shown.value = false;
  await settle();
  await result.reload();   // hidden: nothing read yet
  assert.equal(gateway.to(route).length, before);
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, before + 1);
  await unmount();
});
