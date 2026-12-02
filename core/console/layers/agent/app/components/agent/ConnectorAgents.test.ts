import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentListing } from "../../utils/assignments.ts";
import Agents from "./ConnectorAgents.vue";

const use = (agent: string, mode: string) => ({ agent, agent_name: agent.toUpperCase(), mode, state: "connected", status: "", ok: 3, ko: 1, session: "", session_name: "", n: 0, at: "" });
const listing = { agents: [{ id: "r", name: "Ravel", department: "", face: "" }] } as unknown as AgentListing;
const now = Date.parse("2026-11-26T10:14:00Z");

test("an agent with no key that got the server from the account says compte", async () => {
  const { find } = await mount(Agents, { uses: [use("r", "account")], listing, now });
  assert.match(find("[data-test=connector-agent]")!.textContent!, /compte/);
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
