import { test } from "node:test";
import assert from "node:assert/strict";
import { connectorCalls, connectorCount, connectorMatch, connectorSource, connectorState, connectorSummary, connectorTally, connectorVariable, connectorsTally, seenMatch, keyMode, strictCounts, attachable, connectorMode, connectorTargets, type AgentConnectors, type ConnectorEntry, type ConnectorLine, type ConnectorSeen } from "./agentConnectors.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR = tongueOf("fr");

const line = (server: string, state: string, more: Partial<ConnectorLine> = {}) =>
  ({ server, state, status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", pending: "", ...more }) as ConnectorLine;
const base = { declared: ["a"], harness: "claude", unread: false, lines: [], leaks: [], seen: 0, idle: 0, suggested: [], to_define: [], problems: 0, unreadable: "", strict: null, detached: [] } as AgentConnectors;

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

test("the key's mode: strict, none, account, and unread whatever the key", () => {
  assert.equal(keyMode({ declared: ["a"], unread: false }), "strict");
  assert.equal(keyMode({ declared: [], unread: false }), "none");
  assert.equal(keyMode({ declared: null, unread: false }), "account");
  assert.equal(keyMode({ declared: ["a"], unread: true }), "unread");
  assert.ok(connectorMode("none", FR).label);
});

test("strictCounts: what is lost is the account's called ones not kept, and the never called; those that served are counted apart", () => {
  const plan = { account: 23, never_called: 18, loses: [{ server: "notion", ok: 14, ko: 0, to_define: true }, { server: "github", ok: 32, ko: 0, to_define: false }, { server: "gmail", ok: 0, ko: 0, to_define: true }] };
  const c = strictCounts(plan, ["github"]);
  assert.deepEqual([c.kept, c.lost, c.used, c.lose.map((l) => l.server)], [1, 20, 1, ["notion", "gmail"]]);
  assert.deepEqual([strictCounts(plan, []).lost, strictCounts(plan, []).used], [21, 2]);
});

test("attachable: the servers mcp.toml defines that the key does not name", () => {
  const c = { entries: [entry("a", "connected"), entry("b", "connected"), entry("c", "undefined")] };
  assert.deepEqual(attachable(c, ["a"]).map((e) => e.server), ["b"]);
  assert.deepEqual(attachable(c, null).map((e) => e.server), ["a", "b"]);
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

test("the summary dresses what the brick counted: the states in its order, the agents, the variables absent", () => {
  const c = { tally: [{ state: "failed", n: 2 }, { state: "connected", n: 1 }], using: 2, absent: 2 };
  const m = connectorSummary(c, FR);
  assert.deepEqual(m.states.map((x) => [x.state, x.n, x.label]), [["failed", 2, "en échec"], ["connected", 1, "connecté"]]);
  assert.deepEqual([m.agents, m.absent], [2, 2]);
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

test("the targets of a server: the agents the files declare, ticked where their key names it, an unread one flagged", () => {
  const a = (id: string, mcp: string[] | null, declared = ["instance"]) => ({ id, shown: id.toUpperCase(), declared_by: declared, mcp });
  const entry = { server: "github", uses: [{ agent: "v", mode: "unread" }] } as never;
  const targets = connectorTargets({ agents: [a("r", ["github"]), a("s", []), a("c", null), a("x", ["github"], []), a("v", null)] }, entry);
  assert.deepEqual(targets.map((t) => [t.id, t.named, t.mode, t.unread]), [["r", true, "strict", false], ["s", false, "none", false], ["c", false, "account", false], ["v", false, "unread", true]]);
});
