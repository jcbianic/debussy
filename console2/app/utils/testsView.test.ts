import { test } from "node:test";
import assert from "node:assert/strict";
import { announceRuns, runDur, runPct, testsPlural, presentTests, runStates, sideBySide, runTail } from "./testsView.ts";
import type { TestRun } from "../data/types.ts";

const run = (id: string, over: Partial<TestRun> = {}): TestRun => ({
  id, label: `run ${id}`, commit: "abc1234", trigger: "push", state: "pass", startedMin: 5, total: 10, done: 10, passed: 10, failed: 0, skipped: 0, suites: [], failures: [], ...over,
});
const facts = (runs: TestRun[], over = {}) => ({ runs, captures: [], real: false, summaryOnly: false, ...over });

test("résumé : aucun run, tout vert, rouges, run en cours", () => {
  assert.match(presentTests(facts([])).summary, /Aucun test/);
  assert.equal(presentTests(facts([run("a")])).summary, "Dernier run : tout vert (10 tests)");
  assert.equal(presentTests(facts([run("a", { state: "fail", failed: 2 })])).summary, "Dernier run : 2 rouges sur 10");
  assert.equal(presentTests(facts([run("a", { state: "fail", failed: 1, total: 0 })])).summary, "Dernier run : 1 rouge");
  assert.equal(presentTests(facts([run("b", { state: "running" }), run("a")])).summary, "1 run en cours · dernier run : tout vert (10 tests)");
  assert.equal(presentTests(facts([run("c", { state: "running" }), run("b", { state: "running" })])).summary, "2 runs en cours");
});

test("le dernier run en échec rougit le résumé", () => {
  assert.equal(presentTests(facts([run("a", { state: "fail", failed: 1 })])).bad, true);
  assert.equal(presentTests(facts([run("a")])).bad, false);
});

test("delta avec le run terminé précédent : ton ok si moins de rouges, rien si égal ou en cours", () => {
  const vm = presentTests(facts([run("c", { failed: 0 }), run("b", { state: "running" }), run("a", { state: "fail", failed: 2 })]));
  assert.deepEqual(vm.deltas.c, { text: "2 rouges → 0", tone: "ok" });
  assert.equal(vm.deltas.b, undefined);
  const worse = presentTests(facts([run("b", { state: "fail", failed: 3 }), run("a", { failed: 0 })]));
  assert.deepEqual(worse.deltas.b, { text: "0 rouge → 3", tone: "bad" });
  assert.deepEqual(presentTests(facts([run("b", { failed: 1 }), run("a", { failed: 1 })])).deltas, {});
});

test("relance : seulement en démo, le plus récent run terminé", () => {
  const runs = [run("b", { state: "running" }), run("a")];
  const vm = presentTests(facts(runs));
  assert.deepEqual([vm.canRelaunch, vm.relaunchAllTarget, vm.relaunchAllEnabled], [true, "a", true]);
  assert.equal(presentTests(facts(runs, { real: true })).canRelaunch, false);
  assert.equal(presentTests(facts([run("a", { state: "running" })])).relaunchAllEnabled, false);
});

test("note de résumé : cœur sans détail des échecs et au moins un run ; sorties de terminal ; premier run ouvert", () => {
  assert.equal(presentTests(facts([run("a")], { summaryOnly: true })).summaryOnlyNote, true);
  assert.equal(presentTests(facts([], { summaryOnly: true })).summaryOnlyNote, false);
  const caps = [{ id: "1", kind: "result", title: "", caption: "", lines: [] }, { id: "2", kind: "problem", title: "", caption: "", lines: [] }] as never;
  assert.deepEqual(presentTests(facts([run("a")], { captures: caps })).results.map((c) => c.id), ["1"]);
  assert.equal(presentTests(facts([run("b"), run("a")])).firstOpen, "b");
});

test("annonce : un changement d'état seulement, jamais à l'identique", () => {
  const a = [run("a", { state: "running" })];
  assert.equal(announceRuns(runStates(a), a), "");
  assert.equal(announceRuns({}, a), "Run run a démarré.");
  assert.equal(announceRuns(runStates(a), [run("a", { state: "pass" })]), "Run run a terminé : tout vert.");
  assert.equal(announceRuns(runStates(a), [run("a", { state: "fail", failed: 2 })]), "Run run a terminé : 2 échecs.");
});

test("formats : pluriel, pourcentage borné, durée, queue du log, attendu / obtenu", () => {
  assert.deepEqual([testsPlural(1, "rouge"), testsPlural(2, "rouge"), testsPlural(2, "échec vu", "échecs vus")], ["1 rouge", "2 rouges", "2 échecs vus"]);
  assert.deepEqual([runPct(5, 10), runPct(15, 10), runPct(1, 0)], [50, 100, 0]);
  assert.deepEqual([runDur(undefined), runDur(42.4), runDur(125)], ["", "42 s", "2 min 05 s"]);
  assert.equal(runTail(run("a", { log: ["1", "2", "3", "4", "5", "6", "7"] })).length, 6);
  assert.deepEqual(sideBySide({ expected: "a\nb", actual: "a\nc\nd" } as never), [{ e: "a", a: "a", diff: false }, { e: "b", a: "c", diff: true }, { e: "", a: "d", diff: true }]);
});
