import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Rail from "./Rail.vue";

const detail = (more: Partial<CardDetail> = {}, board = "flux"): CardDetail => ({
  card: { id: 1, title: "T", brief: "", state: "todo", board, type: board ? "evolution" : "", requester: "director", created_at: "", updated_at: "", archived_at: null },
  journal: [], sessions: [], outcome: "", moves: [],
  retypes: [{ type: "vite", label: "Vite", refused: "" }, { type: "analyse", label: "Analyse", refused: "une carte Analyse ne passe pas par todo" }],
  ...more,
});
const props = (d = detail()) => ({ detail: d, busy: false, failure: "" });

test("on a board, the rail says the card's type and where it stands, and offers the types its board admits", async () => {
  const { find, emitted } = await mount(Rail, props(detail({ outcome: "success" })));
  assert.match(find("[data-test=card-facts]")!.textContent!, /Type\s*evolution/);
  assert.match(find("[data-test=card-facts]")!.textContent!, /finie, réussie/);
  const pick = find("[data-test=card-retype]") as HTMLSelectElement;
  assert.deepEqual([...pick.options].map((o) => [o.value, o.disabled]), [["", false], ["vite", false], ["analyse", true]]);
  assert.match(pick.options[2]!.textContent!, /ne passe pas par todo/);
  pick.value = "vite";
  pick.dispatchEvent(new Event("change"));
  await nextTick();
  find("[data-test=card-retype-submit]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.type, [["vite"]]);
});

test("no type to change on no board, or once archived", async () => {
  const { find, set } = await mount(Rail, props(detail({ retypes: [] }, "")));
  assert.equal(find("[data-test=card-retype]"), null);
  assert.doesNotMatch(find("[data-test=card-facts]")!.textContent!, /Type/);
  await set({ detail: detail({ card: { ...detail().card, archived_at: "2026-11-09T10:00:00Z" } }) });
  assert.equal(find("[data-test=card-retype]"), null);
});
