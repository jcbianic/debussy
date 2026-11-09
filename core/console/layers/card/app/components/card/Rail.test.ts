import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Rail from "./Rail.vue";

const detail = (archived_at: string | null, board = ""): CardDetail => ({
  card: { id: 1, title: "T", brief: "", state: "todo", state_at: "", board, requester: "director", created_at: "", updated_at: "", archived_at },
  activity: { word: "manual", since: "", late: false, orchestrator: "", active: 0, cost_usd: 0, deposited: {}, progress: "", progress_at: "" },
  journal: [], sessions: [], moves: [], orchestrator: null, artifacts: [], decisions: [], awaited: [],
});
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;

test("a card is archived in two steps, and an archived card is unarchived in one", async () => {
  const { find, set, emitted } = await mount(Rail, { detail: detail(null), busy: false, failure: "" });
  assert.equal(button(find, "card-unarchive"), null);
  button(find, "card-archive")!.click();
  await set({});
  button(find, "card-archive-confirm")!.click();
  assert.deepEqual(emitted.archive, [[]]);

  await set({ detail: detail("2026-11-09T10:00:00Z") });
  assert.equal(button(find, "card-archive"), null);
  assert.equal(button(find, "card-archive-confirm"), null);
  assert.equal(find("[data-test=card-next-state]"), null);   // an archived card's state no longer changes
  button(find, "card-unarchive")!.click();
  assert.deepEqual(emitted.unarchive, [[]]);
});

test("a card on a board shows its orchestrator, or that it has none, and is told from the rail", async () => {
  const { find, set, emitted } = await mount(Rail, { detail: detail(null), busy: false, failure: "", message: "" });
  assert.equal(find("[data-test=card-tell]"), null); // no board, no orchestrator
  await set({ detail: detail(null, "flux") });
  assert.match(find(".card-none")!.textContent!, /Pas d'orchestrateur/);
  const orchestrator = { id: "s1", name: "card-1", status: "idle" } as unknown as CardDetail["orchestrator"];
  await set({ detail: { ...detail(null, "flux"), orchestrator }, message: "Où en es-tu ?" });
  assert.equal(find("[data-test=card-orchestrator] a")!.getAttribute("href"), "/sessions/card-1");
  find("[data-test=card-tell]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});
