import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, ledOnceGone, nuxt, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { useInstance } from "./useInstance.ts";

startEach(import.meta.url);

const about = (debussy: string) => ({ debussy, checkout: null, commit: null, instance: null, updatable: false });
const check = (running: string) => ({ by: "tag", channel: "nightly", running, latest: "0.2.0-nightly.4", behind: [], up_to_date: true, source: "/up", checked_at: "2026-11-16T08:00:00Z" });

test("what runs is read again when the check says another version runs than the one the console read first", async () => {
  gateway.on("GET /api/instance", about("0.2.0-nightly.2"));
  gateway.on("GET /api/instance/update", check("0.2.0-nightly.2"));
  const { result, unmount } = await mountComposable(() => useInstance());
  await result.ready;
  assert.equal(result.about.value?.debussy, "0.2.0-nightly.2");

  gateway.on("GET /api/instance", about("0.2.0-nightly.4"));
  gateway.on("GET /api/instance/update", check("0.2.0-nightly.4"));
  await tick(300_000);
  await settle();
  assert.equal(result.about.value?.debussy, "0.2.0-nightly.4");
  await unmount();
});

test("567:C1 an update refused NO_TAKER says it in the console's words, does not navigate, opens no follow-up and reads the state again", async () => {
  gateway.on("GET /api/instance", about("0.2.0"));
  gateway.on("GET /api/instance/update", check("0.2.0"));
  gateway.on("POST /api/instance/update", () => { throw gateway.failure(409, "no taker", "NO_TAKER"); });
  const { result, unmount } = await mountComposable(() => useInstance());
  await result.ready;
  nuxt.refreshed.length = 0;
  assert.equal(await result.apply(), false);
  assert.match(result.applyFailure.value, /^Mise à jour refusée : rien ne prend les demandes\./);
  assert.deepEqual(nuxt.refreshed, [["instance-upkeep"]]);
  assert.deepEqual(nuxt.navigations, []);
  assert.equal((nuxt.states.get("instance-transition") as { value: unknown } | undefined)?.value ?? null, null);
  await unmount();
});

test("an update asked leads to the instance's page from the one it is asked on, whichever the menu was opened on; who left before the answer stays where they went", async () => {
  gateway.on("GET /api/instance", about("0.2.0"));
  gateway.on("GET /api/instance/update", check("0.2.0"));
  gateway.on("POST /api/instance/update", {});
  const { result, unmount } = await mountComposable(() => useInstance());
  nuxt.route.path = "/boards/self";
  assert.equal(await result.apply(), true);
  assert.deepEqual(nuxt.navigations.splice(0), ["/instance"]);
  assert.deepEqual(await ledOnceGone("POST /api/instance/update", {}, result.apply), []);
  await unmount();
});
