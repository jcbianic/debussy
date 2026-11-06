import { test } from "node:test";
import assert from "node:assert/strict";
import {
  applyAgentReply, applyAnswer, applyClarification, artFeedbackJournal, artFeedbackMessage, artLabel, diffFeedbackJournal, diffFeedbackMessage, draftsOf, finishRun, hasRunning,
  markSent, newArtComment, newDiffComment, regenerateShot, rerunOf, reviewShot, revealedRuns, stepRun, withShots,
} from "./cardDemo.ts";
import type { ArtifactComment, CardQuestion, DiffComment, TestRun, VisualEvidence } from "../data/types.ts";

const q = (id: string, over: Partial<CardQuestion> = {}): CardQuestion => ({ id, from: "s", step: "framing", atMin: 1, text: id, options: [{ id: "a", label: "Option A" }, { id: "b", label: "Option B" }], status: "open", ...over }) as CardQuestion;
const run = (over: Partial<TestRun> = {}): TestRun => ({ id: "r", label: "run", commit: "abc", trigger: "push", state: "running", outcome: "pass", startedMin: 1, total: 10, done: 0, passed: 0, failed: 0, skipped: 0, suites: [{ name: "s", total: 10, done: 0, failed: 0 }], failures: [], ...over }) as TestRun;

test("applyAnswer : ferme la question, garde l'option et le texte, ajoute un tour ; rien si fermée ou muette", () => {
  const r = applyAnswer([q("1"), q("2")], "1", { optionId: "a", text: "  parce que  " })!;
  assert.equal(r.said, "Option A : parce que");
  const one = r.questions.find((x) => x.id === "1")!;
  assert.deepEqual([one.status, one.answer, one.turns?.length], ["answered", { atMin: 0, optionId: "a", text: "parce que" }, 1]);
  assert.equal(r.questions.find((x) => x.id === "2")!.status, "open");
  assert.equal(applyAnswer([q("1", { status: "answered" })], "1", { optionId: "a" }), undefined);
  assert.equal(applyAnswer([q("1")], "1", { text: "   " }), undefined);
  assert.equal(applyAnswer([q("1")], "zz", { optionId: "a" }), undefined);
});

test("applyClarification : la question reste ouverte avec un tour humain de plus", () => {
  const out = applyClarification([q("1")], "1", " et ? ")!;
  assert.deepEqual([out[0]!.status, out[0]!.turns?.map((t) => [t.from, t.text])], ["open", [["human", "et ?"]]]);
  assert.equal(applyClarification([q("1")], "1", " "), undefined);
  assert.equal(applyClarification([q("1", { status: "answered" })], "1", "x"), undefined);
});

test("applyAgentReply : le prochain followup, puis la réponse par défaut", () => {
  const withFollow = q("1", { followups: ["première", "seconde"] });
  const one = applyAgentReply([withFollow], "1")!;
  assert.equal(one[0]!.turns?.at(-1)?.text, "première");
  const two = applyAgentReply(one, "1")!;
  assert.equal(two[0]!.turns?.at(-1)?.text, "seconde");
  assert.match(applyAgentReply(two, "1")![0]!.turns!.at(-1)!.text, /Je précise dans le cadrage/);
  assert.equal(applyAgentReply([], "1"), undefined);
});

test("runs : un pas avance de 1 à 4 tests, finit au bout, ne touche pas un run terminé", () => {
  assert.equal(stepRun(run({ done: 2 }), () => 0).done, 3);
  assert.equal(stepRun(run({ done: 2 }), () => 0.99).done, 6);
  const end = stepRun(run({ done: 9 }), () => 0.5);
  assert.deepEqual([end.state, end.done], ["pass", 10]);
  assert.equal(finishRun(run({ outcome: "fail", total: 5 })).state, "fail");
  const finished = run({ state: "pass" });
  assert.equal(stepRun(finished), finished);
  assert.deepEqual([hasRunning({ a: [run()] }), hasRunning({ a: [run({ state: "pass" })] }), hasRunning({})], [true, false, false]);
  assert.equal(revealedRuns([run({ state: "pass" })])[0]!.state, "pass");
});

test("rerunOf : un nouveau run en cours, vide, sur le même commit", () => {
  const r = rerunOf(run({ id: "r1", label: "build", total: 7 }), 1234);
  assert.deepEqual([r.id, r.label, r.state, r.done, r.total, r.trigger, r.commit], ["r1-rr1234", "build (relance)", "running", 0, 7, "manuel", "abc"]);
  assert.deepEqual(r.suites, [{ name: "s", total: 10, done: 0, failed: 0 }]);
});

test("retours sur le diff : brouillon, envoyés, message et journal", () => {
  const c = newDiffComment([], "a.ts", 0, 4, "  à revoir ", 99)!;
  assert.deepEqual([c.id, c.text, c.status], ["dc990", "à revoir", "draft"]);
  assert.equal(newDiffComment([], "a.ts", 0, 4, "  ", 1), undefined);
  const list: DiffComment[] = [c, { ...c, id: "x", status: "sent" }];
  assert.equal(draftsOf(list).length, 1);
  assert.deepEqual(markSent(list).map((x) => x.status), ["sent", "sent"]);
  assert.equal(diffFeedbackMessage([c]), "Retours sur le diff (1) :\na.ts:5 — à revoir");
  assert.deepEqual([diffFeedbackJournal(1), diffFeedbackJournal(3)], ["1 retour sur le diff envoyé", "3 retours sur le diff envoyés"]);
});

const visual = { head: "h2", keys: [{ id: "k1", name: "Accueil", commit: "h1", capturedMin: 5 }, { id: "k2", name: "Détail", commit: "h2", capturedMin: 5 }] } as unknown as VisualEvidence;

test("retours sur les artefacts : libellé (piste, écran de piste, écran clé), message, journal", () => {
  const pistes = { question: "?", pistes: [{ id: "p1", title: "Piste 1", screens: [{ id: "s1", name: "Écran 1" }] }] } as never;
  const c = (scope: ArtifactComment["scope"], target: string) => ({ id: "x", scope, target, text: "t", atMin: 0, status: "draft" }) as ArtifactComment;
  assert.deepEqual([artLabel(c("piste", "p1"), pistes, visual), artLabel(c("screen", "s1"), pistes, visual), artLabel(c("screen", "k1"), pistes, visual), artLabel(c("screen", "zz"), pistes, visual)], ["Piste 1", "Écran 1", "Accueil", "zz"]);
  assert.equal(newArtComment([], "piste", "p1", " ", 1), undefined);
  assert.equal(newArtComment([], "piste", "p1", "ok", 7)!.id, "ac70");
  assert.equal(artFeedbackMessage([c("piste", "p1")], () => "Piste 1"), "Retours sur les artefacts (1) :\nPiste Piste 1 — t");
  assert.equal(artFeedbackJournal(2), "2 retours sur les artefacts envoyés");
});

test("écrans : régénérer met la capture au commit courant et fait tomber sa revue ; « ok » ne vaut que pour une capture à jour", () => {
  const r = regenerateShot(visual, {}, { k1: "ok", k2: "retry" }, "k1")!;
  assert.deepEqual([r.shots.k1, r.reviews], [{ commit: "h2", capturedMin: 0 }, { k2: "retry" }]);
  assert.equal(regenerateShot(visual, {}, {}, "zz"), undefined);
  assert.equal(regenerateShot(undefined, {}, {}, "k1"), undefined);
  assert.equal(reviewShot(visual, {}, "k1", "ok"), undefined);          // périmée
  assert.deepEqual(reviewShot(visual, {}, "k1", "retry"), { k1: "retry" });
  assert.deepEqual(reviewShot(visual, {}, "k2", "ok"), { k2: "ok" });
  assert.deepEqual(reviewShot(visual, { k2: "ok" }, "k2", undefined), {});
  assert.equal(reviewShot(visual, {}, "zz", "ok"), undefined);
  const patched = withShots(visual, r.shots)!;
  assert.equal(patched.keys.find((k) => k.id === "k1")!.commit, "h2");
  assert.equal(withShots(visual, undefined), visual);
  assert.equal(reviewShot(patched, {}, "k1", "ok")?.k1, "ok");   // une fois régénérée, elle peut être validée
});
