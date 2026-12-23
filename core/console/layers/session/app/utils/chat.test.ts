import { test } from "node:test";
import assert from "node:assert/strict";
import { TICKS_AFTER, buildChat, currentRun, ticksShown, isSessionSender, senderSpeaker, runWork, toolIcon, toolName, toolSummary, type Who } from "./chat.ts";
import type { Detail, InForceView, MessageView, RunView, SessionView, ToolView, Trace, TracedRun } from "./sessions.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const session = { id: "81b7ec4a", name: "alpha", status: "running", started_at: "2026-11-08T00:30:00Z" } as SessionView;
const run = (n: number, o: Partial<RunView> = {}): RunView => ({
  id: `r${n}`, n, status: "done", started_at: `2026-11-08T0${n}:00:00Z`, ended_at: `2026-11-08T0${n}:05:00Z`, cost_usd: 0.1 * n, turns: n, result: `résultat ${n}`, stop_reason: "", expects: [], missing: [], cut: "", debussy: "", models: [], instructions: "", applied: true, ...o,
});
const msg = (body: string, o: Partial<MessageView> = {}): MessageView => ({ id: null, at: "2026-11-08T01:00:00Z", sender: "director", sender_name: "director", body, state: "delivered", run: "", files: [], preamble: "", text: body, report: null, ...o });
const NOTHING: InForceView = { kept: true, agent: "", run: 1, persona: "", text: "", brief: "" };
const detail = (runs: RunView[], messages: MessageView[], instructions: InForceView = NOTHING): Detail => ({ session, runs, messages, steps: [], instructions });
const traced = (runs: TracedRun[]): Trace => ({
  session: session.id, runs, cwd: "", changes: [], skills: [], connectors: [], servers_read: false, access: null, context: null,
});
const tool = (name: string, arg = "", output = "", ok = true): ToolView => ({ name, arg, output, ok, at: "", server: "", server_tool: "", input_size: 0, input_cut: false, output_size: 0, output_cut: false });

test("a series of tools is summed up by name, in order of first appearance", () => {
  assert.equal(toolSummary([tool("Read"), tool("Edit"), tool("Read"), tool("Read"), tool("Bash")]), "Read ×3, Edit, Bash");
  assert.equal(toolSummary([]), "");
});

test("each run holds what it was asked and what it answered; the pending messages wait apart", () => {
  const chat = buildChat(detail([run(1), run(2)], [msg("un", { run: "r1" }), msg("deux", { run: "r2" }), msg("trois", { state: "pending" })]), undefined, undefined, undefined, FR_TONGUE);
  assert.deepEqual(chat.runs.map((r) => [r.n, r.asked.map((m) => m.body), r.result]), [[1, ["un"], "résultat 1"], [2, ["deux"], "résultat 2"]]);
  assert.deepEqual(chat.queue.map((m) => m.body), ["trois"]);
});

test("a run that is starting or running is live, the others are not", () => {
  const chat = buildChat(detail([run(1), run(2, { status: "running", ended_at: null, result: "", cost_usd: null })], []), undefined, undefined, undefined, FR_TONGUE);
  assert.deepEqual(chat.runs.map((r) => r.live), [false, true]);
  assert.equal(chat.runs[1]?.end, null);
});

test("a message waits for a run to come only when no run is live: none, finished or failed, yes; live or empty queue, no", () => {
  const pending = [msg("attend", { state: "pending" })];
  const live = run(2, { status: "running", ended_at: null, result: "", cost_usd: null });
  assert.equal(buildChat(detail([], pending), undefined, undefined, undefined, FR_TONGUE).waiting, true);
  assert.equal(buildChat(detail([run(1)], pending), undefined, undefined, undefined, FR_TONGUE).waiting, true);
  assert.equal(buildChat(detail([run(1, { status: "failed" })], pending), undefined, undefined, undefined, FR_TONGUE).waiting, true);
  assert.equal(buildChat(detail([run(1), live], pending), undefined, undefined, undefined, FR_TONGUE).waiting, false);
  assert.equal(buildChat(detail([run(1)], []), undefined, undefined, undefined, FR_TONGUE).waiting, false);
});

const say = (text: string) => ({ say: text, say_size: text.length, say_cut: false, tool: null });
const call = (t: ToolView) => ({ say: "", say_size: 0, say_cut: false, tool: t });

test("every run keeps its own steps from the trace: what it said and the tools it called, in order", () => {
  const read = tool("Read", "/w/a.py", "42 lignes");
  const trace = traced([{ id: "r1", n: 1, status: "done", steps: [say("je lis"), call(read), say("je corrige")] }, { id: "r2", n: 2, status: "done", steps: [call(tool("Edit"))] }]);
  const chat = buildChat(detail([run(1), run(2)], []), trace, undefined, undefined, FR_TONGUE);
  assert.deepEqual(chat.runs[0]?.steps, [say("je lis"), call(read), say("je corrige")]);
  assert.deepEqual(chat.runs[1]?.steps.map((s) => s.tool?.name), ["Edit"]);
});

test("before the trace is read, a run has no step yet", () => {
  assert.deepEqual(buildChat(detail([run(1)], []), undefined, undefined, undefined, FR_TONGUE).runs[0]?.steps, []);
});

test("a run that failed or was lost failed; a stopped one did not", () => {
  const chat = buildChat(detail([run(1, { status: "failed" }), run(2, { status: "lost" }), run(3, { status: "stopped" }), run(4)], []), undefined, undefined, undefined, FR_TONGUE);
  assert.deepEqual(chat.runs.map((r) => r.failed), [true, true, false, false]);
});

test("what a run did on the way is counted, its tools summed up, and the last thing it said kept", () => {
  const steps = [say("je lis"), call(tool("Read")), call(tool("Bash", "", "", false)), say("je corrige"), call(tool("Read"))];
  assert.deepEqual(runWork(steps, FR_TONGUE), { count: "2 remarques · 3 outils · 1 échec", tools: "Read ×2, Bash", latest: "je corrige" });
  assert.deepEqual(runWork([call(tool("mcp__github__get_me"))], FR_TONGUE), { count: "1 outil", tools: "github · get_me", latest: "" });
});

test("a connector's tool is named under its connector; the others keep their name", () => {
  assert.equal(toolName("mcp__github__create_pull_request"), "github · create_pull_request");
  assert.equal(toolName("Read"), "Read");
});

test("a run stopped without a result answers with the stop and its reason", () => {
  const chat = buildChat(detail([run(1, { status: "stopped", result: "", stop_reason: "fausse piste" }), run(2, { status: "stopped", result: "" }), run(3, { result: "" })], []), undefined, undefined, undefined, FR_TONGUE);
  assert.deepEqual(chat.runs.map((r) => r.result), ["arrêté : fausse piste", "arrêté", ""]);
});

test("a session with no run has an empty conversation", () => {
  const chat = buildChat(detail([], [msg("premier", { state: "pending" })]), undefined, undefined, undefined, FR_TONGUE);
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

test("the run bar draws its timeline of ticks only for a long thread", () => {
  assert.equal(ticksShown(TICKS_AFTER), false);
  assert.equal(ticksShown(TICKS_AFTER + 1), true);
});

test("a known tool has its icon, an unknown one a wrench", () => {
  assert.equal(toolIcon("Bash"), "i-lucide-terminal");
  assert.equal(toolIcon("Quelque"), "i-lucide-wrench");
});

test("the conversation carries the persona it is given, none by default", () => {
  const persona = { id: "lead", name: "Ravel", has_face: false };
  assert.equal(buildChat(detail([run(1)], []), undefined, undefined, undefined, FR_TONGUE).persona, null);
  assert.deepEqual(buildChat(detail([run(1)], []), null, persona, undefined, FR_TONGUE).persona, persona);
});

test("a message is said by its sender's key: the reader to the right, the engine and a session to the left in a bubble of their own", () => {
  const who = { director: { key: "director", name: "", has_avatar: true }, agents: { s9: { id: "lead", name: "Ravel", has_face: true }, s8: null } };
  const as = (m: Partial<MessageView>, w: Who | undefined = who) => senderSpeaker(msg("a", m), w, FR_TONGUE);
  assert.deepEqual(as({}), { voice: { name: "Directeur", face: "/api/director/avatar" }, side: "right", bubble: "out", by: "Directeur" });
  assert.deepEqual(senderSpeaker(msg("a"), undefined, FR_TONGUE).voice, { name: "Directeur", face: null });
  assert.deepEqual(as({ sender: "engine:sweep", sender_name: "engine:sweep" }), { voice: { name: "Moteur", face: null }, side: "left", bubble: "other", by: "Moteur" });
  assert.deepEqual(as({ sender: "s9", sender_name: "alpha" }), { voice: { name: "Ravel", face: "/api/agents/lead/face" }, side: "left", bubble: "other", by: "alpha" });
  assert.equal(as({ sender: "s8", sender_name: "beta" }).voice.name, "beta");
  assert.equal(senderSpeaker(msg("a", { sender: "s7", sender_name: "gamma" }), undefined, FR_TONGUE).voice.name, "gamma");
});

test("another Director's message is signed by their name, on the other side and in a tint of its own; only the reader's stands on the right", () => {
  const ines: Who = { director: { key: "director:ines", name: "Inès Haddad", has_avatar: true }, agents: {} };
  assert.deepEqual(senderSpeaker(msg("a", { sender: "director:camille", sender_name: "Camille Renaud" }), ines, FR_TONGUE),
    { voice: { name: "Camille Renaud", face: null }, side: "left", bubble: "peer", by: "Camille Renaud" });
  assert.deepEqual(senderSpeaker(msg("a", { sender: "director:ines", sender_name: "Inès Haddad" }), ines, FR_TONGUE),
    { voice: { name: "Inès Haddad", face: "/api/director/avatar" }, side: "right", bubble: "out", by: "Inès Haddad" });
});

test("the anonymous Director is named in the reader's language, theirs when they are the reader", () => {
  const anonymous: Who = { director: { key: "director", name: "", has_avatar: false }, agents: {} };
  const ines: Who = { director: { key: "director:ines", name: "Inès Haddad", has_avatar: false }, agents: {} };
  const m = msg("a", { sender: "director", sender_name: "Directeur" });
  assert.deepEqual([FR_TONGUE, tongueOf("en")].map((t) => senderSpeaker(m, anonymous, t).by), ["Directeur", "Director"]);
  assert.equal(senderSpeaker(m, anonymous, FR_TONGUE).side, "right");
  assert.deepEqual([senderSpeaker(m, ines, FR_TONGUE).side, senderSpeaker(m, ines, tongueOf("en")).voice.name], ["left", "Director"]);
});

test("only a session's key is a session sender", () => {
  assert.deepEqual(["81b7ec4a", "director", "engine:sweep", "external", "ticket:12"].map(isSessionSender), [true, false, false, false, false]);
  assert.deepEqual(buildChat(detail([], []), null, null, { director: null, agents: {} }, FR_TONGUE).who, { director: null, agents: {} });
});

test("the chat carries the session's harness, so the agent without persona is named after it", () => {
  const d = detail([run(1)], []);
  d.session.harness = "vibe";
  assert.equal(buildChat(d, undefined, undefined, undefined, FR_TONGUE).harness, "vibe");
});

test("a run carries whether its text was applied, and the chat the text in force of the session, as the gateway gave it", () => {
  const born: InForceView = { kept: true, agent: "lead", run: 1, persona: "Alma", text: "Tu mènes.", brief: "Le 7." };
  const chat = buildChat(detail([run(1), run(2, { applied: false }), run(3, { applied: null })], [], born), undefined, undefined, undefined, FR_TONGUE);
  assert.deepEqual(chat.runs.map((r) => r.applied), [true, false, null]);
  assert.equal(chat.inForce, born);
  assert.equal(chat.started, session.started_at);
});
