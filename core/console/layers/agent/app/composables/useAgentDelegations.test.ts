import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import type { AgentAssignments } from "../utils/assignments.ts";
import { useAgentDelegations } from "./useAgentDelegations.ts";

startEach(import.meta.url);

const rows = (from: number, n: number) => Array.from({ length: n }, (_, i) => ({ id: from - i, name: `d-${from - i}` }));
const totals: Record<string, number> = { given: 120, received: 3 };
const answer = (req: { query?: Record<string, string> }) => {
  const all = totals[req.query?.among ?? "given"]!;
  const offset = Number(req.query?.offset ?? 0);
  const limit = Number(req.query?.limit ?? 50);
  return { assignments: rows(all - offset, Math.max(0, Math.min(limit, all - offset))), total: all } as unknown as AgentAssignments;
};
const route = "GET /api/agents/lead/assignments";
const queries = () => gateway.to(route).map((r) => r.query);

test("each list reads the page its own address params say, once the tab is shown; hidden, nothing is read", async () => {
  nuxt.route.query = { given_page: "2", received_size: "25" };
  totals.given = 120;
  gateway.on(route, answer as never);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to(route).length, 0);
  shown.value = true;
  await settle();
  const asked = queries();
  assert.equal(asked.length, 2);
  assert.deepEqual(asked.find((q) => q?.among === "given"), { among: "given", limit: 50, offset: 50 });
  assert.deepEqual(asked.find((q) => q?.among === "received"), { among: "received", limit: 25, offset: 0 });
  assert.equal(result.given.data.value?.total, 120);
  assert.equal(result.received.data.value?.total, 3);
  await unmount();
});

test("changing one list does not read the other; coming back to the tab reads nothing", async () => {
  nuxt.route.query = {};
  totals.given = 120;
  gateway.on(route, answer as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to(route).length, 2);
  await result.received.resize(25);
  await settle();
  assert.equal(gateway.to(route).length, 3);
  assert.deepEqual(queries().at(-1), { among: "received", limit: 25, offset: 0 });
  await result.given.show(2);
  await settle();
  assert.equal(gateway.to(route).length, 4);
  assert.deepEqual(queries().at(-1), { among: "given", limit: 50, offset: 50 });
  shown.value = false;
  await settle();
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, 4);
  await unmount();
});

test("a page beyond the last is brought back to it, list by list, the other's keys untouched", async () => {
  nuxt.route.query = { given_page: "9", given_size: "25", received_page: "1", received_size: "10" };
  totals.given = 60;
  gateway.on(route, answer as never);
  const { unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), ref(true)));
  await settle();
  assert.equal(nuxt.route.query.given_page, "3");
  assert.equal(nuxt.route.query.received_size, "10");
  assert.deepEqual(queries().filter((q) => q?.among === "given").at(-1), { among: "given", limit: 25, offset: 50 });
  await unmount();
});

test("an unreadable list says so, and reload reads both again when shown, else when next shown", async () => {
  nuxt.route.query = {};
  totals.given = 2;
  let down = true;
  gateway.on(route, ((req: { query?: Record<string, string> }) => { if (down) throw new Error("down"); return answer(req); }) as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.ok(result.given.error.value);
  assert.ok(result.received.error.value);
  down = false;
  await result.reload();
  assert.equal(result.given.data.value?.total, 2);
  assert.equal(result.received.data.value?.total, 3);
  const before = gateway.to(route).length;
  shown.value = false;
  await settle();
  await result.reload();   // hidden: nothing read yet
  assert.equal(gateway.to(route).length, before);
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, before + 2);
  await unmount();
});
