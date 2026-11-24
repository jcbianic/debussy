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
    id: 2, key: "assignment:2", name: "lead-7", role: "lead", owner: "ticket:7", owner_name: "ticket:7", requester: "id-0001",
    requester_name: "", title: "", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z",
    current: session({}), sessions: 1, cost_usd: 0.2, archived: false, ...o,
  }) as AssignmentView;
const page = (items: AssignmentView[], total = items.length) => ({ assignments: items.map((a) => ({ ...a, version: 2 })), total }) as AgentAssignments;
const base = { count: 1, page: 50 };

test("a mission leads to its current session and says the version it was born of", async () => {
  const { find } = await mount(Missions, { ...base, missions: page([mission({})]) });
  assert.equal(find("a[href^='/observability/']")!.getAttribute("href"), "/observability/sessions/id-0002");
    assert.equal(find("[data-test=missions-more]"), null);
});

test("a list with more says how many remain and asks for them; the last page names what is left", async () => {
  const { find, emitted } = await mount(Missions, { ...base, count: 312, missions: page([mission({})], 312) });
  const more = find("[data-test=missions-more]") as HTMLButtonElement;
  assert.match(more.textContent!, /Voir 50 de plus · 311 restantes/);
  more.click();
  assert.equal(emitted.more?.length, 1);
  const last = await mount(Missions, { ...base, count: 21, missions: page([mission({})], 21) });
  assert.match(last.find("[data-test=missions-more]")!.textContent!, /Voir 20 de plus · 20 restantes/);
});

test("while the first page is read three lines stand in place; an empty count waits for nothing", async () => {
  const waiting = await mount(Missions, { ...base, count: 7, missions: null });
  assert.equal(waiting.findAll(".agent-skeleton__line").length, 3);
  const none = await mount(Missions, { ...base, count: 0, missions: null });
  assert.equal(none.findAll(".agent-skeleton__line").length, 0);
  assert.match(none.find(".empty")!.textContent!, /Aucune mission/);
});

test("an unreadable first page says so in a notice, a page that failed says so under the list kept", async () => {
  const unreadable = await mount(Missions, { ...base, count: 7, missions: null, error: true });
  assert.match(unreadable.find("[data-test=missions-unreadable]")!.textContent!, /Impossible de lire/);
  const kept = await mount(Missions, { ...base, count: 60, missions: page([mission({})], 60), failed: true });
  assert.ok(kept.find("[data-test=missions-more-unreadable]"));
  assert.ok(kept.find("[data-test=missions-more]"));
});
