import { test } from "node:test";
import assert from "node:assert/strict";
import type { HostView } from "@contract";
import { hostOf, pressureOf } from "./host.ts";

const host: HostView = {
  at: "2026-10-28T10:00:00Z", name: "mac", os: "darwin", cores: 10, cpu: { percent: 30, load: [1, 2, 3] }, mem: { usedGb: 8, totalGb: 32 },
  sessions: { running: 1, shared: 1, reserved: 0, max: 4 },
};

test("sans échantillon, pas de machine", () => {
  assert.equal(hostOf(null), null);
});
test("les champs facultatifs absents le restent : disque, capteurs et leur statut ne sont jamais inventés", () => {
  const h = hostOf(host)!;
  assert.equal("diskFreeGb" in h, false);
  assert.equal("sensors" in h, false);
  assert.equal("sensorsStatus" in h, false);
  assert.equal(h.name, "mac");
});
test("les champs facultatifs présents sont repris tels quels", () => {
  const h = hostOf({ ...host, diskFreeGb: 120, sensorsStatus: { state: "missing", reason: "macmon absent" } })!;
  assert.equal(h.diskFreeGb, 120);
  assert.deepEqual(h.sensorsStatus, { state: "missing", reason: "macmon absent" });
});

test("sans machine mesurée, la pression est ok et à zéro", () => {
  assert.deepEqual(pressureOf(null), { level: "ok", cpu: 0, mem: 0, worst: 0 });
});
test("la pression est le pire du CPU et de la mémoire ; 70 % alerte, 90 % est critique", () => {
  assert.deepEqual(pressureOf(hostOf(host)), { level: "ok", cpu: 30, mem: 25, worst: 30 });
  assert.equal(pressureOf(hostOf({ ...host, mem: { usedGb: 23, totalGb: 32 } })).level, "warn");
  assert.deepEqual(pressureOf(hostOf({ ...host, cpu: { percent: 95, load: [1, 2, 3] } })), { level: "critical", cpu: 95, mem: 25, worst: 95 });
});
