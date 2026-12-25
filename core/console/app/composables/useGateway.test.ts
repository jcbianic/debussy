import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, startEach } from "../../test/composable.ts";
import { LEDGER } from "../utils/polling.ts";
import { useAskedPage, useGateway } from "./useGateway.ts";
import { readRule } from "./useRead.ts";

startEach(import.meta.url);

test("a read refused because the Director's session is over leads back to the door, the page shown kept", async () => {
  Object.assign(nuxt.route, { path: "/boards/self", fullPath: "/boards/self?view=x" });
  gateway.on("GET /api/boards", () => { throw gateway.failure(401, "la passerelle ne répond qu'au Directeur"); });
  const { result, unmount } = await mountComposable(() => useGateway());
  await assert.rejects(result("/api/boards"));
  assert.deepEqual(nuxt.navigations, [{ path: "/login", query: { then: "/boards/self?view=x" } }]);
  await unmount();
});

test("a read of the page still shown, refused while another page is on its way, keeps the page asked for", async () => {
  Object.assign(nuxt.route, { path: "/observability/sessions", fullPath: "/observability/sessions" });
  gateway.on("GET /api/sessions", () => { throw gateway.failure(401, "la passerelle ne répond qu'au Directeur"); });
  const { result, unmount } = await mountComposable(() => { useAskedPage().value = "/observability/assignments"; return useGateway(); });
  await assert.rejects(result("/api/sessions"));
  assert.deepEqual(nuxt.navigations, [{ path: "/login", query: { then: "/observability/assignments" } }]);
  await unmount();
});

test("any other failure leads nowhere, nor a 401 on the door itself (a wrong key or password)", async () => {
  gateway.on("GET /api/boards/x", () => { throw gateway.failure(404, "introuvable"); });
  const { result, unmount } = await mountComposable(() => useGateway());
  await assert.rejects(result("/api/boards/x"));
  Object.assign(nuxt.route, { path: "/login", fullPath: "/login" });
  gateway.on("POST /api/director", () => { throw gateway.failure(401, "identifiant ou mot de passe incorrect"); });
  await assert.rejects(result("/api/director", { method: "POST", body: {} }));
  assert.deepEqual(nuxt.navigations, []);
  await unmount();
});

test("an answer is the gateway's", async () => {
  gateway.on("GET /api/limits", { session: { title: 120 } });
  const { result, unmount } = await mountComposable(() => useGateway());
  assert.deepEqual(await result("/api/limits"), { session: { title: 120 } });
  await unmount();
});

test("no answer is the browser's own copy of one, which it would give on Back, however old, until the page has loaded; and a write has it drop the one it keeps of the address, which `no-store` would leave", async (t) => {
  const made = t.mock.method($fetch, "create");
  const { unmount } = await mountComposable(() => useGateway());
  assert.equal(made.mock.calls[0]!.arguments[0].cache, "no-cache");
  await unmount();
});

test("a write that succeeded is an act of the tab: an answer kept from before it is read before a page draws it; a read or a refusal is none", async () => {
  const rule = readRule(false);
  type App = Parameters<typeof rule.left>[0];
  const tab = { isHydrating: false, payload: { data: { a: 1, b: 2 }, _errors: {} }, static: { data: {} }, _asyncData: { a: { _deps: 0 }, b: { _deps: 0 } } } as unknown as App;
  const kept = (k: string) => rule.cached()(k, tab, { cause: "initial" });
  gateway.on("GET /api/limits", {});
  gateway.on("POST /api/cards/2/archive", () => { throw gateway.failure(409, "déjà archivée"); });
  const { result, unmount } = await mountComposable(() => useGateway());
  rule.left(tab, "a");
  await result("/api/limits");
  await assert.rejects(result("/api/cards/2/archive", { method: "POST" }));
  await Promise.resolve();
  assert.equal(kept("a"), 1, "a read and a refused write change nothing");
  gateway.on("POST /api/cards/2/archive", {});
  await result("/api/cards/2/archive", { method: "POST" });
  await Promise.resolve();
  rule.left(tab, "b");
  assert.deepEqual([kept("a"), kept("b")], [undefined, 2], "left before the act: read; after it: drawn");
  await unmount();
});

test("a write leaves the ledger at the mark its answer says; a read's says when it was read, no more", async () => {
  LEDGER.said("m0");
  for (const route of ["GET /api/limits", "POST /api/cards/2/archive"]) gateway.on(route, {});
  const { result, unmount } = await mountComposable(() => useGateway());
  gateway.mark = "m1";
  await result("/api/limits");
  assert.equal(LEDGER.mark, "m0");
  await result("/api/cards/2/archive", { method: "POST" });
  assert.equal(LEDGER.mark, "m1");
  await unmount();
});
