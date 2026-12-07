import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentListing } from "../../utils/assignments.ts";
import Agents from "./ConnectorAgents.vue";

const use = (agent: string, mode: string) => ({ agent, agent_name: agent.toUpperCase(), mode, state: "connected", status: "", ok: 3, ko: 1, session: "", session_name: "", n: 0, at: "" });
const listing = { agents: [{ id: "r", name: "Ravel", shown: "Ravel", title: "Product Owner", description: "", department: "", face: "" }, { id: "s", name: "Satie", shown: "Satie", title: "", description: "", department: "", face: "" }] } as unknown as AgentListing;
const now = Date.parse("2026-11-26T10:14:00Z");

test("an agent with no key that got the server from the account says compte", async () => {
  const { find } = await mount(Agents, { uses: [use("r", "account")], listing, now });
  assert.match(find("[data-test=connector-agent]")!.textContent!, /compte/);
});

test("393:C6 an agent shows its title after its name, and none when its file writes none (393:C8)", async () => {
  const { findAll } = await mount(Agents, { uses: [use("r", "strict"), use("s", "strict")], listing, now });
  const rows = findAll("[data-test=connector-agent]");
  assert.equal(rows[0]!.querySelector("[data-test=role]")!.textContent, "Product Owner");
  assert.equal(rows[1]!.querySelector("[data-test=role]"), null);
});

test("an agent's name leads to its Connectors tab", async () => {
  const { find } = await mount(Agents, { uses: [use("r", "strict")], listing, now });
  assert.equal(find("[data-test=connector-agent-link]")!.getAttribute("href"), "/agents/r?view=connectors");
});

test("an agent the listing does not know is its name, with no link", async () => {
  const { find } = await mount(Agents, { uses: [use("ghost", "strict")], listing, now });
  assert.equal(find("[data-test=connector-agent-link]"), null);
  assert.match(find("[data-test=connector-agent]")!.textContent!, /GHOST/);
});

test("Détacher is offered to an agent whose key names the server, and emits it; never to one served by the account", async () => {
  const { findAll, emitted } = await mount(Agents, { uses: [use("r", "strict"), use("c", "account")], listing, now });
  const rows = findAll("[data-test=connector-agent]");
  assert.equal(rows[1]!.querySelector("[data-test=connector-agent-detach]"), null);
  (rows[0]!.querySelector("[data-test=connector-agent-detach]") as HTMLElement).click();
  assert.deepEqual(emitted.detach, [["r"]]);
});
