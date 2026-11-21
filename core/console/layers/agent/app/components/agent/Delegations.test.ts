import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AssignmentView } from "../../utils/assignments.ts";
import type { Schemas } from "~/utils/gateway.gen";
import Delegations from "./Delegations.vue";

type SessionView = Schemas["SessionView"];

const session = (o: Partial<SessionView>): SessionView =>
  ({ id: "id-0002", name: "relecture", status: "done", started_at: "2026-11-09T10:00:00Z", archived: false, ...o }) as SessionView;
const delegation = (o: Partial<AssignmentView>): AssignmentView =>
  ({
    id: 2, key: "assignment:2", name: "relecture", role: "satie", owner: "assignment:1", owner_name: "ravel-7", requester: "id-0001",
    requester_name: "ravel-7", title: "", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z",
    current: session({}), sessions: 1, cost_usd: 0.2, archived: false, ...o,
  }) as AssignmentView;

test("the delegations given say to which agent each went, the received ones for whom, each leading to its current session", async () => {
  const { find } = await mount(Delegations, { given: [delegation({})], received: [] });
  const given = find("[data-test=delegations-given]")!;
  assert.match(given.textContent!, /Données · 1[\s\S]*relecture[\s\S]*satie[\s\S]*ravel-7/);
  assert.equal(given.querySelector("a[href^='/observability/']")!.getAttribute("href"), "/observability/sessions/id-0002");
  assert.match(find("[data-test=delegations-received]")!.textContent!, /Reçues · 0[\s\S]*Aucun agent ne lui a délégué/);
});
