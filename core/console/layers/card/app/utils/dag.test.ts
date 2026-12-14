import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDagFit, cardDagBecameReady, cardDagCount, cardDagLayout, cardDagLinks, cardDagReady, cardDagReconcile, cardDagKeep, cardDagStatus, cardDagSub, cardDagWaits, cardDagBar, cardDagDrafted, cardDagTrack, cardDagThread, cardDagStep, cardDagFresh, cardDagSnapshot, cardDagLevelLine, type CardDagNode } from "./dag.ts";
import { cardDraftsRead } from "./cardDrafts.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const ZONE = "Europe/Paris";
const q = (id: string, answered = false, at = "2026-11-20T09:12:00"): CardDagNode["questions"][number] => ({
  id, text: id, context: "", background: "", options: [], recommend: "", why: "", after: null, asked: true,
  answer: answered ? { option: "x", label: "X", note: "", at, actor: "director", actor_name: "Directeur" } : null,
});
const node = (id: string, state: string, level: number, needs: string[] = [], more: Partial<CardDagNode> = {}): CardDagNode => ({
  id, label: id.toUpperCase(), needs, unblocks: [], context: "", level, state, questions: state === "dashed" ? [] : [q(`${id}1`), q(`${id}2`)],
  prints: { [`${id}1`]: "p1", [`${id}2`]: "p2" }, comments: [], progress: "", taken: 0, ...more,
});
// a → b, c → d (a diamond), and e dashed after d
const DAG = [node("a", "done", 0), node("b", "ready", 1, ["a"]), node("c", "ready", 1, ["a"]), node("d", "blocked", 2, ["b", "c"]), node("e", "dashed", 3, ["d"])];

test("the levels run left to right at the desk and top to bottom when narrower, each box centred on the boxes it needs", () => {
  const h = cardDagLayout(DAG, "h");
  assert.deepEqual([h.pos.a!.x, h.pos.b!.x, h.pos.d!.x], [18, 18 + 276, 18 + 2 * 276]);
  assert.equal(h.pos.b!.y < h.pos.c!.y, true);   // the file's order within a level
  assert.equal(h.pos.a!.y, (h.pos.b!.y + h.pos.c!.y) / 2);   // a lone box sits among the two of its neighbours
  assert.deepEqual([h.W, h.Ht], [222, 104]);
  const v = cardDagLayout(DAG, "v");
  assert.deepEqual([v.pos.a!.y, v.pos.b!.y, v.pos.d!.y], [18, 18 + 154, 18 + 2 * 154]);
  assert.equal(v.pos.b!.x < v.pos.c!.x, true);
  assert.equal(v.w, 2 * 18 + 2 * 220 + 16);
});

test("the miniature is the same drawing at a small scale", () => {
  const mini = cardDagLayout(DAG, "h", true);
  assert.deepEqual([mini.W, mini.Ht], [18, 10]);
  assert.equal(mini.w, 2 * 2 + 4 * 27 - 9);
});

test("a level is ordered by the middle of the boxes its boxes need, so that links do not cross", () => {
  const two = [node("a", "done", 0), node("b", "done", 0), node("x", "ready", 1, ["b"]), node("y", "ready", 1, ["a"])];
  const { pos } = cardDagLayout(two, "h");
  assert.equal(pos.y!.y < pos.x!.y, true);   // y follows a, which is above b
});

test("a link goes from a box to the one that needs it: curved, dashed towards a dashed box, tinted when its need is done", () => {
  const links = cardDagLinks(DAG, cardDagLayout(DAG, "h"), "h");
  assert.equal(links.length, 5);
  const ab = links.find((l) => l.from === "a" && l.to === "b")!;
  assert.match(ab.d, /^M[\d.]+,[\d.]+ C/);
  assert.deepEqual([ab.dashed, ab.done], [false, true]);
  const de = links.find((l) => l.from === "d" && l.to === "e")!;
  assert.deepEqual([de.dashed, de.done], [true, false]);
});

test("the next ready box follows the file's order and comes back round; the previous goes the other way", () => {
  assert.equal(cardDagReady(DAG, "b", 1), "c");
  assert.equal(cardDagReady(DAG, "c", 1), "b");
  assert.equal(cardDagReady(DAG, "b", -1), "c");
  assert.equal(cardDagReady(DAG, "a", 1), "b");
  assert.equal(cardDagReady([node("a", "done", 0)], "a", 1), undefined);
  assert.equal(cardDagReady([node("a", "ready", 0)], "a", 1), undefined);   // only itself
  assert.equal(cardDagReady([node("a", "reopened", 0)], "", 1), "a");   // a reopened box waits for the Director as a ready one does
});

test("the count says each state present, in words, in a fixed order", () => {
  assert.equal(cardDagCount({ done: 2, ready: 1, dashed: 3, blocked: 0, reopened: 0 }, FR_TONGUE), "2 traitées · 1 prête · 3 à préciser");
  assert.equal(cardDagCount({ reopened: 1, blocked: 2, done: 1, ready: 0, dashed: 0 }, FR_TONGUE), "1 traitée · 1 rouverte · 2 bloquées");
  assert.equal(cardDagCount({}, FR_TONGUE), "");
});

test("a box's line below says what it is waiting for, in the words of the framing", () => {
  assert.equal(cardDagSub(DAG[1]!, DAG, 0, ZONE, FR_TONGUE), "2 questions");
  assert.equal(cardDagSub(DAG[1]!, DAG, 1, ZONE, FR_TONGUE), "1/2 répondues · pas encore envoyée");
  assert.equal(cardDagSub(DAG[3]!, DAG, 0, ZONE, FR_TONGUE), "2 questions · après : B, C");
  assert.equal(cardDagSub(DAG[4]!, DAG, 0, ZONE, FR_TONGUE), "après : D");
  assert.equal(cardDagSub(node("z", "dashed", 0), DAG, 0, ZONE, FR_TONGUE), "L'agent va la préciser");
  assert.equal(cardDagSub(node("o", "ready", 1, [], { questions: [q("o1")] }), DAG, 0, ZONE, FR_TONGUE), "1 question");   // not « 1 questions »
  const sent = node("a", "done", 0, [], { questions: [q("a1", true, "2026-11-20T09:12:00"), q("a2", true, "2026-11-20T09:13:00")] });
  assert.equal(cardDagSub(sent, DAG, 0, ZONE, FR_TONGUE), "Envoyée 09:13");
  assert.equal(cardDagSub({ ...sent, progress: "working" }, DAG, 0, ZONE, FR_TONGUE), "L'agent y travaille");
  assert.equal(cardDagSub({ ...sent, progress: "taken", taken: 3 }, DAG, 0, ZONE, FR_TONGUE), "Prise en compte (v3)");
});

test("the follow-up of a send reads Envoyée, L'agent y travaille, Prise en compte (vN), and none for a box never sent", () => {
  const sent = node("a", "done", 0, [], { questions: [q("a1", true, "2026-11-20T09:12:00")] });
  assert.deepEqual(cardDagTrack(sent, ZONE, FR_TONGUE), []);
  assert.deepEqual(cardDagTrack({ ...sent, progress: "sent" }, ZONE, FR_TONGUE), [{ text: "Envoyée 09:12", on: "done" }, { text: "L'agent y travaille", on: "todo" }, { text: "Prise en compte", on: "todo" }]);
  assert.deepEqual(cardDagTrack({ ...sent, progress: "working" }, ZONE, FR_TONGUE).map((s) => s.on), ["done", "cur", "todo"]);
  assert.deepEqual(cardDagTrack({ ...sent, progress: "taken", taken: 3 }, ZONE, FR_TONGUE).map((s) => [s.text, s.on]), [["Envoyée 09:12", "done"], ["L'agent y travaille", "done"], ["Prise en compte (v3)", "done"]]);
});

test("a box becomes ready between two reads: the ones that were not and are now", () => {
  const before = [node("a", "done", 0), node("b", "blocked", 1, ["a"]), node("c", "dashed", 1, ["a"])];
  const after = [node("a", "done", 0), node("b", "ready", 1, ["a"]), node("c", "ready", 1, ["a"]), node("n", "ready", 1, ["a"])];
  assert.deepEqual(cardDagBecameReady(before, after).map((n) => n.id), ["b", "c", "n"]);
  assert.deepEqual(cardDagBecameReady(after, after), []);
  assert.deepEqual(cardDagBecameReady(undefined, after), []);   // a first read has nothing to compare with
});

test("the status line says the last event: a send, or the version read, with what became ready", () => {
  assert.equal(cardDagStatus({ sent: { label: "Données", at: "09:12" }, ready: ["Stockage"] }, ZONE, FR_TONGUE), "« Données » envoyée à 09:12. « Stockage » devient prête.");
  assert.equal(cardDagStatus({ sent: { label: "Données", at: "09:12" }, ready: ["A", "B"] }, ZONE, FR_TONGUE), "« Données » envoyée à 09:12. « A » et « B » deviennent prêtes.");
  assert.equal(cardDagStatus({ version: { n: 4, at: "2026-11-20T09:14:00" }, ready: [] }, ZONE, FR_TONGUE), "v4 · 09:14");
  assert.equal(cardDagStatus({ version: { n: 4, at: "2026-11-20T09:14:00" }, ready: ["A"] }, ZONE, FR_TONGUE), "v4 · 09:14 · « A » devient prête.");
  assert.equal(cardDagStatus({ ready: [] }, ZONE, FR_TONGUE), "");
});

const entry = { drafts: { b1: { option: "x", other: false, free: "", notes: {} }, b2: { option: "y", other: false, free: "", notes: {} } }, prints: { b1: "p1", b2: "p2" } };

test("a draft is kept while its question is the same and lost when it was rewritten; the others stay", () => {
  const same = { "dag:b": entry };
  assert.deepEqual(cardDagReconcile(same, "dag", DAG), same);
  const rewritten = [...DAG.slice(0, 1), node("b", "ready", 1, ["a"], { prints: { b1: "p1", b2: "other" } }), ...DAG.slice(2)];
  const kept = cardDagReconcile(same, "dag", rewritten);
  assert.deepEqual(Object.keys(kept["dag:b"]!.drafts), ["b1"]);
  assert.deepEqual(kept["dag:b"]!.prints, { b1: "p1" });
});

test("a box removed from the file is forgotten, as is a box whose every draft is lost, and another type's boxes are left", () => {
  const gone = DAG.filter((n) => n.id !== "b");
  assert.deepEqual(cardDagReconcile({ "dag:b": entry, "other:b": entry }, "dag", gone), { "other:b": entry });
  const all = [node("b", "ready", 1, ["a"], { prints: { b1: "x", b2: "y" } })];
  assert.deepEqual(cardDagReconcile({ "dag:b": entry }, "dag", all), {});
});

test("what is drafted takes the print of its question once, and keeps it when another question is drafted", () => {
  const b = DAG[1]!;
  const first = cardDagKeep(undefined, { b1: entry.drafts.b1 }, b);
  assert.deepEqual(first, { drafts: { b1: entry.drafts.b1 }, prints: { b1: "p1" } });
  const stale = { drafts: first.drafts, prints: { b1: "older" } };
  assert.deepEqual(cardDagKeep(stale, entry.drafts, b)!.prints, { b1: "older", b2: "p2" });
  assert.equal(cardDagKeep(first, {}, b), null);   // nothing left to keep
});

test("the drafts of a box are read back, and a store from before them reads without a fault", () => {
  const raw = JSON.stringify({ answers: {}, boxes: { "dag:b": entry, "dag:bad": { drafts: 3 } } });
  assert.deepEqual(cardDraftsRead(raw).boxes, { "dag:b": entry });
  assert.deepEqual(cardDraftsRead(JSON.stringify({ answers: {} })).boxes, {});
  assert.deepEqual(cardDraftsRead(null).boxes, {});
});

test("a box that cannot be answered yet says what it waits for", () => {
  assert.equal(cardDagWaits(DAG[3]!, DAG, FR_TONGUE), "Bloquée. Envoyez d'abord « B » et « C ». Vous pouvez déjà lire les questions et commenter.");
  assert.equal(cardDagWaits(DAG[4]!, DAG, FR_TONGUE), "À préciser. L'agent y mettra ses questions quand « D » sera envoyée.");
  assert.equal(cardDagWaits(node("z", "dashed", 0), DAG, FR_TONGUE), "À préciser. L'agent va y mettre ses questions.");
  assert.equal(cardDagWaits(DAG[1]!, DAG, FR_TONGUE), "");
});

test("a box's bar has a mark per question, by the draft when there is one and by the answer kept else", () => {
  const kept = node("k", "reopened", 1, [], { questions: [q("k1", true), q("k2")] });
  assert.deepEqual(cardDagBar(kept), [true, false]);
  const draft = { k1: { option: "", other: false, free: "", notes: {} }, k2: { option: "", other: true, free: " un mot ", notes: {} } };
  assert.deepEqual(cardDagBar(kept, draft), [false, true]);
  assert.equal(cardDagDrafted(draft), 1);
});

const said = (text: string, at: string) => ({ id: 1, text, mark: null, line: 0, end_line: 0, anchor: "", excerpt: "", nth: 1, zone: null, at, actor: "director", actor_name: "Directeur" });

test("the thread of a box tells its send, then the Director's comments, in time order", () => {
  const sent = node("b", "done", 1, ["a"], { progress: "sent", questions: [q("b1", true, "2026-11-20T09:12:00"), q("b2", true, "2026-11-20T09:12:00")], comments: [said("Plus tard.", "2026-11-20T09:30:00"), said("Avant.", "2026-11-20T09:05:00")] });
  assert.deepEqual(cardDagThread(sent, ZONE, FR_TONGUE).map((m) => [m.kind, m.text, m.hour]), [["comment", "Avant.", "09:05"], ["send", "Boîte envoyée : 2 réponses", "09:12"], ["comment", "Plus tard.", "09:30"]]);
  assert.deepEqual(cardDagThread(node("c", "ready", 1, ["a"]), ZONE, FR_TONGUE), []);
  assert.equal(cardDagThread(node("c", "ready", 1, ["a"], { comments: [said("Une.", "2026-11-20T09:05:00")] }), ZONE, FR_TONGUE).length, 1);
});

test("the box next to another along the links: the one it needs, the one it unblocks, or the one beside it on its level", () => {
  const dag = [node("a", "done", 0, [], { unblocks: ["b", "c"] }), node("b", "ready", 1, ["a"], { unblocks: ["d"] }), node("c", "ready", 1, ["a"], { unblocks: ["d"] }), node("d", "blocked", 2, ["b", "c"])];
  assert.equal(cardDagStep(dag, "b", "need"), "a");
  assert.equal(cardDagStep(dag, "b", "unblock"), "d");
  assert.equal(cardDagStep(dag, "b", "next"), "c");
  assert.equal(cardDagStep(dag, "c", "prev"), "b");
  assert.equal(cardDagStep(dag, "a", "need"), "a");   // nothing that way: it stays
  assert.equal(cardDagStep(dag, "c", "next"), "c");
  assert.equal(cardDagStep(dag, "", "unblock"), "a");   // nothing chosen yet: the first box
});

test("what is new since the version seen: a box that was not there, a dashed one that now has questions; nothing without a version seen", () => {
  const before = cardDagSnapshot([node("a", "done", 0), node("e", "dashed", 1, ["a"])]);
  const now = [node("a", "done", 0), node("e", "ready", 1, ["a"]), node("f", "dashed", 1, ["a"])];
  assert.deepEqual(cardDagFresh(before, now), { e: "refined", f: "new" });
  assert.deepEqual(cardDagFresh(cardDagSnapshot(now), now), {});
  assert.deepEqual(cardDagFresh(undefined, now), {});
});

test("the level line of a box, for the narrow screen: its level, what it comes after, what it unblocks", () => {
  const boxes = [{ id: "a", label: "A", level: 0, needs: [], unblocks: ["b"] }, { id: "b", label: "B", level: 1, needs: ["a"], unblocks: ["c", "d"] }, { id: "c", label: "C", level: 2, needs: ["b"], unblocks: [] }, { id: "d", label: "D", level: 2, needs: ["b"], unblocks: [] }];
  assert.equal(cardDagLevelLine(boxes[1]!, boxes, FR_TONGUE), "Niveau 2 sur 3 · après A · débloque C, D");
  assert.equal(cardDagLevelLine(boxes[0]!, boxes, FR_TONGUE), "Niveau 1 sur 3 · première boîte · débloque B");
  assert.equal(cardDagLevelLine(boxes[2]!, boxes, FR_TONGUE), "Niveau 3 sur 3 · après B · dernière boîte");
});

test("a drawing wider than its zone is scaled to fit it, never up, and never below the floor (below it, the sheet scrolls)", () => {
  assert.equal(cardDagFit(1000, 800), 1);
  assert.equal(cardDagFit(600, 1200), 0.6);   // the floor
  assert.equal(cardDagFit(900, 1000), 0.9);
  assert.equal(cardDagFit(0, 1000), 1);   // a zone not measured yet
});
