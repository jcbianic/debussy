import { test } from "node:test";
import assert from "node:assert/strict";
import type { Schemas } from "./gateway.gen.ts";
import { receiptAt, receiptView } from "./receipt.ts";

const AT = Date.parse("2026-11-26T10:00:00Z");
const MIN = 60_000;
const receipt = (o: Partial<Schemas["AnswerReceipt"]> = {}): Schemas["AnswerReceipt"] =>
  ({ at: "2026-11-26T10:00:00Z", line: 5, to: 4, recipient: "s1", recipient_name: "Schubert", step: "sent", read_at: "", resumed_at: "", said: "", lost_at: "2026-11-26T10:05:00Z", until: "", ...o });

test("each step lights the icons up to it: remise, lue, reprise", () => {
  assert.deepEqual(receiptView(receipt(), AT).reached, ["sent"]);
  assert.deepEqual(receiptView(receipt({ step: "read", lost_at: "" }), AT).reached, ["sent", "read"]);
  assert.deepEqual(receiptView(receipt({ step: "resumed", lost_at: "", until: "2026-11-26T10:20:00Z" }), AT).reached, ["sent", "read", "resumed"]);
});

test("the answer is lost once its lost_at has come, and not before", () => {
  assert.equal(receiptView(receipt(), AT + 4 * MIN).lost, false);
  assert.equal(receiptView(receipt(), AT + 5 * MIN).lost, true);
  assert.equal(receiptView(receipt(), AT + 6 * MIN).lost, true);
});

test("never lost while the recipient runs: the domain gives no lost_at", () => {
  assert.equal(receiptView(receipt({ lost_at: "" }), AT + 60 * MIN).lost, false);
});

test("a resumed receipt is shown until `until`, then hidden; the others always", () => {
  const r = receipt({ step: "resumed", lost_at: "", until: "2026-11-26T10:20:00Z" });
  assert.equal(receiptView(r, AT + 19 * MIN).hidden, false);
  assert.equal(receiptView(r, AT + 20 * MIN).hidden, true);
  assert.equal(receiptView(receipt(), AT + 600 * MIN).hidden, false, "a lost answer stays");
});

test("receipts read at receiptAt read as at the clock, and receiptAt moves only when a lost_at or an until comes", () => {
  const rs = [receipt(), receipt({ line: 6, step: "resumed", lost_at: "", until: "2026-11-26T10:20:00Z" }), receipt({ line: 7, step: "read", lost_at: "" })];
  let before = receiptAt(rs, AT - MIN);
  assert.equal(before, 0);
  for (let now = AT - MIN; now <= AT + 30 * MIN; now += 15_000) {
    const at = receiptAt(rs, now);
    for (const r of rs) assert.deepEqual(receiptView(r, at), receiptView(r, now), `at ${new Date(now).toISOString()}`);
    if (at !== before) assert.ok([AT + 5 * MIN, AT + 20 * MIN].includes(now), `moved at ${new Date(now).toISOString()}`);
    before = at;
  }
  assert.equal(before, AT + 20 * MIN);
});
