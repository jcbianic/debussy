import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { homeBand, homeHealth } from "../../utils/home.ts";
import { inLanguage, tongueOf } from "../../../test/i18n.ts";
import Band from "./Band.vue";
const FR_TONGUE = tongueOf("fr");

const capacity = { running: 1, cap: 3, waiting: 0, paused: false, budget_held: false };
const health = (o: Record<string, unknown> = {}) => homeHealth({ capacity, host: { level: "ok" }, quota: { level: "ok" }, held: "", ...o } as never, FR_TONGUE);
const quota = { level: "ok", reading: { windows: [{ used: 0.62, reset: false }] } };
const props = (o: { band?: Record<string, unknown>; health?: unknown; filter?: string; loading?: boolean } = {}) => ({
  band: homeBand({ loading: o.loading ?? false, hand: 2, cards: 1, agent: 1, queued: 0, failed: 3, calm: false, quota: quota as never, ...o.band }, FR_TONGUE),
  health: o.health === undefined ? health() : o.health, filter: o.filter ?? "", loading: o.loading ?? false,
});

test("the light says its reason and leads to the tab that watches the worst part", async () => {
  const { find } = await mount(Band, props({ health: health({ host: { level: "warn" } }) }));
  assert.equal(find("[data-test=home-health]")!.getAttribute("data-level"), "warn");
  assert.match(find("[data-test=home-health-said]")!.textContent!, /À surveiller : machine, machine à surveiller/);
  assert.equal(find("[data-test=home-health]")!.getAttribute("href"), "/observability/host");
});

test("green only when everything was read and fine, unknown when a reading failed", async () => {
  const ok = await mount(Band, props());
  assert.equal(ok.find("[data-test=home-health]")!.getAttribute("data-level"), "ok");
  assert.equal(ok.find("[data-test=home-health-said]")!.textContent, "Ça tourne.");
  const unknown = await mount(Band, props({ health: health({ quota: null }) }));
  assert.equal(unknown.find("[data-test=home-health]")!.getAttribute("data-level"), "unknown");
});

test("each counter is a button that says whether it is pressed, and pressing it emits its filter", async () => {
  const { find, findAll, emitted, set } = await mount(Band, props({ filter: "failed" }));
  const buttons = findAll("button[data-filter]");
  assert.deepEqual(buttons.map((b) => b.getAttribute("data-filter")), ["hand", "agent", "queued", "failed"]);
  assert.deepEqual(buttons.map((b) => b.getAttribute("aria-pressed")), ["false", "false", "false", "true"]);
  (find("[data-filter=agent]") as HTMLElement).click();
  assert.deepEqual(emitted.filter, [["agent"]]);
  await set({ filter: "hand" });
  assert.equal(find("[data-filter=hand]")!.getAttribute("aria-pressed"), "true");
});

test("the figures are drawn with their tone, and a zero is marked as such", async () => {
  const { find } = await mount(Band, props());
  assert.equal(find("[data-filter=hand]")!.getAttribute("data-tone"), "human");
  assert.equal(find("[data-filter=hand] .band__n")!.textContent, "2");
  assert.equal(find("[data-filter=hand]")!.getAttribute("title"), "1 fil + 1 carte");
  assert.equal(find("[data-filter=failed]")!.getAttribute("data-tone"), "bad");
  assert.equal(find("[data-filter=queued]")!.hasAttribute("data-zero"), true);
  assert.equal(find("[data-filter=agent]")!.hasAttribute("data-zero"), false);
});

test("calm: the hand becomes a tick that says nothing awaits you, in the ok tone, and is not marked as a zero", async () => {
  const { find } = await mount(Band, props({ band: { hand: 0, agent: 0, failed: 0, calm: true } }));
  const hand = find("[data-filter=hand]")!;
  assert.equal(hand.getAttribute("data-tone"), "ok");
  assert.equal(hand.hasAttribute("data-zero"), false);
  assert.equal(hand.querySelector(".band__n")!.textContent, "✓");
  assert.match(hand.textContent!, /Rien ne vous attend/);
  assert.equal(find("[data-test=home-band]")!.getAttribute("data-calm"), "");
});

test("while the reads are not done the figures are dashes and the band says it is busy", async () => {
  const { find, findAll } = await mount(Band, props({ loading: true }));
  assert.deepEqual(findAll(".band__n").map((n) => n.textContent), ["–", "–", "–", "–"]);
  assert.equal(find("[data-test=home-band]")!.getAttribute("aria-busy"), "true");
});

test("a health not read yet judges nothing: no level, « Lecture… », a link that leads to the instance, and a band that says it is busy beside counters that are read", async () => {
  const { find, findAll, set } = await mount(Band, props({ health: null, band: { quota: undefined } }));
  const link = find("[data-test=home-health]")!;
  assert.deepEqual([link.hasAttribute("data-level"), link.getAttribute("href"), find("[data-test=home-health-said]")!.textContent], [false, "/instance", "Lecture…"]);
  assert.equal(find("[data-test=home-band]")!.getAttribute("aria-busy"), "true");
  assert.deepEqual(findAll(".band__n").map((n) => n.textContent), ["2", "1", "0", "3"]);
  assert.match(find("[data-test=home-quota]")!.textContent!, /–/);
  await set({ health: health() });
  assert.equal(find("[data-test=home-band]")!.hasAttribute("aria-busy"), false);
});

test("the quota is a gauge with its figure, its level and its meter value", async () => {
  const { find } = await mount(Band, props({ band: { quota: { level: "warn", reading: { windows: [{ used: 0.91, reset: false }] } } } }));
  const gauge = find("[data-test=home-quota] [role=meter]")!;
  assert.equal(gauge.getAttribute("aria-valuenow"), "91");
  assert.equal(gauge.getAttribute("data-level"), "warn");
  assert.match(find("[data-test=home-quota]")!.textContent!, /91 %/);
});

test("a quota not measured or not readable draws no gauge and says why", async () => {
  const none = await mount(Band, props({ band: { quota: { level: "neutral", reading: null } } }));
  assert.equal(none.find("[role=meter]"), null);
  assert.match(none.find("[data-test=home-quota]")!.textContent!, /pas encore mesuré/);
  const bad = await mount(Band, props({ band: { quota: null } }));
  assert.equal(bad.find("[role=meter]"), null);
  assert.match(bad.find("[data-test=home-quota]")!.textContent!, /lecture impossible/);
});

test("the place for « + Demande » is a slot, empty until a demand can be made", async () => {
  const empty = await mount(Band, props());
  assert.equal(empty.find("[data-test=home-demand]")!.children.length, 0);
  const filled = await mount(Band, props(), { demand: () => "Demande" });
  assert.equal(filled.find("[data-test=home-demand]")!.textContent, "Demande");
});

test("in English, the counters and the quota are in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Band, { ...props({ band: { hand: 0, agent: 0, failed: 0, calm: true } }), band: homeBand({ loading: false, hand: 0, cards: 0, agent: 0, queued: 0, failed: 0, calm: true, quota: null }, tongueOf("en")) });
    assert.match(find("[data-filter=hand]")!.textContent!, /Nothing awaits you/);
    assert.match(find("[data-test=home-quota]")!.textContent!, /Quota/);
  });
});
