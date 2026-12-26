import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import DayPick from "./DayPick.vue";

test("the day before, the day after and a date are asked of the page; nothing after today", async () => {
  const s = await mount(DayPick, { day: "2026-03-01", today: "2026-03-02" });
  const [before, after] = s.findAll("button") as HTMLButtonElement[];
  const date = s.find("input[type=date]") as HTMLInputElement;
  assert.equal(date.value, "2026-03-01");
  before!.click();
  after!.click();
  date.value = "2026-01-15";
  date.dispatchEvent(new Event("change", { bubbles: true }));
  assert.deepEqual(s.emitted.day, [["2026-02-28"], ["2026-03-02"], ["2026-01-15"]]);
  await s.set({ day: "2026-03-02" });
  assert.equal(after!.disabled, true);
});
