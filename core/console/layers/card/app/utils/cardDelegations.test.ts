import { test } from "node:test";
import assert from "node:assert/strict";
import { delegationDoing, delegationHint, delegationQuiet, delegationAfter, delegationFor, delegationName, delegationOrder, delegationState, delegationTime, delegationWaits, delegationsHead, type Delegation } from "./cardDelegations.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
const at = (time: string) => `2026-11-08T${time}Z`;
const line = (key: string, extra: Partial<Delegation> = {}): Delegation => ({
  key, name: `${key} · pour card-handler`, agent: key, persona: key.toUpperCase(), title: "", has_face: false, depth: 1, by: "assignment:0", by_name: "Bach",
  session: `s-${key}`, run: 1, state: "running", since: at("10:00:00"), ended_at: null, cost_usd: 0, ask: "Fais-le.", said: "", failure: "", step: null, ...extra,
});

test("the delegations come in the order they were given, a second level right after the one that gave it", () => {
  const a = line("a", { since: at("10:00:00") });
  const b = line("b", { since: at("10:01:00") });
  const c = line("c", { since: at("10:02:00"), depth: 2, by: "a" });
  const d = line("d", { since: at("10:03:00"), depth: 2, by: "b" });
  const e = line("e", { since: at("10:04:00") });
  assert.deepEqual(delegationOrder([e, d, c, b, a]).map((x) => x.key), ["a", "c", "b", "d", "e"]);
});

test("a delegation of the second level says whom it works for, one of the first says nothing", () => {
  assert.equal(delegationFor(line("a")), "");
  assert.equal(delegationFor(line("c", { depth: 2, by: "a", by_name: "Farrenc" })), "pour Farrenc");
});

test("it is named by its persona, else by its name", () => {
  assert.equal(delegationName(line("a")), "A");
  assert.equal(delegationName(line("a", { persona: "" })), "a · pour card-handler");
});

test("the time runs with `now` while it works, and stops at its end once it gave back", () => {
  const running = line("a");
  assert.equal(delegationTime(running, Date.parse(at("10:00:45")), FR), "45 s");
  assert.equal(delegationTime(running, Date.parse(at("10:02:05")), FR), "2 min 05 s");
  const done = line("a", { state: "done", ended_at: at("10:03:00") });
  assert.equal(delegationTime(done, Date.parse(at("11:00:00")), FR), "3 min 00 s");
});

test("each state has a word and an icon, never the colour alone", () => {
  const seen = (state: Delegation["state"]) => delegationState(line("a", { state }), FR);
  assert.deepEqual(seen("running"), { word: "travaille", icon: "i-lucide-loader-circle" });
  assert.deepEqual(seen("done"), { word: "a rendu", icon: "i-lucide-check" });
  assert.deepEqual(seen("failed"), { word: "a échoué", icon: "i-lucide-triangle-alert" });
  assert.equal(delegationState(line("a"), EN).word, "works");
});

test("a delegation that gave back and has a delegate of its own still shown is waiting for it", () => {
  const a = line("a", { state: "done", ended_at: at("10:03:00") });
  const c = line("c", { depth: 2, by: "a" });
  assert.deepEqual([...delegationWaits([a, c], FR)], [["a", "attend C"]]);
  assert.equal(delegationWaits([a], FR).size, 0);
  assert.equal(delegationWaits([line("a"), c], FR).size, 0, "one that works waits for no one");
});

test("the head counts the delegations by state, the ones that work first", () => {
  const w = (n: number) => Array.from({ length: n }, (_, i) => line(`w${i}`));
  const done = line("d", { state: "done", ended_at: at("10:03:00") });
  const failed = line("f", { state: "failed", ended_at: at("10:03:00") });
  assert.deepEqual(delegationsHead([...w(2), done], FR), ["2 travaillent", "1 a rendu"]);
  assert.deepEqual(delegationsHead([...w(1), done, done, failed], FR), ["1 travaille", "2 ont rendu", "1 a échoué"]);
  assert.deepEqual(delegationsHead([failed, failed], EN), ["2 failed"]);
});

test("what the owner will do is said once it gave back or failed, and nothing while it works", () => {
  assert.equal(delegationAfter(line("a"), FR), "");
  assert.equal(delegationAfter(line("a", { state: "done" }), FR), "Bach le lira à son prochain run.");
  assert.equal(delegationAfter(line("a", { state: "failed" }), FR), "Bach l'apprendra à son prochain run.");
});

const tool = (text: string, time = "10:00:00") => ({ kind: "tool", line: text, at: time ? at(time) : "" });

test("what a delegation at work does is its last step's line, « Travaille… » alone when it has none yet", () => {
  assert.equal(delegationDoing(line("a", { step: tool("Read docs/GLOSSARY.md") }), FR), "Travaille… · Read docs/GLOSSARY.md");
  assert.equal(delegationDoing(line("a", { step: { kind: "say", line: "Je lis le glossaire.", at: "" } }), FR), "Travaille… · Je lis le glossaire.");
  assert.equal(delegationDoing(line("a"), FR), "Travaille…");
});

test("« rien depuis 1 min » begins at 60 s after the step, not before, and never for a step with no time", () => {
  const d = line("a", { step: tool("Read x", "10:00:00") });
  assert.equal(delegationQuiet(d, Date.parse(at("10:00:59"))), false);
  assert.equal(delegationQuiet(d, Date.parse(at("10:01:00"))), true);
  assert.equal(delegationQuiet(line("a", { step: tool("Read x", "") }), Date.parse(at("12:00:00"))), false);
  assert.equal(delegationQuiet(line("a"), Date.parse(at("12:00:00"))), false);
  assert.equal(delegationQuiet(line("a", { state: "done", step: tool("Read x") }), Date.parse(at("12:00:00"))), false);
});

test("what a delegation that gave back says is its last word, what a failed one says is its error", () => {
  assert.equal(delegationHint(line("a", { state: "done", said: "Voici le plan.\nEn détail." })), "Voici le plan.");
  assert.equal(delegationHint(line("a", { state: "failed", failure: "Boom" })), "Boom");
  assert.equal(delegationHint(line("a")), "");
});
