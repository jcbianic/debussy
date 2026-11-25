import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ColumnDrain from "./ColumnDrain.vue";

const DAY = 86_400;
const drain = (more = {}) => ({ column: "build", cards: 12, exits: 30, seconds: 12 * DAY, ...more });
const props = (more = {}) => ({ drain: drain(more), label: "Construction" });

test("a drain is a quiet figure with its hourglass: « ≈ 12 j », focusable, no button", async () => {
  const { find } = await mount(ColumnDrain, props());
  const el = find("[data-test=column-drain]")!;
  assert.equal(el.textContent!.trim(), "≈ 12 j");
  assert.equal(el.getAttribute("tabindex"), "0");
  assert.notEqual(el.tagName, "BUTTON");
  assert.equal(el.hasAttribute("data-unknown"), false);
});

test("its label says the stock, the exits over 30 days and the caveat", async () => {
  const { find } = await mount(ColumnDrain, props());
  const label = find("[data-test=column-drain]")!.getAttribute("aria-label")!;
  assert.match(label, /12 cartes dans Construction/);
  assert.match(label, /30 sorties sur 30 j/);
  assert.match(label, /ignore les arrivées et les retours : estimation optimiste/i);
});

test("under a day: « < 1 j » with its caveat; empty: « 0 j » with none", async () => {
  const { find, set } = await mount(ColumnDrain, props({ cards: 2, exits: 75, seconds: 3600 }));
  assert.equal(find("[data-test=column-drain]")!.textContent!.trim(), "< 1 j");
  assert.match(find("[data-test=column-drain]")!.getAttribute("aria-label")!, /optimiste/);
  await set(props({ cards: 0, exits: 3, seconds: 0 }));
  assert.equal(find("[data-test=column-drain]")!.textContent!.trim(), "0 j");
  assert.doesNotMatch(find("[data-test=column-drain]")!.getAttribute("aria-label")!, /optimiste/);
});

test("too few exits: « — », marked unknown, and the label says it takes 5 exits at least", async () => {
  const { find } = await mount(ColumnDrain, props({ exits: 3, seconds: null }));
  const el = find("[data-test=column-drain]")!;
  assert.equal(el.textContent!.trim(), "—");
  assert.equal(el.hasAttribute("data-unknown"), true);
  assert.match(el.getAttribute("aria-label")!, /5 sorties au moins/);
  assert.doesNotMatch(el.getAttribute("aria-label")!, /optimiste/);
});

test("a drain not read yet draws nothing", async () => {
  const { find } = await mount(ColumnDrain, { drain: undefined, label: "Construction" });
  assert.equal(find("[data-test=column-drain]"), null);
});

test("its tooltip sets back the one-line look Nuxt UI gives a tip: the bubble class is asked for", async () => {
  const { find } = await mount(ColumnDrain, props());
  assert.equal(find("[data-ui-content]")!.getAttribute("data-ui-content"), "column-drain__bubble");
});
