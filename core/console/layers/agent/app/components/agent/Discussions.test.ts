import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AssignmentView } from "../../utils/assignments.ts";
import type { Schemas } from "~/utils/gateway.gen";
import Discussions from "./Discussions.vue";

const session = (o: Partial<Schemas["SessionView"]>) =>
  ({ id: "id-0001", name: "agent-air", status: "done", started_at: "2026-11-09T10:00:00Z", archived: false, awaits: false, ...o }) as Schemas["SessionView"];
const hand = (who: Schemas["Hand"]["who"]): Schemas["Hand"] => ({ who, since: "2026-11-09T10:00:00Z", said: "" });
const thread = (o: Partial<AssignmentView>): AssignmentView =>
  ({
    id: 1, key: "assignment:1", name: "agent-air", role: "steward", owner: "director", owner_name: "director", requester: "director", requester_name: "director",
    title: "À propos de AIR", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z", current: session({}), sessions: 1, cost_usd: 0, archived: false, hand: hand("idle"), ...o,
  }) as AssignmentView;

const threads = [
  thread({ id: 2, key: "assignment:2", name: "agent-air.2", current: session({ id: "id-0002", awaits: true }), hand: hand("director") }),
  thread({ id: 3, key: "assignment:3", name: "agent-air.3", archived: true, current: null }),
  thread({}),
];

test("one row per thread, in the order received, with no place column: a discussion is always with the instance's steward", async () => {
  const { find, findAll } = await mount(Discussions, { discussions: threads });
  const rows = findAll("[data-test=discussion-row]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=discussion-open]")!.textContent!.trim()), ["agent-air.2", "agent-air.3", "agent-air"]);
  assert.equal(rows[0]!.querySelector("a")!.getAttribute("href"), "/observability/sessions/id-0002");
  assert.doesNotMatch(find("[data-test=discussions]")!.textContent!, /Lieu/);
});

test("a click on a thread's name asks to open it, by name", async () => {
  const { findAll, emitted } = await mount(Discussions, { discussions: threads });
  (findAll("[data-test=discussion-open]")[2] as HTMLElement).click();
  assert.deepEqual(emitted.open, [["agent-air"]]);
});

test("a thread whose session spoke last to someone else, or that is closed, does not say it waits for the Director", async () => {
  const { findAll } = await mount(Discussions, {
    discussions: [
      thread({ id: 8, key: "assignment:8", name: "agent-air.8", current: session({ awaits: true }), hand: hand("idle") }),
      thread({ id: 9, key: "assignment:9", name: "agent-air.9", current: session({ awaits: true }), hand: hand("closed"), archived: true }),
    ],
  });
  assert.equal(findAll("[data-test=discussion-awaits]").length, 0);
});

test("a thread waiting for the Director says so, an archived one says it is archived", async () => {
  const { findAll } = await mount(Discussions, { discussions: threads });
  const rows = findAll("[data-test=discussion-row]");
  assert.match(rows[0]!.querySelector("[data-test=discussion-awaits]")!.textContent!, /vous attend/);
  assert.equal(rows[2]!.querySelector("[data-test=discussion-awaits]"), null);
  assert.match(rows[1]!.textContent!, /archivée/);
});
