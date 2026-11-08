import { test } from "node:test";
import assert from "node:assert/strict";
import type { Card, StepId } from "../data/types.ts";
import { columnFamilies, familyBlocks, familyPillText, familyProgressText, familySegments, familySpans, familyTag, familyWaitingText } from "./family.ts";

const card = (task: string, step: StepId, extra: Partial<Card> = {}): Card => ({ context: "self", task, step, sinceMin: 0, title: task, trigger: "", ...extra });
const waiting = { since: "2026-11-06T09:00:00Z", item: "x", gesture: "go" as const, cta: "Go" };

// d14 (mère, Cadrage) coupée en d15 (Construction) et d16 à d18 (Cadrage, comme elle).
const d14 = card("d14", "framing", { orchestrated: { why: "", who: "o", children: ["d15", "d16", "d17", "d18"] } });
const d15 = card("d15", "building", { orchestrated: { why: "", who: "o", parent: "d14" } });
const d16 = card("d16", "framing", { orchestrated: { why: "", who: "o", parent: "d14", awaiting: true } });
const d17 = card("d17", "framing", { orchestrated: { why: "", who: "o", parent: "d14" }, waitingDirector: waiting });
const d18 = card("d18", "framing", { orchestrated: { why: "", who: "o", parent: "d14", awaiting: true } });
const other = card("d99", "framing");
const all = [d14, d15, d16, d17, d18, other];

test("dans la colonne de la mère : un bloc réel avec les enfants de cette colonne, le compte sur toute la famille, et ni la mère ni ses enfants dans le reste", () => {
  const { families, rest } = familyBlocks([d14, other, d16, d17, d18], all);
  assert.deepEqual(families, [{ mother: d14, ghost: false, children: [d16, d17, d18], done: 0, total: 4, waiting: 3 }]);
  assert.deepEqual(rest, [other]);
});
test("dans une colonne qui ne tient qu'un enfant : un bloc fantôme, la mère est prise dans toutes les cartes", () => {
  const { families, rest } = familyBlocks([d15], all);
  assert.deepEqual(families, [{ mother: d14, ghost: true, children: [d15], done: 0, total: 4, waiting: 3 }]);
  assert.deepEqual(rest, []);
});
test("une colonne sans enfant d'aucune famille n'a pas de bloc et garde ses cartes dans l'ordre", () => {
  const { families, rest } = familyBlocks([other, card("d20", "framing")], all);
  assert.deepEqual(families, []);
  assert.deepEqual(rest.map((c) => c.task), ["d99", "d20"]);
});
test("un enfant dont la mère n'est pas dans toutes les cartes reste dans le reste", () => {
  const { families, rest } = familyBlocks([d16, other], [d16, other]);
  assert.deepEqual(families, []);
  assert.deepEqual(rest, [d16, other]);
});
test("un enfant inconnu compte dans le total, et le fait est compté seulement pour les enfants livrés", () => {
  const mother = card("m1", "building", { orchestrated: { why: "", who: "o", children: ["c1", "c2", "ghost"] } });
  const c1 = card("c1", "delivered", { orchestrated: { why: "", who: "o", parent: "m1" } });
  const c2 = card("c2", "building", { orchestrated: { why: "", who: "o", parent: "m1" } });
  const { families } = familyBlocks([mother, c2], [mother, c1, c2]);
  assert.deepEqual(families, [{ mother, ghost: false, children: [c2], done: 1, total: 3, waiting: 0 }]);
});

test("le texte d'avancement accorde livrée au nombre", () => {
  assert.equal(familyProgressText(0, 4), "0 livrée sur 4");
  assert.equal(familyProgressText(1, 4), "1 livrée sur 4");
  assert.equal(familyProgressText(3, 4), "3 livrées sur 4");
});
test("le rappel « à toi » : rien à zéro, singulier à un, pluriel au-delà", () => {
  assert.equal(familyWaitingText(0), "");
  assert.equal(familyWaitingText(1), "1 sous-carte attend toi");
  assert.equal(familyWaitingText(3), "3 sous-cartes attendent toi");
});
test("les segments d'avancement : une case par enfant, les livrées d'abord puis celles qui attendent le Directeur", () => {
  assert.deepEqual(familySegments({ done: 1, total: 4, waiting: 2 }), ["done", "you", "you", "todo"]);
  assert.deepEqual(familySegments({ done: 0, total: 2, waiting: 0 }), ["todo", "todo"]);
  assert.deepEqual(familySegments({ done: 3, total: 2, waiting: 5 }), ["done", "done"]);
});

test("la pastille du bandeau : singulier à un, pluriel au-delà, rien à zéro", () => {
  assert.equal(familyPillText(0), "");
  assert.equal(familyPillText(1), "1 attend toi");
  assert.equal(familyPillText(3), "3 attendent toi");
});

test("une colonne terminée n'a pas de halo : ses cartes restent toutes dans le reste, même la mère et ses enfants", () => {
  const delivered = card("d30", "delivered", { orchestrated: { why: "", who: "o", children: ["d31"] } });
  const kid = card("d31", "delivered", { orchestrated: { why: "", who: "o", parent: "d30" } });
  const { families, rest } = columnFamilies([delivered, kid], [delivered, kid], true);
  assert.deepEqual(families, []);
  assert.deepEqual(rest, [delivered, kid]);
  assert.equal(columnFamilies([d14, d16], all, false).families.length, 1);
});

// d14 sur quatre colonnes : Cadrage (d99 seul), À trancher (la mère et d16 d17 d18), Construction (d15), Livré (rien de la famille).
const col = (cards: Card[], terminal = false) => ({ cards, terminal });
const board = [[col([other])], [col([d14, d16, d17, d18])], [col([d15])], [col([card("d50", "delivered")], true)]];

test("le bandeau d'une famille s'étend de sa première à sa dernière colonne à halo, avec le compte de toute la famille", () => {
  const spans = familySpans(board, all);
  assert.deepEqual(spans, [{ mother: d14, from: 1, to: 2, row: 0, done: 0, total: 4, waiting: 3 }]);
});
test("une famille qui n'a un enfant que dans une colonne terminée n'a pas de bandeau", () => {
  const kid = card("d61", "delivered", { orchestrated: { why: "", who: "o", parent: "d60" } });
  const mother = card("d60", "building", { orchestrated: { why: "", who: "o", children: ["d61"] } });
  assert.deepEqual(familySpans([[col([kid], true)], [col([card("d62", "building")])]], [kid, mother]), []);
});
test("deux familles dont les colonnes se recouvrent ont chacune leur ligne ; deux qui ne se recouvrent pas partagent la première", () => {
  const mk = (m: string, ids: string[]) => ids.map((id) => card(id, "building", { orchestrated: { why: "", who: "o", parent: m } }));
  const [a1, a2] = mk("ma", ["a1", "a2"]); const [b1, b2] = mk("mb", ["b1", "b2"]); const [c1] = mk("mc", ["c1"]);
  const ma = card("ma", "framing", { orchestrated: { why: "", who: "o", children: ["a1", "a2"] } });
  const mb = card("mb", "framing", { orchestrated: { why: "", who: "o", children: ["b1", "b2"] } });
  const mc = card("mc", "framing", { orchestrated: { why: "", who: "o", children: ["c1"] } });
  const cols = [[col([a1!])], [col([a2!, b1!])], [col([b2!])], [col([c1!])]];
  const spans = familySpans(cols, [ma, mb, mc, a1!, a2!, b1!, b2!, c1!]);
  assert.deepEqual(spans.map((s) => [s.mother.task, s.from, s.to, s.row]), [["ma", 0, 1, 0], ["mb", 1, 2, 1], ["mc", 3, 3, 0]]);
});

test("l'étiquette d'une famille est la fin de l'identifiant de la mère, sans la date", () => {
  assert.equal(familyTag("2026-11-06-d14"), "d14");
  assert.equal(familyTag("d14"), "d14");
});
