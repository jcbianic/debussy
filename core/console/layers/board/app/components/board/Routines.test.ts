import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Routines from "./Routines.vue";

const NOW = Date.parse("2026-11-10T10:18:00Z");
const declared = { id: "hygiene", label: "Hygiène d'architecture", every: 30, title: "T", type: "", brief: "", quota: "ok", places: 1, empty: false };
const waiting = { routine: declared, on: true, card: 12, last_at: "2026-11-10T10:00:00Z", next_at: "2026-11-10T10:30:00Z", held: "waiting", why: "prochaine à 2026-11-10T10:30:00Z" };
const never = { routine: { ...declared, id: "vite", label: "Vite", quota: "", places: 0 }, on: false, card: 0, last_at: "", next_at: "", held: "off", why: "coupée sur cette machine" };
const props = (more = {}) => ({ board: "flux", routines: [waiting, never], now: NOW, busy: false, failure: "", ...more });
const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("a routine says its interval, what it asks, when the next card is due and the card it last opened, a link", async () => {
  const { find } = await mount(Routines, props());
  const r = "[data-test=board-routine-hygiene]";
  assert.equal(text(find, `${r} .board-routine__head b`), "Hygiène d'architecture");
  assert.equal(text(find, `${r} .board-routine__head .num`), "toutes les 30 min");
  assert.equal(text(find, `${r} [data-test=board-routine-held]`), "En attente");
  assert.equal(text(find, `${r} [data-test=board-routine-asks]`), "Demande : quota « ok » au pire · 1 place libre");
  assert.equal(text(find, `${r} [data-test=board-routine-next]`), "prochaine dans 12 min");
  assert.equal(text(find, `${r} [data-test=board-routine-last]`), "Dernière carte : n° 12 · il y a 18 min");
  assert.equal(find(`${r} [data-test=board-routine-last] a`)!.getAttribute("href"), "/cards/12");
});

test("a routine that never opened a card, and is switched off, says so, asks nothing, and offers to switch it on", async () => {
  const { find } = await mount(Routines, props());
  const r = "[data-test=board-routine-vite]";
  assert.equal(text(find, `${r} [data-test=board-routine-held]`), "Coupée");
  assert.equal(find(`${r} [data-test=board-routine-asks]`), null);
  assert.equal(text(find, `${r} [data-test=board-routine-never]`), "Aucune carte ouverte pour l'instant.");
  assert.equal(text(find, `${r} [data-test=board-routine-switch]`), "Réactiver");
  assert.equal(text(find, "[data-test=board-routine-hygiene] [data-test=board-routine-switch]"), "Couper");
});

test("a routine held by a board that is not empty says it in a neutral pill", async () => {
  const held = { ...waiting, routine: { ...declared, empty: true }, held: "nonempty", why: "le board compte 1 carte ni finie ni archivée" };
  const { find } = await mount(Routines, props({ routines: [held] }));
  assert.equal(text(find, "[data-test=board-routine-held]"), "Board non vide");
  assert.equal(find("[data-test=board-routine-held]")!.getAttribute("data-tone"), null);
  assert.equal(text(find, "[data-test=board-routine-asks]"), "Demande : quota « ok » au pire · 1 place libre · board vide");
});

test("what holds a routine back is its pill and the brick's reason", async () => {
  const held = { ...waiting, held: "quota", why: "le quota dépasse « ok »" };
  const { find } = await mount(Routines, props({ routines: [held] }));
  assert.equal(text(find, "[data-test=board-routine-held]"), "Retenue par le quota");
  assert.equal(text(find, "[data-test=board-routine-next]"), "le quota dépasse « ok »");
});

test("a routine that nothing holds back says it is ready, with no pill", async () => {
  const { find } = await mount(Routines, props({ routines: [{ ...waiting, held: "", next_at: "" }] }));
  assert.equal(find("[data-test=board-routine-held]"), null);
  assert.equal(text(find, "[data-test=board-routine-next]"), "prête : s'ouvre à la prochaine passe");
});

test("the buttons ask to run a routine now and to switch it off or on", async () => {
  const { find, emitted } = await mount(Routines, props());
  (find("[data-test=board-routine-hygiene] [data-test=board-routine-run]") as HTMLButtonElement).click();
  (find("[data-test=board-routine-hygiene] [data-test=board-routine-switch]") as HTMLButtonElement).click();
  (find("[data-test=board-routine-vite] [data-test=board-routine-switch]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.run, [["hygiene"]]);
  assert.deepEqual(emitted.switch, [["hygiene", false], ["vite", true]]);
});

test("while one acts no button answers, and a refusal is said", async () => {
  const { find, findAll, set } = await mount(Routines, props({ busy: true, failure: "Déjà une carte" }));
  assert.ok(findAll("button").every((b) => (b as HTMLButtonElement).disabled));
  assert.equal(text(find, "[data-test=board-routine-error]"), "Déjà une carte");
  await set({ busy: false, failure: "" });
  assert.equal(find("[data-test=board-routine-error]"), null);
});
