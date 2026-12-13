import { test } from "node:test";
import assert from "node:assert/strict";
import { agentDelegationRows, type DelegationPartner } from "./agentDelegations.ts";

const partners = (n: number): DelegationPartner[] =>
  Array.from({ length: n }, (_, i) => ({ agent: `a${i}`, agent_name: `Agent ${i}`, title: "", description: "", has_face: false, given: n - i, received: i % 3 }));

test("8 partners or fewer are all shown, nothing folds", () => {
  const r = agentDelegationRows(partners(8), false);
  assert.equal(r.rows.length, 8);
  assert.equal(r.foldable, false);
  assert.equal(r.hidden, 0);
});

test("from 9 partners, 7 are shown and the rest is counted; open shows them all", () => {
  const folded = agentDelegationRows(partners(9), false);
  assert.equal(folded.rows.length, 7);
  assert.equal(folded.foldable, true);
  assert.equal(folded.hidden, 2);
  assert.equal(folded.open, false);
  const open = agentDelegationRows(partners(12), true);
  assert.equal(open.rows.length, 12);
  assert.equal(open.hidden, 5);
  assert.equal(open.open, true);
});

test("a picked partner that the fold hides unfolds it; a picked one in view does not", () => {
  assert.equal(agentDelegationRows(partners(12), false, "a9").rows.length, 12);
  assert.equal(agentDelegationRows(partners(12), false, "a3").rows.length, 7);
  assert.equal(agentDelegationRows(partners(12), false, "unknown").rows.length, 7);
});

test("the bars' maximum is the largest count of any partner, folded or not, and at least 1", () => {
  const ps = partners(12);
  ps[11] = { ...ps[11]!, received: 40 };
  assert.equal(agentDelegationRows(ps, false).max, 40);
  assert.equal(agentDelegationRows([], false).max, 1);
});
