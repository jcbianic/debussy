import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDelivered, DeliveredCard } from "../../utils/boardDelivered.ts";
import DeliveredNetwork from "./DeliveredNetwork.vue";

const card = (id: number, theme: string, more: Partial<DeliveredCard> = {}): DeliveredCard => ({ id, title: `Carte ${id}`, theme, type: "work", type_label: "Travail", state: "done", state_label: "Livrée", delivered_at: `2026-11-${10 + id}T12:00:00Z`, archived: false, cost_usd: 0, parent: 0, asked_from: "", ...more });
const view = (): BoardDelivered => ({
  board: "flux", board_name: "Flux", total: 4,
  themes: [{ theme: "Quota", cards: 2 }, { theme: "Cadence", cards: 1 }, { theme: "", cards: 1 }],
  cards: [card(5, "", { parent: 9 }), card(4, "Cadence", { asked_from: "card:2" }), card(2, "Quota", { parent: 1 }), card(1, "Quota")],
  parents: [{ id: 9, title: "Mère en cours", state_label: "En cours", outcome: "" }],
});

test("a node per delivered card, and a ghost for the mother that is not", async () => {
  const { findAll } = await mount(DeliveredNetwork, { delivered: view() });
  assert.equal(findAll("[data-test=network-node]").length, 4);
  assert.equal(findAll("[data-test=network-ghost]").length, 1);
});

test("a hull per theme, with its name and its count", async () => {
  const { findAll } = await mount(DeliveredNetwork, { delivered: view() });
  assert.deepEqual(findAll("[data-test=network-hull-name]").map((e) => e.textContent), ["Quota", "Cadence", "Sans thème"]);
  assert.deepEqual(findAll("[data-test=network-hull-count]").map((e) => e.textContent!.trim()), ["2", "1", "1"]);
});

test("the legend counts the links of each kind", async () => {
  const { find } = await mount(DeliveredNetwork, { delivered: view() });
  assert.equal(find("[data-test=network-legend-parent]")!.textContent!.replace(/\D+/g, " ").trim(), "2");
  assert.equal(find("[data-test=network-legend-origin]")!.textContent!.replace(/\D+/g, " ").trim(), "1");
});

test("a node leads to its card's page, and can be reached by keyboard", async () => {
  const { findAll } = await mount(DeliveredNetwork, { delivered: view() });
  const nodes = findAll("[data-test=network-node]");
  assert.deepEqual(nodes.map((n) => n.getAttribute("href")).sort(), ["/cards/1", "/cards/2", "/cards/4", "/cards/5"]);
});

test("hovering a node shows its number, title, theme and date", async () => {
  const { findAll, find } = await mount(DeliveredNetwork, { delivered: view() });
  assert.equal(find("[data-test=network-hover]"), null);
  const two = findAll("[data-test=network-node]").find((n) => n.getAttribute("href") === "/cards/2")!;
  two.dispatchEvent(new Event("mouseover", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  const text = find("[data-test=network-hover]")!.textContent!;
  assert.match(text, /n° 2/);
  assert.match(text, /Carte 2/);
  assert.match(text, /Quota/);
});

test("the view can be fitted again, and zoomed", async () => {
  const { find } = await mount(DeliveredNetwork, { delivered: view() });
  const before = find("[data-test=network-world]")!.getAttribute("transform");
  (find("[data-test=network-zoom-in]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.notEqual(find("[data-test=network-world]")!.getAttribute("transform"), before);
  (find("[data-test=network-fit]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=network-world]")!.getAttribute("transform"), before);
});

test("a node's colour is its theme's tint, as data", async () => {
  const { findAll } = await mount(DeliveredNetwork, { delivered: view() });
  const tints = findAll("[data-test=network-hull]").map((h) => h.getAttribute("data-tint"));
  assert.deepEqual(tints, ["red", "orange", ""]);
});

test("under reduced motion nothing moves: the stylesheet has no transition for the network", () => {
  const css = readFileSync(new URL("../../../../../app/assets/css/components/board.css", import.meta.url), "utf8");
  const block = /@media \(prefers-reduced-motion: reduce\)\s*\{[^}]*\.delivered-network[^}]*\}/.exec(css);
  assert.ok(block, "a reduced-motion rule for .delivered-network");
  assert.match(block![0], /transition: none|animation: none/);
});

test("with the release axis, a column per release in the order of the tags, then not yet published, then without release, and each node in its column", async () => {
  const v = { ...view(), release_tags: ["v1", "v2"], cards: [card(5, "", { release: "none" }), card(4, "Cadence", { release: "unreleased" }), card(2, "Quota", { release: "v2" }), card(1, "Quota", { release: "v1" })] };
  const { findAll } = await mount(DeliveredNetwork, { delivered: v, axis: true });
  assert.deepEqual(findAll("[data-test=network-column-name]").map((e) => e.textContent), ["v1", "v2", "Pas encore publiée", "Sans release"]);
  assert.deepEqual(findAll("[data-test=network-column-count]").map((e) => e.textContent!.trim()), ["1", "1", "1", "1"]);
  const xs = (el: Element) => Number(el.querySelector("circle")!.getAttribute("cx"));
  const x = new Map(findAll("[data-test=network-node]").map((n) => [n.getAttribute("aria-label")!.match(/\d+/)![0], xs(n)]));
  assert.ok(x.get("1")! < x.get("2")! && x.get("2")! < x.get("4")! && x.get("4")! < x.get("5")!);
});

test("without the axis, or with an axis and no reading, there is no column", async () => {
  assert.equal((await mount(DeliveredNetwork, { delivered: view(), axis: true })).findAll("[data-test=network-column]").length, 0);
  assert.equal((await mount(DeliveredNetwork, { delivered: view() })).findAll("[data-test=network-column]").length, 0);
});
