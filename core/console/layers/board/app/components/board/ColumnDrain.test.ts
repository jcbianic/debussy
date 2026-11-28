import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ColumnDrain from "./ColumnDrain.vue";

const H = 3600;
const drain = (more = {}) => ({ column: "build", cards: 12, exits: 9, places: 2, median: 3 * H, seconds: 18 * H, ...more });
const props = (more = {}) => ({ drain: drain(more) });

test("a drain is a quiet figure with its hourglass: « ≈ 18 h », focusable, no button", async () => {
  const { find } = await mount(ColumnDrain, props());
  const el = find("[data-test=column-drain]")!;
  assert.equal(el.textContent!.trim(), "≈ 18 h");
  assert.equal(el.getAttribute("tabindex"), "0");
  assert.notEqual(el.tagName, "BUTTON");
  assert.equal(el.hasAttribute("data-unknown"), false);
});

test("its label says the cards, the places, the median over the exits and the caveat", async () => {
  const { find } = await mount(ColumnDrain, props());
  const label = find("[data-test=column-drain]")!.getAttribute("aria-label")!;
  assert.match(label, /12 cartes · 2 places · 3 h par carte \(médiane de 9 sorties sur 30 j\)/);
  assert.match(label, /Temps de travail seul/);
  assert.match(label, /Le calendrier sera plus long/);
});

test("under an hour: « < 1 h » with its caveat; 50 h: « ≈ 50 h »; empty: « 0 h » with none", async () => {
  const { find, set } = await mount(ColumnDrain, props({ cards: 2, places: 2, median: 1800, seconds: 1800 }));
  assert.equal(find("[data-test=column-drain]")!.textContent!.trim(), "< 1 h");
  assert.match(find("[data-test=column-drain]")!.getAttribute("aria-label")!, /Temps de travail seul/);
  await set(props({ seconds: 50 * H }));
  assert.equal(find("[data-test=column-drain]")!.textContent!.trim(), "≈ 50 h");
  await set(props({ cards: 0, exits: 3, places: 0, median: null, seconds: 0 }));
  assert.equal(find("[data-test=column-drain]")!.textContent!.trim(), "0 h");
  assert.doesNotMatch(find("[data-test=column-drain]")!.getAttribute("aria-label")!, /Temps de travail seul/);
});

test("too few exits: « — », marked unknown, and the label says it takes 5 exits at least", async () => {
  const { find } = await mount(ColumnDrain, props({ exits: 3, median: null, seconds: null }));
  const el = find("[data-test=column-drain]")!;
  assert.equal(el.textContent!.trim(), "—");
  assert.equal(el.hasAttribute("data-unknown"), true);
  assert.match(el.getAttribute("aria-label")!, /5 sorties au moins/);
  assert.doesNotMatch(el.getAttribute("aria-label")!, /Temps de travail seul/);
});

test("a drain not read yet draws nothing", async () => {
  const { find } = await mount(ColumnDrain, { drain: undefined });
  assert.equal(find("[data-test=column-drain]"), null);
});

test("its tooltip sets back the one-line look Nuxt UI gives a tip: the bubble class is asked for", async () => {
  const { find } = await mount(ColumnDrain, props());
  assert.equal(find("[data-ui-content]")!.getAttribute("data-ui-content"), "column-drain__bubble");
});
