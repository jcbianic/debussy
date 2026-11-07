import { test } from "node:test";
import assert from "node:assert/strict";
import type { TimelinePhaseView, TimelineView } from "@contract";
import { toCardDetail } from "./cardView.ts";
import { barSplit, fmtLines, fmtSec, frictionChips, phaseWidth, summaryText, summaryOf, timelineModel } from "./timeline.ts";

const phase = (label: string, rest: Partial<TimelinePhaseView> = {}): TimelinePhaseView => ({
  label, start: "2026-11-05T10:00:00Z", end: "2026-11-05T10:10:00Z", open: false, durationSec: 600, workSec: 600, waitSec: 0, systemSec: 0,
  raw: [], actors: [], agents: [], lands: [], checks: [], waits: [], signals: [], ...rest,
});
const tl = (rest: Partial<TimelineView> = {}): TimelineView => ({
  start: "2026-11-05T10:00:00Z", end: "2026-11-05T13:18:00Z", live: false, totalSec: 11880, workSec: 5040, waitSec: 4800, systemSec: 2040, costUsd: 7.26,
  heldSec: 780, friction: [], frictionCount: 0, phases: [], signals: [], runs: [], ...rest,
});

test("les durées se disent en français : secondes, minutes, heures", () => {
  assert.equal(fmtSec(8), "8 s");
  assert.equal(fmtSec(155), "2 min 35 s");
  assert.equal(fmtSec(300), "5 min");
  assert.equal(fmtSec(2940), "49 min");
  assert.equal(fmtSec(3720), "1 h 02");
  assert.equal(fmtSec(4320), "1 h 12");
  assert.equal(fmtSec(11880), "3 h 18");
  assert.equal(fmtSec(0), "0 s");
  assert.equal(fmtSec(undefined), "");
});

test("le bouton d'une phase repliée accorde « ligne » au singulier", () => {
  assert.equal(fmtLines(1), "1 ligne");
  assert.equal(fmtLines(7), "7 lignes");
});

test("la répartition d'une phase fait toujours 100, jamais NaN quand le total est nul", () => {
  // 5065 + 4828 + 2010 = 11903 s : 42,55 / 40,56 / 16,89 % ; le plus fort reste emporte le point manquant.
  assert.deepEqual(barSplit(5065, 4828, 2010), { work: 42, wait: 41, system: 17 });
  assert.deepEqual(barSplit(600, 0, 0), { work: 100, wait: 0, system: 0 });
  assert.deepEqual(barSplit(0, 0, 0), { work: 0, wait: 0, system: 0 });
  assert.deepEqual(barSplit(Number.NaN, -5, 0), { work: 0, wait: 0, system: 0 });
});

test("la largeur d'un bloc de phase est relative à la plus longue, jamais sous 2 %", () => {
  assert.equal(phaseWidth(3720, 3720), 100);
  assert.equal(phaseWidth(1860, 3720), 50);
  assert.equal(phaseWidth(10, 3720), 2);
  assert.equal(phaseWidth(10, 0), 0);
});

test("la phrase d'une carte livrée : durée, coût, puis où est passé le temps", () => {
  assert.equal(summaryText(summaryOf(tl(), { delivered: true })),
    "Livrée en 3 h 18, 7,26 $. Elle a attendu ta réponse 1 h 20 (40 %), travaillé 1 h 24 (43 %) et attendu le système 34 min (17 %).");
});

test("la phrase d'une carte en cours dit depuis quand, et l'attente du Directeur ouverte", () => {
  const live = tl({ live: true, totalSec: 4320, workSec: 4320, waitSec: 0, systemSec: 0, costUsd: 2.1,
    phases: [phase("validation", { open: true, waits: [{ start: "2026-11-05T10:00:00Z", end: "2026-11-05T10:12:00Z", kind: "ask", seconds: 720, open: true }] })] });
  assert.equal(summaryText(summaryOf(live, { delivered: false })), "En cours depuis 1 h 12, 2,10 $. Elle t'attend depuis 12 min.");
  const noCost = tl({ live: true, totalSec: 600, workSec: 600, waitSec: 0, systemSec: 0, costUsd: undefined });
  assert.equal(summaryText(summaryOf(noCost, { delivered: false })), "En cours depuis 10 min.");
});

test("une carte bloquée dit sa raison et ne compte pas le blocage en attente du Directeur", () => {
  const blocked = tl({ totalSec: 3120, workSec: 1695, waitSec: 0, systemSec: 1425, costUsd: undefined });
  assert.equal(summaryText(summaryOf(blocked, { delivered: false, blocked: "droit de capture manquant" })), "Bloquée après 52 min : droit de capture manquant.");
});

test("les signaux de friction se disent avec leur compte ; l'attente longue en toutes lettres", () => {
  const chips = frictionChips(tl({ friction: [{ kind: "refused", count: 4 }, { kind: "held", count: 3 }, { kind: "resume", count: 7 }, { kind: "long_wait", count: 1 }, { kind: "free_text", count: 1 }] }));
  assert.deepEqual(chips.map((c) => c.text), ["4 atterrissages refusés", "3 pools pleins · 13 min", "7 reprises de session", "Attente du Directeur > 20 min", "1 message hors verdict"]);
  assert.equal(chips[0]!.tone, "bad");
  assert.equal(frictionChips(tl({ friction: [{ kind: "refused", count: 1 }, { kind: "long_wait", count: 2 }] })).map((c) => c.text).join("|"), "1 atterrissage refusé|2 attentes du Directeur > 20 min");
  assert.deepEqual(frictionChips(tl()), []);
});

test("sans chronologie, le modèle est nul : le Journal garde sa liste d'aujourd'hui", () => {
  assert.equal(timelineModel(undefined, { delivered: false }), null);
});

test("une phase sans friction est repliée sur sa ligne d'agents, la phase en friction est dépliée avec ses essais", () => {
  const plan = phase("plan", { durationSec: 300, workSec: 300, costUsd: 0.67, agents: [
    { type: "architect", label: "Architecte", durationSec: 108, costUsd: 0.29, id: "a", source: "dag" },
    { type: "planner", label: "Planificateur", durationSec: 182, costUsd: 0.38, id: "b", source: "dag" },
  ] });
  const land = phase("atterrissage", { durationSec: 3720, workSec: 1140, waitSec: 1380, systemSec: 1200, costUsd: 0.42,
    lands: [{ at: "2026-11-05T10:05:00Z", outcome: "refused", reason: "test_pytest_passes en échec", code: 3, detail: "bin/test", testsSec: 195 }],
    signals: [{ kind: "refused", at: "2026-11-05T10:05:00Z", label: "test_pytest_passes en échec" }, { kind: "resume", at: "2026-11-05T10:06:00Z", label: "run 6" }],
    waits: [{ start: "2026-11-05T10:06:00Z", end: "2026-11-05T10:12:00Z", kind: "ask", seconds: 347, open: false }] });
  const m = timelineModel(tl({ phases: [plan, land] }), { delivered: true })!;
  const [p, a] = m.phases;
  assert.equal(p!.label, "Plan");
  assert.equal(p!.open, false);
  assert.equal(p!.fric, false);
  assert.equal(p!.compact, "architect 1 min 48 (≈ 0,29 $) · planner 3 min 02 (≈ 0,38 $)");
  assert.equal(p!.duration, "5 min");
  assert.equal(p!.cost, "0,67 $");
  assert.equal(p!.width, 8);
  assert.equal(a!.open, true);
  assert.equal(a!.fric, true);
  assert.equal(a!.duration, "1 h 02");
  assert.deepEqual(a!.split, { work: 31, wait: 37, system: 32 });
  const refusal = a!.rows.find((r) => r.refusal)!;
  assert.equal(refusal.text, "Atterrissage refusé : test_pytest_passes en échec");
  assert.equal(refusal.small, "code 3 · bin/test");
  assert.equal(refusal.chip?.text, "3 min 15 s");
  // Le refus n'est pas redit par son signal ; la reprise l'est.
  assert.equal(a!.rows.filter((r) => /refusé/.test(r.text)).length, 1);
  assert.ok(a!.rows.some((r) => r.text === "Reprise de session : run 6"));
  assert.ok(a!.rows.some((r) => r.text.startsWith("Attente du Directeur") && r.chip?.text === "5 min 47 s"));
});

test("les agents d'un même type se regroupent sur la ligne repliée : nombre, durée, coût", () => {
  const impl = phase("implémentation", { durationSec: 2534, workSec: 2534, agents: [1, 2, 3].map((n) => ({ type: "implementer", label: `tranche ${n}`, durationSec: 600, costUsd: 0.4, id: `i${n}`, source: "journal" as const })) });
  const m = timelineModel(tl({ phases: [impl] }), { delivered: true })!;
  assert.equal(m.phases[0]!.compact, "implementer ×3 : 30 min (≈ 1,20 $)");
});

test("une phase libre se range sous « Autre » et ne plante pas à durée nulle", () => {
  const m = timelineModel(tl({ phases: [phase("autre", { durationSec: 0, workSec: 0 })] }), { delivered: true })!;
  assert.equal(m.phases[0]!.label, "Autre");
  assert.deepEqual(m.phases[0]!.split, { work: 0, wait: 0, system: 0 });
  assert.equal(m.phases[0]!.width, 0);
});

test("la fiche garde la chronologie du cœur dans core ; une carte classique n'en a pas", () => {
  const T = tl({ phases: [phase("plan")] });
  assert.deepEqual(toCardDetail({ task: "2026-11-05-x1", rev: "r", timeline: T }, Date.parse("2026-11-05T14:00:00Z")).core?.timeline, T);
  assert.equal(toCardDetail({ task: "2026-11-05-x2", rev: "r" }, Date.parse("2026-11-05T14:00:00Z")).core?.timeline, undefined);
});
