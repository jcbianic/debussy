import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, tick, startEach } from "../../../../test/composable.ts";
import type { Call } from "../../../../test/nuxt.ts";
import { useSessionTable } from "./useSessionTable.ts";

startEach(import.meta.url);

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

test("the search asks from the first key, back on the first page, then for what is typed when that has answered", async () => {
  nuxt.route.query = { page: "2", size: "10" };
  const answers: (() => void)[] = [];
  gateway.on("GET /api/sessions", (call: Call) => (call.query?.q ? new Promise((done) => { answers.push(() => done(listing(100))); }) : listing(100)));
  const { result, unmount } = await open();
  const words = () => asked().flatMap((c) => (c.query?.q ? [c.query.q] : []));

  result.text.value = "a";
  await settle();
  assert.deepEqual(nuxt.route.query, { q: "a", size: "10" });
  assert.equal(last().query!.offset, 0);
  for (const text of ["al", "alpha "]) { result.text.value = text; await settle(); }
  assert.deepEqual(words(), ["a"], "one at a time");
  answers[0]!();
  await settle();
  assert.deepEqual(nuxt.route.query, { q: "alpha", size: "10" });
  assert.deepEqual(words(), ["a", "alpha"]);
  answers[1]!();
  await settle();
  result.text.value = "alpha";
  await settle();
  assert.deepEqual(words(), ["a", "alpha"], "the same words ask nothing");
  await unmount();
});

test("what is typed before an answer and left there is never applied", async () => {
  gateway.on("GET /api/sessions", (call: Call) => (call.query?.q ? new Promise(() => {}) : listing(0)));
  const { result, unmount } = await open();
  result.text.value = "l";
  await settle();
  result.text.value = "late";
  await settle();
  await unmount();
  await tick(1000);
  assert.equal(nuxt.route.query.q, "l");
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
