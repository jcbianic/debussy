import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Rail from "./Rail.vue";

const detail = (archived_at: string | null): CardDetail => ({
  card: { id: 1, title: "T", brief: "", state: "todo", board: "", requester: "director", created_at: "", updated_at: "", archived_at },
  journal: [], sessions: [], moves: [],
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
