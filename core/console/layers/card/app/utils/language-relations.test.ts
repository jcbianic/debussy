// What the card layer's utils write for the relations view, in the reader's language: French is the reference (cardRelations.test.ts),
// English is here. Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { relationsFixture } from "../../../../test/relations.ts";
import { cardExchangeView, cardInstrumentsEmpty, cardInstrumentsSummary, cardPartyMark, cardRelationsAria, cardRelationsLabel, cardRelationsLegend, cardRelationsNote } from "./cardRelations.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const { card, instruments } = relationsFixture;

test("the star's sentences, labels and legend are said in English, and in French", () => {
  const r = card(2);
  assert.ok(cardRelationsLegend(r, "assignment:1", en).some((l) => l.label === "Director"));
  assert.ok(cardRelationsLegend(r, "assignment:1", fr).some((l) => l.label === "Directeur"));
  assert.match(cardRelationsLabel(r, "assignment:1", "director", "Europe/Paris", en)[1]!, /^creates the card · /);
  assert.match(cardRelationsLabel(r, "assignment:1", "director", "Europe/Paris", fr)[1]!, /^crée la carte · /);
  assert.match(cardRelationsAria(r, "assignment:1", "assignment:1", en), /at the centre.*\. Space: its summary$/);
  assert.match(cardRelationsAria(r, "assignment:1", "assignment:1", fr), /au centre.*\. Espace : son résumé$/);
  assert.match(cardRelationsNote(card(0), "assignment:1", en), /has not asked anyone yet: the relations will appear at its first delegation\.$/);
  const marked = (state: string, tongue: typeof en) => cardPartyMark({ states: [{ state }] } as never, tongue);
  assert.deepEqual([marked("running", en), marked("idle", en), marked("done", en)], ["● active", "paused", ""]);
  assert.deepEqual([marked("running", fr), marked("idle", fr)], ["● actif", "en pause"]);
});

test("an exchange's lines and the rings' summaries are said in English, and in French", () => {
  const r = card(2);
  const view = (tongue: typeof en) => cardExchangeView(r, "assignment:1", "director", "Europe/Paris", undefined, tongue)!;
  assert.equal(view(en).what, "Director");
  assert.equal(view(fr).what, "Directeur");
  assert.match(view(en).items[0]!.route, / · (message|instruction|report|journal)$/);
  assert.equal(cardInstrumentsSummary(undefined, "tools", en), "reading…");
  assert.equal(cardInstrumentsSummary(instruments({ readable: false, tools: [] }), "tools", en), "unreadable");
  assert.equal(cardInstrumentsSummary(instruments({ readable: false, tools: [] }), "tools", fr), "illisibles");
  assert.equal(cardInstrumentsEmpty(instruments({ tools: [], skills: [] }), "skills", "t3", en), "no skill activated by t3");
  assert.equal(cardInstrumentsEmpty(undefined, "tools", "t3", en), "Reading the tools…");
});

test("the relations' counts agree at 0, 1 and 2, in French and in English", () => {
  // eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- each plural of the list, at 0, 1 and 2
  const said = (tongue: typeof en, key: string) => [0, 1, 2].map((n) => tongue.t(key as never, { n }));
  assert.deepEqual(said(en, "card.relations.runs"), ["0 runs", "1 run", "2 runs"]);
  assert.deepEqual(said(fr, "card.relations.runs"), ["0 run", "1 run", "2 runs"]);
  assert.deepEqual(said(en, "card.relations.tools"), ["0 tools", "1 tool", "2 tools"]);
  assert.deepEqual(said(fr, "card.relations.tools"), ["0 outil", "1 outil", "2 outils"]);
  assert.deepEqual(said(en, "card.relations.calls"), ["0 calls", "1 call", "2 calls"]);
  assert.deepEqual(said(fr, "card.relations.calls"), ["0 appel", "1 appel", "2 appels"]);
  assert.deepEqual(said(en, "card.relations.activations"), ["0 activations", "1 activation", "2 activations"]);
  assert.deepEqual(said(fr, "card.relations.activations"), ["0 activation", "1 activation", "2 activations"]);
  assert.deepEqual(said(en, "card.relations.others"), ["+ 0 others", "+ 1 other", "+ 2 others"]);
  assert.deepEqual(said(fr, "card.relations.others"), ["+ 0 autre", "+ 1 autre", "+ 2 autres"]);
});
