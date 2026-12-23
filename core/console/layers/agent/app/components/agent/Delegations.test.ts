import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentAssignments, AssignmentView } from "../../utils/assignments.ts";
import type { Schemas } from "~/utils/gateway.gen";
import type { AgentDelegations as AgentDelegationsSummary } from "../../utils/agentDelegations.ts";
import Delegations from "./Delegations.vue";

type SessionView = Schemas["SessionView"];

const session = (o: Partial<SessionView>): SessionView =>
  ({ id: "id-0002", name: "relecture", status: "done", started_at: "2026-11-09T10:00:00Z", archived: false, ...o }) as SessionView;
const delegation = (o: Partial<AssignmentView>): AssignmentView =>
  ({
    id: 2, key: "assignment:2", name: "relecture", role: "satie", owner: "assignment:1", place: "", place_name: "", thread: "", thread_name: "", owner_name: "ravel-7", requester: "id-0001",
    requester_name: "ravel-7", title: "", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z",
    current: session({}), sessions: 1, cost_usd: 0.2, archived: false, ...o,
  }) as AssignmentView;
const page = (items: AssignmentView[], total = items.length) => ({ assignments: items.map((a) => ({ ...a, version: 0 })), total }) as AgentAssignments;
const at = { given: { page: 1, size: 50 }, received: { page: 1, size: 50 } };
const base = { counts: { given: 0, received: 0 }, at };

test("the delegations given say to which agent each went, the received ones for whom, each leading to its current session; the heads say the counts", async () => {
  const { find } = await mount(Delegations, { ...base, given: page([delegation({})]), received: page([]), counts: { given: 1, received: 0 } });
  const given = find("[data-test=delegations-given]")!;
  assert.match(given.textContent!, /Confiées · 1[\s\S]*relecture[\s\S]*satie[\s\S]*ravel-7/);
  assert.equal(given.querySelector("a[href^='/observability/']")!.getAttribute("href"), "/observability/sessions/id-0002");
  assert.match(find("[data-test=delegations-received]")!.textContent!, /Reçues · 0[\s\S]*Aucun agent ne lui a délégué/);
});

test("each list has its pager, which emits the page and the size asked with its list", async () => {
  const { find, emitted } = await mount(Delegations, {
    ...base, given: page([delegation({})], 312), received: page([delegation({})], 60), counts: { given: 312, received: 60 },
    at: { given: { page: 2, size: 50 }, received: { page: 1, size: 25 } },
  });
  const given = find("[data-test=delegations-given]")!;
  const received = find("[data-test=delegations-received]")!;
  assert.match(given.textContent!, /Confiées · 312/);
  assert.match(given.querySelector("[data-test=range]")!.textContent!, /51.100 sur 312/);
  assert.match(received.querySelector("[data-test=range]")!.textContent!, /1.25 sur 60/);
  (Array.from(given.querySelectorAll(".pager__nav button")).find((b) => b.getAttribute("aria-label") === "Page 3") as HTMLButtonElement).click();
  assert.deepEqual(emitted.page?.[0], ["given", 3]);
  const select = received.querySelector(".pager select") as HTMLSelectElement;
  select.value = "50";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.size?.[0], ["received", 50]);
});

test("while a list is read three lines stand in place, its head and count already there; an empty count waits for nothing", async () => {
  const { find, findAll } = await mount(Delegations, { ...base, given: null, received: null, counts: { given: 7, received: 0 } });
  const given = find("[data-test=delegations-given]")!;
  assert.match(given.textContent!, /Confiées · 7/);
  assert.equal(given.querySelectorAll(".agent-skeleton__line").length, 3);
  assert.equal(find("[data-test=delegations-received]")!.querySelector(".agent-skeleton__line"), null);
  assert.equal(findAll("[data-test=delegations-unreadable]").length, 0);
});

test("a list that cannot be read says so in a notice, the other list keeping its own state", async () => {
  const { find } = await mount(Delegations, {
    ...base, given: null, received: page([delegation({})], 3), error: { given: true }, counts: { given: 7, received: 3 },
  });
  assert.match(find("[data-test=delegations-given] [data-test=delegations-unreadable]")!.textContent!, /Impossible de lire/);
  assert.equal(find("[data-test=delegations-received] [data-test=delegations-unreadable]"), null);
  assert.ok(find("[data-test=delegations-received] .pager"));
});

const summary = {
  given: 4, received: 3,
  partners: [{ agent: "f1", agent_name: "Farrenc", given: 4, received: 3 }, { agent: "c2", agent_name: "Chopin", given: 0, received: 0 }],
} as AgentDelegationsSummary;
const filtered = { ...base, summary, partner: "f1", counts: { given: 9, received: 8 }, given: page([delegation({})], 4), received: page([delegation({})], 3) };

test("an agent with no delegation at all shows one empty, no summary and no table, whatever the summary says", async () => {
  const { find, findAll } = await mount(Delegations, { ...base, given: null, received: null, summary: null });
  assert.equal(findAll("[data-test=delegations-none]").length, 1);
  assert.match(find("[data-test=delegations-none]")!.textContent!, /Aucune délégation/);
  assert.equal(find("[data-test=delegations-summary]"), null);
  assert.equal(find("[data-test=delegations-summary-skeleton]"), null);
  assert.equal(find("[data-test=delegations-given]"), null);
});

test("with a partner picked a chip names it, never by its id, and its × lets it go; the heads say the filtered counts", async () => {
  const { find, emitted } = await mount(Delegations, filtered);
  const chip = find("[data-test=delegations-filter]")!;
  assert.match(chip.textContent!, /Farrenc/);
  assert.doesNotMatch(chip.textContent!, /f1/);
  assert.match(find("[data-test=delegations-given]")!.textContent!, /Confiées à Farrenc · 4/);
  assert.match(find("[data-test=delegations-received]")!.textContent!, /Reçues de Farrenc · 3/);
  (find("[data-test=delegations-clear]") as HTMLButtonElement).click();
  assert.equal(emitted.clear?.length, 1);
});

test("the chip's name comes from the table when the summary is not read yet, else is not an id", async () => {
  const fromTable = await mount(Delegations, { ...filtered, summary: null, given: page([delegation({ role: "f1", role_name: "Farrenc" })], 4) });
  assert.match(fromTable.find("[data-test=delegations-filter]")!.textContent!, /Farrenc/);
  const none = await mount(Delegations, { ...filtered, summary: null, given: null });
  assert.doesNotMatch(none.find("[data-test=delegations-filter]")!.textContent!, /f1/);
});

test("a way picked reduces the other list to one line that says how many are hidden and shows them again; none, no line", async () => {
  const { find, emitted } = await mount(Delegations, { ...filtered, side: "given" });
  assert.equal(find("[data-test=delegations-received]"), null);
  assert.match(find("[data-test=delegations-received-hidden]")!.textContent!, /3 reçues de Farrenc, masquées/);
  (find("[data-test=delegations-show]") as HTMLButtonElement).click();
  assert.equal(emitted.show?.length, 1);
  const zero = await mount(Delegations, { ...filtered, side: "received", summary: { ...summary, partners: [{ agent: "f1", agent_name: "Farrenc", given: 0, received: 3 }] } });
  assert.equal(zero.find("[data-test=delegations-given-hidden]"), null);
  assert.equal(zero.find("[data-test=delegations-given]"), null);
});

test("the butterfly's pick is passed up", async () => {
  const { find, emitted } = await mount(Delegations, { ...base, summary, counts: { given: 4, received: 3 }, given: page([], 4), received: page([], 3) });
  (find("[data-test=partner-line]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.pick?.[0], ["f1", null]);
});
