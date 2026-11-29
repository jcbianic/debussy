import { test } from "node:test";
import assert from "node:assert/strict";
import { ADVICE, WAITING } from "../../test/fixtures.ts";
import type { CardDetail } from "./cards.ts";
import { cardTalkAsks, cardTalkTarget } from "./cardTalk.ts";

type Line = CardDetail["journal"][number];
const line = (id: number, more: Partial<Line> = {}): Line => ({ id, at: "2026-11-09T10:00:00Z", actor: "id-1", actor_name: "card-42", kind: "note", text: "", card: 1, card_title: "Le tri", ...more });
const asked = (id: number, at: string) => line(id, { kind: "question", label: "Question au Directeur", text: "Une page ou deux ?", at });
const answer = (id: number, to: number, at: string, text = "Une seule.") => line(id, { kind: "answer", label: "Réponse du Directeur", actor: "director", actor_name: "Directeur", text, to, at });
const detail = (more: Partial<Pick<CardDetail, "waiting" | "journal">> = {}) => ({ waiting: [], journal: [], ...more });

test("the lines that wait are the asks of the tail, by place", () => {
  const asks = cardTalkAsks(detail({ waiting: [{ ...WAITING, id: 20 }, WAITING, ADVICE] }), null);
  assert.deepEqual(asks.map((a) => [a.id, a.state]), [[14, "pending"], [16, "pending"], [20, "pending"]]);
  assert.equal(asks[0]!.text, WAITING.text);
  assert.equal(asks[0]!.who, "card-42");
});

test("a line answered is an ask with its answer, matched by `to`, and the kind that answered it", () => {
  const asks = cardTalkAsks(detail({ journal: [asked(14, "2026-11-09T10:05:00Z"), line(15), answer(17, 14, "2026-11-09T10:09:00Z")] }), null);
  assert.equal(asks.length, 1);
  const [ask] = asks;
  assert.deepEqual([ask!.id, ask!.state, ask!.text, ask!.label], [14, "done", "Une page ou deux ?", "Question au Directeur"]);
  assert.deepEqual(ask!.answer, { text: "Une seule.", kind: "answer", label: "Réponse du Directeur", at: "2026-11-09T10:09:00Z" });
});

test("a line that waits and a line answered come in one order, by place", () => {
  const asks = cardTalkAsks(detail({ waiting: [{ ...WAITING, id: 30 }], journal: [asked(14, "2026-11-09T10:05:00Z"), answer(17, 14, "2026-11-09T10:09:00Z")] }), null);
  assert.deepEqual(asks.map((a) => [a.id, a.state]), [[14, "done"], [30, "pending"]]);
});

test("an ask answered leaves the tail once a run began after its answer, and stays while none did", () => {
  const journal = [asked(14, "2026-11-09T10:05:00Z"), answer(17, 14, "2026-11-09T10:09:00Z")];
  assert.equal(cardTalkAsks(detail({ journal }), null).length, 1, "no run at all");
  assert.equal(cardTalkAsks(detail({ journal }), "2026-11-09T10:07:00Z").length, 1, "the last run began before the answer");
  assert.equal(cardTalkAsks(detail({ journal }), "2026-11-09T10:10:00Z").length, 0, "a run began after: it carries the answer");
});

test("an ask that waits stays in the tail whatever the runs did", () => {
  assert.equal(cardTalkAsks(detail({ waiting: [WAITING] }), "2026-11-09T11:00:00Z").length, 1);
});

test("the target is the last ask that waits and that the Director may answer", () => {
  const asks = cardTalkAsks(detail({ waiting: [WAITING, { ...WAITING, id: 20 }] }), null);
  assert.equal(cardTalkTarget(asks, null, false)?.id, 20);
});

test("an ask chosen is the target while it waits; one that no longer does gives the last again", () => {
  const asks = cardTalkAsks(detail({ waiting: [WAITING, { ...WAITING, id: 20 }] }), null);
  assert.equal(cardTalkTarget(asks, 14, false)?.id, 14);
  assert.equal(cardTalkTarget(asks, 99, false)?.id, 20);
});

test("after ✕ there is no target", () => {
  const asks = cardTalkAsks(detail({ waiting: [WAITING] }), null);
  assert.equal(cardTalkTarget(asks, null, true), null);
});

test("a line a session answers is never a target, nor one answered", () => {
  const asks = cardTalkAsks(detail({ waiting: [WAITING, ADVICE], journal: [asked(10, "2026-11-09T09:00:00Z"), answer(11, 10, "2026-11-09T09:01:00Z")] }), null);
  assert.equal(cardTalkTarget(asks, null, false)?.id, 14);
  assert.equal(cardTalkTarget(asks, 16, false)?.id, 14, "choosing a line a session answers changes nothing");
  assert.equal(cardTalkTarget(asks.filter((a) => a.id !== 14), null, false), null);
});
