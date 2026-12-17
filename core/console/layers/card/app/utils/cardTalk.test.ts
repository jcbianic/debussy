import { test } from "node:test";
import assert from "node:assert/strict";
import { ADVICE, GROUPS, QUESTIONS, QUESTIONS_DONE, WAITING, journalLine } from "../../test/fixtures.ts";
import type { CardDetail } from "./cards.ts";
import { cardMarkLinks, cardMarkNote, cardMarksAt, cardTalkAsks, cardTalkTarget } from "./cardTalk.ts";
import type { CardTalkMark } from "./cardTalk.ts";

const line = journalLine;
const asked = (id: number, at: string) => line(id, { kind: "question", label: "Question au Directeur", text: "Une page ou deux ?", at });
const answer = (id: number, to: number, at: string, text = "Une seule.") => line(id, { kind: "answer", label: "Réponse du Directeur", actor: "director", actor_name: "Directeur", text, to, at });
const detail = (more: Partial<Pick<CardDetail, "waiting" | "journal" | "groups">> = {}) => ({ waiting: [], journal: [], groups: [], ...more });
const groupOf = (shelf: typeof QUESTIONS) => [{ ...GROUPS[0]!, types: [shelf] }];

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

test("an open questionnaire is an ask of the tail, at the time of its last deposit", () => {
  const asks = cardTalkAsks(detail({ groups: groupOf(QUESTIONS) }), null);
  assert.equal(asks.length, 1);
  assert.deepEqual([asks[0]!.id, asks[0]!.state, asks[0]!.at], [12, "pending", "2026-11-09T10:00:00Z"]);
  assert.equal(asks[0]!.questionnaire?.questions.length, 2);
  assert.equal(asks[0]!.line, null, "the field never answers it as a line");
  assert.equal(cardTalkTarget(asks, null, false), null);
});

test("a questionnaire answered follows the exit rule of an ask answered", () => {
  const answered = { ...QUESTIONS_DONE, versions: [{ ...QUESTIONS_DONE.versions[0]!, deposits: [{ ...QUESTIONS_DONE.versions[0]!.deposits[0]!, questions: QUESTIONS_DONE.versions[0]!.deposits[0]!.questions.map((q) => ({ ...q, answer: { ...q.answer!, at: "2026-11-09T10:30:00Z" } })) }] }] };
  const groups = groupOf(answered);
  assert.deepEqual(cardTalkAsks(detail({ groups }), null).map((a) => a.state), ["done"]);
  assert.equal(cardTalkAsks(detail({ groups }), "2026-11-09T10:20:00Z").length, 1, "no run since the answer");
  assert.equal(cardTalkAsks(detail({ groups }), "2026-11-09T10:40:00Z").length, 0, "a run carries it");
});

const mark = (more: Partial<CardTalkMark> = {}): CardTalkMark => ({ kind: "deposit", where: "during", run: 2, message: 0, type: "framing", label: "Cadrage", form: "file", version: 2, latest: 2, state: "current", at: "2026-11-09T10:05:00Z", actor: "s", actor_name: "Vivaldi", files: [{ id: 41, name: "cadrage.md", pruned: false }], ...more });

test("the marks of an anchor are those that stand there: the head of the thread, a run's `during`, a run's reply", () => {
  const all = [mark({ where: "lead", run: 0 }), mark({ run: 2 }), mark({ where: "reply", run: 2 }), mark({ run: 3 })];
  assert.deepEqual(cardMarksAt(all, "lead").map((m) => m.where), ["lead"]);
  assert.deepEqual(cardMarksAt(all, "during", 2).map((m) => [m.where, m.run]), [["during", 2]]);
  assert.deepEqual(cardMarksAt(all, "reply", 2).map((m) => [m.where, m.run]), [["reply", 2]]);
  assert.deepEqual(cardMarksAt(all, "reply", 5), []);
});

test("a mark of a form with a page opens its version on its first file, and each file opens its own", () => {
  const links = cardMarkLinks({ id: 12 }, mark({ files: [{ id: 41, name: "a.md", pruned: false }, { id: 42, name: "b.md", pruned: false }] }));
  assert.equal(links.open, "/cards/12/artifacts/framing/2?f=41");
  assert.deepEqual(links.files.map((f) => f.to), ["/cards/12/artifacts/framing/2?f=41", "/cards/12/artifacts/framing/2?f=42"]);
  assert.equal(links.latest, null);
});

test("a pruned file has no link, and the mark opens on the first file that is left", () => {
  const links = cardMarkLinks({ id: 12 }, mark({ files: [{ id: 41, name: "a.md", pruned: true }, { id: 42, name: "b.md", pruned: false }] }));
  assert.deepEqual(links.files.map((f) => f.to), [null, "/cards/12/artifacts/framing/2?f=42"]);
  assert.equal(links.open, "/cards/12/artifacts/framing/2?f=42");
  assert.equal(cardMarkLinks({ id: 12 }, mark({ files: [{ id: 41, name: "a.md", pruned: true }] })).open, null);
});

test("a replaced mark leads to the latest version, a form with no page opens the tab of its type", () => {
  assert.equal(cardMarkLinks({ id: 12 }, mark({ version: 1, latest: 3, state: "replaced" })).latest, "/cards/12/artifacts/framing/3");
  const link = cardMarkLinks({ id: 12 }, mark({ form: "link" }));
  assert.equal(link.open, "/cards/12?vue=framing");
  assert.equal(link.files[0]!.to, "/cards/12?vue=framing");
});

test("a mark's note: the first version, what it replaces, what replaced it (first), a file pruned", () => {
  assert.deepEqual(cardMarkNote(mark({ version: 1 })), { kind: "first", n: 1 });
  assert.deepEqual(cardMarkNote(mark({ version: 3, latest: 3 })), { kind: "replaces", n: 2 });
  assert.deepEqual(cardMarkNote(mark({ version: 1, latest: 3, state: "replaced" })), { kind: "replaced", n: 3 });
  assert.deepEqual(cardMarkNote(mark({ version: 2, files: [{ id: 41, name: "a.md", pruned: true }] })), { kind: "pruned", n: 0 });
});

test("a replaced mark of a form with no page leads to the tab of its type, not to a page that form does not have", () => {
  assert.equal(cardMarkLinks({ id: 12 }, mark({ form: "link", version: 1, latest: 2, state: "replaced" })).latest, "/cards/12?vue=framing");
});

const cite = (more: Partial<CardTalkMark> = {}) => mark({ kind: "cite", where: "reply", files: [], actor: "", actor_name: "", ...more });

test("the marks of a message are those under that message of that run", () => {
  const all = [cite({ where: "message", run: 2, message: 7 }), cite({ where: "message", run: 2, message: 8 }), cite({ where: "message", run: 3, message: 7 })];
  assert.deepEqual(cardMarksAt(all, "message", 2, 7).map((m) => [m.run, m.message]), [[2, 7]]);
});

test("a citation opens its version on its page, the latest when the version is missing, the tab of its type when nothing is deposited", () => {  // 555:C6
  assert.equal(cardMarkLinks({ id: 12 }, cite({ version: 2, latest: 2 })).open, "/cards/12/artifacts/framing/2");
  assert.equal(cardMarkLinks({ id: 12 }, cite({ version: 1, latest: 3, state: "replaced" })).latest, "/cards/12/artifacts/framing/3");
  assert.equal(cardMarkLinks({ id: 12 }, cite({ version: 7, latest: 2, state: "missing" })).open, "/cards/12/artifacts/framing/2");
  assert.equal(cardMarkLinks({ id: 12 }, cite({ version: 0, latest: 0, state: "absent" })).open, "/cards/12?vue=framing");
});

test("the note of a citation: its state when it has one, nothing when it is current", () => {
  assert.deepEqual(cardMarkNote(cite({ state: "absent", version: 0 })), { kind: "absent", n: 0 });
  assert.deepEqual(cardMarkNote(cite({ state: "missing", version: 7 })), { kind: "missing", n: 7 });
  assert.deepEqual(cardMarkNote(cite({ version: 3, latest: 3 })), { kind: "none", n: 0 });
  assert.deepEqual(cardMarkNote(cite({ version: 1, latest: 3, state: "replaced" })), { kind: "replaced", n: 3 });
});
