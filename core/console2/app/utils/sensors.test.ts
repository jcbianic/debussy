import { test } from "node:test";
import assert from "node:assert/strict";
import { sensorMetrics, sensorsNotice, swapLevel, tempLevel } from "./sensors.ts";

const NOW = Date.parse("2026-10-29T10:00:00Z");
const s = { source: "macmon" as const, at: "2026-10-29T09:59:30Z", cpu: { e: { percent: 76, mhz: 1963 }, p: { percent: 45 } }, gpu: { percent: 8, mhz: 396 }, powerW: { cpu: 5.4, gpu: 0.1, total: 5.5, system: 26.1 }, tempC: { cpu: 91.1 }, mem: { usedGb: 11.1, totalGb: 16, swapUsedGb: 3.2, swapTotalGb: 4 } };

test("seuils : température et swap", () => {
  assert.deepEqual([tempLevel(70), tempLevel(85), tempLevel(95)], ["ok", "warn", "bad"]);
  assert.deepEqual([swapLevel(1, 4), swapLevel(3.2, 4), swapLevel(3.8, 4), swapLevel(1, 0)], ["ok", "warn", "bad", "ok"]);
});
test("avis : rien hors Apple Silicon, l'installation quand macmon manque, l'âge de la dernière mesure en cas d'erreur", () => {
  assert.equal(sensorsNotice(undefined, undefined, NOW), undefined);
  assert.equal(sensorsNotice(undefined, { state: "off", reason: "x" }, NOW), undefined);
  assert.deepEqual(sensorsNotice(undefined, { state: "missing", reason: "pas installé" }, NOW), { kind: "install", text: "pas installé", command: "brew install macmon" });
  assert.deepEqual(sensorsNotice(undefined, { state: "error", reason: "délai" }, NOW), { kind: "error", text: "délai" });
  assert.deepEqual(sensorsNotice(s, { state: "error", reason: "délai" }, NOW), { kind: "stale", text: "délai. Dernière mesure il y a 30 s." });
  assert.match((sensorsNotice(s, { state: "error", reason: "d" }, NOW + 600_000) as { text: string }).text, /11 min/);
});
test("mesures : seulement celles que macmon donne, dans l'ordre, avec leur niveau", () => {
  const m = sensorMetrics(s);
  assert.deepEqual(m.map((x) => x.key), ["power", "e", "p", "gpu", "temp", "swap"]);
  assert.equal(m[0]!.value, "5,5 W"); assert.equal(m[0]!.sub, "CPU 5,4 W · GPU 0,1 W · machine entière 26 W");
  assert.deepEqual([m[4]!.value, m[4]!.level, m[5]!.level], ["91 °C", "warn", "warn"]);
  assert.equal(m[2]!.sub, undefined);
  assert.deepEqual(sensorMetrics({ source: "macmon", at: "x", gpu: { percent: 1 } }).map((x) => x.key), ["gpu"]);
});
