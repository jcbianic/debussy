// What the session layer's utils write, in the reader's language: French is the reference (the tests of each util say it), English is here.
// A plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { buildChat, runWork } from "./chat.ts";
import { MODELS } from "../../../../app/utils/models.ts";
import { PERIODS, periodLabel, sessionTabs, type Detail, type RunView, type SessionView, type TraceStep } from "./sessions.ts";
import { countsText, pairView, partiesOf, sequence, buildPairs, waitText, type Tree, type TreeMessage, type TreeNode } from "./sessionTree.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

const say = (text: string): TraceStep => ({ say: text, say_size: text.length, say_cut: false, tool: null });
const call = (ok = true): TraceStep => ({ say: "", say_size: 0, say_cut: false, tool: { name: "Read", arg: "a", output: "", ok, at: "", server: "", server_tool: "", input_size: 0, input_cut: false, output_size: 0, output_cut: false } });
const steps = (notes: number, tools: number, failed: number): TraceStep[] => [
  ...Array.from({ length: notes }, () => say("note")), ...Array.from({ length: tools - failed }, () => call()), ...Array.from({ length: failed }, () => call(false)),
];

test("what a run did is counted, each word agreeing with its number, at 0, 1 and 2", () => {
  const count = (tongue: typeof fr, n: number) => runWork(steps(n, n, n === 2 ? 1 : 0), tongue).count;
  assert.deepEqual([0, 1, 2].map((n) => count(fr, n)), ["", "1 remarque · 1 outil", "2 remarques · 2 outils · 1 échec"]);
  assert.deepEqual([0, 1, 2].map((n) => count(en, n)), ["", "1 note · 1 tool", "2 notes · 2 tools · 1 failure"]);
});

test("a stopped run says it, with its reason when it has one", () => {
  const run = { id: "r1", n: 1, status: "stopped", started_at: "2026-11-08T01:00:00Z", ended_at: "2026-11-08T01:05:00Z", cost_usd: 0, turns: 1, result: "", stop_reason: "trop long", models: [] } as unknown as RunView;
  const detail = { session: { id: "a", name: "a", status: "stopped" } as SessionView, runs: [run], messages: [], steps: [] } as unknown as Detail;
  assert.equal(buildChat(detail, null, null, undefined, fr).runs[0]!.result, "arrêté : trop long");
  assert.equal(buildChat(detail, null, null, undefined, en).runs[0]!.result, "stopped: trop long");
  assert.equal(buildChat({ ...detail, runs: [{ ...run, stop_reason: "" }] }, null, null, undefined, en).runs[0]!.result, "stopped");
});

test("the tabs, the budget's periods and the model choices are said in the reader's language", () => {
  assert.deepEqual(sessionTabs(3, en).map((t) => t.label), ["Conversation", "Tree · 3"]);
  assert.equal(periodLabel("week", fr), "7 j");
  assert.equal(periodLabel("week", en), "7 d");
  assert.deepEqual(PERIODS.map((p) => en.label(p.label)), ["24 h", "7 d", "30 d"]);
  assert.equal(en.label(MODELS[0]!.label), "Default");
  assert.equal(fr.label(MODELS[0]!.label), "Défaut");
});

const at = (min: number) => `2026-11-08T10:${String(min).padStart(2, "0")}:00Z`;
const node = (o: Partial<TreeNode> & { id: string; name: string }): TreeNode =>
  ({ title: "", role: "", status: "done", archived: false, owner: "director", owner_name: "director", depth: 0, started_at: at(0), ended_at: null, cost_usd: 0, tree_cost_usd: 0, runs: [], link: null, ...o }) as TreeNode;
const message = (o: Partial<TreeMessage> & { id: number; sender: string; session: string; body: string; at: string }): TreeMessage =>
  ({ sender_name: o.sender, sender_run: null, run: 1, state: "delivered", delivered_at: o.at, link: null, ...o }) as TreeMessage;
const tree = {
  root: "lead", focus: "lead", partial: false, counts: { sessions: 2, runs: 0, running: 0, cost_usd: 0 },
  sessions: [node({ id: "lead", name: "lead", title: "Pilote", cost_usd: 1, tree_cost_usd: 3 }), node({ id: "ia", name: "impl-a", title: "Partie A", owner: "lead", owner_name: "lead", depth: 1, link: 0 })],
  messages: [
    message({ id: 1, sender: "director", session: "lead", body: "pilote", at: at(0) }),
    message({ id: 2, sender: "lead", session: "ia", body: "partie A", at: at(2), delivered_at: null, state: "pending", run: null, link: 0 }),
    message({ id: 3, sender: "x1", sender_name: "ailleurs", session: "lead", body: "coucou", at: at(5) }),
  ],
  links: [{ owner: "lead", owner_name: "lead", session: "ia", steps: [{ at: at(2), message: 2, run: null }], down: 1, up: 0, results: 0 }],
} as unknown as Tree;

test("the results of a link are counted at 0, 1 and 2, in both languages", () => {
  const counts = (tongue: typeof fr) => [0, 1, 2].map((res) => countsText({ down: 1, up: 2, res }, tongue));
  assert.deepEqual(counts(fr), ["↓1 ↑2", "↓1 ↑2 · 1 résultat", "↓1 ↑2 · 2 résultats"]);
  assert.deepEqual(counts(en), ["↓1 ↑2", "↓1 ↑2 · 1 result", "↓1 ↑2 · 2 results"]);
});

test("a message's wait is said in the reader's language", () => {
  const pending = tree.messages[1]!;
  assert.equal(waitText(pending, "UTC", undefined, fr), "en attente");
  assert.equal(waitText(pending, "UTC", Date.parse(at(5)), fr), "en attente · 3 min");
  assert.equal(waitText(pending, "UTC", Date.parse(at(5)), en), "waiting · 3 min");
  assert.equal(waitText(tree.messages[2]!, "UTC", undefined, en), "read by r1");
});

test("the parties of a tree and the panel of a link are said in English", () => {
  const parties = partiesOf(tree, en);
  assert.deepEqual([parties.get("director")?.name, parties.get("director")?.title, parties.get("x1")?.title], ["Director", "console", "outside the tree"]);
  assert.match(parties.get("lead")!.cost!, /sub-tree/);
  const view = pairView(tree, buildPairs(tree), 0, "UTC", Date.parse(at(5)), en)!;
  assert.equal(view.what, "owner → sub-session link · « Partie A »");
  assert.equal(view.items[0]!.wait, "waiting for 3 min");
  assert.equal(pairView(tree, buildPairs(tree), 1, "UTC", undefined, en)!.what, "the Director's messages");
});

test("the diagram's columns and arrows are said in the reader's language", () => {
  const layout = sequence(tree, buildPairs(tree), "UTC", Date.parse(at(5)), undefined, en);
  assert.equal(layout.columns[0]!.name, "Director");
  assert.equal(layout.arrows.find((a) => a.id === "m2")!.sub, "waiting · 3 min");
});
