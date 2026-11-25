import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, tick, startEach } from "../../../../test/composable.ts";
import { useAssignmentList } from "./useAssignmentList.ts";

startEach(import.meta.url);

const route = "GET /api/assignments";
const listing = (total: number) => ({ assignments: [], total });

test("the page the address says is read, and every tick reads exactly that page again", async () => {
  nuxt.route.query = { page: "4", size: "25" };
  gateway.on(route, listing(200));
  const { unmount } = await mountComposable(() => useAssignmentList());
  await settle();
  assert.deepEqual(gateway.to(route).map((r) => r.query), [{ limit: 25, offset: 75 }]);
  await tick(60_000);
  const queries = gateway.to(route).map((r) => r.query);
  assert.ok(queries.length >= 2, "the list is read again");
  assert.deepEqual(new Set(queries.map((q) => JSON.stringify(q))), new Set([JSON.stringify({ limit: 25, offset: 75 })]));
  await unmount();
});

test("changing page reads again, and a page beyond the last is brought back to it", async () => {
  nuxt.route.query = {};
  gateway.on(route, listing(120));
  const { result, unmount } = await mountComposable(() => useAssignmentList());
  await settle();
  await result.show(2);
  await settle();
  assert.deepEqual(gateway.to(route).at(-1)!.query, { limit: 50, offset: 50 });
  assert.equal(result.total.value, 120);
  await result.show(9);
  await settle();
  assert.equal(nuxt.route.query.page, "3");
  await unmount();
});
