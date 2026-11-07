import { test } from "node:test";
import assert from "node:assert/strict";
import { L } from "./labels.ts";
import { activityOf, PENDING_MIN, burnOf, liveLine, liveMinutes, stageVerb, phaseKey, phaseLanesOf, DEFAULT_STACKS, lanesOf, splitRecent, stacksFor, stacksOf, liveByTask, NO_SUBJECT, subjectOf } from "./boardModel.ts";

test("le thème du cœur l'emporte, et n'est pas déduit", () => {
  assert.deepEqual(subjectOf({ task: "a", title: "Fermer une carte", theme: "Chartes" }), { name: "Chartes", inferred: false });
});

test("le sujet se déduit du titre, la première règle gagne", () => {
  const s = (title: string) => subjectOf({ task: "a", title }).name;
  assert.equal(s("Bouton « Fermer » sur les cartes en cours"), "Fermeture");
  assert.equal(s("Carte repliée du board : le nom ouvre la ligne"), "Board & cartes");
  assert.equal(s("Carte livrée : badge « en attente de publication »"), "Livraison");
  assert.equal(s("La page de détail d'une fiche est cassée"), "Fiche de carte");
  assert.equal(s("Sonder le quota d'usage Claude"), "Quota & compte");
  assert.equal(s("Une phrase sans rapport"), NO_SUBJECT);
  assert.equal(subjectOf({ task: "a", title: "Une phrase sans rapport" }).inferred, true);
});

test("les sujets les plus actifs passent devant, « Autres » ferme la marche", () => {
  const cards = [
    { task: "1", step: "delivered", title: "Console : favicon" },
    { task: "2", step: "delivered", title: "Console : bandeau" },
    { task: "3", step: "building", title: "Board : colonnes" },
    { task: "4", step: "building", title: "Fermer une carte" },
    { task: "5", step: "framing", title: "Sans rapport" },
  ];
  const lanes = lanesOf(cards, (c) => c.task === "4", (c) => c.step === "delivered");
  assert.deepEqual(lanes.map((l) => l.subject), ["Fermeture", "Board & cartes", "Console & instance", NO_SUBJECT]);
});

test("« À classer » (carte sans thème chez Guildery) ferme la marche, même avec des cartes actives", () => {
  const cards = [
    { task: "1", step: "building", theme: "À classer", title: "a" },
    { task: "2", step: "building", theme: "À classer", title: "b" },
    { task: "3", step: "delivered", theme: "Console", title: "c" },
  ];
  assert.deepEqual(lanesOf(cards, () => false, (c) => c.step === "delivered").map((l) => l.subject), ["Console", "À classer"]);
});

test("les sessions vivantes se rangent par tâche, la plus ancienne d'abord, et se totalisent", () => {
  const live = liveByTask(
    [{ task: "a", m: 3, c: 0.5 }, { task: "a", m: 9, c: 0.25 }, { task: "b", m: 1, c: 0 }, { task: "c", m: 0, c: 0, off: true }],
    (s) => (("off" in s) ? null : { id: String(s.m), role: "build", minutes: s.m, costUsd: s.c }),
  );
  assert.deepEqual(live.get("a")!.map((l) => l.minutes), [9, 3]);
  assert.equal(live.has("c"), false);
  assert.deepEqual(burnOf(live), { sessions: 3, costUsd: 0.75, cards: 2 });
});

test("les colonnes empilées suivent la config, ignorent les étapes inconnues et gardent les oubliées à la fin", () => {
  const ids = ["framing", "awaiting-verdict", "building", "review", "landing", "delivered", "rejected", "closed"];
  assert.deepEqual(stacksOf(ids), [["framing", "awaiting-verdict"], ["building", "review"], ["landing", "delivered", "closed", "rejected"]]);
  // L'étape « Go transmis » de Guildery se range dans la colonne de la construction, pas dans une colonne à elle.
  assert.deepEqual(stacksOf(["framing", "awaiting-verdict", "go-sent", "building", "delivered", "closed"]), [["framing", "awaiting-verdict"], ["go-sent", "building"], ["delivered", "closed"]]);
  assert.deepEqual(stacksOf(["building", "review"], [["building", "ghost"], ["review"]]), [["building"], ["review"]]);
});

test("board self : « À valider » en tête de la 3e colonne, puis « En atterrissage », puis Livré / Fermé / Rejeté ; la production garde ses colonnes", () => {
  // Les étapes du snapshot : celles de self, plus celles d'un contexte de production (review, rejected).
  const ids = ["framing", "awaiting-verdict", "go-sent", "building", "review", "validation", "landing", "delivered", "rejected", "closed"];
  assert.deepEqual(stacksFor("self", ids), [["framing", "awaiting-verdict"], ["go-sent", "building", "review"], ["validation", "landing", "delivered", "closed", "rejected"]]);
  assert.deepEqual(stacksFor("production", ids), stacksOf(ids, DEFAULT_STACKS));
  assert.deepEqual(stacksFor("production", ids)[2], ["landing", "delivered", "closed", "rejected"]);
});

test("trois états distincts : à toi, en cours, à l'arrêt", () => {
  const done = (s: string) => s === "delivered";
  assert.equal(activityOf({ step: "awaiting-verdict" }, true, true, done), "needs-you");
  assert.equal(activityOf({ step: "building", blocker: "?" }, false, true, done), "needs-you");
  assert.equal(activityOf({ step: "building" }, true, true, done), "live");
  assert.equal(activityOf({ step: "building" }, false, true, done), "idle");
  assert.equal(activityOf({ step: "building" }, false, false, done), "unknown");
  assert.equal(activityOf({ step: "delivered" }, true, true, done), "done");
  assert.equal(activityOf({ step: "go-sent", orchestrated: { awaiting: true } }, false, true, done), "needs-you");   // l'orchestrateur attend le Director
  assert.equal(activityOf({ step: "go-sent", orchestrated: { awaiting: true } }, true, true, done), "needs-you");
  assert.equal(activityOf({ step: "go-sent", orchestrated: {} }, false, true, done), "idle");
});

test("une carte en atterrissage (bin/land, en file ou en cours) n'est ni « à l'arrêt » ni « en cours »", () => {
  const done = (s: string) => s === "delivered";
  for (const phase of ["queued", "running"] as const) {
    assert.equal(activityOf({ step: "building", landing: { phase } }, false, true, done), "landing");
    assert.equal(activityOf({ step: "building", landing: { phase } }, false, false, done), "landing");   // preuve positive : même sans les sessions
    assert.equal(activityOf({ step: "building", landing: { phase } }, true, true, done), "landing");
  }
  assert.equal(activityOf({ step: "awaiting-verdict", landing: { phase: "running" } }, false, true, done), "needs-you");
  assert.equal(activityOf({ step: "delivered", landing: { phase: "running" } }, false, true, done), "done");
  assert.equal(activityOf({ step: "building" }, false, true, done), "idle");   // sans marqueur : comme avant
});

test("une carte en atterrissage sans marqueur ni session est à venir, pas à l'arrêt", () => {
  const done = (s: string) => s === "delivered";
  assert.equal(activityOf({ step: "landing" }, false, true, done), "landing-soon");
  assert.equal(activityOf({ step: "landing" }, false, false, done), "landing-soon");
  assert.equal(activityOf({ step: "landing" }, true, true, done), "live");
  assert.equal(activityOf({ step: "landing", landing: { phase: "queued" } }, false, true, done), "landing");
  assert.equal(activityOf({ step: "landing", context: "production" }, false, true, done), "idle");   // la tick n'atterrit pas une PR de production
  assert.equal(activityOf({ step: "building" }, false, true, done), "idle");
});

test("un Go en réserve (Mode présence) est en attente, jamais à l'arrêt, quel que soit son âge", () => {
  const done = (s: string) => s === "delivered";
  const held = { held: true as const };
  assert.equal(activityOf({ step: "go-sent", sinceMin: 600, orchestrated: held }, false, true, done), "pending");
  assert.equal(activityOf({ step: "go-sent", sinceMin: 600, orchestrated: held }, false, false, done), "pending");   // le cœur le dit : pas besoin de ses sessions
  assert.equal(activityOf({ step: "go-sent", sinceMin: 600, orchestrated: {} }, false, true, done), "idle");
  assert.equal(activityOf({ step: "go-sent", sinceMin: 600, orchestrated: held }, true, true, done), "live");   // une session tourne : le Go n'est plus retenu
  assert.equal(activityOf({ step: "go-sent", sinceMin: 600, orchestrated: held, blocker: "?" }, false, true, done), "needs-you");
  assert.equal(activityOf({ step: "delivered", orchestrated: held }, false, true, done), "done");
});

test("une carte sans session depuis moins de 30 s est en attente, pas à l'arrêt", () => {
  const done = (s: string) => s === "delivered";
  assert.equal(PENDING_MIN, 0.5);
  assert.equal(activityOf({ step: "go-sent", sinceMin: 0.1 }, false, true, done), "pending");
  assert.equal(activityOf({ step: "building", sinceMin: 0.49 }, false, true, done), "pending");
  assert.equal(activityOf({ step: "building", sinceMin: 0.5 }, false, true, done), "idle");
  assert.equal(activityOf({ step: "building", sinceMin: 5 }, false, true, done), "idle");
  assert.equal(activityOf({ step: "building" }, false, true, done), "idle");   // sans sinceMin : comme avant
  // À 0,1 min, les autres états l'emportent.
  assert.equal(activityOf({ step: "building", sinceMin: 0.1 }, true, true, done), "live");
  assert.equal(activityOf({ step: "building", sinceMin: 0.1 }, false, false, done), "unknown");
  assert.equal(activityOf({ step: "building", sinceMin: 0.1, landing: { phase: "queued" } }, false, true, done), "landing");
  assert.equal(activityOf({ step: "building", sinceMin: 0.1, blocker: "?" }, false, true, done), "needs-you");
  assert.equal(activityOf({ step: "awaiting-verdict", sinceMin: 0.1 }, false, true, done), "needs-you");
  assert.equal(activityOf({ step: "delivered", sinceMin: 0.1 }, false, true, done), "done");
  // Une carte en atterrissage n'est jamais « en attente » : « à venir » (self) ou à l'arrêt (production).
  assert.equal(activityOf({ step: "landing", sinceMin: 0.1 }, false, true, done), "landing-soon");
  assert.equal(activityOf({ step: "landing", sinceMin: 0.1, context: "production" }, false, true, done), "idle");
});

test("les 12 dernières cartes passent à plat, la plus récente d'abord ; le reste va à l'archive", () => {
  const cards = Array.from({ length: 15 }, (_, i) => ({ task: `t${i}`, sinceMin: ((i * 7) % 15) * 10 + i }));
  const { recent, archive } = splitRecent(cards);
  assert.equal(recent.length, 12);
  assert.equal(archive.length, 3);
  assert.deepEqual(recent.map((c) => c.sinceMin), recent.map((c) => c.sinceMin).sort((a, b) => a - b));
  assert.ok(Math.max(...recent.map((c) => c.sinceMin)) < Math.min(...archive.map((c) => c.sinceMin)));
  assert.deepEqual(splitRecent(cards.slice(0, 5)).archive, []);
});

test("liveLine says role, duration, extra sessions, agents and cost", () => {
  const r = { id: "r", role: "Orchestration", minutes: 12 };
  assert.equal(liveLine([r], 2), "Orchestration · 12 min · +2 agents");
  assert.equal(liveLine([r], 1), "Orchestration · 12 min · +1 agent");
  assert.equal(liveLine([r], 0), "Orchestration · 12 min");
  assert.equal(liveLine([r]), "Orchestration · 12 min");
  assert.equal(liveLine([{ id: "b", role: "Construction", minutes: 12, costUsd: 0.3 }, { id: "v", role: "Revue", minutes: 3, costUsd: 0.2 }]), "Construction · 12 min +1 · 0.50 $");
  assert.equal(liveLine([]), "");
  assert.equal(liveLine([{ id: "r", role: "Orchestration", minutes: 90 }]), "Orchestration · 1 h");
});

test("l'étiquette d'une carte en atterrissage sans marqueur dit qu'elle est en route, et pourquoi", () => {
  assert.equal(L.tile.landingSoon, "Atterrissage à venir");
  assert.equal(L.tile.landingSoonHint, "le tick la fait atterrir à son prochain passage");
});

test("liveLine says the stage of an orchestrated card, not Orchestration; classic roles and the agents plural are unchanged", () => {
  const r = { id: "r", role: "Orchestration", minutes: 12 };
  assert.equal(liveLine([r], 2, { step: "building", phase: "revue" }), "Review · 12 min · +2 agents");
  assert.equal(liveLine([r], 1, { step: "framing" }), "Cadrage · 12 min · +1 agent");
  assert.equal(liveLine([r], 0, { step: "building" }), "Construction · 12 min");
  assert.equal(liveLine([{ id: "b", role: "Construction", minutes: 12 }], undefined, { step: "building", phase: "preuves" }), "Construction · 12 min");
  assert.equal(liveLine([r]), "Orchestration · 12 min");
});

test("phaseKey ranks a journal phase by prefix", () => {
  assert.equal(phaseKey("conception"), "conception");
  assert.equal(phaseKey("plan"), "plan");
  assert.equal(phaseKey("Planification"), "plan");
  for (const p of ["implémentation", "Implementation (tranche 6)", "build"]) assert.equal(phaseKey(p), "implementation");
  for (const p of ["revue", "review", "Relecture"]) assert.equal(phaseKey(p), "review");
  for (const p of ["preuve", " Preuves "]) assert.equal(phaseKey(p), "preuve");
  for (const p of ["", undefined, "framing", "xyz"]) assert.equal(phaseKey(p), undefined);
});

test("a stage-named orchestration session shows the card's time in its step, not the session's age; other roles keep their minutes", () => {
  const r = { id: "r", role: "Orchestration", minutes: 3 };
  const stage = { step: "building", phase: "implémentation", sinceMin: 180 };
  assert.equal(liveLine([r], undefined, stage), "Implémentation · 3 h");
  assert.equal(liveLine([r], 2, { step: "building", phase: "implémentation" }), "Implémentation · 3 min · +2 agents");
  assert.equal(liveLine([{ id: "b", role: "Construction", minutes: 12 }], undefined, stage), "Construction · 12 min");
  assert.equal(liveLine([r]), "Orchestration · 3 min");
  assert.equal(liveMinutes(r, stage), 180);
  assert.equal(liveMinutes(r, { step: "building" }), 3);
  assert.equal(liveMinutes(r), 3);
  assert.equal(liveMinutes({ id: "b", role: "Construction", minutes: 12 }, stage), 12);
});

test("stageVerb names the stage: Cadrage at framing, else the journal phase by prefix, else the step label", () => {
  assert.equal(stageVerb("framing"), "Cadrage");
  assert.equal(stageVerb("framing", "implémentation"), "Cadrage");
  const b = (phase: string) => stageVerb("building", phase);
  assert.equal(b("conception"), "Conception");
  assert.equal(b("plan"), "Planification");
  assert.equal(b("implémentation"), "Implémentation");
  assert.equal(b("Implementation (tranche 6)"), "Implémentation");
  assert.equal(b("revue"), "Review");
  assert.equal(b("preuves"), "Preuves");
  assert.equal(b("build"), "Implémentation");
  assert.equal(stageVerb("building", "framing"), "Construction");
  assert.equal(stageVerb("building"), "Construction");
  assert.equal(b("relecture"), "Review");
  assert.equal(b("preuve"), "Preuves");
  assert.equal(stageVerb("review", ""), "Review");
  assert.equal(stageVerb("go-sent"), "Go transmis");
});

test("une carte en construction qui attend le Director est à toi, même avec une session qui tourne (SUP-5)", () => {
  const done = (s: string) => s === "delivered";
  const w = { since: "2026-11-05T13:00:00Z", item: "q2", gesture: "answer" as const, cta: "Quelle forme ?" };
  assert.equal(activityOf({ step: "building", waitingDirector: w }, true, true, done), "needs-you");
  assert.equal(activityOf({ step: "building", waitingDirector: w }, false, false, done), "needs-you");
});

test("phaseLanesOf: fixed order, empty groups hidden, no phase last", () => {
  const c = (id: string, phase?: string) => ({ id, ...(phase === undefined ? {} : { orchestrated: { phase } }) });
  const cards = [c("a", "preuves"), c("b", "build"), c("c"), c("d", "Conception"), c("e", "relecture"), c("f", "xyz"), c("g", "build")];
  const lanes = phaseLanesOf(cards);
  assert.deepEqual(lanes.map((l) => l.subject), ["Conception", "Implémentation", "Review", "Preuve", "Autres"]);
  assert.deepEqual(lanes.map((l) => l.cards.map((x) => x.id)), [["d"], ["b", "g"], ["e"], ["a"], ["c", "f"]]);
  assert.ok(lanes.every((l) => l.inferred === false));
  // a second pass with the proof card first: the order stays fixed
  assert.deepEqual(phaseLanesOf([c("p", "preuve"), c("i", "implementation")]).map((l) => l.subject), ["Implémentation", "Preuve"]);
});
