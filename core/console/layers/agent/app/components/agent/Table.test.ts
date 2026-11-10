import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AssignmentView } from "../../utils/assignments.ts";
import type { Schemas } from "~/utils/gateway.gen";
import Table from "./Table.vue";

type SessionView = Schemas["SessionView"];

const session = (o: Partial<SessionView>): SessionView =>
  ({ id: "id-0001", name: "lead-7", status: "running", started_at: "2026-11-09T10:00:00Z", archived: false, ...o }) as SessionView;
const assignment = (o: Partial<AssignmentView>): AssignmentView =>
  ({
    id: 1, key: "assignment:1", name: "lead-7", role: "lead", owner: "ticket:7", owner_name: "ticket:7", requester: "director",
    requester_name: "director", title: "Mène le ticket 7", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z",
    current: session({}), sessions: 1, cost_usd: 0.5, archived: false, ...o,
  }) as AssignmentView;

test("each assignment shows its role, whom it works for, its current session leading to its page with its status, and what it cost", async () => {
  const assignments = [assignment({}), assignment({ id: 2, key: "assignment:2", name: "keeper", role: "instance-master", owner_name: "instance:demo", title: "", current: null, cost_usd: 0 })];
  const { findAll } = await mount(Table, { assignments });
  const [lead, keeper] = findAll("[data-test=assignment-row]");
  assert.match(lead!.textContent!, /lead-7[\s\S]*Mène le ticket 7[\s\S]*lead[\s\S]*ticket:7[\s\S]*running[\s\S]*\$0\.50/);
  assert.equal(lead!.querySelector("a")!.getAttribute("href"), "/sessions/id-0001");   // by its id, never its name
  assert.equal(lead!.querySelector(".pill")!.getAttribute("data-tone"), "active");
  assert.match(keeper!.textContent!, /keeper[\s\S]*instance-master[\s\S]*instance:demo[\s\S]*aucune encore[\s\S]*\$0\.00/);
  assert.equal(keeper!.querySelector("a"), null);
});

test("on an agent's page, each assignment shows the version it was born of in place of its role, and an archived one says so", async () => {
  const assignments = [{ ...assignment({}), version: 2 }, { ...assignment({ id: 2, key: "assignment:2", name: "lead-6", archived: true }), version: 1 }];
  const { findAll } = await mount(Table, { assignments, version: true });
  assert.deepEqual(findAll("th").map((th) => th.textContent), ["Affectation", "Version", "Pour", "Session courante", "Coût"]);
  const [now, then] = findAll("[data-test=assignment-row]");
  assert.match(now!.textContent!, /lead-7[\s\S]*v2[\s\S]*ticket:7/);
  assert.doesNotMatch(now!.textContent!, /archivée/);
  assert.match(then!.textContent!, /lead-6[\s\S]*archivée[\s\S]*v1/);
});
