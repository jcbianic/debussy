import { test } from "node:test";
import assert from "node:assert/strict";
import { cardHeldModel } from "./cardHeld.ts";
import type { CardHeldDecision, CardHeldReason } from "./cards.ts";

const reason = (kind: CardHeldReason["kind"], who: CardHeldReason["who"], extra: Partial<CardHeldReason> = {}): CardHeldReason => ({ kind, who, what: "", type: "", label: "", count: 0, line: 0, ...extra });
const held = (...reasons: CardHeldReason[]): CardHeldDecision => ({ id: "framing", label: "Valider le cadrage", on: [], options: [], reasons });

test("544:C1 nothing is held: no model, so the foot offers the decision", () => {
  assert.equal(cardHeldModel([]), null);
});

test("544:C1 the pills count each kind in the fixed order, whatever the order of the reasons", () => {
  const m = cardHeldModel([held(reason("question", "director"), reason("stale", "handler", { type: "a" }), reason("missing", "handler"), reason("stale", "handler", { type: "b" }))])!;
  assert.deepEqual(m.tally, [{ kind: "missing", n: 1 }, { kind: "stale", n: 2 }, { kind: "question", n: 1 }]);
});

test("544:C1 what suspends every decision counts once, whatever the number of decisions it is on", () => {
  const q = reason("question", "director", { type: "questions", line: 0 });
  const m = cardHeldModel([held(q, reason("missing", "handler", { type: "a" })), held(q, reason("missing", "handler", { type: "b" }))])!;
  assert.deepEqual(m.tally, [{ kind: "missing", n: 2 }, { kind: "question", n: 1 }]);
  assert.equal(m.reasons.length, 3);
});

test("544:C1 each hand is named once, and the card is « à vous » only when a reason is the Director's", () => {
  const handler = cardHeldModel([held(reason("missing", "handler"), reason("stale", "handler"))])!;
  assert.deepEqual([handler.hands, handler.you], [["handler"], false]);
  const both = cardHeldModel([held(reason("missing", "handler"), reason("question", "director"))])!;
  assert.deepEqual([both.hands, both.you], [["handler", "director"], true]);
});
