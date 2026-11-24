import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentAssignments, AssignmentView } from "../../utils/assignments.ts";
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
const page = (items: AssignmentView[], total = items.length) => ({ assignments: items.map((a) => ({ ...a, version: 0 })), total }) as AgentAssignments;
const base = { counts: { given: 0, received: 0 }, page: 50 };

test("the delegations given say to which agent each went, the received ones for whom, each leading to its current session; the heads say the counts", async () => {
  const { find } = await mount(Delegations, { ...base, given: page([delegation({})]), received: page([]), counts: { given: 1, received: 0 } });
  const given = find("[data-test=delegations-given]")!;
  assert.match(given.textContent!, /Données · 1[\s\S]*relecture[\s\S]*satie[\s\S]*ravel-7/);
  assert.equal(given.querySelector("a[href^='/observability/']")!.getAttribute("href"), "/observability/sessions/id-0002");
  assert.match(find("[data-test=delegations-received]")!.textContent!, /Reçues · 0[\s\S]*Aucun agent ne lui a délégué/);
});

test("a head reads its count from the page, not from what is shown, and a list with more says how many remain and asks for them", async () => {
  const { find, emitted } = await mount(Delegations, { ...base, given: page([delegation({})], 312), received: page([]), counts: { given: 312, received: 0 } });
  const given = find("[data-test=delegations-given]")!;
  assert.match(given.textContent!, /Données · 312/);
  const more = given.querySelector<HTMLButtonElement>("[data-test=delegations-more]")!;
  assert.match(more.textContent!, /Voir 50 de plus · 311 restantes/);
  more.click();
  assert.deepEqual(emitted.more, [["given"]]);
  assert.equal(find("[data-test=delegations-received]")!.querySelector("[data-test=delegations-more]"), null);
});

test("the last page names what is left and a list whole has no button", async () => {
  const { find } = await mount(Delegations, { ...base, given: page([delegation({})], 21), received: page([]), counts: { given: 21, received: 0 } });
  assert.match(find("[data-test=delegations-more]")!.textContent!, /Voir 20 de plus · 20 restantes/);
});

test("while a list is read three lines stand in place, its head and count already there; an empty count waits for nothing", async () => {
  const { find, findAll } = await mount(Delegations, { ...base, given: null, received: null, counts: { given: 7, received: 0 } });
  const given = find("[data-test=delegations-given]")!;
  assert.match(given.textContent!, /Données · 7/);
  assert.equal(given.querySelectorAll(".agent-skeleton__line").length, 3);
  assert.equal(find("[data-test=delegations-received]")!.querySelector(".agent-skeleton__line"), null);
  assert.equal(findAll("[data-test=delegations-unreadable]").length, 0);
});

test("a list that cannot be read says so in a notice, and a page that failed says so under the list kept", async () => {
  const unreadable = await mount(Delegations, { ...base, given: null, received: null, error: true, counts: { given: 7, received: 0 } });
  assert.match(unreadable.find("[data-test=delegations-unreadable]")!.textContent!, /Impossible de lire/);
  const kept = await mount(Delegations, { ...base, given: page([delegation({})], 60), received: page([]), failed: "given", counts: { given: 60, received: 0 } });
  assert.ok(kept.find("[data-test=delegations-more-unreadable]"));
  assert.ok(kept.find("[data-test=delegations-more]"));   // and the list is still there to ask again
});
