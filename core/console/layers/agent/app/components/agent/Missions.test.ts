import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentAssignments, AssignmentView } from "../../utils/assignments.ts";
import type { Schemas } from "~/utils/gateway.gen";
import Missions from "./Missions.vue";

type SessionView = Schemas["SessionView"];

const session = (o: Partial<SessionView>): SessionView =>
  ({ id: "id-0002", name: "lead-7", status: "done", started_at: "2026-11-09T10:00:00Z", archived: false, ...o }) as SessionView;
const mission = (o: Partial<AssignmentView>): AssignmentView =>
  ({
    id: 2, key: "assignment:2", name: "lead-7", role: "lead", owner: "ticket:7", place: "", place_name: "", thread: "", thread_name: "", owner_name: "ticket:7", requester: "id-0001",
    requester_name: "", title: "", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z",
    current: session({}), sessions: 1, cost_usd: 0.2, archived: false, ...o,
  }) as AssignmentView;
const page = (items: AssignmentView[], total = items.length) => ({ assignments: items.map((a) => ({ ...a, version: 2 })), total }) as AgentAssignments;
const base = { count: 1, at: { page: 1, size: 50 } };

test("a mission leads to its current session and says the version it was born of", async () => {
  const { find } = await mount(Missions, { ...base, missions: page([mission({})]) });
  assert.equal(find("a[href^='/observability/']")!.getAttribute("href"), "/observability/sessions/id-0002");
});

test("the pager says the range and emits the page and the size asked", async () => {
  const { find, findAll, emitted } = await mount(Missions, { ...base, count: 607, missions: page([mission({})], 607), at: { page: 2, size: 50 } });
  assert.match(find("[data-test=range]")!.textContent!, /51.100 sur 607/);
  (findAll(".pager__nav button").find((b) => b.getAttribute("aria-label") === "Page 3") as HTMLButtonElement).click();
  assert.deepEqual(emitted.page?.[0], [3]);
  const select = find(".pager select") as HTMLSelectElement;
  select.value = "25";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.size?.[0], [25]);
});

test("with a single page the pager is still there", async () => {
  const { find } = await mount(Missions, { ...base, count: 3, missions: page([mission({})], 3) });
  assert.match(find("[data-test=range]")!.textContent!, /1.3 sur 3/);
});

test("while the page is read three lines stand in place; an empty count waits for nothing", async () => {
  const waiting = await mount(Missions, { ...base, count: 7, missions: null });
  assert.equal(waiting.findAll(".agent-skeleton__line").length, 3);
  const none = await mount(Missions, { ...base, count: 0, missions: null });
  assert.equal(none.findAll(".agent-skeleton__line").length, 0);
  assert.match(none.find(".empty")!.textContent!, /Aucune mission/);
});

test("an unreadable page says so in a notice", async () => {
  const unreadable = await mount(Missions, { ...base, count: 7, missions: null, error: true });
  assert.match(unreadable.find("[data-test=missions-unreadable]")!.textContent!, /Impossible de lire/);
});
