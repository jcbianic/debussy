import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AssignmentView } from "../../utils/assignments.ts";
import type { Schemas } from "~/utils/gateway.gen";
import { inLanguage } from "../../../../../test/i18n.ts";
import Conversations from "./Conversations.vue";

const session = (o: Partial<Schemas["SessionView"]>) =>
  ({ id: "id-0001", name: "talk-dev", status: "done", started_at: "2026-11-09T10:00:00Z", archived: false, awaits: false, ...o }) as Schemas["SessionView"];
const hand = (who: Schemas["Hand"]["who"]): Schemas["Hand"] => ({ who, since: "2026-11-09T10:00:00Z", said: "" });
const talk = (o: Partial<AssignmentView>): AssignmentView =>
  ({
    id: 1, key: "assignment:1", name: "talk-dev", role: "dev", owner: "director", owner_name: "director", requester: "director", requester_name: "director",
    title: "Conversation avec Vivaldi", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z", current: session({}), sessions: 1, cost_usd: 0, archived: false, hand: hand("idle"), ...o,
  }) as AssignmentView;

test("each conversation of the agent says where it is held: the name its owner has, « instance » for the Director's own", async () => {
  const conversations = [
    talk({ id: 2, key: "assignment:2", name: "talk-b-dev", owner: "site:b", owner_name: "site:b", title: "Vivaldi · Deux", current: session({ id: "id-0002", awaits: true }), hand: hand("director") }),
    talk({ id: 3, key: "assignment:3", name: "talk-c-dev", owner: "site:c", owner_name: "site:c", title: "Vivaldi · c", current: null }),
    talk({}),
  ];
  const { findAll } = await mount(Conversations, { conversations, places: { "site:b": "Deux" } });
  const rows = findAll("[data-test=conversation-row]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=conversation-place]")!.textContent), ["Deux", "site:c", "instance"]);   // an owner the brick does not name keeps its key
  assert.equal(rows[0]!.querySelector("a")!.getAttribute("href"), "/observability/sessions/id-0002");
  assert.ok(rows[0]!.querySelector("[data-test=conversation-awaits]"));   // it waits for the Director
  assert.equal(rows[2]!.querySelector("[data-test=conversation-awaits]"), null);
});

test("the mark is drawn for the Director's turn alone: not for a session at rest that spoke last, not for a closed conversation", async () => {
  const conversations = [
    talk({ id: 5, key: "assignment:5", current: session({ awaits: true }), hand: hand("idle") }),
    talk({ id: 6, key: "assignment:6", current: session({ awaits: true }), hand: hand("closed"), archived: true }),
    talk({ id: 7, key: "assignment:7", current: session({ awaits: true }), hand: hand("director") }),
  ];
  const { findAll } = await mount(Conversations, { conversations, places: {} });
  const rows = findAll("[data-test=conversation-row]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=conversation-awaits]") !== null), [false, false, true]);
});

test("in English, the table of conversations and its place are said in English", async () => {
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Conversations, { conversations: [talk({ current: session({ awaits: true }), hand: hand("director") }), talk({ id: 4, key: "assignment:4", current: null, archived: true })], places: {} });
    assert.equal(find("[data-test=conversation-place]")!.textContent, "instance");
    assert.equal(find("[data-test=conversation-awaits]")!.textContent, "waits for you");
    assert.match(findAll("[data-test=conversation-row]")[1]!.textContent!, /archived.*none yet/);
    assert.match(find("[data-test=conversations]")!.textContent!, /Current session/);
  });
});
