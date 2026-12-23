import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit, BoardAgentWork } from "../../utils/boardTeam.ts";
import AgentWork from "./AgentWork.vue";

const recruit = { agent: "ravel", agent_name: "Ravel", posts: [{ function: "board-steward", post: "" }], working: true, has_face: false, cards: 2, reliefs: 0, title: "Product Owner" } as BoardRecruit;
const line = (o: Partial<BoardAgentWork["sessions"][number]>) =>
  ({ session: "s1", kind: "card", card: 1, what: "Titre 1", state_label: "À faire", delegated: false, working: true, awaits: false, since: "2026-11-25T10:00:00Z", said: "Fini.", ...o }) as BoardAgentWork["sessions"][number];
const work = (sessions: BoardAgentWork["sessions"], elsewhere = 0): BoardAgentWork => ({ board: "flux", agent: "ravel", cards: [], sessions, elsewhere });
const props = (w: BoardAgentWork | null) => ({ recruit, presence: "working", work: w, cardTo: (c: { board: string; id: number }) => `/boards/${c.board}/cards/${c.id}`, sessionTo: (k: string) => `/observability/sessions/${k}`, board: "flux", now: Date.parse("2026-11-25T10:05:00Z") });

test("a line per session, in the order the brick gives, each leading to its session and, for a card, to the card", async () => {
  const w = work([line({}), line({ session: "s2", card: 2, what: "Titre 2", working: false, delegated: true, awaits: true }), line({ session: "s3", kind: "talk", card: 0, what: "", working: false })]);
  const { findAll } = await mount(AgentWork, props(w));
  const rows = findAll("[data-test=work-line]");
  assert.equal(rows.length, 3);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=work-session]")!.getAttribute("href")), ["/observability/sessions/s1", "/observability/sessions/s2", "/observability/sessions/s3"]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=work-card]")?.getAttribute("href") ?? null), ["/boards/flux/cards/1", "/boards/flux/cards/2", null]);
  assert.equal(rows[0]!.querySelector("[data-test=work-delegated]"), null);
  assert.ok(rows[1]!.querySelector("[data-test=work-delegated]"));
  assert.ok(rows[1]!.querySelector("[data-test=work-awaits]"));
  assert.equal(rows[0]!.querySelector("[data-test=work-said]")!.textContent, "Fini.");
  assert.equal(rows[2]!.querySelector("[data-test=work-what]")!.textContent!.trim(), "Conversation");
});

test("with no session it says so, and « Lui écrire » asks for the conversation", async () => {
  const { find, emitted } = await mount(AgentWork, props(work([])));
  assert.ok(find("[data-test=work-empty]"));
  (find("[data-test=work-write]") as HTMLElement).click();
  assert.deepEqual(emitted.talk, [[]]);
});

test("the link to what it holds elsewhere shows only when there is some", async () => {
  const { find, set } = await mount(AgentWork, props(work([line({})])));
  assert.equal(find("[data-test=work-elsewhere]"), null);
  await set({ work: work([line({})], 3) });
  assert.equal(find("[data-test=work-elsewhere]")!.getAttribute("href"), "/agents/ravel");
  assert.match(find("[data-test=work-elsewhere]")!.textContent!, /3/);
});
