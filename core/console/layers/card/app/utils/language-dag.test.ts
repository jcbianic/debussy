// What the card layer's utils write for a DAG, a verdict panel and a prototype's proposal, in the reader's language: French is the
// reference (dag.test.ts, cards.test.ts), English is here. Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { cardDagComments, cardDagCount, cardDagLevelLine, cardDagStatus, cardDagSub, cardDagThread, cardDagTrack, cardDagWaits, CARD_DAG_STATES, type CardDagNode } from "./dag.ts";
import { cardDecideNextText, cardDecideNothing, cardDecideTabs, cardPrototypeProposal } from "./cards.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const ZONE = "Europe/Paris";
const node = (id: string, state: string, more: Partial<CardDagNode> = {}): CardDagNode => ({
  id, label: id.toUpperCase(), needs: [], unblocks: [], context: "", level: 0, state, questions: [], prints: {}, comments: [], progress: "", taken: 0, ...more,
});

test("a box's states, counts, waits and lines are said in English, and in French", () => {
  assert.equal(en.label(CARD_DAG_STATES.blocked!), "Blocked");
  assert.equal(fr.label(CARD_DAG_STATES.blocked!), "Bloquée");
  const tally = { done: 2, ready: 1, dashed: 3 };
  assert.equal(cardDagCount(tally, en), "2 done · 1 ready · 3 to specify");
  assert.equal(cardDagCount(tally, fr), "2 traitées · 1 prête · 3 à préciser");
  const a = node("a", "ready"), b = node("b", "ready"), c = node("c", "blocked", { needs: ["a", "b"] }), d = node("d", "dashed", { needs: ["a"] });
  assert.equal(cardDagWaits(c, [a, b, c], en), "Blocked. Send “A” and “B” first. You can already read the questions and comment.");
  assert.equal(cardDagWaits(d, [a, d], en), "To specify. The agent will put its questions there once “A” is sent.");
  assert.equal(cardDagWaits(d, [a, d], fr), "À préciser. L'agent y mettra ses questions quand « A » sera envoyée.");
  assert.equal(cardDagSub(d, [a, d], 0, ZONE, en), "after: A");
  assert.equal(cardDagSub(a, [a], 0, ZONE, en), "0 questions");
  assert.equal(cardDagSub(node("q", "ready", { questions: [{ id: "x" }, { id: "y" }] as never }), [], 1, ZONE, en), "1/2 answered · not sent yet");
  assert.equal(cardDagSub(node("t", "ready", { progress: "taken", taken: 4 }), [], 0, ZONE, en), "Taken into account (v4)");
  assert.deepEqual(cardDagTrack(node("s", "ready", { progress: "working" }), ZONE, en).map((s) => s.text), ["Sent", "The agent is working on it", "Taken into account"]);
  assert.equal(cardDagLevelLine({ level: 1, needs: ["a"], unblocks: [] }, [{ id: "a", label: "A", level: 0 }, { id: "z", label: "Z", level: 2 }], en), "Level 2 of 3 · after A · last box");
  assert.equal(cardDagLevelLine({ level: 1, needs: ["a"], unblocks: [] }, [{ id: "a", label: "A", level: 0 }, { id: "z", label: "Z", level: 2 }], fr), "Niveau 2 sur 3 · après A · dernière boîte");
});

test("the DAG's status line and thread follow the language", () => {
  assert.equal(cardDagStatus({ sent: { label: "Scope", at: "10:15" }, ready: ["Data", "Channel"] }, ZONE, en), "“Scope” sent at 10:15. “Data” and “Channel” are now ready.");
  assert.equal(cardDagStatus({ sent: { label: "Périmètre", at: "10:15" }, ready: ["Données"] }, ZONE, fr), "« Périmètre » envoyée à 10:15. « Données » devient prête.");
  const answered = node("a", "done", { questions: [{ id: "x", answer: { at: "2026-11-20T09:12:00" } }] as never });
  assert.equal(cardDagThread(answered, ZONE, en)[0]!.text, "Box sent: 1 answer");
});

test("the DAG's counts agree at 0, 1 and 2, in French and in English", () => {
  // eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- each plural of the list, at 0, 1 and 2
  const said = (tongue: typeof en, key: string, params: Record<string, unknown> = {}) => [0, 1, 2].map((n) => tongue.t(key as never, { n, ...params }));
  assert.deepEqual([0, 1, 2].map((n) => cardDagComments(n, en)), ["0 comments", "1 comment", "2 comments"]);
  assert.deepEqual([0, 1, 2].map((n) => cardDagComments(n, fr)), ["0 commentaire", "1 commentaire", "2 commentaires"]);
  assert.deepEqual(said(en, "card.dag.questions"), ["0 questions", "1 question", "2 questions"]);
  assert.deepEqual(said(fr, "card.dag.questions"), ["0 question", "1 question", "2 questions"]);
  assert.deepEqual(said(en, "card.dag.answersSent"), ["0 answers sent", "1 answer sent", "2 answers sent"]);
  assert.deepEqual(said(fr, "card.dag.answersSent"), ["0 réponse envoyée", "1 réponse envoyée", "2 réponses envoyées"]);
  assert.deepEqual(said(en, "card.dag.count.done"), ["0 done", "1 done", "2 done"]);
  assert.deepEqual(said(fr, "card.dag.count.done"), ["0 traitée", "1 traitée", "2 traitées"]);
  assert.deepEqual(said(en, "card.dag.becameReady", { boxes: "A" }), ["A are now ready.", "A is now ready.", "A are now ready."]);
  assert.deepEqual(said(fr, "card.dag.becameReady", { boxes: "A" }), ["A devient prête.", "A devient prête.", "A deviennent prêtes."]);
  assert.deepEqual(said(en, "card.decide.next"), ["Next card (0 more to decide)", "Next card (1 more to decide)", "Next card (2 more to decide)"]);
  assert.deepEqual([0, 1, 2].map((n) => cardDecideNextText(n, fr)), ["Carte suivante (0 autre à trancher)", "Carte suivante (1 autre à trancher)", "Carte suivante (2 autres à trancher)"]);
});

test("the verdict panel's words and a prototype's proposal are said in English, and in French", () => {
  const card = (waits_for: string, waits_on: string, ...decisions: unknown[]) => ({ activity: { waits_for, waits_on }, decisions }) as never;
  assert.equal(cardDecideNothing(card("", ""), en), "Nothing to decide on this card.");
  assert.equal(cardDecideNothing(card("handler", "redo the framing"), en), "Nothing to decide: its handler must redo the framing");
  assert.equal(cardDecideNothing(card("", "", { text: "Verdict : Go", at: "2026-11-19T12:50:31Z" }), en), "Already decided: Go, 12:50");
  assert.deepEqual(cardDecideTabs([], [1], en), [{ id: "answers", label: "Answers" }]);
  assert.deepEqual(cardDecideTabs([], [1], fr), [{ id: "answers", label: "Réponses" }]);
  assert.equal(cardPrototypeProposal({ type: "note", text: "Too dense" }, [], en), "The prototype proposes to write this note in the journal: “Too dense”");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 9, question: "sort", option: "c", note: "Clearer" }, [], en), "The prototype proposes: answer “c” to “sort”, with the note “Clearer”");
  assert.equal(cardPrototypeProposal({ type: "choice", artifact: 9, question: "tri", option: "c" }, [], fr), "Le prototype propose : réponse « c » à « tri »");
});
