import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentConnectors, ConnectorLine } from "../../utils/agentConnectors.ts";
import Connectors from "./Connectors.vue";

const line = (server: string, state: string, more: Partial<ConnectorLine> = {}) =>
  ({ server, state, status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", pending: "", ...more }) as ConnectorLine;
const strict = {
  declared: ["linear", "figma", "github"], harness: "claude", unread: false, seen: 0, idle: 0, suggested: [], to_define: [], problems: 2, unreadable: "", strict: null, detached: [], attachable: [], mode: "strict",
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

test("without a key: a warning says what it receives, no line to copy is offered, and the table says what a strict key keeps or loses", async () => {
  const strictPlan = { account: 23, never_called: 20, lost: 21, used: 1, keeps: [{ server: "github", ok: 12, ko: 0, called: true, kept: false, absent: [] }], loses: [{ server: "slack", ok: 3, ko: 0, to_define: true }] };
  const c = { ...strict, declared: null, mode: "account", seen: 23, idle: 20, suggested: ["github", "slack"], to_define: ["slack"], leaks: [], strict: strictPlan, lines: [line("github", "connected", { ok: 12 }), line("slack", "connected", { ok: 3 })] } as AgentConnectors;
  const { find, findAll } = await mount(Connectors, { ...props, connectors: c });
  assert.match(find("[data-test=agent-mcp-lead]")!.textContent!, /reçoit les 23 connecteurs du compte/);
  assert.equal(find("[data-test=agent-mcp-copy]"), null);
  assert.equal(find("[data-test=agent-mcp-suggested]"), null);
  assert.match(find("[data-test=agent-mcp-hidden]")!.textContent!, /20 jamais appelés/);
  assert.deepEqual(findAll("[data-test=agent-mcp-strict]").map((x) => x.textContent!.trim()), ["garde", "perd · à définir"]);
  assert.equal(findAll("[data-test=agent-mcp-detach]").length, 0);
});

test("the act bar says the key's mode as a segmented control, and attaching emits the servers asked", async () => {
  const { find, emitted } = await mount(Connectors, { ...props, candidates: [{ server: "slack", state: "connected", defined: true, uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "" }] });
  assert.match(find("[data-test=agent-mcp-mode]")!.textContent!, /Strict/);
  (find("[data-test=attach-pop] input") as HTMLInputElement).click();
  await new Promise((r) => setTimeout(r));
  (find("[data-test=attach-go]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.attach, [[["slack"]]]);
});

test("on a strict key each row has a Détacher, which emits its server; a refusal is a notice", async () => {
  const { find, findAll, emitted } = await mount(Connectors, { ...props, failure: "refusé" });
  const detach = findAll("[data-test=agent-mcp-lines] [data-test=agent-mcp-detach]");
  assert.equal(detach.length, 3);
  (detach[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.detach, [["figma"]]);
  assert.match(find("[data-test=agent-mcp-failure]")!.textContent!, /refusé/);
});

test("a key that names nothing says so and draws no table", async () => {
  const { find } = await mount(Connectors, { ...props, connectors: { ...strict, declared: [], mode: "none", lines: [], leaks: [], problems: 0 } });
  assert.match(find("[data-test=agent-mcp-view]")!.textContent!, /mcp = \[\]/);
  assert.match(find("[data-test=agent-mcp-mode]")!.textContent!, /Aucun/);
  assert.match(find("[data-test=agent-mcp-view]")!.textContent!, /« Compte » lui rend/);   // the way back to the account's connectors is said, by the mode control
  assert.ok(find("[data-test=attach-trigger]"));   // attaching stays possible: no warning, it loses nothing
  assert.equal(find("table"), null);
});

test("on Vibe the key is ignored and the lines are dimmed, their calls unread", async () => {
  const c = { ...strict, harness: "vibe", unread: true, mode: "unread", problems: 0, leaks: [], lines: [line("github", "unread")] } as AgentConnectors;
  const { find, findAll } = await mount(Connectors, { ...props, connectors: c });
  assert.match(find("[data-test=agent-mcp-lead]")!.textContent!, /Mistral Vibe/);
  assert.equal(find("[data-test=agent-mcp-bar]"), null);   // no act on Vibe
  assert.equal(findAll("[data-test=agent-mcp-detach]").length, 0);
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

test("a server the last run was not given carries « prochaine mission »; a detached one stays, struck and dimmed, until the next run", async () => {
  const c = { ...strict, lines: [line("github", "connected", { pending: "next" }), line("linear", "connected")], detached: [line("figma", "connected", { pending: "gone", ok: 4 })], leaks: [] } as AgentConnectors;
  const { find, findAll } = await mount(Connectors, { ...props, connectors: c, version: 14 });
  const rows = findAll("[data-test=agent-mcp-lines] [data-test=agent-mcp]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=agent-mcp-next]") !== null), [true, false, true]);
  assert.match(rows[0]!.textContent!, /prochaine mission/);
  assert.deepEqual(rows.map((r) => r.hasAttribute("data-gone")), [false, false, true]);
  assert.equal(rows[2]!.querySelector(".mcp-name")!.textContent, "figma");
  assert.equal(rows[2]!.querySelector("[data-test=agent-mcp-detach]"), null);   // already detached: nothing to undo here
  assert.match(find("[data-test=agent-mcp-version]")!.textContent!, /v14 · effective à la prochaine mission/);
});

test("with nothing pending there is no pill and no version line", async () => {
  const { find } = await mount(Connectors, { ...props, version: 14 });
  assert.equal(find("[data-test=agent-mcp-next]"), null);
  assert.equal(find("[data-test=agent-mcp-version]"), null);
});

test("the mode is a segmented control « Reçoit »: the current one pressed, a click emits the mode asked and nothing else", async () => {
  const { find, findAll, emitted } = await mount(Connectors, props);
  const seg = findAll("[data-test=agent-mcp-mode] button");
  assert.deepEqual(seg.map((b) => [b.textContent!.trim(), b.getAttribute("aria-pressed")]), [["Compte", "false"], ["Strict", "true"], ["Aucun", "false"]]);
  assert.match(find("[data-test=agent-mcp-bar]")!.textContent!, /Reçoit/);
  (seg[2] as HTMLButtonElement).click();
  assert.deepEqual(emitted.mode, [["none"]]);
  assert.equal(emitted.attach, undefined);
  assert.equal(emitted.detach, undefined);
});

test("none → strict opens the Attacher list here and emits nothing", async () => {
  const { findAll, emitted } = await mount(Connectors, { ...props, connectors: { ...strict, declared: [], mode: "none", lines: [], leaks: [] } as AgentConnectors, candidates: [] });
  (findAll("[data-test=agent-mcp-mode] button")[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(emitted.mode, undefined);
  assert.ok(document.querySelector("[data-test=attach-pop]"));
});
