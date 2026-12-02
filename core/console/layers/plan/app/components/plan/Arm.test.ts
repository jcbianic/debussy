import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Arm from "./Arm.vue";

const LOAD = { key: "intake:3", board: "p", board_name: "Produit", capacity: 4, running: 4, queued: 1, full: true, paused: false };
const body = async (more: Parameters<typeof props>[0] = {}, extra: Record<string, unknown> = {}) => (await mount(Arm, props(more, extra))).find("form")!.textContent ?? "";
const props = (load: Partial<typeof LOAD> = {}, more: Record<string, unknown> = {}) => ({ open: true, title: "Un tri", load: { ...LOAD, ...load }, busy: false, failure: "", ...more });

test("it shows the board and its load: its place, what works, what waits", async () => {
  const text = await body();
  assert.match(text, /Produit/);
  assert.match(text, /4\/4 en cours · 1 dans la file/);
});

test("a full board says the card will wait for a place; a free one, that it starts at once", async () => {
  assert.match(await body(), /plein.*attendra une place/);
  assert.match(await body({ running: 1, queued: 0, full: false }), /partira tout de suite/);
});

test("a board with no limit says so, and a paused one says the card will wait", async () => {
  assert.match(await body({ capacity: 0, running: 2, queued: 0, full: false }), /2 en cours, sans limite/);
  assert.match(await body({ paused: true, full: false }), /en pause/);
});

test("confirming emits the arming once, and the refusal is told in the dialog", async () => {
  const { find, emitted } = await mount(Arm, props({}, { failure: "intake:3 a déjà sa carte : #7" }));
  assert.match(find("[role=alert]")!.textContent ?? "", /déjà sa carte/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.confirm?.length, 1);
});
