import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import type { AgentAssignments } from "../utils/assignments.ts";
import { useAgentMissions } from "./useAgentMissions.ts";

startEach(import.meta.url);

const rows = (from: number, n: number) => Array.from({ length: n }, (_, i) => ({ id: from - i, name: `m-${from - i}` }));
const answer = (all: number) => (req: { query?: Record<string, string> }) => {
  const offset = Number(req.query?.offset ?? 0);
  const limit = Number(req.query?.limit ?? 50);
  return { assignments: rows(all - offset, Math.max(0, Math.min(limit, all - offset))), total: all } as unknown as AgentAssignments;
};
const route = "GET /api/agents/lead/assignments";
const queries = () => gateway.to(route).map((r) => r.query);

test("the page the address says is read, among its own, once the tab is shown; hidden, nothing is read", async () => {
  nuxt.route.query = { page: "3", size: "25" };
  gateway.on(route, answer(120) as never);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentMissions(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to(route).length, 0);
  shown.value = true;
  await settle();
  assert.deepEqual(queries(), [{ among: "own", limit: 25, offset: 50 }]);
  assert.equal(result.data.value?.total, 120);
  await unmount();
});

test("changing page reads again; coming back to the tab at the page already read does not", async () => {
  nuxt.route.query = {};
  gateway.on(route, answer(120) as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentMissions(ref("lead"), shown));
  await settle();
  await result.show(2);
  await settle();
  assert.deepEqual(queries().at(-1), { among: "own", limit: 50, offset: 50 });
  assert.equal(gateway.to(route).length, 2);
  shown.value = false;
  await settle();
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, 2);
  await unmount();
});

test("a page beyond the last is brought back to it", async () => {
  nuxt.route.query = { page: "9", size: "25" };
  gateway.on(route, answer(60) as never);
  const { unmount } = await mountComposable(() => useAgentMissions(ref("lead"), ref(true)));
  await settle();
  assert.equal(nuxt.route.query.page, "3");
  assert.deepEqual(queries().at(-1), { among: "own", limit: 25, offset: 50 });
  await unmount();
});

test("an unreadable tab says so, and reload reads the page again when shown, else when next shown", async () => {
  nuxt.route.query = {};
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
  await result.reload();
  assert.equal(gateway.to(route).length, before);
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, before + 1);
  await unmount();
});

test("the missions of one version are read under their own key, with the version asked, and not mixed with the agent's own list", async () => {
  nuxt.route.query = {};
  gateway.on(route, answer(5) as never);
  const version = ref<number | null>(2);
  const { result, unmount } = await mountComposable(() => useAgentMissions(ref("lead"), ref(true), version));
  await settle();
  assert.deepEqual(queries().at(-1), { among: "own", limit: 50, offset: 0, version: 2 });
  version.value = 1;
  await settle();
  assert.deepEqual(queries().at(-1), { among: "own", limit: 50, offset: 0, version: 1 });
  assert.equal(result.data.value?.total, 5);
  await unmount();
});

test("while no version is open, the list of a version's missions reads nothing, and does not draw the agent's own", async () => {
  nuxt.route.query = {};
  gateway.on(route, answer(5) as never);
  const { result, unmount } = await mountComposable(() => ({ own: useAgentMissions(ref("lead"), ref(true)), version: useAgentMissions(ref("lead"), ref(true), ref(null)) }));
  await settle();
  assert.equal(result.own.data.value?.total, 5);
  assert.equal(result.version.data.value ?? null, null);
  assert.equal(gateway.to(route).length, 1);
  await unmount();
});

test("the page of another tab's list, which the address says while the missions are hidden, is not read for them; shown again, theirs is", async () => {
  nuxt.route.query = {};
  gateway.on(route, answer(120) as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentMissions(ref("lead"), shown));
  await settle();
  shown.value = false;
  nuxt.route.query = { page: "2" };
  await settle();
  assert.deepEqual([gateway.to(route).length, result.data.value?.assignments.length], [1, 50]);
  shown.value = true;
  await settle();
  assert.deepEqual(queries().map((q) => q?.offset), [0, 50]);
  await unmount();
});
