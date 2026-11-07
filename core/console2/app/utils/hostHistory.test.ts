import { test } from "node:test";
import assert from "node:assert/strict";
import type { HostHistoryView } from "../../contract-guildery/host-history.ts";
import { segments } from "./hostHistory.ts";

// Des fixtures à la main, à la forme de GET /api/host/history : jamais recalculées par le code qu'elles éprouvent.
const view = (points: HostHistoryView["points"], stepS = 300): HostHistoryView => ({ period: "24h", source: "fine", stepS, since: points[0]?.at ?? null, points });
const T0 = Date.parse("2026-11-06T10:00:00+01:00");
const at = (min: number) => new Date(T0 + min * 60_000).toISOString();

test("trois relevés à 5 min d'écart : un seul tracé", () => {
  const v = view([{ at: at(0), mem_avail_pct: 60 }, { at: at(5), mem_avail_pct: 58 }, { at: at(10), mem_avail_pct: 55 }]);
  assert.deepEqual(segments(v, "mem"), [[{ t: T0, v: 60 }, { t: T0 + 300_000, v: 58 }, { t: T0 + 600_000, v: 55 }]]);
});

test("un trou de 20 min coupe le tracé en deux : on ne relie pas ce qu'on n'a pas mesuré", () => {
  const v = view([{ at: at(0), mem_avail_pct: 60 }, { at: at(5), mem_avail_pct: 58 }, { at: at(25), mem_avail_pct: 50 }, { at: at(30), mem_avail_pct: 49 }]);
  assert.deepEqual(segments(v, "mem").map((s) => s.length), [2, 2]);
});

test("un relevé sans swap_pct coupe la courbe du swap, sans jamais valoir 0", () => {
  const v = view([{ at: at(0), swap_pct: 10 }, { at: at(5) }, { at: at(10), swap_pct: 12 }]);
  const s = segments(v, "swap");
  assert.deepEqual(s, [[{ t: T0, v: 10 }], [{ t: T0 + 600_000, v: 12 }]]);
  assert.ok(s.flat().every((p) => p.v !== 0));
});

test("le CPU est la charge rapportée aux cœurs : 2 sur 4 cœurs, 50 %", () => {
  assert.deepEqual(segments(view([{ at: at(0), load: 2, cores: 4 }]), "cpu"), [[{ t: T0, v: 50 }]]);
});

test("sans cœurs (ou sans charge), pas de point CPU", () => {
  assert.deepEqual(segments(view([{ at: at(0), load: 2 }, { at: at(5), cores: 4 }]), "cpu"), []);
});

test("l'historique horaire tolère un écart d'une heure, pas de trois", () => {
  const h = (n: number) => new Date(T0 + n * 3_600_000).toISOString();
  const v = view([{ at: h(0), swap_pct: 1 }, { at: h(1), swap_pct: 2 }, { at: h(4), swap_pct: 3 }], 3600);
  assert.deepEqual(segments(v, "swap").map((s) => s.length), [2, 1]);
});

test("un historique vide : aucun tracé", () => {
  assert.deepEqual(segments(view([]), "cpu"), []);
});
