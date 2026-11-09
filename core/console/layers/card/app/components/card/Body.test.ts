import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Body from "./Body.vue";

const detail = (brief: string): CardDetail => ({
  card: { id: 1, title: "T", brief, state: "todo", board: "flux", type: "carte", requester: "director", created_at: "", updated_at: "", archived_at: null },
  journal: [{ id: 1, at: "2026-11-08T10:00:00Z", actor: "director", kind: "created", text: "T" }],
  sessions: [], outcome: "", moves: [], retypes: [],
});

test("a card shows what is asked, or that nothing is, and its journal", async () => {
  const { find, set } = await mount(Body, { detail: detail("Une page.") });
  assert.equal(find("[data-test=card-brief]")!.textContent, "Une page.");
  assert.match(find("[data-test=card-journal]")!.textContent!, /a créé la carte « T »/);
  await set({ detail: detail("") });
  assert.equal(find("[data-test=card-brief]"), null);
});
