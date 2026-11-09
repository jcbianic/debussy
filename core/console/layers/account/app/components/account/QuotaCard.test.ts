import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import QuotaCard from "./QuotaCard.vue";

const reading = (windows: object[]) => ({ seen_at: "2026-11-09T09:00:00Z", windows, source: "probe", session_name: "" });
const win = (kind: string, used: number, status = "allowed") => ({ kind, used, resets_at: "", status, reset: false, level: status === "allowed_warning" ? "warn" : "ok" });
const NONE = { email: "", seen: "", seen_at: null, differs: false };
const OTHER = { email: "jean@example.org", seen: "marie@example.org", seen_at: "2026-11-09T09:00:00Z", differs: true };

test("it shows each window's share, tinted by its level, and leads to the quota's tab of Observabilité", async () => {
  const { find, findAll } = await mount(QuotaCard, { quota: { reading: reading([win("five_hour", 0.2), win("seven_day", 0.77, "allowed_warning")]), level: "warn", fresh: true, probed_at: null, problem: "", expected: NONE } });
  const card = find("[data-test=quota-card]")!;
  assert.equal(card.getAttribute("href"), "/observability/quota");
  assert.equal(card.getAttribute("data-tone"), "warn");
  assert.equal(card.getAttribute("data-stale"), null);
  assert.deepEqual(findAll(".quota-card__value").map((v) => [v.textContent, v.getAttribute("data-tone")]), [["5 h20 %", "ok"], ["7 j77 %", "warn"]]);
});

test("a stale reading is dimmed; no reading, no card", async () => {
  const { find, set } = await mount(QuotaCard, { quota: { reading: reading([win("seven_day", 0.5)]), level: "ok", fresh: false, probed_at: null, problem: "", expected: NONE } });
  assert.equal(find("[data-test=quota-card]")!.getAttribute("data-stale"), "true");
  await set({ quota: { reading: null, level: "neutral", fresh: false, probed_at: null, problem: "", expected: NONE } });
  assert.equal(find("[data-test=quota-card]"), null);
  await set({ quota: null });
  assert.equal(find("[data-test=quota-card]"), null);
});

test("another account than the expected one is said, with a reading or without", async () => {
  const { find, set } = await mount(QuotaCard, { quota: { reading: reading([win("seven_day", 0.5)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: OTHER } });
  assert.match(find("[data-test=quota-card-other]")!.textContent!, /autre compte/);
  assert.match(find("[data-test=quota-card]")!.getAttribute("title")!, /connecté à marie@example\.org, mais cette instance attend jean@example\.org/);
  await set({ quota: { reading: null, level: "neutral", fresh: false, probed_at: null, problem: "", expected: OTHER } });
  assert.notEqual(find("[data-test=quota-card-other]"), null);
  await set({ quota: { reading: reading([win("seven_day", 0.5)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: { ...OTHER, differs: false } } });
  assert.equal(find("[data-test=quota-card-other]"), null);
  assert.match(find("[data-test=quota-card]")!.getAttribute("title")!, /^Quota du compte/);
});
