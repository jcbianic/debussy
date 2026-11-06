import { test } from "node:test";
import assert from "node:assert/strict";
import { delayBar, postmortemSavedNote, presentPostmortem, proposalBar, type PostmortemFacts } from "./postmortemView.ts";
import type { Postmortem, PostmortemDisplay } from "../data/types.ts";

const core = (over: Partial<PostmortemDisplay> = {}): PostmortemDisplay => ({ status: "écrit", wentWell: [], toImprove: [], followups: [], ...over });
const pm = { outcome: "atteint", deliveryMin: 30, targetMin: 60, cost: 1, expected: "", observed: "", wentWell: [], toImprove: [], followups: [] } as Postmortem;
const facts = (over: Partial<PostmortemFacts> = {}): PostmortemFacts => ({ pm: undefined, core: undefined, canWrite: true, canEdit: true, editing: false, sending: false, problem: null, ...over });

test("trois états : cœur, proposition de la démo, rien (le cœur prime)", () => {
  assert.equal(presentPostmortem(facts({ core: core(), pm })).kind, "core");
  assert.equal(presentPostmortem(facts({ pm })).kind, "proposal");
  assert.equal(presentPostmortem(facts()).kind, "empty");
});

test("le formulaire : un post-mortem à écrire, ou en cours de modification, si le cœur le reçoit", () => {
  assert.equal(presentPostmortem(facts({ core: core({ status: "à écrire" }) })).showForm, true);
  assert.equal(presentPostmortem(facts({ core: core() })).showForm, false);
  assert.equal(presentPostmortem(facts({ core: core(), editing: true })).showForm, true);
  assert.equal(presentPostmortem(facts({ core: core({ status: "à écrire" }), canWrite: false })).showForm, false);
  assert.equal(presentPostmortem(facts({ pm, editing: true })).showForm, false);
});

test("lecture seule : à écrire mais le cœur ne reçoit pas de post-mortem", () => {
  assert.equal(presentPostmortem(facts({ core: core({ status: "à écrire" }), canWrite: false })).readOnlyNote, true);
  assert.equal(presentPostmortem(facts({ core: core({ status: "à écrire" }) })).readOnlyNote, false);
  assert.equal(presentPostmortem(facts({ core: core(), canWrite: false })).readOnlyNote, false);
});

test("piste délai contre cible : en retard, remplissage et repère bornés ; rien sans cible", () => {
  assert.deepEqual(delayBar(90, 60), { late: true, fill: 100, mark: (60 / 90) * 100 });
  assert.deepEqual(delayBar(30, 60), { late: false, fill: 50, mark: 100 });
  assert.equal(delayBar(30, undefined), undefined);
  assert.equal(delayBar(undefined, 60), undefined);
  assert.deepEqual(delayBar(0, 0), { late: false, fill: 0, mark: 0 });
  assert.deepEqual(proposalBar(pm), { late: false, fill: 50, mark: 100 });
  assert.equal(proposalBar({ deliveryMin: 80, targetMin: 40 }).late, true);
});

test("la barre du cœur ne se calcule que pour un post-mortem du cœur ; celle de la proposition que pour la proposition", () => {
  const a = presentPostmortem(facts({ core: core({ deliveryMin: 30, targetMin: 60 }) }));
  assert.deepEqual([!!a.coreBar, !!a.proposalBar], [true, false]);
  const b = presentPostmortem(facts({ pm }));
  assert.deepEqual([!!b.coreBar, !!b.proposalBar], [false, true]);
});

test("date d'écriture et note d'enregistrement", () => {
  assert.equal(presentPostmortem(facts({ core: core() })).recorded, "");
  assert.equal(presentPostmortem(facts({ core: core({ recordedMin: 0 }) })).recorded, "à l'instant");
  assert.deepEqual([postmortemSavedNote(0), postmortemSavedNote(1), postmortemSavedNote(3)], [undefined, "1 suite envoyée au cœur.", "3 suites envoyées au cœur."]);
});
