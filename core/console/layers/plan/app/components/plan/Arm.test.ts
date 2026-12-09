import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Arm from "./Arm.vue";

const LOAD = { key: "intake:3", board: "p", board_name: "Produit", capacity: 4, running: 4, queued: 1, full: true, paused: false, addressee: "", addressee_name: "", runner_name: "", absent: "", received: [] as { key: string; title: string; card: number; handoff: number }[] };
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

test("an addressed intake says whose name the card is born in and at which runner", async () => {
  const text = await body({ addressee: "boris", addressee_name: "Boris", runner_name: "desk" });
  assert.match(text, /naîtra au nom de Boris/);
  assert.match(text, /desk/);
  assert.doesNotMatch(await body(), /au nom de/);
});

test("an addressee whose runner no longer answers: the card is born and waits", async () => {
  const text = await body({ addressee: "boris", addressee_name: "Boris", runner_name: "desk", absent: "silencieux depuis 2026-12-01T10:00:00Z" });
  assert.match(text, /silencieux depuis/);
  assert.match(text, /attendra/);
});

test("the handoffs the brief will receive are listed, one without a handoff saying so", async () => {
  const text = await body({ received: [{ key: "intake:1", title: "Maquette", card: 212, handoff: 3 }, { key: "intake:4", title: "Erreurs", card: 214, handoff: 0 }] });
  assert.match(text, /Maquette.*remise v3/);
  assert.match(text, /Erreurs.*sans remise/);
});
