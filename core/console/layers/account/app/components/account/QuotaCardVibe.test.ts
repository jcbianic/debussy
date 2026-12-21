import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import QuotaCard from "./QuotaCard.vue";

const reading = (windows: object[], blank = "", source = "probe") => ({ seen_at: "2026-11-09T09:00:00Z", windows, source, session_name: "", blank });
const win = (kind: string, used: number, level = "ok", extra = {}) => ({ kind, used, resets_at: "2999-12-14T09:00:00Z", status: "allowed", reset: false, level, target: null, pace: "unknown", ...extra });
const NONE = { email: "", seen: "", seen_at: null, differs: false };
const claude = { reading: reading([win("five_hour", 0.34), win("seven_day", 0.61)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: NONE };
const vibe = (windows: object[], o: Record<string, unknown> = {}, blank = "") => ({ reading: reading(windows, blank, "provider"), level: "ok", fresh: true, probed_at: null, problem: "", expected: NONE, pacing: null, closed: null, ...o });
const month = (used: number, level = "ok", extra = {}) => win("month", used, level, { beyond: "refused", ...extra });
const BOTH = [{ harness: "claude", name: "Claude Code", added: true }, { harness: "vibe", name: "Mistral Vibe", added: true }];
const base = { providers: BOTH, account: null, leaving: false, failure: "", clock: () => Date.now() };
const values = (findAll: (s: string) => Element[]) => findAll(".quota-card__value").map((v) => [v.textContent, v.getAttribute("data-tone")]);

test("after 5 h and 7 j, a thin rule then the month, tinted by its level", async () => {
  const { find, findAll } = await mount(QuotaCard, { ...base, quota: claude, vibe: vibe([month(0.42)]) });
  assert.deepEqual(values(findAll), [["5 h34 %", "ok"], ["7 j61 %", "ok"], ["mois42 %", "ok"]]);
  assert.equal(find("[data-test=quota-card-vibe]")!.getAttribute("data-harness"), "vibe");
  assert.match(find("[data-test=quota-card-vibe]")!.getAttribute("title")!, /Mistral Vibe, forfait du mois/);
});

test("the dot takes the worst of both harnesses", async () => {
  const { find } = await mount(QuotaCard, { ...base, quota: claude, vibe: vibe([month(0.88, "warn")]) });
  assert.equal(find("[data-test=quota-card]")!.getAttribute("data-tone"), "warn");
  const bad = await mount(QuotaCard, { ...base, quota: claude, vibe: vibe([month(1, "bad", { status: "rejected" })], { closed: { kind: "month", until: "2999-12-14T09:00:00Z" } }) });
  assert.equal(bad.find("[data-test=quota-card]")!.getAttribute("data-tone"), "bad");
});

test("an API key, a refused key, no key, or an unread quota show no month in the pill", async () => {
  for (const v of [vibe([], {}, "billed"), vibe([], {}, "denied"), vibe([]), vibe([], { reading: null }), null]) {
    const { findAll } = await mount(QuotaCard, { ...base, quota: claude, vibe: v });
    assert.deepEqual(values(findAll).map((x) => x[0]), ["5 h34 %", "7 j61 %"]);
  }
});

test("the pill shows when only Mistral has something to say", async () => {
  const { find, findAll } = await mount(QuotaCard, { ...base, quota: null, vibe: vibe([month(0.42)]) });
  assert.deepEqual(values(findAll), [["mois42 %", "ok"]]);
  assert.ok(find("[data-test=quota-card]"));
  const none = await mount(QuotaCard, { ...base, quota: null, vibe: vibe([], {}, "billed") });
  assert.equal(none.find("[data-test=quota-card]"), null);
});

test("without the vibe prop the pill is Claude's alone", async () => {
  const { findAll, find } = await mount(QuotaCard, { ...base, quota: claude });
  assert.deepEqual(values(findAll).map((x) => x[0]), ["5 h34 %", "7 j61 %"]);
  assert.equal(find("[data-test=quota-card-vibe]"), null);
});

test("the popover has two titled groups, and the logout names Claude Code", async () => {
  const { find, findAll } = await mount(QuotaCard, { ...base, account: { logged_in: true, email: "jean@example.org", organization: "", plan: "max", provider: "", method: "", expires_at: "", expected: NONE, login: null }, quota: claude, vibe: vibe([month(0.42)]) });
  assert.deepEqual(findAll(".quota-pop__name").map((n) => n.textContent), ["Claude Code", "Mistral Vibe"]);
  assert.ok(find("[data-test=quota-pop-seven_day]"));
  assert.ok(find("[data-test=allowance-pop-month]"));
  assert.match(find("[data-test=account-logout]")!.textContent!, /Déconnecter Claude Code/);
});

test("the popover opens for Mistral alone, without Claude's group", async () => {
  const { find, findAll } = await mount(QuotaCard, { ...base, quota: null, vibe: vibe([month(0.42)]) });
  assert.deepEqual(findAll(".quota-pop__name").map((n) => n.textContent), ["Mistral Vibe"]);
  assert.equal(find("[data-test=quota-pop-who]"), null);
});
