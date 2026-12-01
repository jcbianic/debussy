// What the card layer's utils write for a card's page (not its artifacts), in the reader's language: French is the reference
// (cards.test.ts), English is here. Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import type { CardDemand } from "./cards.ts";
import type { CardPhase, CardRow, CardTimelineView } from "./cardTimeline.ts";
import { cardCrumbs, cardDemandMark, cardDemandText, cardLinkState, cardOutcomeText, cardTabLabel } from "./cards.ts";
import { cardFrictionChips, cardPhaseLabel, cardPhaseWindow, cardRowText, cardTimelineSummary, cardWaitHint } from "./cardTimeline.ts";
import { cardRailAction } from "./cardRail.ts";
import { cardRailMetrics, cardTimeSplit } from "./cardTime.ts";
import { cardMeasureModules, type CardMeasure } from "./cardMeasure.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

const row = (o: Partial<CardRow>): CardRow => ({
  at: "2026-11-09T10:00:00Z", kind: "note", text: "", label: "", actor: "", actor_name: "", session: "", session_name: "", run: 0, status: "", seconds: 0,
  cost_usd: null, open: false, friction: false, job: 0, code: null, queued_s: 0, long_queue: false, detached: true, ...o,
});
const phase = (o: Partial<CardPhase>): CardPhase => ({
  state: "build", label: "Build", start: "2026-11-09T10:00:00Z", end: "2026-11-09T10:41:00Z", open: false, by: "director", by_name: "director",
  total_s: 2460, split: { work_s: 600, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 60 }, cost_usd: 1.2, rows: [], ...o,
});
const timeline = (o: Partial<CardTimelineView>): CardTimelineView => ({
  card: 1, lead: null, start: "", end: "", live: true, runs: 3, sessions: 2, interventions: 4, total_s: 3600, split: { work_s: 1500, job_run_s: 0, job_queued_s: 0, wait_s: 1800, system_s: 300 }, cost_usd: 1.7, waiting_s: 0,
  friction: [], phases: [], ...o,
});
const said = (parts: { text: string; bold?: boolean }[]) => parts.map((p) => (p.bold ? `*${p.text}*` : p.text)).join("");

test("the friction chips and the waits agree at 0, 1 and 2, in French and in English", () => {
  const failed = (n: number, tongue = en) => cardFrictionChips(timeline({ friction: [{ kind: "failed", count: n }] }), tongue)[0]!.text;
  assert.deepEqual([0, 1, 2].map((n) => failed(n)), ["0 failed runs", "1 failed run", "2 failed runs"]);
  assert.deepEqual([0, 1, 2].map((n) => failed(n, fr)), ["0 run en échec", "1 run en échec", "2 runs en échec"]);
  const green = (n: number, tongue = en) => cardFrictionChips(timeline({ friction: [{ kind: "not_green", count: n }] }), tongue)[0]!.text;
  assert.deepEqual([0, 1, 2].map((n) => green(n)), ["0 decisions not green", "1 decision not green", "2 decisions not green"]);
  assert.deepEqual([0, 1, 2].map((n) => green(n, fr)), ["0 décision pas verte", "1 décision pas verte", "2 décisions pas vertes"]);
  const long = (n: number, tongue = en) => cardFrictionChips(timeline({ friction: [{ kind: "long_wait", count: n }] }), tongue)[0]!.text;
  assert.deepEqual([1, 2].map((n) => long(n)), ["Director's wait > 20 min", "2 Director's waits > 20 min"]);
  assert.deepEqual([1, 2].map((n) => long(n, fr)), ["Attente du Directeur > 20 min", "2 attentes du Directeur > 20 min"]);
  const waits = (n: number, tongue = en) => cardWaitHint(timeline({ phases: [phase({ rows: Array.from({ length: n }, () => row({ kind: "wait", seconds: 1800 })) })] }), tongue);
  assert.deepEqual([0, 1, 2].map((n) => waits(n)), ["", "1 wait, the longest 30 min", "2 waits, the longest 30 min"]);
  assert.deepEqual([0, 1, 2].map((n) => waits(n, fr)), ["", "1 attente, la plus longue 30 min", "2 attentes, la plus longue 30 min"]);
});

test("the timeline's sentence, its phases and its rows are said in English", () => {
  assert.equal(said(cardTimelineSummary(timeline({}), "", en)), "In progress for *1 h 00*, *$1.70*.");
  assert.equal(said(cardTimelineSummary(timeline({ waiting_s: 720, cost_usd: 0 }), "", en)), "In progress for *1 h 00*. It has been waiting for you for *12 min*.");
  assert.equal(said(cardTimelineSummary(timeline({}), "success", en)), "Delivered in *1 h 00*, *$1.70*. It worked for *25 min* (42 %), waited for your answer for *30 min* (50 %) and waited for the system for *5 min* (8 %).");
  assert.equal(said(cardTimelineSummary(timeline({ live: false, split: { work_s: 0, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 0 } }), "", en)), "Archived after *1 h 00*, *$1.70*.");
  assert.equal(cardPhaseLabel(phase({ state: "", label: "" }), en), "Before its first state");
  assert.equal(cardPhaseWindow(phase({ open: true }), "UTC", en), "09/11 10:00 → now");
  assert.equal(cardRowText(row({ kind: "run", session_name: "card-1", run: 2, status: "failed" }), en), "card-1 · run 2 failed");
  assert.equal(cardRowText(row({ kind: "wait", text: "Verdict", open: true }), en), "Director's wait: Verdict (ongoing)");
  assert.equal(cardRowText(row({ kind: "run", session_name: "card-1", run: 2, status: "odd" }), en), "card-1 · run 2 odd", "a status the console does not know is shown as it is");
  assert.deepEqual(cardRailMetrics(timeline({}), en).map((m) => m.label), ["Runs", "Sessions", "Director's interventions"]);
  assert.equal(cardRailMetrics(timeline({}), fr)[0]!.label, "Runs");
  const lead = { work_s: 60, job_run_s: 60, job_queued_s: 0, wait_s: 60, system_s: 60, total_s: 240 };
  assert.deepEqual(cardTimeSplit(lead, en)!.parts.map((p) => p.label), ["Work", "Jobs", "Director's wait", "System"]);
  assert.deepEqual(cardTimeSplit(lead, fr)!.parts.map((p) => p.label), ["Travail", "Jobs", "Attente du Directeur", "Système"]);
});

test("a demand, an outcome, a pull request's state, a tab and a trail are said in English", () => {
  const demand = { type: "spec", type_label: "Spec", required: true, deposited: false, missing: true, state_label: "Framing", always: true } as CardDemand;
  assert.equal(cardDemandMark([demand], "spec", en), "asked for · required · missing");
  assert.equal(cardDemandText(demand, en), "Spec · required · missing · for Framing · a deposit after the request is also required by the board");
  assert.equal(cardDemandMark([{ ...demand, required: false, deposited: true, missing: false }], "spec", fr), "demandé · facultatif · déposé");
  assert.deepEqual(["success", "failure", ""].map((o) => cardOutcomeText(o, en)), ["finished, succeeded", "finished, failed", "in progress"]);
  assert.deepEqual(["open", "merged", "closed"].map((s) => cardLinkState(s, en)!.label), ["Open", "Merged", "Closed"]);
  assert.equal(cardLinkState("merged", fr)!.label, "Fusionnée");
  assert.deepEqual(["journal", "diff", "timeline", "echange"].map((t) => cardTabLabel(t, [], en)), ["Journal", "Diff", "Timeline", "Talk"]);
  assert.equal(cardCrumbs({ id: 1, title: "T", board: "self" }, "Self", "timeline", [], en)[2]!.label, "Timeline");
});

test("the rail's first gesture and the quality rows are said in English, and an absent reading says so", () => {
  const detail = { card: { archived_at: null }, activity: { word: "awaits" }, awaited: [{ deposits: [{ id: 1, type: "demo" }] }], groups: [{ label: "", types: [{ type: "demo", form: "file", count: 1, versions: [{ n: 1, decision: null, deposits: [{ id: 1, type: "demo" }] }] }] }] } as unknown as Parameters<typeof cardRailAction>[0];
  assert.equal(cardRailAction(detail, {}, en)?.label, "Decide");
  assert.equal(cardRailAction(detail, {}, fr)?.label, "Décider");
  const r = (metric: string, card: unknown, repo: unknown, files: string[] = [], reads = "absent") => ({ metric, card, repo, files, head: null, reads, why: "" });
  const m = (rows: unknown[]) => ({ at: "", commit: "", dirty: false, suite: "full", reference: null, rows }) as unknown as CardMeasure;
  const rows = cardMeasureModules(m([
    r("coverage", [{ name: "total_delta", value: 0.2 }], [{ name: "total", value: 98.4 }, { name: "patch_covered", value: 12 }]),
    r("hotspots", [{ name: "touched", value: 2 }], [{ name: "top5_share", value: 0.93 }], ["a.py"]),
    r("tests", [{ name: "time.total_delta", value: 20 }], [{ name: "slow", value: 3 }]),
    r("complexity", null, [{ name: "python", value: 22 }]),
    r("lines", [{ name: "source_grown", value: 4 }, { name: "test_p95", value: 9 }], null),
  ]), en, 8);
  assert.deepEqual(rows.map((x) => x.label), ["Patch coverage", "Hotspots touched", "Tests added", "Complex functions", "Net lines"]);
  assert.deepEqual(rows[0]!.detail, ["Δ overall +0,2 pt", "overall 98,4 % · patch lines covered 12"]);
  assert.deepEqual(rows[1]!.detail, ["hotspots touched 2", "share of the top 5 93 %"]);
  assert.deepEqual(rows[2]!.detail, ["Δ total duration +20 s", "over 1 s 3"]);
  assert.deepEqual(rows[3]!.detail, ["Python 22"]);
  assert.deepEqual(rows[4]!.detail, ["source grows above the p95 4 · test p95 9"]);
  assert.equal(cardMeasureModules(m([r("lines", null, null)]), fr, 8)[0]!.figure, "absente");
});
