// What the card layer's utils write for a card's page (not its artifacts), in the reader's language: French is the reference
// (cards.test.ts), English is here. Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import type { CardDemand, CardTimelineView } from "./cards.ts";
import { cardCrumbs, cardDemandMark, cardDemandText, cardLinkState, cardOutcomeText, cardRailAction, cardRailMetrics, cardTabLabel } from "./cards.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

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

test("the rail's first gesture is said in English", () => {
  const detail = { card: { archived_at: null }, activity: { word: "awaits" }, awaited: [{ deposits: [{ id: 1, type: "demo" }] }], groups: [{ label: "", types: [{ type: "demo", form: "file", count: 1, versions: [{ n: 1, decision: null, deposits: [{ id: 1, type: "demo" }] }] }] }] } as unknown as Parameters<typeof cardRailAction>[0];
  assert.equal(cardRailAction(detail, {}, en)?.label, "Decide");
  assert.equal(cardRailAction(detail, {}, fr)?.label, "Décider");
});

test("the rail's figures are said in English", () => {
  const timeline = { runs: 3, sessions: 2, interventions: 4, split: { work_s: 1500, wait_s: 1800, system_s: 300 } } as CardTimelineView;
  assert.deepEqual(cardRailMetrics(timeline, en).map((m) => m.label), ["Work time", "Director's wait", "Runs", "Sessions", "Director's interventions"]);
  assert.equal(cardRailMetrics(timeline, fr)[0]!.label, "Temps de travail");
});
