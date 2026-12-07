// The instance's connectors drawn from what the brick says: its counts and tally dressed as pills, one row a defined server, « Vus dans les runs » apart
// with no act, and the empty and unreadable states. The presenter judges nothing: it counts nothing either.
import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Catalogue from "./ConnectorsCatalogue.vue";

const entry = (server: string, state: string) => ({ server, state, defined: state !== "undefined", uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", fix: state === "failed" });
const whole = {
  entries: [entry("sentry", "failed"), entry("github", "connected")],
  seen: [{ server: "claude_ai_Notion", source: "claude.ai", ok: 17, ko: 0, agents: [{ id: "b", name: "Bach" }], at: "2026-11-26T09:00:00Z", failed: false }, { server: "claude_ai_Gmail", source: "claude.ai", ok: 0, ko: 0, agents: [{ id: "b", name: "Bach" }], at: "2026-11-26T09:00:00Z", failed: true }],
  to_fix: 1, unreadable: "", tally: [{ state: "failed", n: 1 }, { state: "connected", n: 1 }], using: 3, absent: 2,
};
const props = { catalogue: whole, whole, now: Date.parse("2026-11-26T10:14:00Z") };

test("the head says the brick's counts and the pills its tally in its order, then the variables absent", async () => {
  const { find, findAll } = await mount(Catalogue, props);
  assert.match(find("[data-test=connectors-counts]")!.textContent!, /2 serveurs · 3 agents · 1 à régler/);
  assert.deepEqual(findAll("[data-test=connectors-summary-state]").map((p) => p.textContent!.replace(/\s+/g, " ").trim()), ["1 en échec", "1 connecté"]);
  assert.match(find("[data-test=connectors-summary-absent]")!.textContent!, /2/);
});

test("each row has the act slot, for each defined server; the connectors seen are apart and have none", async () => {
  const { findAll } = await mount(Catalogue, { ...props }, { act: () => h("i", { "data-test": "act" }) });
  assert.equal(findAll("[data-test=connector-row]").length, 2);
  assert.equal(findAll("[data-test=connector-row] [data-test=act]").length, 2);
  assert.equal(findAll("[data-test=connector-seen]").length, 2);
  assert.equal(findAll("[data-test=connector-seen] [data-test=act]").length, 0);
});

test("352:C1 a connector seen failing is marked so in « Vus dans les runs », and every row is an anchor for the attention's act", async () => {
  const { find, findAll } = await mount(Catalogue, props);
  assert.deepEqual(findAll("[data-test=connector-seen]").map((r) => [r.getAttribute("data-server"), !!r.querySelector("[data-test=connector-seen-failed]")]), [["claude_ai_Notion", false], ["claude_ai_Gmail", true]]);
  assert.ok(find("#mcp-sentry") && find("#mcp-claude_ai_Gmail"));
});

test("nothing defined, nothing seen, says so; an unreadable file is a notice", async () => {
  const empty = { entries: [], seen: [], to_fix: 0, unreadable: "", tally: [], using: 0, absent: 0 };
  assert.ok((await mount(Catalogue, { ...props, catalogue: empty, whole: empty })).find("[data-test=connectors-none]"));
  const broken = { ...empty, unreadable: "mcp.toml : TOML invalide" };
  assert.match((await mount(Catalogue, { ...props, catalogue: broken, whole: broken })).find("[data-test=connectors-unreadable]")!.textContent!, /TOML invalide/);
});

test("352:C7 a login is open for one server at a time, and the slot connect closes it", async () => {
  const needs = { ...entry("sentry", "failed"), kind: "remote", connectable: true, uses: [{ agent: "r", agent_name: "R", mode: "strict", state: "failed", status: "needs-auth", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "" }] };
  const two = { ...whole, entries: [needs, { ...needs, server: "figma" }] };
  const slots = { connect: ({ entry: e, close }: { entry: { server: string }; close: () => void }) => h("button", { "data-test": "region", onClick: close }, e.server) };
  const { find, findAll } = await mount(Catalogue, { ...props, catalogue: two, whole: two }, slots as unknown as Record<string, () => unknown>);
  const press = async (server: string) => { (find(`[data-server=${server}] [data-test=connector-connect]`) as HTMLElement).click(); await new Promise((r) => setTimeout(r, 0)); };
  await press("sentry");
  assert.deepEqual(findAll("[data-test=region]").map((r) => r.textContent), ["sentry"]);
  await press("figma");
  assert.deepEqual(findAll("[data-test=region]").map((r) => r.textContent), ["figma"]);
  (find("[data-test=region]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(findAll("[data-test=region]").length, 0);
});
