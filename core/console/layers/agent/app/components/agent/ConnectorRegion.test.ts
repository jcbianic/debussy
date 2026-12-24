import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import { useAgentLibrary } from "../../composables/useAgentLibrary.ts";
import Region from "./ConnectorRegion.vue";

startEach(import.meta.url);

const use = (agent: string, more: Record<string, unknown> = {}) => ({ agent, agent_name: agent.toUpperCase(), mode: "strict", state: "connected", status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more });
const entry = (more: Record<string, unknown> = {}) =>
  ({ server: "github", state: "connected", defined: true, uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more });
const PAGE = {
  entry: entry({
    uses: [use("r", { ok: 300, ko: 8, session: "s1", session_name: "Ravel", at: "2026-11-26T09:00:00Z" }), use("c", { mode: "account", ok: 108, ko: 0 })],
    variables: [{ name: "GITHUB_TOKEN", present: false }, { name: "GITHUB_ORG", present: true }], ok: 408, ko: 8, session: "s1", session_name: "Ravel", at: "2026-11-26T09:00:00Z",
  }),
  usage: { days: [], tools: [], since: "", before_ok: 0, before_ko: 0 },
  command: "npx", args: ["-y", "@modelcontextprotocol/server-github"], unreadable: "",
};
const props = { name: "github", now: Date.parse("2026-11-26T10:14:00Z") };
const serve = (p: unknown) => { gateway.on("GET /api/connectors/github", () => p); gateway.on("GET /api/connectors", () => ({ entries: [(p as typeof PAGE).entry], seen: [], to_fix: 0, unreadable: "", tally: [], using: 0, absent: 0 })); gateway.on("GET /api/agents", () => ({ agents: [{ id: "r", name: "Ravel", shown: "Ravel", declared_by: ["instance"], mcp: ["github"], mcp_mode: "strict", department: "", face: "" }, { id: "k", name: "Kodaly", shown: "Kodaly", declared_by: ["instance"], mcp: ["linear"], mcp_mode: "strict", department: "", face: "" }], places: [] })); };

test("it asks for the server and draws its head: state, agents, calls, last run", async () => {
  serve(PAGE);
  const { find } = await mount(Region, props);
  await settle();
  assert.equal(gateway.to("GET /api/connectors/github").length, 1);
  const head = find("[data-test=connector-head]")!.textContent!;
  assert.match(head, /connecté/);
  assert.match(head, /2 agents/);
  assert.match(head, /408 ✓ · 8 ✕/);
  assert.match(head, /dernier run/);
});

test("the definition shows the command, the arguments and the variables by name, with nothing to edit", async () => {
  serve(PAGE);
  const { find, findAll } = await mount(Region, props);
  await settle();
  const def = find("[data-test=connector-definition]")!;
  assert.match(def.textContent!, /npx[\s\S]*-y[\s\S]*server-github/);
  assert.match(def.textContent!, /GITHUB_TOKEN absente/);
  assert.match(def.textContent!, /GITHUB_ORG/);
  assert.match(def.textContent!, /Demandez-en un à l'Instance Steward\.\s*mcp\.toml/);
  assert.equal(def.querySelectorAll("input, textarea, button:not([aria-expanded])").length, 0);
  assert.equal(findAll("[data-test=connector-definition] [data-absent]").length, 1);
});

test("each agent is a row with its mode, state and calls; an agent served by the account says compte", async () => {
  serve(PAGE);
  const { findAll } = await mount(Region, props);
  await settle();
  const rows = findAll("[data-test=connector-agent]");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /RAVEL|Ravel/);
  assert.match(rows[0]!.textContent!, /strict/);
  assert.match(rows[0]!.textContent!, /300 ✓ · 8 ✕/);
  assert.match(rows[1]!.textContent!, /compte/);
  assert.match(rows[1]!.textContent!, /108 ✓ · 0 ✕/);
});

test("a server that no mcp.toml defines is a notice and the agents that name it", async () => {
  serve({ entry: entry({ state: "undefined", defined: false, uses: [use("r", { state: "undefined" })] }), command: "", args: [], unreadable: "" });
  const { find, findAll } = await mount(Region, props);
  await settle();
  assert.match(find("[data-test=connector-undefined]")!.textContent!, /absent de mcp\.toml/);
  assert.equal(find("[data-test=connector-definition]"), null);
  assert.equal(findAll("[data-test=connector-agent]").length, 1);
});

test("an unknown name is introuvable, not a failure", async () => {
  gateway.on("GET /api/connectors/github", () => { throw gateway.failure(404, "Aucun serveur", "NO_SERVER"); });
  gateway.on("GET /api/agents", () => ({ agents: [], places: [] }));
  const { find } = await mount(Region, props);
  await settle();
  assert.ok(find("[data-test=connector-missing]"));
  assert.equal(find("[data-test=connector-error]"), null);
});

test("a server without a call in 30 days says so", async () => {
  serve({ ...PAGE, entry: entry({ uses: [use("r")] }) });
  const { find } = await mount(Region, props);
  await settle();
  assert.match(find("[data-test=connector-head]")!.textContent!, /aucun appel|—/);
});

const KEY = { declared: ["linear"], harness: "claude", unread: false, lines: [], leaks: [], seen: 0, idle: 0, suggested: [], to_define: [], problems: 0, unreadable: "", strict: null, attachable: [], mode: "strict" };
const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };

test("« Détacher » of a row and the head's popover send the PATCH the agent's tab sends, and refresh the page's reads", async () => {
  serve(PAGE);
  gateway.on("PATCH /api/agents/r", () => ({ agent: "r" }));
  gateway.on("PATCH /api/agents/k", () => ({ agent: "k" }));
  gateway.on("GET /api/agents/k", () => ({ agent: { id: "k", name: "Kodaly" }, connectors: KEY }));
  const { find, findAll } = await mount(Region, props);
  await settle();
  await click(find("[data-test=connector-agent-detach]"));
  assert.deepEqual(gateway.to("PATCH /api/agents/r").map((c) => c.body), [{ disconnect: ["github"] }]);
  assert.match(nuxt.toasts.at(-1)!.title, /github détaché de Ravel/);
  assert.ok(nuxt.refreshed.some((k) => k.includes("library-connector-github")));
  await click(find("[data-test=add-trigger]"));
  await click(findAll("[data-test=add-agent] input")[1]!);
  assert.deepEqual(gateway.to("PATCH /api/agents/k").map((c) => c.body), [{ connect: ["github"] }]);
});

test("its menu says the agents of now and who has it, whenever the Library's lists were read, which the layout holds; each is asked once a visit", async () => {
  const agent = (id: string, mcp: string[]) => ({ id, shown: id, name: id, declared_by: ["instance"], mcp, mcp_mode: "strict" });
  serve({ ...PAGE, entry: entry() });
  gateway.on("GET /api/agents", () => ({ agents: [agent("ravel", [])], places: [] }));
  const layout = await mountComposable(() => useAgentLibrary(() => true));
  serve({ ...PAGE, entry: entry({ uses: [use("ravel")] }) });   // given to it since, and an agent recruited
  gateway.on("GET /api/agents", () => ({ agents: [agent("ravel", ["github"]), agent("satie", [])], places: [] }));
  gateway.calls.length = 0;
  const { find, findAll } = await mount(Region, props);
  await settle();
  await click(find("[data-test=add-trigger]"));
  assert.deepEqual(findAll("[data-test=add-agent]").map((li) => [li.getAttribute("data-agent"), li.querySelector("input")!.checked]), [["ravel", true], ["satie", false]]);
  assert.deepEqual(gateway.calls.map((c) => c.path).sort(), ["/api/agents", "/api/connectors", "/api/connectors/github"]);
  await layout.unmount();
});

const DAYS = Array.from({ length: 30 }, (_, i) => ({ day: `2026-11-${String(i + 1).padStart(2, "0")}`, ok: i === 24 ? 5 : 0, ko: 0 }));

test("with a detail, « Par jour » and « Par outil » are drawn, the tools after a line saying since when", async () => {
  serve({ ...PAGE, usage: { days: DAYS, since: "2026-11-18T09:00:00Z", before_ok: 59, before_ko: 1, tools: [{ tool: "list_pull_requests", ok: 5, ko: 0, agents: [{ id: "r", name: "Ravel" }], last: "2026-11-26T09:00:00Z" }] } });
  const { find, findAll } = await mount(Region, props);
  await settle();
  assert.equal(findAll("[data-test=day]").length, 30);
  assert.equal(findAll("[data-test=connector-tool]").length, 1);
  assert.ok(find("[data-test=tools-since]"));
  assert.equal(find("[data-test=tools-empty]"), null);
});

test("with calls but no detail yet, « Par outil » says it starts with the runs after the migration", async () => {
  serve({ ...PAGE, usage: { days: DAYS, since: "", before_ok: 59, before_ko: 1, tools: [] } });
  const { find, findAll } = await mount(Region, props);
  await settle();
  assert.equal(findAll("[data-test=day]").length, 30);
  assert.match(find("[data-test=tools-empty]")!.textContent!, /commence avec les runs terminés après la migration/);
});

test("with no call in 30 days, one empty state replaces the graph and the tools", async () => {
  serve(PAGE);
  const { find } = await mount(Region, props);
  await settle();
  assert.match(find("[data-test=usage-empty]")!.textContent!, /Aucun appel en 30 jours/);
  assert.equal(find("[data-test=day]"), null);
  assert.equal(find("[data-test=tools-empty]"), null);
});
