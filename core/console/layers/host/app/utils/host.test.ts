import { test } from "node:test";
import assert from "node:assert/strict";
import { hostDetail, hostHistoryStatus, hostSeries, hostThermalSeries, type HostHistoryView, type HostPoint, type HostView } from "./host.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const GIB = 2 ** 30;
const machine: HostView = {
  at: "2026-11-09T12:00:00Z", cores: 8, load: 2, cpu_wait: 1.5, mem_total: 32 * GIB, mem_available: 8 * GIB, mem_used: 24 * GIB, swap_total: null, swap_used: null,
  disk_used: 450 * GIB, disk_free: 50 * GIB, measures: [], level: "ok", strain: { level: "ok", said: "" }, thermal: null,
};
const point = (at: string, cpu: number | null, gap = false): HostPoint => ({ at, cpu, mem: null, swap: null, disk: null, cpu_c: null, nvme_c: null, pressure: null, gap });

test("a measure's numbers are said in French, and nothing for what was not read", () => {
  assert.equal(hostDetail(machine, "cpu", FR_TONGUE), "charge 2,00 / 8 cœurs · attente 1,5 %");
  assert.equal(hostDetail({ ...machine, cpu_wait: null }, "cpu", FR_TONGUE), "charge 2,00 / 8 cœurs");
  assert.equal(hostDetail(machine, "mem", FR_TONGUE), "24,0 Gio / 32,0 Gio");
  assert.equal(hostDetail(machine, "disk", FR_TONGUE), "50,0 Gio libres");
  assert.equal(hostDetail(machine, "swap", FR_TONGUE), "");
});

test("a line stops at a gap and where the measure was not read", () => {
  const points = [point("2026-11-09T10:00:00Z", 10), point("2026-11-09T10:05:00Z", 20), point("2026-11-09T10:10:00Z", null),
    point("2026-11-09T10:15:00Z", 30), point("2026-11-09T10:30:00Z", 40, true)];
  const [cpu, mem] = hostSeries(points, FR_TONGUE);
  assert.deepEqual([cpu!.key, cpu!.label, mem!.label], ["cpu", "CPU", "Mémoire"]);
  assert.deepEqual(cpu!.pieces.map((s) => s.map((p) => p.v)), [[10, 20], [30], [40]]);
  assert.deepEqual(mem!.pieces, []);
});

test("the history says its step and since when, or that it holds nothing yet", () => {
  const h: HostHistoryView = { period: "30d", step: 3600, start: "2026-10-10T12:00:00Z", end: "2026-11-09T12:00:00Z", since: "2026-11-09T08:12:00Z",
    points: [point("2026-11-09T08:00:00Z", 1)] };
  assert.equal(hostHistoryStatus(h, "UTC", FR_TONGUE), "Un point toutes les heures, depuis le 9 nov., 08:12.");
  assert.equal(hostHistoryStatus(h, "Europe/Paris", FR_TONGUE), "Un point toutes les heures, depuis le 9 nov., 09:12.");
  assert.equal(hostHistoryStatus({ ...h, step: 300 }, "UTC", FR_TONGUE), "Un point toutes les 5 min, depuis le 9 nov., 08:12.");
  assert.match(hostHistoryStatus({ ...h, points: [], since: null }, "UTC", FR_TONGUE), /^Pas encore de relevé/);
});

const hot = (at: string, cpu_c: number | null, nvme_c: number | null = null, gap = false): HostPoint => ({ ...point(at, null, gap), cpu_c, nvme_c });

test("the temperatures are a line per kind in °C, broken at a gap and where nothing was read, apart from the shares", () => {
  const points = [hot("2026-11-09T10:00:00Z", 50, 40), hot("2026-11-09T10:05:00Z", 60, 41), hot("2026-11-09T10:10:00Z", null, 42),
    hot("2026-11-09T10:15:00Z", 70, 43), hot("2026-11-09T10:30:00Z", 80, null, true)];
  const thermal = hostThermalSeries(points, FR_TONGUE)!;
  assert.deepEqual([thermal.max, thermal.grid], [100, [0, 25, 50, 75, 100]]);
  const [cpu, nvme] = thermal.series;
  assert.deepEqual([cpu!.key, cpu!.label, nvme!.label], ["cpu_c", "CPU", "NVMe"]);
  assert.deepEqual(cpu!.pieces.map((s) => s.map((p) => p.v)), [[50, 60], [70], [80]]);
  assert.deepEqual(nvme!.pieces.map((s) => s.map((p) => p.v)), [[40, 41, 42, 43]]);
  assert.deepEqual(hostSeries(points, FR_TONGUE)[0]!.pieces, []);
});

test("the scale grows past 100 °C rather than clipping, and nothing read draws nothing", () => {
  assert.equal(hostThermalSeries([hot("2026-11-09T10:00:00Z", 112)], FR_TONGUE)!.max, 125);
  assert.equal(hostThermalSeries([hot("2026-11-09T10:00:00Z", null)], FR_TONGUE), null);
  assert.equal(hostThermalSeries([], FR_TONGUE), null);
});

test("on a Mac the pressure is one line from 0 to 4", () => {
  const mac = (at: string, pressure: number | null, gap = false): HostPoint => ({ ...hot(at, null, null, gap), pressure });
  const thermal = hostThermalSeries([mac("2026-11-09T10:00:00Z", 0), mac("2026-11-09T10:05:00Z", 2), mac("2026-11-09T10:10:00Z", null), mac("2026-11-09T10:15:00Z", 1)], FR_TONGUE)!;
  assert.deepEqual([thermal.max, thermal.grid, thermal.series.map((s) => s.key)], [4, [0, 1, 2, 3, 4], ["pressure"]]);
  assert.deepEqual(thermal.series[0]!.pieces.map((s) => s.map((p) => p.v)), [[0, 2], [1]]);
});
