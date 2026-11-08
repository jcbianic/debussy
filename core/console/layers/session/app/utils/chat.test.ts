import { test } from "node:test";
import assert from "node:assert/strict";
import { FLAT_MAX, buildChat, currentRun, isCompact, parseTool, toolIcon, toolSummary } from "./chat.ts";
import type { Detail, MessageView, RunView, SessionView, StepView } from "./sessions.ts";

const session = { id: "81b7ec4a", name: "alpha", status: "running" } as SessionView;
const run = (n: number, o: Partial<RunView> = {}): RunView => ({
  id: `r${n}`, n, status: "done", started_at: `2026-11-08T0${n}:00:00Z`, ended_at: `2026-11-08T0${n}:05:00Z`, cost_usd: 0.1 * n, turns: n, result: `résultat ${n}`, stop_reason: "", ...o,
});
const msg = (body: string, o: Partial<MessageView> = {}): MessageView => ({ id: null, at: "2026-11-08T01:00:00Z", sender: "director", body, state: "delivered", run: "", ...o });
const detail = (runs: RunView[], messages: MessageView[], steps: StepView[] = []): Detail => ({ session, runs, messages, steps });

test("a tool step is a name and what it was given", () => {
  assert.deepEqual(parseTool('Read {"file_path": "/w/a.py"}'), { name: "Read", arg: '{"file_path": "/w/a.py"}' });
  assert.deepEqual(parseTool("Bash"), { name: "Bash", arg: "" });
});

test("a series of tools is summed up by name, in order of first appearance", () => {
  const t = (name: string) => ({ name, arg: "" });
  assert.equal(toolSummary([t("Read"), t("Edit"), t("Read"), t("Read"), t("Bash")]), "Read ×3, Edit, Bash");
  assert.equal(toolSummary([]), "");
});

test("each run holds what it was asked and what it answered; the pending messages wait apart", () => {
  const chat = buildChat(detail([run(1), run(2)], [msg("un", { run: "r1" }), msg("deux", { run: "r2" }), msg("trois", { state: "pending" })]));
  assert.deepEqual(chat.runs.map((r) => [r.n, r.asked.map((m) => m.body), r.result]), [[1, ["un"], "résultat 1"], [2, ["deux"], "résultat 2"]]);
  assert.deepEqual(chat.queue.map((m) => m.body), ["trois"]);
});

test("a run that is starting or running is live, the others are not", () => {
  const chat = buildChat(detail([run(1), run(2, { status: "running", ended_at: null, result: "", cost_usd: null })], []));
  assert.deepEqual(chat.runs.map((r) => r.live), [false, true]);
  assert.equal(chat.runs[1]?.end, null);
});

test("the steps belong to the latest run only: its tools and what it said on the way", () => {
  const steps: StepView[] = [{ kind: "say", text: "je lis" }, { kind: "tool", text: 'Read {"f": 1}' }, { kind: "tool", text: "Bash" }, { kind: "result", text: "fini" }];
  const chat = buildChat(detail([run(1), run(2)], [], steps));
  assert.deepEqual(chat.runs[0]?.tools, []);
  assert.deepEqual(chat.runs[1]?.tools.map((t) => t.name), ["Read", "Bash"]);
  assert.deepEqual(chat.runs[1]?.says, ["je lis"]);
});

test("a run stopped without a result answers with the stop and its reason", () => {
  const chat = buildChat(detail([run(1, { status: "stopped", result: "", stop_reason: "fausse piste" }), run(2, { status: "stopped", result: "" }), run(3, { result: "" })], []));
  assert.deepEqual(chat.runs.map((r) => r.result), ["arrêté : fausse piste", "arrêté", ""]);
});

test("a session with no run has an empty conversation", () => {
  const chat = buildChat(detail([], [msg("premier", { state: "pending" })]));
  assert.deepEqual([chat.runs.length, chat.queue.length, chat.last], [0, 1, null]);
});

test("the current run is the last whose marker has passed the top; at the bottom it is the last run", () => {
  const anchors = [{ n: 1, top: 0 }, { n: 2, top: 300 }, { n: 3, top: 900 }];
  assert.equal(currentRun(anchors, 0, false), 1);
  assert.equal(currentRun(anchors, 290, false), 2);
  assert.equal(currentRun(anchors, 860, false), 2);
  assert.equal(currentRun(anchors, 880, false), 3);
  assert.equal(currentRun(anchors, 100, true), 3);
  assert.equal(currentRun([], 0, true), 0);
});

test("the run bar is flat up to a few runs, then compact", () => {
  assert.equal(isCompact(FLAT_MAX), false);
  assert.equal(isCompact(FLAT_MAX + 1), true);
});

test("a known tool has its icon, an unknown one a wrench", () => {
  assert.equal(toolIcon("Bash"), "i-lucide-terminal");
  assert.equal(toolIcon("Quelque"), "i-lucide-wrench");
});
