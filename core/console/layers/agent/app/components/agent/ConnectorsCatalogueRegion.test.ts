// never draws a value of a variable
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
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
const serve = (c: unknown) => { gateway.on("GET /api/connectors", () => c); gateway.on("GET /api/agents", () => ({ agents: [], places: [] })); };

test("it asks for /api/connectors and draws each server with its state and its calls", async () => {
  serve(CATALOGUE);
  const { find, findAll } = await mount(Region, props);
  await settle();
  assert.ok(gateway.to("GET /api/connectors").length >= 1);   // the catalogue's own key: Nuxt shares one read between its readers, the fake does not
  const rows = findAll("[data-test=connector-row]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-server")), ["sentry", "github"]);
  assert.match(rows[0]!.textContent!, /en échec[\s\S]*needs-auth/);
  assert.match(rows[1]!.textContent!, /408 ✓ · 8 ✕/);
  assert.match(find("[data-test=connectors-counts]")!.textContent!, /2 serveurs · 2 agents · 1 à régler/);
  assert.match(find("[data-test=connectors-summary-absent]")!.textContent!, /1[\s\S]*variable absente/);
  assert.match(rows[0]!.querySelector("[data-absent]")!.textContent!, /SENTRY_AUTH_TOKEN absente/);
});

for (const [answer, reading] of [[() => new Promise(() => undefined), true], [() => { throw gateway.failure(422, "library.toml ne se lit pas"); }, false]] as const) {
  test(reading ? "a catalogue is said to be read until it answers" : "a catalogue refused is no longer said to be read, nor to hold nothing: the Library's bar, above it, says why", async () => {
    gateway.on("GET /api/agents", () => ({ agents: [], places: [] }));
    gateway.on("GET /api/connectors", answer);
    const { find } = await mount(Region, { ...props, filter: { source: "", q: "git" } });
    await settle();
    assert.deepEqual([!!find("[data-test=connectors-reading]"), !!find("[data-test=connectors-nomatch]")], [reading, false]);
  });
}

test("the connectors the runs saw are apart, with their source and no act", async () => {
  serve(CATALOGUE);
  const { find } = await mount(Region, props);
  await settle();
  const seen = find("[data-test=connectors-seen]")!;
  assert.match(seen.textContent!, /Du compte \(1\)[\s\S]*claude_ai_Notion[\s\S]*claude\.ai[\s\S]*17 ✓ · 0 ✕/);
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
  assert.match(find("[data-test=connectors-none]")!.textContent!, /Aucun serveur défini\. Demandez-en un à l'Instance Steward\.\s*mcp\.toml/);
});

test("a term that leaves nothing says so, and narrows the rows otherwise", async () => {
  serve(CATALOGUE);
  const { find, findAll, set } = await mount(Region, { ...props, filter: { source: "", q: "git" } });
  await settle();
  assert.deepEqual(findAll("[data-test=connector-row]").map((r) => r.getAttribute("data-server")), ["github"]);
  await set({ filter: { source: "", q: "zzz" } });
  assert.ok(find("[data-test=connectors-nomatch]"));
});

test("a row's popover attaches and detaches through the agent's PATCH; a server « vu » has no popover; an agent with no key opens the strict dialog", async () => {
  const KEY = { declared: ["github"], harness: "claude", unread: false, lines: [], leaks: [], seen: 0, idle: 0, suggested: [], to_define: [], problems: 0, unreadable: "", strict: null, attachable: [], mode: "strict" };
  const PLAN = { account: 2, never_called: 0, lost: 0, used: 0, keeps: [{ server: "sentry", ok: 0, ko: 0, called: false, kept: true, absent: [] }], loses: [] };
  const NO_KEY = { ...KEY, declared: null, mode: "account", strict: PLAN };
  gateway.on("GET /api/agents/c/strict", () => PLAN);
  gateway.on("GET /api/connectors", () => CATALOGUE);
  gateway.on("GET /api/agents", () => ({ agents: [
    { id: "r", name: "Ravel", shown: "Ravel", declared_by: ["instance"], mcp: ["github"], mcp_mode: "strict" }, { id: "c", name: "Chopin", shown: "Chopin", declared_by: ["instance"], mcp: null, mcp_mode: "account" }], places: [] }));
  gateway.on("GET /api/agents/r", () => ({ agent: { id: "r", name: "Ravel" }, connectors: KEY }));
  gateway.on("GET /api/agents/c", () => ({ agent: { id: "c", name: "Chopin" }, connectors: NO_KEY }));
  gateway.on("PATCH /api/agents/r", () => ({ agent: "r" }));
  gateway.on("PATCH /api/agents/c", () => ({ agent: "c" }));
  const { find, findAll } = await mount(Region, props);
  await settle();
  assert.equal(findAll("[data-test=add-trigger]").length, 2);
  const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };
  await click(find("[data-server=sentry] [data-test=add-trigger]"));
  await click(findAll("[data-test=add-agent] input")[0]!);
  assert.deepEqual(gateway.to("PATCH /api/agents/r").map((c) => c.body), [{ connect: ["sentry"] }]);
  await click(findAll("[data-test=add-agent] input")[1]!);
  assert.ok(find("[data-test=strict-dialog]"));
  assert.deepEqual(gateway.to("PATCH /api/agents/c"), []);
  await click(find("[data-test=strict-go]"));
  assert.deepEqual(gateway.to("PATCH /api/agents/c").map((c) => c.body), [{ connect: ["sentry"], strict: true }]);
  assert.ok(nuxt.refreshed.length > 0);
});

test("the connectors of the account show even with nothing in mcp.toml, whose empty leads to the page of the agent that writes it", async () => {
  serve({ ...CATALOGUE, entries: [] });
  gateway.on("GET /api/agents", () => ({ agents: [], places: [{ scope: "instance", name: "", agents: [{ agent: "k7m2qx", posts: [{ post: "", function: "instance-steward" }], recruit: false }] }] }));
  const { find } = await mount(Region, props);
  await settle();
  assert.equal(find("[data-test=connectors-none] a")!.getAttribute("href"), "/agents/k7m2qx");
  assert.match(find("[data-test=connectors-seen]")!.textContent!, /Du compte \(1\)/);
});
