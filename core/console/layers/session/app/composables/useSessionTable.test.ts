import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, start, stop, tick } from "../../../../test/composable.ts";
import type { Call } from "../../../../test/nuxt.ts";
import { useSessionTable } from "./useSessionTable.ts";

beforeEach(start);
afterEach(stop);

const session = (id: string) => ({ id, name: id, status: "done", owner: "director", owner_name: "Director", sub_sessions: id === "root" ? 1 : 0 });
const listing = (total: number, ids: string[] = []) => ({ sessions: ids.map(session), total, capacity: {} });
const open = () => mountComposable(() => useSessionTable());
const asked = () => gateway.to("GET /api/sessions");
const last = () => asked()[asked().length - 1]!;

test("the table is read as the URL says, and again when the URL changes", async () => {
  nuxt.route.query = { status: "failed", page: "2", size: "10" };
  gateway.on("GET /api/sessions", listing(30));
  const { result, unmount } = await open();
  assert.deepEqual(last().query, { status: "failed", limit: 10, offset: 10 });

  await result.setStatus("done");
  await tick(0);
  assert.equal(last().query!.status, "done");
  await unmount();
});

test("changing a filter, the order or the size goes back to the first page; changing page keeps the rest", async () => {
  nuxt.route.query = { page: "3", size: "10" };
  gateway.on("GET /api/sessions", listing(100));
  const { result, unmount } = await open();

  await result.setPage(4);
  assert.deepEqual(nuxt.route.query, { page: "4", size: "10" });
  await result.setStatus("failed");
  assert.deepEqual(nuxt.route.query, { status: "failed", size: "10" });
  await result.setPage(2);
  await result.setArchived(true);
  assert.deepEqual(nuxt.route.query, { status: "failed", archived: "1", size: "10" });
  await result.setPage(2);
  await result.setSort("name");
  assert.equal(nuxt.route.query.page, undefined);
  await result.setPage(2);
  await result.setSize(25);
  assert.equal(nuxt.route.query.page, undefined);
  assert.equal(nuxt.route.query.size, undefined);
  await unmount();
});

test("the search waits for the typing to stop, then goes back to the first page", async () => {
  nuxt.route.query = { page: "2", size: "10" };
  gateway.on("GET /api/sessions", listing(100));
  const { result, unmount } = await open();

  result.text.value = "alp";
  await settle();
  await tick(200);
  result.text.value = "alpha ";
  await settle();
  await tick(200);
  assert.equal(nuxt.route.query.q, undefined, "each key typed gives the delay again");
  await tick(50);
  assert.deepEqual(nuxt.route.query, { q: "alpha", size: "10" });
  assert.equal(last().query!.q, "alpha");
  assert.equal(last().query!.offset, 0);
  await unmount();
});

test("a search typed and unmounted before its delay is never applied", async () => {
  gateway.on("GET /api/sessions", listing(0));
  const { result, unmount } = await open();
  result.text.value = "late";
  await settle();
  await unmount();
  await tick(1000);
  assert.equal(nuxt.route.query.q, undefined);
});

test("a page beyond the last goes back to the last, once the list says how many there are", async () => {
  nuxt.route.query = { page: "9", size: "10" };
  gateway.on("GET /api/sessions", listing(25, ["a"]));
  const { result, unmount } = await open();
  assert.equal(nuxt.route.query.page, "3");
  assert.equal(result.bounds.value.page, 3);
  await unmount();
});

test("the list is read again and again, with the sessions unfolded", async () => {
  gateway.on("GET /api/sessions", (call: Call) => (call.query?.owner ? listing(1, ["child"]) : listing(1, ["root"])));
  const { result, unmount } = await open();
  assert.deepEqual(result.rows.value.map((r) => r.session.id), ["root"]);

  result.toggle("root");
  await tick(0);
  assert.deepEqual(result.rows.value.map((r) => [r.session.id, r.depth]), [["root", 0], ["child", 1]]);

  const before = asked().length;
  await tick(2000);
  assert.equal(asked().length - before, 2, "the page and the unfolded session");
  await unmount();
});
