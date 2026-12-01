import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Intake from "./Intake.vue";

const intake = { key: "intake:1", source: "idea", title: "Juger les captures au pouce", brief: "", board: "", group: "", type: "", triage: "raw", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director" };
const NOW = Date.parse("2026-12-01T10:00:00Z");

test("an intake says its title, its age and that it is raw, and no emitted id", async () => {
  const { find } = await mount(Intake, { intake, current: false, now: NOW });
  const row = find("[data-test=plan-intake]")!;
  assert.match(row.textContent ?? "", /Juger les captures au pouce/);
  assert.match(row.textContent ?? "", /brute/);
  assert.match(row.textContent ?? "", /il y a 3 j/);
  assert.doesNotMatch(row.textContent ?? "", /intake:1/);
});

test("the one in front is marked current, and choosing a row emits its key", async () => {
  const { find, emitted, set } = await mount(Intake, { intake, current: true, now: NOW });
  const row = find("[data-test=plan-intake]") as HTMLButtonElement;
  assert.equal(row.getAttribute("aria-current"), "true");
  row.click();
  assert.deepEqual(emitted.open, [["intake:1"]]);
  await set({ current: false });
  assert.equal(row.getAttribute("aria-current"), null);
});
