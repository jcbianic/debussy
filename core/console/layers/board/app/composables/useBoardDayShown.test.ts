import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, shallowRef, startEach } from "../../../../test/composable.ts";
import { useBoardDayShown } from "./useBoardDayShown.ts";

startEach(import.meta.url);

test("midnight carries along who follows the live end alone; who stepped back keeps their day", async () => {
  const today = shallowRef("2026-12-01"), asked = shallowRef(""), live = shallowRef(true);
  const { result: r, unmount } = await mountComposable(() => useBoardDayShown(() => asked.value, () => today.value, () => live.value));
  today.value = "2026-12-02";
  assert.equal(r.day.value, "2026-12-02");
  live.value = false;
  today.value = "2026-12-03";
  assert.equal(r.day.value, "2026-12-02");
  asked.value = "2026-11-20";
  assert.equal(r.day.value, "2026-11-20");
  asked.value = "";   // today asked for by name leaves the address
  r.take("2026-12-03");
  assert.equal(r.day.value, "2026-12-03");
  await unmount();
});
