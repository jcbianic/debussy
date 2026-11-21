import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Measures from "./Measures.vue";
import type { HostView } from "../../utils/host.ts";

const GIB = 2 ** 30;
const host: HostView = {
  at: "2026-11-09T12:00:00Z", cores: 8, load: 2, cpu_wait: null, mem_total: 32 * GIB, mem_available: 8 * GIB, mem_used: 24 * GIB, swap_total: null, swap_used: null,
  disk_used: null, disk_free: null, level: "warn", strain: { level: "warn", said: "mémoire 87 %" }, thermal: null,
  measures: [{ key: "cpu", pct: 25, level: "ok", warn: 50, bad: 80 }, { key: "mem", pct: 87.4, level: "warn", warn: 85, bad: 95 }],
};

test("a gauge per measure read, tinted by its level, with the numbers behind it", async () => {
  const { find, findAll } = await mount(Measures, { host });
  assert.equal(findAll(".host-measure").length, 2);
  assert.equal(find("[data-test=host-measure-swap]"), null);
  const mem = find("[data-test=host-measure-mem]")!;
  assert.equal(mem.querySelector(".gauge")!.getAttribute("data-tone"), "warn");
  assert.equal(mem.querySelector(".gauge__center b")!.textContent, "87 %");
  assert.equal(mem.querySelector(".host-measure__detail")!.textContent, "24,0 Gio / 32,0 Gio");
});
