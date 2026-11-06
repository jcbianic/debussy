import { test } from "node:test";
import assert from "node:assert/strict";
import { commentsOnFile, commentsOnLine, commentStatus, diffBaseOf, diffDirOf, diffRows, diffTotals, presentDiff, sentFeedbackToast } from "./diffView.ts";
import { cardMode } from "./cardMode.ts";
import type { DiffComment, DiffFile } from "../data/types.ts";

const file: DiffFile = { path: "src/a.ts", status: "modified", add: 2, del: 1, hunks: [{ header: "@@ -10,3 +20,4 @@ fn", lines: [{ t: "ctx", text: "x" }, { t: "del", text: "y" }, { t: "add", text: "z" }, { t: "add", text: "w" }, { t: "ctx", text: "v" }] }] } as DiffFile;
const c = (over: Partial<DiffComment> = {}): DiffComment => ({ id: "1", file: "src/a.ts", hunk: 0, line: 1, text: "t", atMin: 0, status: "draft", ...over });

test("diffRows : l'en-tête de hunk, puis les lignes numérotées (nouveau côté, ancien pour une suppression)", () => {
  const rows = diffRows(file);
  assert.deepEqual(rows.map((r) => [r.kind, r.t, r.n]), [["hunk", "hunk", undefined], ["line", "ctx", 20], ["line", "del", 11], ["line", "add", 21], ["line", "add", 22], ["line", "ctx", 23]]);
  assert.deepEqual([rows[1]!.h, rows[1]!.l, rows[3]!.l], [0, 0, 2]);
  assert.deepEqual(diffRows(undefined), []);
});

test("diffRows : sans en-tête lisible, on compte depuis 1", () => {
  const f = { ...file, hunks: [{ header: "bizarre", lines: [{ t: "add", text: "a" }] }] } as DiffFile;
  assert.equal(diffRows(f)[1]!.n, 1);
});

test("totaux et noms de fichier", () => {
  assert.deepEqual(diffTotals([file, { ...file, add: 5, del: 0 }]), { add: 7, del: 1 });
  assert.deepEqual([diffDirOf("src/a.ts"), diffBaseOf("src/a.ts"), diffDirOf("a.ts"), diffBaseOf("a.ts")], ["src/", "a.ts", "", "a.ts"]);
});

test("retours par ligne et par fichier", () => {
  const list = [c(), c({ id: "2", line: 2 }), c({ id: "3", file: "b.ts" })];
  assert.deepEqual(commentsOnLine(list, "src/a.ts", 0, 1).map((x) => x.id), ["1"]);
  assert.equal(commentsOnFile(list, "src/a.ts"), 2);
  assert.deepEqual(commentsOnLine(list, undefined, 0, 1), []);
});

test("statut d'un retour : brouillon, pris en compte (avec l'itération), envoyé (la démo dit « envoyé », un cœur « à la session »)", () => {
  const demo = cardMode(true), core = cardMode(false);
  assert.equal(commentStatus(c(), core), "brouillon");
  assert.equal(commentStatus(c({ status: "considered" }), core), "pris en compte");
  assert.equal(commentStatus(c({ status: "considered", consumedIteration: 3 }), core), "pris en compte à l'itération 3");
  assert.equal(commentStatus(c({ status: "sent" }), demo), "envoyé");
  assert.equal(commentStatus(c({ status: "sent" }), core), "envoyé à la session");
});

test("toast d'un envoi : la démo renvoie à la session, un cœur dit ce qui suit", () => {
  assert.deepEqual(sentFeedbackToast(1, cardMode(true), "branche"), { title: "1 retour renvoyé à la session", description: "branche" });
  const core = sentFeedbackToast(2, cardMode(false), "branche");
  assert.equal(core.title, "2 retours envoyés");
  assert.match(core.description!, /repasse « À valider »/);
});

test("lecture seule : cœur sans commentaires, ou carte livrée", () => {
  const base = { diff: undefined, comments: [], draftCount: 0, hasCommentsFeature: true, delivered: false, mode: cardMode(false), sending: false, err: "" };
  assert.equal(presentDiff(base).readonly, false);
  assert.equal(presentDiff({ ...base, hasCommentsFeature: false }).readonly, true);
  assert.equal(presentDiff({ ...base, delivered: true }).readonly, true);
  assert.deepEqual(presentDiff({ ...base, diff: { files: [file] } as never }).total, { add: 2, del: 1 });
});
