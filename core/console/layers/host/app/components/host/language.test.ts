// The Host brick's presenters in English: the words are the catalogue's, the plurals agree, the numbers use the reader's decimal mark.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Card from "./Card.vue";
import Chart from "./Chart.vue";
import Measures from "./Measures.vue";
import type { HostHistoryView, HostView } from "../../utils/host.ts";

const GIB = 2 ** 30;
const host = (cores: number): HostView => ({
  at: "2026-11-09T07:57:50Z", cores, load: 0.7, cpu_wait: 2, mem_total: 16 * GIB, mem_available: 2 * GIB, mem_used: 14.5 * GIB, swap_total: null, swap_used: null,
  disk_used: 10 * GIB, disk_free: 30 * GIB, level: "warn", strain: { level: "warn", said: "" }, thermal: null,
  measures: [{ key: "cpu", pct: 17.5, level: "ok", warn: 50, bad: 80 }, { key: "mem", pct: 87.5, level: "warn", warn: 85, bad: 95 }, { key: "disk", pct: 25, level: "ok", warn: 90, bad: 95 }],
});
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("the card and the measures say the machine's level, its shares and the numbers behind them in English", async () => {
  await inLanguage("en", async () => {
    const card = await mount(Card, { host: host(4) });
    assert.equal(card.find("[data-test=host-card]")!.getAttribute("aria-label"), "Machine: machine to watch");
    assert.deepEqual(card.findAll(".host-card__value").map((v) => text(v)), ["CPU18 %", "RAM88 %", "Disk25 %"]);
    assert.match(text(card.find("[data-test=host-pop]")), /machine to watchread at \d\d:\d\d/);
    assert.equal(text(card.find("[data-test=host-pop-cpu] .host-pop__detail")), "load 0.70 / 4 cores · wait 2.0 %");
    assert.equal(text(card.find("[data-test=host-pop-mem] .host-pop__detail")), "14.5 GiB / 16.0 GiB");
    assert.equal(text(card.find("[data-test=host-pop-disk] .host-pop__detail")), "30.0 GiB free");
    assert.equal(text(card.find("[data-test=host-pop-link]")), "See the history");
    assert.equal(text((await mount(Measures, { host: host(1) })).find("[data-test=host-measure-cpu] .host-measure__detail")), "load 0.70 / 1 core · wait 2.0 %");
  });
});

test("the history says its step, its period and its legend in English", async () => {
  const history: HostHistoryView = { period: "24h", step: 300, start: "2026-11-08T12:00:00Z", end: "2026-11-09T12:00:00Z", since: "2026-11-09T10:00:00Z", points: [{ at: "2026-11-09T10:00:00Z", cpu: 20, mem: 50, swap: null, disk: 90, cpu_c: 55, nvme_c: null, pressure: null, gap: false }] };
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Chart, { history, modelValue: "24h" });
    assert.equal(text(find("h2")), "History");
    assert.match(text(find("[data-test=host-history-status]")), /^One point every 5 min, since /);
    assert.deepEqual([...findAll(".line-chart")[0]!.querySelectorAll(".line-chart__legend li")].map((li) => text(li)), ["CPU", "Memory", "Swap", "Disk", "from 0 to 100 % used"]);
    assert.deepEqual(findAll("[data-test=host-history-thermal] .line-chart__legend li").map((li) => text(li)), ["CPU", "NVMe", "in °C"]);
    assert.match(text((await mount(Chart, { history: { ...history, points: [] }, modelValue: "7d" })).find("[data-test=host-history-status]")), /^No reading yet/);
  });
});

test("the thermal line is in English: degrees on Linux, the pressure in words on a Mac", async () => {
  const line = async (thermal: HostView["thermal"]) => (await mount(Card, { host: { ...host(4), thermal } })).findAll("[data-test=host-pop-thermal] span").map((x) => text(x)).join(" ").trim();
  await inLanguage("en", async () => {
    assert.equal(await line({ level: "ok", pressure: null, temperatures: [{ kind: "cpu", label: "Tdie", celsius: 52, level: "ok" }] }), "Temperature 52.0 °C cpu Tdie");
    assert.equal(await line({ level: "warn", pressure: 1, temperatures: [] }), "Temperature pressure moderate");
  });
});
