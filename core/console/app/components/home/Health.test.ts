import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { homeHealth } from "../../utils/home.ts";
import Health from "./Health.vue";
import { tongueOf } from "../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const capacity = { running: 1, cap: 3, waiting: 0, paused: false, budget_held: false };
const health = (o: Record<string, unknown> = {}) => homeHealth({ capacity, host: { level: "ok" }, quota: { level: "ok" }, held: false, ...o } as never, FR_TONGUE);

test("the light says its level and its reason, and each part leads to its tab", async () => {
  const { find, findAll } = await mount(Health, { health: health({ host: { level: "warn" } }) });
  assert.equal(find("[data-test=home-health]")!.getAttribute("data-level"), "warn");
  assert.match(find("[data-test=home-health-said]")!.textContent!, /À surveiller : machine, machine à surveiller/);
  assert.deepEqual(findAll("a").map((a) => a.getAttribute("href")), ["/observability/sessions", "/observability/host", "/observability/quota", "/observability/queue"]);
  assert.equal(find("[data-test=home-health-host]")!.getAttribute("data-level"), "warn");
});

test("green only when everything was read and fine", async () => {
  const { find } = await mount(Health, { health: health() });
  assert.equal(find("[data-test=home-health]")!.getAttribute("data-level"), "ok");
  assert.equal(find("[data-test=home-health-said]")!.textContent, "Ça tourne.");
});

test("a reading that failed shows unknown, and says which", async () => {
  const { find } = await mount(Health, { health: health({ quota: null }) });
  assert.equal(find("[data-test=home-health]")!.getAttribute("data-level"), "unknown");
  assert.match(find("[data-test=home-health-said]")!.textContent!, /^État inconnu : quota/);
});
