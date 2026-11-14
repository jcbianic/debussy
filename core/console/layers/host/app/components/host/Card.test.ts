import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Card from "./Card.vue";
import type { HostView } from "../../utils/host.ts";

const GIB = 2 ** 30;
const host: HostView = {
  at: "2026-11-09T07:57:50Z", cores: 4, load: 0.7, cpu_wait: 2, mem_total: 16 * GIB, mem_available: 2 * GIB, mem_used: 14 * GIB, swap_total: null, swap_used: null,
  disk_used: 10 * GIB, disk_free: 30 * GIB, level: "warn", strain: { level: "warn", said: "mémoire 88 %" },
  measures: [{ key: "cpu", pct: 17.5, level: "ok", warn: 50, bad: 80 }, { key: "mem", pct: 87.5, level: "warn", warn: 85, bad: 95 },
    { key: "disk", pct: 25, level: "ok", warn: 90, bad: 95 }],
};

test("the card says the machine's level and each measure's share", async () => {
  const { find, findAll } = await mount(Card, { host });
  const card = find("[data-test=host-card]")!;
  assert.equal(card.getAttribute("data-tone"), "warn");
  assert.equal(card.getAttribute("aria-label"), "Machine : machine à surveiller");
  assert.deepEqual(findAll(".host-card__value").map((v) => v.textContent!.replace(/\s+/g, " ").trim()), ["CPU18 %", "RAM88 %", "Disque25 %"]);
});

test("its popover gives each measure a bar tinted by its level, the numbers behind it, and the way to the history", async () => {
  const { find } = await mount(Card, { host });
  const mem = find("[data-test=host-pop-mem]")!;
  assert.equal(mem.querySelector(".host-pop__bar")!.getAttribute("data-tone"), "warn");
  assert.equal(mem.querySelector(".host-pop__fill")!.getAttribute("width"), "87.5");
  assert.equal(mem.querySelector(".host-pop__detail")!.textContent, "14,0 Gio / 16,0 Gio");
  assert.match(find("[data-test=host-pop]")!.textContent!, /relevé à 07:57 \(UTC\)/);
  assert.equal(find("[data-test=host-pop-link]")!.getAttribute("href"), "/observability/host");
});

test("nothing before the first read", async () => {
  const { find } = await mount(Card, { host: null });
  assert.equal(find("[data-test=host-card]"), null);
});
