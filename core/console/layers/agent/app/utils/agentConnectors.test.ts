import { test } from "node:test";
import assert from "node:assert/strict";
import { connectorCalls, connectorCount, connectorMatch, connectorSource, connectorState, connectorSummary, connectorTally, connectorVariable, connectorsSaid, connectorsTally, seenMatch, attachable, connectorMode, connectorTargets, modeStep, type AgentConnectors, type ConnectorCatalogue, type ConnectorEntry, type ConnectorLine, type ConnectorSeen } from "./agentConnectors.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR = tongueOf("fr");

const line = (server: string, state: string, more: Partial<ConnectorLine> = {}) =>
  ({ server, state, status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", pending: "", ...more }) as ConnectorLine;
const base = { declared: ["a"], harness: "claude", unread: false, lines: [], leaks: [], seen: 0, idle: [], suggested: [], to_define: [], problems: 0, unreadable: "", strict: null, detached: [], attachable: [], mode: "strict" } as AgentConnectors;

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

test("a mode is dressed with an icon and a word, whatever the brick says", () => {
  for (const m of ["strict", "none", "account", "unread"]) assert.ok(connectorMode(m, FR).label && connectorMode(m, FR).icon, m);
});

test("attachable: the catalogue's defined servers that the brick says the key does not name", () => {
  const c = { entries: [entry("a", "connected"), entry("b", "connected"), entry("c", "undefined")] };
  assert.deepEqual(attachable(c, ["b", "c"]).map((e) => e.server), ["b"]);
  assert.deepEqual(attachable(c, []).map((e) => e.server), []);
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
  const a = (id: string, mcp: string[] | null, declared = ["instance"], mode = mcp == null ? "account" : mcp.length ? "strict" : "none") => ({ id, shown: id.toUpperCase(), declared_by: declared, mcp, mcp_mode: mode });
  const entry = { server: "github" };
  const targets = connectorTargets({ agents: [a("r", ["github"]), a("s", []), a("c", null), a("x", ["github"], []), a("v", null, ["instance"], "unread")] }, entry)!;
  assert.equal(connectorTargets(undefined, entry), undefined, "not read is not none");
  assert.deepEqual(targets.map((t) => [t.id, t.named, t.mode, t.unread]), [["r", true, "strict", false], ["s", false, "none", false], ["c", false, "account", false], ["v", false, "unread", true]]);
});

test("a click on a mode never writes: it names the step that does, by the pair (from, to)", () => {
  const table = [["account", "strict", "dialog"], ["account", "none", "dialog"], ["strict", "account", "banner"], ["none", "account", "banner"], ["strict", "none", "banner"], ["none", "strict", "attach"]] as const;
  for (const [from, to, step] of table) assert.equal(modeStep(from, to), step, `${from} → ${to}`);
  for (const m of ["account", "strict", "none"] as const) assert.equal(modeStep(m, m), null);
});

test("the Library's tab says what is defined and what the account gives, a plain number without the account", () => {
  const entry = (server: string) => ({ server, uses: [], variables: [] }) as unknown as ConnectorCatalogue["entries"][number];
  const seen = [{ server: "claude_ai_Gmail" }, { server: "claude_ai_Notion" }] as ConnectorCatalogue["seen"];
  assert.equal(connectorsSaid({ entries: [], seen }, tongueOf("fr")), "0 défini · 2 du compte");
  assert.equal(connectorsSaid({ entries: [entry("github")], seen: [] }, tongueOf("fr")), "1");
  assert.equal(connectorsSaid({ entries: [], seen }, tongueOf("en"), "gmail"), "0 defined · 1 from the account");
  assert.deepEqual(connectorsTally({ entries: [entry("github")], seen }), { "": 3 });
});
