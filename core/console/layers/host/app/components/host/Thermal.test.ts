import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Thermal from "./Thermal.vue";
import type { HostView } from "../../utils/host.ts";

// What a row says, its parts apart as the eye reads them.
const text = (el: Element | null) => [...el!.querySelectorAll("span")].map((x) => x.textContent!.trim()).join(" ");

test("on Linux, a row per component: label, °C and level, with no gauge nor share", async () => {
  const thermal: HostView["thermal"] = {
    level: "bad", pressure: null,
    temperatures: [{ kind: "cpu", label: "Tdie", celsius: 96, level: "bad" }, { kind: "nvme", label: "Composite", celsius: 52.04, level: "ok" }],
  };
  const { find, findAll } = await mount(Thermal, { thermal });
  assert.equal(findAll(".host-thermal__row").length, 2);
  const cpu = find("[data-test=host-thermal-cpu-Tdie]")!;
  assert.equal(cpu.getAttribute("data-tone"), "bad");
  assert.equal(text(cpu), "cpu Tdie 96,0 °C critique");
  assert.match(text(find("[data-test=host-thermal-nvme-Composite]")), /52,0 °C/);
  assert.equal(find(".gauge"), null);
  assert.doesNotMatch(find("[data-test=host-thermal]")!.textContent!, /%/);
});

test("on a Mac, the pressure in words with its level", async () => {
  const { find, findAll } = await mount(Thermal, { thermal: { level: "warn", pressure: 1, temperatures: [] } });
  assert.equal(findAll(".host-thermal__row").length, 1);
  const row = find("[data-test=host-thermal-pressure]")!;
  assert.equal(row.getAttribute("data-tone"), "warn");
  assert.match(text(row), /modérée/);
});

test("nothing is drawn when there is no thermal", async () => {
  const { find } = await mount(Thermal, { thermal: null });
  assert.equal(find("[data-test=host-thermal]"), null);
});
