import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/agents.ts";
import type { Schemas } from "~/utils/gateway.gen";
import Table from "./Table.vue";

type SessionView = Schemas["SessionView"];

const session = (o: Partial<SessionView>): SessionView =>
  ({ id: "id-0001", name: "lead-7", status: "running", started_at: "2026-11-09T10:00:00Z", archived: false, ...o }) as SessionView;
const agent = (o: Partial<AgentView>): AgentView =>
  ({
    id: 1, key: "agent:1", name: "lead-7", role: "lead", owner: "ticket:7", owner_name: "ticket:7", requester: "director",
    requester_name: "director", title: "Mène le ticket 7", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z",
    current: session({}), sessions: 1, cost_usd: 0.5, archived: false, ...o,
  }) as AgentView;

test("each agent shows its role, whom it works for, its current session leading to its page with its status, and what it cost", async () => {
  const agents = [agent({}), agent({ id: 2, key: "agent:2", name: "keeper", role: "instance-master", owner_name: "instance:demo", title: "", current: null, cost_usd: 0 })];
  const { findAll } = await mount(Table, { agents });
  const [lead, keeper] = findAll("[data-test=agent-row]");
  assert.match(lead!.textContent!, /lead-7[\s\S]*Mène le ticket 7[\s\S]*lead[\s\S]*ticket:7[\s\S]*running[\s\S]*\$0\.50/);
  assert.equal(lead!.querySelector("a")!.getAttribute("href"), "/sessions/id-0001");   // by its id, never its name
  assert.equal(lead!.querySelector(".pill")!.getAttribute("data-tone"), "active");
  assert.match(keeper!.textContent!, /keeper[\s\S]*instance-master[\s\S]*instance:demo[\s\S]*aucune encore[\s\S]*\$0\.00/);
  assert.equal(keeper!.querySelector("a"), null);
});
