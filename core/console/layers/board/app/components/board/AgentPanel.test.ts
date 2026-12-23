import { test } from "node:test";
import assert from "node:assert/strict";
import { mount as mountPanel } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import type { BoardRecruit, BoardAgentWork } from "../../utils/boardTeam.ts";
import AgentPanel from "./AgentPanel.vue";

startEach(import.meta.url);

const recruit = { agent: "ravel", agent_name: "Ravel", posts: [{ function: "board-steward", post: "" }], working: true, has_face: false, cards: 0, reliefs: 0 } as BoardRecruit;
const work: BoardAgentWork = { board: "flux", agent: "ravel", cards: [], sessions: [], elsewhere: 0 };
const talk = { title: "Conversation · Ravel", conversations: [], session: null, selected: "", fresh: false, clock: () => 0, persona: null, agentTo: "/agents/ravel" };
const mount = async (...args: Parameters<typeof mountPanel>) => { const m = await mountPanel(...args); await settle(); return m; };
const base = { open: true, tab: "work", recruit, presence: "working", work, board: "flux", cardTo: () => "", sessionTo: () => "", ...talk };

test("it opens on the tab it is given: « En cours » draws the work, « Conversation » the conversation's pane", async () => {
  const { find, set } = await mount(AgentPanel, base);
  assert.ok(find("[data-test=work-empty]"));
  assert.equal(find("[data-test=talk-start]"), null);
  await set({ tab: "talk" });
  assert.ok(find("[data-test=talk-start]"));
  assert.equal(find("[data-test=work-empty]"), null);
});

test("choosing the other tab says so", async () => {
  const { findAll, emitted } = await mount(AgentPanel, base);
  const tabs = findAll("[data-test=agent-tabs] button") as HTMLElement[];
  assert.equal(tabs.length, 2);
  tabs[1]!.click();
  assert.deepEqual(emitted["update:tab"], [["talk"]]);
});

test("« Lui écrire » of the work passes to the conversation", async () => {
  const { find, emitted } = await mount(AgentPanel, base);
  (find("[data-test=work-write]") as HTMLElement).click();
  assert.deepEqual(emitted["update:tab"], [["talk"]]);
});

test("the conversation offers no file: the recruit's route takes none, and what is written goes to the owner's send", async () => {
  const told: string[] = [];
  const { find } = await mount(AgentPanel, { ...base, tab: "talk", send: async (text: string) => { told.push(text); } });
  assert.equal(find("[data-test=attach]"), null);
  const area = find("textarea[data-test=talk]") as HTMLTextAreaElement;
  area.value = "Bonjour";
  area.dispatchEvent(new Event("input"));
  await settle();
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(told, ["Bonjour"]);
  assert.equal(gateway.calls.filter((c) => c.method === "POST").length, 0);
});
