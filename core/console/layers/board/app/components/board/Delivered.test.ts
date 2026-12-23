import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { tongueOf } from "../../../../../test/i18n.ts";
import { dayTime, localZone } from "../../../../../app/utils/format.ts";
import { deliveredFilter, deliveredShape, type BoardDelivered } from "../../utils/boardDelivered.ts";
import Delivered from "./Delivered.vue";

const card = (id: number, theme: string) => ({ id, title: `Carte ${id}`, theme, type: "work", type_label: "Travail", state: "done", state_label: "Livrée", delivered_at: `2026-11-${10 + id}T12:00:00Z`, archived: false, cost_usd: 0, parent: 0, asked_from: "" });
const full = (): BoardDelivered => ({ board: "flux", board_name: "Flux", total: 3, themes: [{ theme: "Quota", cards: 2 }, { theme: "", cards: 1 }], cards: [card(3, ""), card(2, "Quota"), card(1, "Quota")], parents: [] });
const empty = (): BoardDelivered => ({ board: "flux", board_name: "Flux", total: 0, themes: [], cards: [], parents: [] });
const props = (more = {}) => ({ delivered: full(), failure: "", filtered: false, shape: "islands", ...more });

test("a board with no card delivered says so", async () => {
  const { find } = await mount(Delivered, props({ delivered: empty() }));
  assert.equal(find("[data-test=board-delivered-empty]")!.textContent!.trim(), "Aucune carte livrée sur ce board");
  assert.equal(find("[data-test=board-delivered-clear]"), null);
});

test("a filter that leaves nothing says so and offers to clear it", async () => {
  const { find, emitted } = await mount(Delivered, props({ delivered: empty(), filtered: true }));
  assert.match(find("[data-test=board-delivered-empty]")!.textContent!, /Aucune carte livrée ne passe ce filtre/);
  (find("[data-test=board-delivered-clear]") as HTMLElement).click();
  assert.equal(emitted.clear!.length, 1);
});

test("the delivered is a tile per theme, in the order the brick gave, « Sans thème » last", async () => {
  const { findAll, find } = await mount(Delivered, props());
  assert.deepEqual(findAll("[data-test=delivered-tile-name]").map((e) => e.textContent), ["Quota", "Sans thème"]);
  assert.equal(find("[data-test=board-delivered-empty]"), null);
});

test("what is not read yet says it reads, and a failure says why in place of the tiles", async () => {
  const { find, set } = await mount(Delivered, props({ delivered: null }));
  assert.ok(find("[data-test=board-delivered-reading]"));
  await set({ failure: "introuvable" });
  assert.equal(find("[data-test=board-delivered-failure]")!.textContent!.trim(), "introuvable");
  assert.equal(find("[data-test=board-delivered-reading]"), null);
});

test("the network is drawn when the shape is the network, the islands when it is the islands", async () => {
  const net = await mount(Delivered, props({ shape: "network" }));
  assert.ok(net.find("[data-test=board-delivered-network]"));
  assert.equal(net.find("[data-test=board-delivered-islands]"), null);
  const isl = await mount(Delivered, props({ shape: "islands" }));
  assert.ok(isl.find("[data-test=board-delivered-islands]"));
  assert.equal(isl.find("[data-test=board-delivered-network]"), null);
});

test("a switch says which shape is drawn and asks for the other", async () => {
  const { find, findAll, emitted } = await mount(Delivered, props({ shape: "network" }));
  const buttons = findAll("[data-test=delivered-shape]") as HTMLElement[];
  assert.deepEqual(buttons.map((b) => b.getAttribute("aria-pressed")), ["false", "true", "false"]);
  buttons[2]!.click();
  assert.deepEqual(emitted.shape, [["islands"]]);
  assert.ok(find("[data-test=delivered-shapes]"));
});

test("with nothing delivered there is no switch", async () => {
  const { find } = await mount(Delivered, props({ delivered: empty(), shape: "network" }));
  assert.equal(find("[data-test=delivered-shapes]"), null);
});

test("the filters sit above the tiles, count what is shown over what was delivered, and pass a change up", async () => {
  const narrow = { ...full(), total: 1, themes: [{ theme: "Quota", cards: 1 }], cards: [card(2, "Quota")] };
  const { find, emitted } = await mount(Delivered, props({ delivered: narrow, whole: full(), filter: deliveredFilter({ theme: "Quota", parent: "none" }) }));
  assert.match(find("[data-test=delivered-filter-count]")!.textContent!, /1\s*\/\s*3/);
  (find("[data-test=delivered-filter-clear]") as HTMLElement).click();
  assert.deepEqual(emitted.filter![0], [deliveredFilter({})]);
});

test("the release axis is a switch of the network, pressed when it is on, and there is none on the islands", async () => {
  const { find, emitted, set } = await mount(Delivered, props({ shape: "network", axis: false }));
  const button = find("[data-test=delivered-axis]") as HTMLElement;
  assert.equal(button.getAttribute("aria-pressed"), "false");
  button.click();
  assert.deepEqual(emitted.axis, [[true]]);
  await set({ axis: true });
  assert.equal(find("[data-test=delivered-axis]")!.getAttribute("aria-pressed"), "true");
  await set({ shape: "islands" });
  assert.equal(find("[data-test=delivered-axis]"), null);
});

test("the list says of each card delivered its title, a link to its page, when at the reader's hour, and its cost, in the brick's order", async () => {
  const view = { ...full(), cards: [{ ...card(3, ""), title: "Mode sombre de la boutique", cost_usd: 8.98 }, { ...card(1, "Quota"), cost_usd: 0.49 }] };
  const { find, findAll } = await mount(Delivered, props({ delivered: view, shape: deliveredShape({}) }));
  const rows = findAll("[data-test=delivered-row]");
  assert.deepEqual(rows.map((r) => [...r.querySelectorAll("td")].map((td) => td.textContent!.trim())), [
    ["Mode sombre de la boutique", dayTime("2026-11-13T12:00:00Z", localZone(), tongueOf("fr")), "8,98\u00a0$US"], ["Carte 1", dayTime("2026-11-11T12:00:00Z", localZone(), tongueOf("fr")), "0,49\u00a0$US"],
  ]);
  assert.deepEqual(rows.map((r) => r.querySelector("a")!.getAttribute("href")), ["/cards/3", "/cards/1"]);
  assert.deepEqual(findAll("[data-test=delivered-shape]").map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Liste", "true"], ["Réseau", "false"], ["Îlots", "false"]]);
  assert.equal(find("[data-test=board-delivered-network]"), null);
});
