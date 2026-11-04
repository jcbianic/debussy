import { test } from "node:test";
import assert from "node:assert/strict";
import type { ExchangeAskView, ExchangesView, ExchangeView } from "@contract";
import { canAnswer, openAsks, rowsOf } from "./exchanges.ts";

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
