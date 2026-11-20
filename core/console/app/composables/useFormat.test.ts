import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../test/composable.ts";
import { useState } from "../../test/nuxt.ts";
import { localZone } from "../utils/format.ts";
import { useFormat } from "./useFormat.ts";

startEach(import.meta.url);

test("the formatters are bound to the reader's zone, and follow it when it changes", async () => {
  const { result, unmount } = await mountComposable(useFormat);
  result.zone.value = "UTC";
  assert.equal(result.hour("2026-11-08T13:05:00Z"), "13:05");
  assert.equal(result.shortTime("2026-11-08T13:05:00Z"), "08/11 13:05");
  assert.equal(result.dayTime("2026-11-08T13:05:00Z"), "8 nov., 13:05");
  result.zone.value = "Asia/Tokyo";   // what the reader's zone will do: every formatter follows it
  assert.equal(result.hour("2026-11-08T13:05:00Z"), "22:05");
  await unmount();
});

// The stub of `useCookie` keeps the cookie's value in the state `cookie:<name>`.
const withCookie = async (value: string | null) => {
  const { result, unmount } = await mountComposable(() => { useState("cookie:debussy-zone", () => value); return useFormat(); });
  return { zone: result.zone.value, unmount };
};

test("the zone comes from the cookie `debussy-zone` when it names a zone", async () => {
  const { zone, unmount } = await withCookie("Asia/Tokyo");
  assert.equal(zone, "Asia/Tokyo");
  await unmount();
});

test("with no cookie, or one that names no zone, it is the runtime's own", async () => {
  for (const value of [null, "", "n'importe quoi"]) {
    const { zone, unmount } = await withCookie(value);
    assert.equal(zone, localZone(), String(value));
    await unmount();
  }
});
