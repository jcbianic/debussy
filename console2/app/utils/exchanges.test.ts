import { test } from "node:test";
import assert from "node:assert/strict";
import type { ExchangeAskView, ExchangesView, ExchangeView } from "@contract";
import { awaitsYou, canAnswer, designOf, openAsks, replyTarget, rowsOf } from "./exchanges.ts";

const T = "2026-11-04-x1";
const base = { awaiting: false, validating: false, ready: false, openQuestions: [] };
const ask = (id: string, status: "open" | "answered"): ExchangeAskView => ({ id, text: `Question ${id} ?`, options: [{ id: "a", label: "Oui" }, { id: "b", label: "Non" }], validate: false, status });
const e = (n: number, from: ExchangeView["from"], kind: ExchangeView["kind"], rest: Partial<ExchangeView> = {}): ExchangeView => ({ id: `t:${n}`, at: `2026-11-04T10:0${n}:00+01:00`, from, kind, ...rest });

test("rowsOf(undefined) est vide", () => assert.deepEqual(rowsOf(undefined, T), []));

test("l'orchestrateur à gauche, le Director à droite, le moteur au centre", () => {
  const rows = rowsOf({ ...base, entries: [e(0, "engine", "armed", { text: "idée" }), e(1, "orchestrator", "say", { say: "update", text: "je lis" }), e(2, "director", "answer", { answer: { verdict: "go", at: "x" } })] }, T);
  assert.deepEqual(rows.map((r) => r.side), ["center", "left", "right"]);
  assert.equal(rows[1]!.say, "update");
});

test("une preuve dont l'URL sort de la route artifact de la carte est écartée", () => {
  const ok = { name: "a.png", url: `/api/card/${T}/artifact/a.png`, kind: "image" as const, note: false, caption: "L'écran" };
  const rows = rowsOf({ ...base, entries: [e(0, "orchestrator", "proof", { proof: ok }), e(1, "orchestrator", "proof", { proof: { ...ok, url: "https://evil.example/a.png" } }), e(2, "orchestrator", "proof", { proof: { ...ok, url: `/api/card/${T}/artifact/../x` } })] }, T);
  assert.equal(rows.length, 1);
  assert.deepEqual(rows[0]!.proof, { name: "a.png", src: ok.url, kind: "image", note: false, caption: "L'écran" });
});

test("le cadrage porte ses questions ; une réponse garde la question et l'option choisie", () => {
  const rows = rowsOf({ ...base, awaiting: true, entries: [e(0, "orchestrator", "frame", { title: "Cadrage", asks: [ask("f1", "answered"), ask("f2", "open")] }), e(1, "director", "answer", { answer: { question: "f1", optionId: "b", at: "x" } })] }, T);
  assert.equal(rows[0]!.asks.length, 2);
  assert.deepEqual(rows[1]!.about, { text: "Question f1 ?", label: "Non" });
  assert.equal(rows[0]!.awaiting, true);
});

test("ce qui attend le Director se distingue de ce qui est passé", () => {
  const rows = rowsOf({ ...base, awaiting: true, entries: [e(0, "orchestrator", "ask", { ask: ask("q1", "answered") }), e(1, "orchestrator", "ask", { ask: ask("q2", "open") }), e(2, "orchestrator", "say", { say: "plan", text: "x" })] }, T);
  assert.deepEqual(rows.map((r) => r.awaiting), [false, true, false]);
});

test("un cadrage suivi d'un Go n'attend plus", () => {
  const rows = rowsOf({ ...base, awaiting: true, entries: [e(0, "orchestrator", "frame", { title: "C", asks: [] }), e(1, "director", "answer", { answer: { verdict: "go", at: "x" } })] }, T);
  assert.equal(rows[0]!.awaiting, false);
});

test("openAsks ne compte que les ouvertes ; canAnswer demande un geste servi", () => {
  const rows = rowsOf({ ...base, awaiting: true, entries: [e(0, "orchestrator", "frame", { title: "C", asks: [ask("f1", "answered"), ask("f2", "open")] })] }, T);
  assert.deepEqual(openAsks(rows).map((a) => a.id), ["f2"]);
  assert.equal(canAnswer({ ...base, awaiting: true, entries: [] }, false), false);
  assert.equal(canAnswer({ ...base, awaiting: true, entries: [] }, true), true);
  assert.equal(canAnswer(undefined, true), false);
});

test("les questions d'un cadrage tranché par le Go ne se répondent plus : fermées, pas « à toi » ; celles d'une ask restent ouvertes", () => {
  const rows = rowsOf({ ...base, awaiting: true, openQuestions: ["q1"], entries: [
    e(0, "orchestrator", "frame", { title: "C", asks: [ask("f1", "open")] }), e(1, "director", "answer", { answer: { verdict: "go", at: "x" } }), e(2, "orchestrator", "ask", { ask: ask("q1", "open") })] }, T);
  assert.deepEqual(rows[0]!.closed, ["f1"]);
  assert.equal(rows[0]!.awaiting, false);
  assert.deepEqual(rows[2]!.closed, []);
  assert.equal(rows[2]!.awaiting, true);
  assert.deepEqual(openAsks(rows).map((a) => a.id), ["q1"]);
});

// La phase Conception (LOCAL-PATCHES n° 12) : ses questions, ses réponses et ses écrans n'apparaissent pas dans Échanges.
const design = (id: string, status: "open" | "answered"): ExchangeAskView => ({ ...ask(id, status), topic: "conception" });
const proofOf = (name: string, topic?: "conception") => ({ name, url: `/api/card/${T}/artifact/${name}`, kind: "image" as const, note: false, ...(topic ? { topic } : {}) });
const withDesign = (): ExchangesView => ({ ...base, awaiting: true, entries: [
  e(0, "orchestrator", "ask", { ask: design("c1", "answered") }),
  e(1, "director", "answer", { answer: { question: "c1", optionId: "a", at: "x" } }),
  e(2, "orchestrator", "proof", { proof: proofOf("proto-1.png", "conception") }),
  e(3, "orchestrator", "ask", { ask: design("c2", "open") }),
  e(4, "orchestrator", "proof", { proof: proofOf("a.png") }),
  e(5, "orchestrator", "ask", { ask: ask("q1", "answered") }),
  e(6, "director", "answer", { answer: { question: "q1", optionId: "b", at: "x" } })] });

test("rowsOf écarte la question de conception, sa réponse et l'écran de proto, et garde le reste", () => {
  const rows = rowsOf(withDesign(), T);
  assert.deepEqual(rows.map((r) => r.id), ["t:4", "t:5", "t:6"]);
});

test("openAsks ne compte pas la question de conception ouverte", () => {
  assert.deepEqual(openAsks(rowsOf(withDesign(), T)), []);
});

test("awaitsYou : faux quand seule une question de conception est ouverte, vrai pour un cadrage ou une ask ouverts", () => {
  const x = withDesign();
  assert.equal(x.awaiting, true);
  assert.equal(awaitsYou(x, rowsOf(x, T)), false);
  const framing: ExchangesView = { ...base, awaiting: true, entries: [...x.entries, e(7, "orchestrator", "frame", { title: "C", asks: [ask("f1", "open")] })] };
  assert.equal(awaitsYou(framing, rowsOf(framing, T)), true);
  const plain: ExchangesView = { ...base, awaiting: true, entries: [...x.entries, e(7, "orchestrator", "ask", { ask: ask("q2", "open") })] };
  assert.equal(awaitsYou(plain, rowsOf(plain, T)), true);
  const calm: ExchangesView = { ...base, awaiting: false, entries: x.entries };
  assert.equal(awaitsYou(calm, rowsOf(calm, T)), false);
  assert.equal(awaitsYou(undefined, []), false);
});

test("awaitsYou : une attente sans question de conception reste celle de la carte (validation, blocage)", () => {
  const x: ExchangesView = { ...base, awaiting: true, entries: [e(0, "engine", "blocked", { text: "bloqué" })] };
  assert.equal(awaitsYou(x, rowsOf(x, T)), true);
});

test("designOf : les questions de conception, la plus ancienne d'abord, avec leurs réponses, et celle qui reste ouverte", () => {
  const d = designOf(withDesign());
  assert.deepEqual(d.asks.map((a) => a.ask.id), ["c1", "c2"]);
  assert.deepEqual(d.asks[0]!.answers, [{ question: "c1", optionId: "a", at: "x" }]);
  assert.deepEqual(d.asks[1]!.answers, []);
  assert.equal(d.open?.id, "c2");
});

test("designOf : sans conception, rien ; tout répondu, pas de question ouverte", () => {
  assert.deepEqual(designOf(undefined), { asks: [], open: undefined });
  assert.deepEqual(designOf({ ...base, entries: [e(0, "orchestrator", "ask", { ask: ask("q1", "open") })] }), { asks: [], open: undefined });
  const done = designOf({ ...base, entries: [e(0, "orchestrator", "ask", { ask: design("c1", "answered") }), e(1, "director", "answer", { answer: { question: "c1", at: "x" } })] });
  assert.equal(done.asks.length, 1);
  assert.equal(done.open, undefined);
});

// La note d'un superviseur de carte (`from: taskmaster`, `kind: note`, SUP-6) : une ligne à part, un avis, jamais ce qui attend le Director.
test("une note du superviseur est une ligne « aside » qui n'attend rien et n'ouvre aucune question", () => {
  const x: ExchangesView = { ...base, awaiting: true, openQuestions: ["q1"], entries: [
    e(0, "orchestrator", "ask", { ask: ask("q1", "open") }),
    e(1, "taskmaster", "note", { text: "Le run tourne en rond depuis 20 min.", topic: "flag", by: "boardmaster" })] };
  const rows = rowsOf(x, T);
  assert.deepEqual({ side: rows[1]!.side, from: rows[1]!.from, kind: rows[1]!.kind, awaiting: rows[1]!.awaiting, asks: rows[1]!.asks, topic: rows[1]!.topic, by: rows[1]!.by },
    { side: "aside", from: "taskmaster", kind: "note", awaiting: false, asks: [], topic: "flag", by: "boardmaster" });
  assert.equal(rows[1]!.text, "Le run tourne en rond depuis 20 min.");
  const without: ExchangesView = { ...x, entries: x.entries.slice(0, 1) };
  assert.equal(awaitsYou(x, rows), awaitsYou(without, rowsOf(without, T)));
  assert.equal(canAnswer(x, true), canAnswer(without, true));
  assert.deepEqual(openAsks(rows).map((a) => a.id), ["q1"]);
});

test("replyTarget : la question de conception ouverte reçoit le texte libre ; sinon le texte reste un message", () => {
  const ent = (...asks: ExchangeAskView[]) => ({ ...base, awaiting: true, entries: asks.map((a, i) => e(i, "orchestrator", "ask", { ask: a })) });
  assert.equal(replyTarget(ent(design("c1", "open"))), "c1");
  assert.equal(replyTarget(ent(design("c1", "answered"))), undefined);
  assert.equal(replyTarget(ent(ask("q1", "open"))), undefined);
  assert.equal(replyTarget(ent(design("c1", "open"), design("c2", "open"))), "c2");
  assert.equal(replyTarget(undefined), undefined);
});
