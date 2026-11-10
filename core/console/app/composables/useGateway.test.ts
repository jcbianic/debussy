import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, startEach } from "../../test/composable.ts";
import { useGateway } from "./useGateway.ts";

startEach(import.meta.url);

test("a read refused because the Director's session is over leads back to the door, the page shown kept", async () => {
  Object.assign(nuxt.route, { path: "/boards/self", fullPath: "/boards/self?view=x" });
  gateway.on("GET /api/boards", () => { throw gateway.failure(401, "la passerelle ne répond qu'au Directeur"); });
  const { result, unmount } = await mountComposable(() => useGateway());
  await assert.rejects(result("/api/boards"));   // the page still says the read failed
  assert.deepEqual(nuxt.navigations, [{ path: "/login", query: { then: "/boards/self?view=x" } }]);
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
