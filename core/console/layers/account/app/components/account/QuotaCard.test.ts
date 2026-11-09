import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import QuotaCard from "./QuotaCard.vue";

const reading = (windows: object[]) => ({ seen_at: "2026-11-09T09:00:00Z", windows, source: "probe", session_name: "" });
const win = (kind: string, used: number, status = "allowed") => ({ kind, used, resets_at: "", status, reset: false });

test("it shows each window's share, tinted by its level, and leads to the quota's tab of Observabilité", async () => {
  const { find, findAll } = await mount(QuotaCard, { quota: { reading: reading([win("five_hour", 0.2), win("seven_day", 0.77, "allowed_warning")]), fresh: true, probed_at: null, problem: "" } });
  const card = find("[data-test=quota-card]")!;
  assert.equal(card.getAttribute("href"), "/observability/quota");
  assert.equal(card.getAttribute("data-tone"), "warn");
  assert.equal(card.getAttribute("data-stale"), null);
  assert.deepEqual(findAll(".quota-card__value").map((v) => [v.textContent, v.getAttribute("data-tone")]), [["5 h20 %", "ok"], ["7 j77 %", "warn"]]);
});

test("a stale reading is dimmed; no reading, no card", async () => {
  const { find, set } = await mount(QuotaCard, { quota: { reading: reading([win("seven_day", 0.5)]), fresh: false, probed_at: null, problem: "" } });
  assert.equal(find("[data-test=quota-card]")!.getAttribute("data-stale"), "true");
  await set({ quota: { reading: null, fresh: false, probed_at: null, problem: "" } });
  assert.equal(find("[data-test=quota-card]"), null);
  await set({ quota: null });
  assert.equal(find("[data-test=quota-card]"), null);
});
