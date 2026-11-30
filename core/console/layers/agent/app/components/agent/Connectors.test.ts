import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentConnectors, ConnectorLine } from "../../utils/agentConnectors.ts";
import Connectors from "./Connectors.vue";

const line = (server: string, state: string, more: Partial<ConnectorLine> = {}) =>
  ({ server, state, status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more }) as ConnectorLine;
const strict = {
  declared: ["linear", "figma", "github"], harness: "claude", unread: false, seen: 0, idle: 0, suggested: [], to_define: [], problems: 2, unreadable: "",
  lines: [line("linear", "failed", { status: "needs-auth", ko: 3, session: "s1", session_name: "Ravel", at: "2026-11-26T10:00:00Z" }), line("figma", "undefined"), line("github", "connected", { ok: 34, ko: 1, session: "s1", session_name: "Ravel", at: "2026-11-26T10:00:00Z" })],
  leaks: [line("gmail", "undeclared", { ok: 2, session: "s2", session_name: "Ravel", at: "2026-11-26T08:00:00Z" })],
} as AgentConnectors;
const props = { connectors: strict, now: Date.parse("2026-11-26T10:14:00Z") };

test("the lines are drawn in the order received, each with its state's icon and word", async () => {
  const { findAll } = await mount(Connectors, props);
  const rows = findAll("[data-test=agent-mcp-lines] [data-test=agent-mcp]");
  assert.deepEqual(rows.map((r) => r.querySelector(".mcp-name")!.textContent), ["linear", "figma", "github"]);   // not sorted again
  assert.match(rows[0]!.textContent!, /en échec[\s\S]*needs-auth/);
  assert.ok(rows[0]!.querySelector("[data-test=agent-mcp-state] [data-icon]"));
  assert.match(rows[1]!.textContent!, /non défini/);
  assert.match(rows[2]!.textContent!, /34 ✓ · 1 ✕/);
  assert.match(rows[2]!.textContent!, /il y a 14 min/);
  assert.equal(rows[2]!.querySelector("a")!.getAttribute("href"), "/observability/sessions/s1");
});

test("the tally says each count in words, one label per number", async () => {
  const { findAll } = await mount(Connectors, props);
  const pills = findAll("[data-test=agent-mcp-tally] li");
  assert.deepEqual(pills.map((p) => p.textContent!.replace(/\s+/g, " ").trim()), ["1 connecté", "1 en échec", "1 non défini", "1 non déclaré"]);
  assert.ok(pills.every((p) => p.querySelector("[data-icon]") && p.getAttribute("aria-label")));
});

test("what was seen without being declared has its own section", async () => {
  const { find } = await mount(Connectors, props);
  const leaks = find("[data-test=agent-mcp-leaks]")!;
  assert.match(leaks.textContent!, /Vus sans être déclarés[\s\S]*gmail[\s\S]*non déclaré/);
  assert.equal(find("[data-test=agent-mcp-leaks] [data-test=agent-mcp]")!.textContent!.includes("gmail"), true);
  assert.equal(leaks.querySelectorAll("[data-test=agent-mcp]").length, 1);
});

test("without a leak there is no section for it", async () => {
  const { find } = await mount(Connectors, { ...props, connectors: { ...strict, leaks: [] } });
  assert.equal(find("[data-test=agent-mcp-leaks]"), null);
});

test("without a key: a warning says what it receives and the line to write is offered, copied on a click", async () => {
  const c = { ...strict, declared: null, seen: 23, idle: 20, suggested: ["github", "slack"], to_define: ["slack"], leaks: [], lines: [line("github", "connected", { ok: 12 }), line("slack", "connected", { ok: 3 })] } as AgentConnectors;
  const { find, emitted } = await mount(Connectors, { ...props, connectors: c });
  assert.match(find("[data-test=agent-mcp-lead]")!.textContent!, /reçoit les 23 connecteurs du compte/);
  assert.equal(find("[data-test=agent-mcp-suggested]")!.textContent!.trim(), 'mcp = ["github", "slack"]');
  assert.match(find("[data-test=agent-mcp-lead]")!.textContent!, /À définir dans mcp\.toml : slack/);
  assert.match(find("[data-test=agent-mcp-hidden]")!.textContent!, /20 jamais appelés/);
  (find("[data-test=agent-mcp-copy]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [['mcp = ["github", "slack"]']]);
});

test("a key that names nothing says so and draws no table", async () => {
  const { find } = await mount(Connectors, { ...props, connectors: { ...strict, declared: [], lines: [], leaks: [], problems: 0 } });
  assert.match(find("[data-test=agent-mcp-view]")!.textContent!, /mcp = \[\]/);
  assert.equal(find("table"), null);
});

test("on Vibe the key is ignored and the lines are dimmed, their calls unread", async () => {
  const c = { ...strict, harness: "vibe", unread: true, problems: 0, leaks: [], lines: [line("github", "unread")] } as AgentConnectors;
  const { find, findAll } = await mount(Connectors, { ...props, connectors: c });
  assert.match(find("[data-test=agent-mcp-lead]")!.textContent!, /Mistral Vibe/);
  assert.equal(findAll("[data-test=agent-mcp]")[0]!.hasAttribute("data-dim"), true);
  assert.match(findAll("[data-test=agent-mcp]")[0]!.textContent!, /non lu[\s\S]*—/);
});

test("a mcp.toml that defines nothing says why", async () => {
  const { find } = await mount(Connectors, { ...props, connectors: { ...strict, unreadable: "valeur écrite dans mcp.toml" } });
  assert.match(find("[data-test=agent-mcp-unreadable]")!.textContent!, /valeur écrite dans mcp\.toml/);
});

test("the headers are columns for screen readers", async () => {
  const { findAll } = await mount(Connectors, props);
  assert.ok(findAll("th").every((th) => th.getAttribute("scope") === "col"));
});
