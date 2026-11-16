import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { useInstance } from "./useInstance.ts";

startEach(import.meta.url);

const about = (debussy: string) => ({ debussy, checkout: null, commit: null, dev: null, instance: null, updatable: false });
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
