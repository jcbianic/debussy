import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import QuotaCard from "./QuotaCard.vue";

const reading = (windows: object[]) => ({ seen_at: "2026-11-09T09:00:00Z", windows, source: "probe", session_name: "" });
const win = (kind: string, used: number, status = "allowed") => ({ kind, used, resets_at: "", status, reset: false, level: status === "allowed_warning" ? "warn" : "ok", target: null, pace: "unknown" });
const NONE = { email: "", seen: "", seen_at: null, differs: false };
const ACCOUNT = { logged_in: true, email: "jean@example.org", organization: "", plan: "max", provider: "", method: "", expires_at: "", expected: NONE, login: null };
const base = { account: null, leaving: false, failure: "" };
const OTHER = { email: "jean@example.org", seen: "marie@example.org", seen_at: "2026-11-09T09:00:00Z", differs: true };

test("it shows each window's share, tinted by its level, and is a button, not a link", async () => {
  const { find, findAll } = await mount(QuotaCard, { ...base, quota: { reading: reading([win("five_hour", 0.2), win("seven_day", 0.77, "allowed_warning")]), level: "warn", fresh: true, probed_at: null, problem: "", expected: NONE } });
  const card = find("[data-test=quota-card]")!;
  assert.equal(card.tagName, "BUTTON");
  assert.equal(card.getAttribute("href"), null);
  assert.equal(card.getAttribute("data-tone"), "warn");
  assert.equal(card.getAttribute("data-stale"), null);
  assert.deepEqual(findAll(".quota-card__value").map((v) => [v.textContent, v.getAttribute("data-tone")]), [["5 h20 %", "ok"], ["7 j77 %", "warn"]]);
});

test("a stale reading is dimmed; no reading, no card", async () => {
  const { find, set } = await mount(QuotaCard, { ...base, quota: { reading: reading([win("seven_day", 0.5)]), level: "ok", fresh: false, probed_at: null, problem: "", expected: NONE } });
  assert.equal(find("[data-test=quota-card]")!.getAttribute("data-stale"), "true");
  await set({ quota: { reading: null, level: "neutral", fresh: false, probed_at: null, problem: "", expected: NONE } });
  assert.equal(find("[data-test=quota-card]"), null);
  await set({ quota: null });
  assert.equal(find("[data-test=quota-card]"), null);
});

test("another account than the expected one is said, with a reading or without", async () => {
  const { find, set } = await mount(QuotaCard, { ...base, quota: { reading: reading([win("seven_day", 0.5)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: OTHER } });
  assert.match(find("[data-test=quota-card-other]")!.textContent!, /autre compte/);
  assert.match(find("[data-test=quota-card]")!.getAttribute("title")!, /connecté à marie@example\.org, mais cette instance attend jean@example\.org/);
  await set({ quota: { reading: null, level: "neutral", fresh: false, probed_at: null, problem: "", expected: OTHER } });
  assert.notEqual(find("[data-test=quota-card-other]"), null);
  await set({ quota: { reading: reading([win("seven_day", 0.5)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: { ...OTHER, differs: false } } });
  assert.equal(find("[data-test=quota-card-other]"), null);
  assert.match(find("[data-test=quota-card]")!.getAttribute("title")!, /^Quota du compte/);
});

const mounted = (extra: object = {}) => mount(QuotaCard, { ...base, quota: { reading: reading([win("five_hour", 0.2), win("seven_day", 0.77, "allowed_warning")]), level: "warn", fresh: true, probed_at: null, problem: "", expected: NONE }, ...extra });

test("its popover marks each window's target on its bar and says the pace", async () => {
  const w = { ...win("seven_day", 0.77, "allowed_warning"), target: 0.5, pace: "above" };
  const { find, findAll } = await mounted({ account: ACCOUNT, quota: { reading: reading([win("five_hour", 0.2), w]), level: "warn", fresh: true, probed_at: null, problem: "", expected: NONE } });
  assert.deepEqual(findAll(".quota-pop__target").map((l) => l.getAttribute("x1")), ["50"]);
  assert.match(find("[data-test=quota-pop-seven_day] .quota-pop__detail")!.textContent!, /au-dessus de la cible \(cible 50 %\)/);
});

test("its popover gives the account, each window's bar and the way to the consumption", async () => {
  const { find, findAll } = await mounted({ account: ACCOUNT });
  assert.match(find("[data-test=quota-pop-who]")!.textContent!, /jean@example\.org/);
  assert.deepEqual(findAll(".quota-pop__fill").map((f) => f.getAttribute("width")), ["20", "77"]);
  assert.equal(find("[data-test=quota-pop-seven_day] .quota-pop__bar")!.getAttribute("data-tone"), "warn");
  assert.equal(find("[data-test=quota-pop-link]")!.getAttribute("href"), "/observability/quota");
  assert.equal(find("[data-test=quota-pop-account]"), null);
});

test("it logs out in two steps, and says why it could not", async () => {
  const { find, emitted, set } = await mounted({ account: ACCOUNT });
  (find("[data-test=account-logout]") as HTMLElement).click();
  await set({});
  const logouts = () => emitted.logout?.length ?? 0;
  assert.equal(logouts(), 0);
  (find("[data-test=account-logout-confirm]") as HTMLElement).click();
  assert.equal(logouts(), 1);
  await set({ failure: "une session tourne" });
  assert.match(find("[data-test=quota-pop]")!.textContent!, /une session tourne/);
});

test("logged out, or not read yet, there is nothing to log out of; another account leads to the Compte page", async () => {
  const { find, set } = await mounted();
  assert.equal(find("[data-test=account-logout]"), null);
  assert.match(find("[data-test=quota-pop-who]")!.textContent!, /Compte non lu/);
  await set({ account: { ...ACCOUNT, logged_in: false, email: "" } });
  assert.match(find("[data-test=quota-pop-who]")!.textContent!, /déconnecté/);
  await set({ account: ACCOUNT, quota: { reading: reading([win("seven_day", 0.5)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: OTHER } });
  assert.equal(find("[data-test=quota-pop-account]")!.getAttribute("href"), "/account");
  assert.match(find("[data-test=quota-pop-other]")!.textContent!, /marie@example\.org/);
});

const PACING = (over: object = {}) => ({ mode: "burn", kind: "seven_day", set_at: null, held: "", ...over });
const withPacing = (pacing: object, extra: object = {}) => mounted({ account: ACCOUNT, quota: { reading: reading([win("five_hour", 0.2), win("seven_day", 0.62)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: NONE, pacing, ...extra } });

test("its popover asks for the pace: the mode, and in target mode the window followed", async () => {
  const { find, emitted, set } = await withPacing(PACING());
  assert.equal(find("[data-test=quota-pace-window]"), null);  // burn: no window to choose
  (find("[data-test=quota-pace-target]") as HTMLElement).click();
  assert.deepEqual(emitted.pace, [["target", "seven_day"]]);  // the window kept
  await set({ quota: { reading: reading([win("seven_day", 0.62)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: NONE, pacing: PACING({ mode: "target" }) } });
  (find("[data-test=quota-pace-kind-five_hour]") as HTMLElement).click();
  assert.deepEqual(emitted.pace.at(-1), ["target", "five_hour"]);
  (find("[data-test=quota-pace-kind-seven_day]") as HTMLElement).click();
  assert.deepEqual(emitted.pace.at(-1), ["target", "seven_day"]);
  (find("[data-test=quota-pace-burn]") as HTMLElement).click();
  assert.deepEqual(emitted.pace.at(-1), ["burn", "seven_day"]);
});

test("its popover says what the pace holds, or that it is within the target, and that use outside Debussy counts", async () => {
  const { find, set } = await withPacing(PACING({ mode: "target", held: "rythme dépassé : 7 j à 62 % pour une cible de 48 % : en attente" }));
  assert.match(find("[data-test=quota-pace-state]")!.textContent!, /rythme dépassé : 7 j à 62 %/);
  assert.match(find("[data-test=quota-pace-outside]")!.textContent!, /terminal.*claude\.ai/);
  await set({ quota: { reading: reading([win("seven_day", 0.4)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: NONE, pacing: PACING({ mode: "target" }) } });
  assert.match(find("[data-test=quota-pace-state]")!.textContent!, /dans la cible/);
  await set({ quota: { reading: reading([win("seven_day", 0.4)]), level: "ok", fresh: true, probed_at: null, problem: "", expected: NONE, pacing: PACING() } });
  assert.equal(find("[data-test=quota-pace-state]"), null);  // burn holds nothing to say
});

test("in target mode the card stays reachable without a reading; in burn it has nothing to show", async () => {
  const none = { reading: null, level: "neutral", fresh: false, probed_at: null, problem: "", expected: NONE };
  const { find, set } = await mount(QuotaCard, { ...base, quota: { ...none, pacing: PACING({ mode: "target" }) } });
  assert.notEqual(find("[data-test=quota-card]"), null);
  assert.notEqual(find("[data-test=quota-pace-burn]"), null);
  await set({ quota: { ...none, pacing: PACING() } });
  assert.equal(find("[data-test=quota-card]"), null);
});
