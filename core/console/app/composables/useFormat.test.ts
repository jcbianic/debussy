import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../test/composable.ts";
import { useFormat } from "./useFormat.ts";

startEach(import.meta.url);

test("the formatters are bound to the reader's zone, UTC for now", async () => {
  const { result, unmount } = await mountComposable(useFormat);
  assert.equal(result.zone.value, "UTC");
  assert.equal(result.hour("2026-11-08T13:05:00Z"), "13:05");
  assert.equal(result.shortTime("2026-11-08T13:05:00Z"), "08/11 13:05");
  assert.equal(result.dayTime("2026-11-08T13:05:00Z"), "8 nov., 13:05");
  result.zone.value = "Europe/Paris";   // what the reader's zone will do: every formatter follows it
  assert.equal(result.hour("2026-11-08T13:05:00Z"), "14:05");
  await unmount();
});
