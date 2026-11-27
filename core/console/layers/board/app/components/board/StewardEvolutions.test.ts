import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StewardEvolutions from "./StewardEvolutions.vue";

const card = (id: number, title: string, state = "cadrage") => ({ id, title, state, asked_from: "board:prod" });
const base = {
  requests: [card(212, "Le steward signale les cartes sans handler", "construction"), card(209, "Colonne Revue : limite à 3", "validation")],
  activity: { 212: { handler_name: "Boulanger" }, 209: { handler_name: "Boulanger" } },
  selected: 0, asking: false,
};

test("it lists the open requests of the board, a row each with its number, its title, its state and its handler", async () => {
  const { find, findAll } = await mount(StewardEvolutions, base);
  const rows = findAll("[data-test=evolution-row]");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /212/);
  assert.match(rows[0]!.textContent!, /Le steward signale les cartes sans handler/);
  assert.match(rows[0]!.textContent!, /construction/);
  assert.match(rows[0]!.textContent!, /Boulanger/);
  assert.equal(find("[data-test=evolutions-count]")!.textContent!.trim(), "2");
});

test("a row picks its request, the one shown is marked, and « Demander » asks for a new one", async () => {
  const { findAll, find, emitted, set } = await mount(StewardEvolutions, { ...base, selected: 209 });
  assert.equal(findAll("[data-test=evolution-row]")[1]!.getAttribute("aria-current"), "true");
  assert.equal(findAll("[data-test=evolution-row]")[0]!.getAttribute("aria-current"), null);
  (findAll("[data-test=evolution-pick]")[0] as HTMLElement).click();
  assert.deepEqual(emitted.pick, [[base.requests[0]]]);
  (find("[data-test=evolution-ask]") as HTMLElement).click();
  assert.equal(emitted.ask?.length, 1);
  assert.equal(find("[data-test=evolution-ask]")!.getAttribute("aria-current"), null);
  await set({ asking: true, selected: 0 });
  assert.equal(find("[data-test=evolution-ask]")!.getAttribute("aria-current"), "true");
});

test("with no request open it says so and still offers to ask", async () => {
  const { find, findAll } = await mount(StewardEvolutions, { ...base, requests: [] });
  assert.equal(findAll("[data-test=evolution-row]").length, 0);
  assert.match(find("[data-test=evolutions]")!.textContent!, /Aucune évolution ouverte/);
  assert.notEqual(find("[data-test=evolution-ask]"), null);
});
