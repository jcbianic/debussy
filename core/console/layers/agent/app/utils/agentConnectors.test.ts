import { test } from "node:test";
import assert from "node:assert/strict";
import { connectorCalls, connectorCount, connectorState, connectorTally, mcpLine, type AgentConnectors, type ConnectorLine } from "./agentConnectors.ts";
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
