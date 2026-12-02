// The Library's Connectors on the fake gateway: it asks for /api/connectors and draws the servers and their calls; says why when mcp.toml defines nothing
// or does not read; leaves « Vus dans les runs » out when nothing was seen; never draws a value of a variable.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./ConnectorsCatalogueRegion.vue";

startEach(import.meta.url);

const use = (agent: string, more: Record<string, unknown> = {}) => ({ agent, agent_name: agent, mode: "strict", state: "connected", status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more });
const entry = (server: string, state: string, more: Record<string, unknown> = {}) =>
  ({ server, state, defined: state !== "undefined", uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more });
const CATALOGUE = {
  entries: [
    entry("sentry", "failed", { uses: [use("s", { status: "needs-auth", state: "failed" })], variables: [{ name: "SENTRY_AUTH_TOKEN", present: false }, { name: "SENTRY_ORG", present: true }], ko: 2 }),
    entry("github", "connected", { uses: [use("r"), use("s")], ok: 408, ko: 8, session: "s1", session_name: "Ravel", at: "2026-11-26T09:00:00Z" }),
  ],
  seen: [{ server: "claude_ai_Notion", source: "claude.ai", ok: 17, ko: 0, agents: [{ id: "b", name: "Bach" }], at: "2026-11-26T09:00:00Z" }],
  to_fix: 1,
  unreadable: "",
  tally: [{ state: "failed", n: 1 }, { state: "connected", n: 1 }], using: 2, absent: 1,
};
const props = { filter: { source: "", q: "" }, now: Date.parse("2026-11-26T10:14:00Z") };
const serve = (c: unknown) => { gateway.on("GET /api/connectors", () => c); gateway.on("GET /api/agents", () => ({ agents: [], organisation: [] })); };

test("it asks for /api/connectors and draws each server with its state and its calls", async () => {
  serve(CATALOGUE);
  const { find, findAll } = await mount(Region, props);
  await settle();
  assert.equal(gateway.to("GET /api/connectors").length, 1);
  const rows = findAll("[data-test=connector-row]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-server")), ["sentry", "github"]);
  assert.match(rows[0]!.textContent!, /en échec[\s\S]*needs-auth/);
  assert.match(rows[1]!.textContent!, /408 ✓ · 8 ✕/);
  assert.match(find("[data-test=connectors-counts]")!.textContent!, /2 serveurs · 2 agents · 1 à régler/);
  assert.match(find("[data-test=connectors-summary-absent]")!.textContent!, /1[\s\S]*variable absente/);
  assert.match(rows[0]!.querySelector("[data-absent]")!.textContent!, /SENTRY_AUTH_TOKEN absente/);
});

test("the connectors the runs saw are apart, with their source and no act", async () => {
  serve(CATALOGUE);
  const { find } = await mount(Region, props);
  await settle();
  const seen = find("[data-test=connectors-seen]")!;
  assert.match(seen.textContent!, /Vus dans les runs[\s\S]*claude_ai_Notion[\s\S]*claude\.ai[\s\S]*17 ✓ · 0 ✕/);
  assert.equal(seen.querySelector("button[data-test=install-trigger]"), null);
});

test("with nothing seen, the section is not drawn", async () => {
  serve({ ...CATALOGUE, seen: [] });
  const { find } = await mount(Region, props);
  await settle();
  assert.equal(find("[data-test=connectors-seen]"), null);
});

test("an mcp.toml that does not read is a notice, and the servers the agents name are not defined", async () => {
  serve({ entries: [entry("github", "undefined")], seen: [], to_fix: 1, unreadable: "mcp.toml : TOML invalide", tally: [{ state: "undefined", n: 1 }], using: 0, absent: 0 });
  const { find } = await mount(Region, props);
  await settle();
  assert.match(find("[data-test=connectors-unreadable]")!.textContent!, /mcp\.toml ne définit rien : mcp\.toml : TOML invalide/);
  assert.match(find("[data-test=connector-undefined]")!.textContent!, /absent de mcp\.toml/);
});

test("no mcp.toml says so, with who edits it", async () => {
  serve({ entries: [], seen: [], to_fix: 0, unreadable: "", tally: [], using: 0, absent: 0 });
  const { find } = await mount(Region, props);
  await settle();
  assert.match(find("[data-test=connectors-none]")!.textContent!, /Aucun serveur défini\. mcp\.toml se modifie à la main ou par l'Instance Steward\./);
});

test("a term that leaves nothing says so, and narrows the rows otherwise", async () => {
  serve(CATALOGUE);
  const { find, findAll, set } = await mount(Region, { ...props, filter: { source: "", q: "git" } });
  await settle();
  assert.deepEqual(findAll("[data-test=connector-row]").map((r) => r.getAttribute("data-server")), ["github"]);
  await set({ filter: { source: "", q: "zzz" } });
  assert.ok(find("[data-test=connectors-nomatch]"));
});
