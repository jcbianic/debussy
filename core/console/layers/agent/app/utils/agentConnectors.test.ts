import { test } from "node:test";
import assert from "node:assert/strict";
import { connectorCalls, connectorCount, connectorMatch, connectorSource, connectorState, connectorSummary, connectorTally, connectorVariable, connectorsTally, mcpLine, seenMatch, type AgentConnectors, type ConnectorEntry, type ConnectorLine, type ConnectorSeen } from "./agentConnectors.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR = tongueOf("fr");

const line = (server: string, state: string, more: Partial<ConnectorLine> = {}) =>
  ({ server, state, status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more }) as ConnectorLine;
const base = { declared: ["a"], harness: "claude", unread: false, lines: [], leaks: [], seen: 0, idle: 0, suggested: [], to_define: [], problems: 0, unreadable: "" } as AgentConnectors;

test("every state has an icon and a word, never a colour alone", () => {
  for (const s of ["failed", "undefined", "unknown", "connected", "undeclared", "unread"]) {
    const x = connectorState(s, FR);
    assert.ok(x.icon.startsWith("i-lucide-") && x.label && x.tone, s);
  }
  assert.equal(connectorState("failed", FR).label, "en échec");
  assert.equal(connectorState("undeclared", FR).tone, "bad");
});

test("the tally counts each state, the leaks as undeclared, in a fixed order, with its word agreeing in number", () => {
  const c = { ...base, lines: [line("a", "failed"), line("b", "connected"), line("c", "connected")], leaks: [line("g", "undeclared")] };
  assert.deepEqual(connectorTally(c, FR).map((x) => [x.state, x.n, x.label]), [["connected", 2, "connectés"], ["failed", 1, "en échec"], ["undeclared", 1, "non déclaré"]]);
});

test("the tab counts the keys named, « compte » without a key; a problem of the brick is what to settle", () => {
  assert.equal(connectorCount({ ...base, declared: ["a", "b"] }, FR), "2");
  assert.equal(connectorCount({ ...base, declared: [] }, FR), "0");
  assert.equal(connectorCount({ ...base, declared: null }, FR), "compte");
});

test("the calls are said in marks and in words; unread says nothing", () => {
  assert.deepEqual(connectorCalls(line("a", "connected", { ok: 34, ko: 1 }), FR), { text: "34 ✓ · 1 ✕", label: "34 appels réussis, 1 en échec" });
  assert.deepEqual(connectorCalls(line("a", "unread"), FR), { text: "—", label: "appels non lus" });
});

test("the line to write in the agent's file names the servers, quoted", () => {
  assert.equal(mcpLine(["github", "slack"]), 'mcp = ["github", "slack"]');
});

const entry = (server: string, state: string, more: Partial<ConnectorEntry> = {}) =>
  ({ server, state, defined: state !== "undefined", uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more }) as ConnectorEntry;

test("a variable is its name, and says so when .env.local gives it no value", () => {
  assert.deepEqual(connectorVariable({ name: "SENTRY_ORG", present: true }, FR), { text: "SENTRY_ORG", title: "", absent: false });
  assert.deepEqual(connectorVariable({ name: "SENTRY_AUTH_TOKEN", present: false }, FR), { text: "SENTRY_AUTH_TOKEN absente", title: "absente de .env.local", absent: true });
});

test("a source is said by the domain's word: claude.ai or the account", () => {
  assert.equal(connectorSource("claude.ai", FR), "claude.ai");
  assert.equal(connectorSource("account", FR), "compte");
});

test("the summary counts each state once and the variables absent, in the tally's order", () => {
  const c = { entries: [entry("a", "failed", { variables: [{ name: "X", present: false }, { name: "Y", present: false }] }), entry("b", "connected"), entry("c", "failed")], seen: [], to_fix: 2, unreadable: "" };
  const s = connectorSummary(c, FR);
  assert.deepEqual(s.states.map((x) => [x.state, x.n]), [["connected", 1], ["failed", 2]]);
  assert.equal(s.absent, 2);
  assert.equal(s.agents, 0);
});

test("the agents counted are the distinct ones that use a server", () => {
  const use = (agent: string) => ({ agent, agent_name: agent, mode: "strict", state: "connected", status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "" });
  const c = { entries: [entry("a", "connected", { uses: [use("r"), use("s")] }), entry("b", "connected", { uses: [use("r")] })], seen: [], to_fix: 0, unreadable: "" };
  assert.equal(connectorSummary(c, FR).agents, 2);
});

test("the term narrows servers by name, variable and agent; a seen connector by name and source", () => {
  const e = entry("github", "connected", { variables: [{ name: "GITHUB_TOKEN", present: true }], uses: [{ agent: "r", agent_name: "Ravel" } as ConnectorEntry["uses"][number]] });
  assert.ok(connectorMatch(e, { source: "", q: "git" }) && connectorMatch(e, { source: "", q: "ravel" }) && connectorMatch(e, { source: "", q: "token" }));
  assert.equal(connectorMatch(e, { source: "", q: "sentry" }), false);
  assert.ok(seenMatch({ server: "claude_ai_Notion", source: "claude.ai" } as ConnectorSeen, { source: "", q: "notion" }));
});

test("the tab counts the servers of the instance, under the term", () => {
  const c = { entries: [entry("github", "connected"), entry("sentry", "failed")], seen: [], to_fix: 0, unreadable: "" };
  assert.deepEqual(connectorsTally(c, ""), { "": 2 });
  assert.deepEqual(connectorsTally(c, "sen"), { "": 1 });
});
