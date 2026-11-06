import { test } from "node:test";
import assert from "node:assert/strict";
import { CLARIFY_TIMEOUT_MIN, nextUndrafted, optionForKey, presentQuestions, answerLabel, type QuestionsFacts } from "./questionsView.ts";
import type { CardQuestion } from "../data/types.ts";
import { cardMode } from "./cardMode.ts";

const opt = (id: string) => ({ id, label: `Option ${id}` });
const q = (id: string, over: Partial<CardQuestion> = {}): CardQuestion => ({
  id, from: "s1", step: "framing", atMin: 10, text: `Question ${id}`, options: [opt("a"), opt("b"), opt("c")], status: "open", ...over,
});
const facts = (questions: CardQuestion[], over: Partial<QuestionsFacts> = {}): QuestionsFacts => ({
  questions, pos: 0, drafts: {}, mode: cardMode(false), orchestrated: false, canAnswers: false, canClarify: true, closed: false, cardSinceMin: 0, sending: () => false, ...over,
});

test("les questions se rangent : ouvertes (la plus ancienne d'abord : atMin le plus grand), répondues (dans l'ordre des réponses), restées sans réponse", () => {
  const vm = presentQuestions(facts([
    q("old", { atMin: 50 }), q("new", { atMin: 5 }),
    q("d2", { status: "answered", answer: { optionId: "a", atMin: 8 } }), q("d1", { status: "answered", answer: { optionId: "b", atMin: 3 } }),
    q("l", { status: "lapsed" }),
  ]));
  assert.deepEqual(vm.open.map((x) => x.id), ["old", "new"]);
  assert.deepEqual(vm.done.map((x) => x.id), ["d1", "d2"]);
  assert.deepEqual(vm.lapsed.map((x) => x.id), ["l"]);
  assert.equal(vm.current?.q.id, "old");
});

test("la position est bornée aux questions ouvertes", () => {
  const vm = presentQuestions(facts([q("a"), q("b", { atMin: 20 })], { pos: 9 }));
  assert.equal(vm.pos, 1);
  assert.equal(vm.current?.position, 2);
  assert.equal(vm.current?.canNext, false);
  assert.equal(vm.current?.canPrev, true);
  assert.equal(presentQuestions(facts([], { pos: 3 })).current, undefined);
});

test("la recommandation passe d'abord, touche 1 ; les autres réponses suivent", () => {
  const vm = presentQuestions(facts([q("a", { recommendation: { optionId: "b", why: "parce que" } })]));
  assert.equal(vm.current?.recommended?.id, "b");
  assert.deepEqual(vm.current?.others.map((x) => [x.option.id, x.key]), [["a", 2], ["c", 3]]);
  assert.equal(optionForKey(vm, 1)?.id, "b");
  assert.equal(optionForKey(vm, 3)?.id, "c");
  assert.equal(optionForKey(vm, 9), undefined);
});

test("sans recommandation, les réponses se numérotent depuis 1", () => {
  const vm = presentQuestions(facts([q("a")]));
  assert.equal(vm.current?.recommended, undefined);
  assert.deepEqual(vm.current?.others.map((x) => x.key), [1, 2, 3]);
  assert.equal(optionForKey(vm, 1)?.id, "a");
});

test("le lot : carte orchestrée, le cœur accepte `answers`, au moins deux questions ouvertes", () => {
  const two = [q("a"), q("b", { atMin: 20 })];
  assert.equal(presentQuestions(facts(two, { orchestrated: true, canAnswers: true })).batch, true);
  assert.equal(presentQuestions(facts(two, { orchestrated: true, canAnswers: false })).batch, false);
  assert.equal(presentQuestions(facts([q("a")], { orchestrated: true, canAnswers: true })).batch, false);
});

test("les brouillons : prêts à partir, marque de la question courante, libellé", () => {
  const two = [q("a"), q("b", { atMin: 20 })];
  const vm = presentQuestions(facts(two, { orchestrated: true, canAnswers: true, drafts: { a: { optionId: "c" }, b: { text: "  libre  " }, zz: { optionId: "a" } } }));
  assert.deepEqual(vm.pending.map((r) => r.question), ["b", "a"]);   // dans l'ordre des questions ouvertes
  assert.equal(vm.current?.drafted, true);
  assert.equal(vm.current?.draftLabel, "libre");
  assert.equal(presentQuestions(facts(two, { pos: 1, drafts: { a: { optionId: "c" } } })).current?.draftLabel, "Option c");
  assert.equal(presentQuestions(facts(two, { drafts: { a: { optionId: "c" } } })).current?.drafted, false);
});

test("l'envoi en cours occupe la pane : celui de la réponse, celui du lot", () => {
  const sending = (k: string) => k === "answer:a";
  assert.equal(presentQuestions(facts([q("a")], { sending })).busy, true);
  assert.equal(presentQuestions(facts([q("a")], { sending: (k) => k === "answers" })).busy, true);
  assert.equal(presentQuestions(facts([q("a")])).busy, false);
});

test("précision : en attente tant que le dernier tour est le nôtre, en panne passé le délai (jamais en démo)", () => {
  const mine = q("a", { turns: [{ from: "human", text: "?", atMin: CLARIFY_TIMEOUT_MIN }] });
  assert.deepEqual([presentQuestions(facts([mine])).current?.waiting, presentQuestions(facts([mine])).current?.stalled], [true, true]);
  assert.equal(presentQuestions(facts([mine], { mode: cardMode(true) })).current?.stalled, false);
  const fresh = q("a", { turns: [{ from: "human", text: "?", atMin: 0.2 }] });
  assert.deepEqual([presentQuestions(facts([fresh])).current?.waiting, presentQuestions(facts([fresh])).current?.stalled], [true, false]);
  const answered = q("a", { turns: [{ from: "human", text: "?", atMin: 3 }, { from: "agent", text: "!", atMin: 2 }] });
  assert.equal(presentQuestions(facts([answered])).current?.waiting, false);
  assert.equal(presentQuestions(facts([q("a")], { sending: (k) => k === "clarify:a" })).current?.waiting, true);
  assert.equal(presentQuestions(facts([mine], { sending: (k) => k === "clarify:a" })).current?.stalled, false);
});

test("version du cadrage : dite seulement après un recadrage ; périmée si le cadrage courant est plus récent", () => {
  const v = (asAtVersion: number | undefined, framing?: { version: number; status: string }) => presentQuestions(facts([q("a", { asAtVersion })], { framing })).current;
  assert.equal(v(1, { version: 1, status: "ok" })?.version, undefined);
  assert.equal(v(2, { version: 2, status: "ok" })?.version, 2);
  assert.equal(v(2, { version: 2, status: "ok" })?.outdated, false);
  assert.equal(v(1, { version: 3, status: "ok" })?.version, 1);
  assert.equal(v(1, { version: 3, status: "ok" })?.outdated, true);
  assert.equal(v(undefined, { version: 3, status: "ok" })?.version, undefined);
});

test("recadrage en cours : ta réponse est plus récente que le cadrage, jamais en démo", () => {
  const answered = q("d", { status: "answered", answer: { optionId: "a", atMin: 2 } });
  const base = { framing: { version: 1, status: "adjusting" }, cardSinceMin: 5 };
  assert.equal(presentQuestions(facts([answered], base)).reframing, true);
  assert.equal(presentQuestions(facts([answered], { ...base, mode: cardMode(true) })).reframing, false);
  assert.equal(presentQuestions(facts([answered], { ...base, framing: { version: 1, status: "ok" } })).reframing, false);
  assert.equal(presentQuestions(facts([answered], { ...base, cardSinceMin: 1 })).reframing, false);
});

test("nextUndrafted : la suivante sans brouillon, en reprenant par le début ; rien s'il n'en reste pas", () => {
  assert.equal(nextUndrafted(["a", "b", "c"], 0, new Set(["a"])), 1);
  assert.equal(nextUndrafted(["a", "b", "c"], 1, new Set(["a", "b", "c"])), undefined);
  assert.equal(nextUndrafted(["a", "b", "c"], 2, new Set(["c", "b"])), 0);
  assert.equal(nextUndrafted(["a"], 0, new Set()), undefined);
});

test("answerLabel : la réponse libre, sinon le libellé de l'option", () => {
  assert.equal(answerLabel(q("a", { status: "answered", answer: { optionId: "b", atMin: 1 } })), "Option b");
  assert.equal(answerLabel(q("a", { status: "answered", answer: { text: "mon avis", optionId: "b", atMin: 1 } })), "mon avis");
});
