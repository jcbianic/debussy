import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Routines from "./Routines.vue";

const NOW = Date.parse("2026-11-10T10:18:00Z");
const declared = { id: "hygiene", label: "Hygiène d'architecture", every: 30, title: "T", type: "", brief: "", quota: "ok", places: 1, empty: false };
const waiting = { routine: declared, on: true, card: 12, last_at: "2026-11-10T10:00:00Z", next_at: "2026-11-10T10:30:00Z", held: "waiting", why: "prochaine à 2026-11-10T10:30:00Z" };
const never = { routine: { ...declared, id: "vite", label: "Vite", quota: "", places: 0 }, on: false, card: 0, last_at: "", next_at: "", held: "off", why: "coupée sur cette machine" };
const props = (more = {}) => ({ board: "flux", routines: [waiting, never], clock: () => NOW, busy: false, failure: "", ...more });
const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("470:C3 a routine's head opens it; its line, its interval, its last card, Lancer and Couper as before", async () => {
  const { find, emitted } = await mount(Routines, props());
  const r = "[data-test=board-routine-hygiene]";
  assert.equal(text(find, `${r} [data-test=board-routine-open] b`), "Hygiène d'architecture");
  assert.equal(find(`${r} [data-test=board-routine-open]`)!.getAttribute("aria-haspopup"), "dialog");
  assert.equal(find(`${r} [data-test=board-routine-open]`)!.getAttribute("title"), "Ouvrir la routine « Hygiène d'architecture »");
  (find(`${r} [data-test=board-routine-open]`) as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["hygiene"]]);
  assert.equal(text(find, `${r} [data-test=board-routine-next]`), "Prochaine dans 12 min");
  assert.equal(find(`${r} [data-test=board-routine-held]`), null);   // no « En attente » pill: it is the name of another section
  assert.equal(text(find, `${r} [data-test=board-routine-every]`), "toutes les 30 min · Demande : quota « ok » au pire · 1 place libre");
  assert.equal(text(find, `${r} [data-test=board-routine-last]`), "Dernière carte : n° 12 · il y a 18 min");
  assert.equal(find(`${r} [data-test=board-routine-last] a`)!.getAttribute("href"), "/cards/12");
});

test("in the panel, no head and no last card: the panel says which routine and lists its cards", async () => {
  const { find } = await mount(Routines, props({ panel: true, routines: [waiting] }));
  const r = "[data-test=board-routine-hygiene]";
  assert.equal(find(`${r} [data-test=board-routine-open]`), null);
  assert.equal(find(`${r} [data-test=board-routine-last]`), null);
  assert.equal(find(`${r} [data-test=board-routine-never]`), null);
  assert.equal(text(find, `${r} [data-test=board-routine-next]`), "Prochaine dans 12 min");
  assert.ok(find(`${r} [data-test=board-routine-run]`));
});

test("a routine whose card is still at work says so, with a link to it and no pill", async () => {
  const { find } = await mount(Routines, props({ routines: [{ ...waiting, held: "running", card: 468 }] }));
  assert.equal(text(find, "[data-test=board-routine-next]"), "Sa carte n° 468 travaille encore");
  assert.equal(find("[data-test=board-routine-next] a")!.getAttribute("href"), "/cards/468");
  assert.equal(find("[data-test=board-routine-held]"), null);
  assert.equal(find("[data-test=board-routine-last]"), null); // its card is already named by the line
});

test("a routine that never opened a card, and is switched off, says so, asks nothing, alerts, and offers to switch it on", async () => {
  const { find } = await mount(Routines, props());
  const r = "[data-test=board-routine-vite]";
  assert.equal(text(find, `${r} [data-test=board-routine-held]`), "Coupée");
  assert.equal(find(`${r} [data-test=board-routine-held]`)!.getAttribute("data-tone"), "warn");
  assert.equal(text(find, `${r} [data-test=board-routine-why]`), "coupée sur cette machine");
  assert.equal(text(find, `${r} [data-test=board-routine-every]`), "toutes les 30 min");
  assert.equal(text(find, `${r} [data-test=board-routine-never]`), "Aucune carte ouverte pour l'instant.");
  assert.equal(text(find, `${r} [data-test=board-routine-switch]`), "Réactiver");
  assert.equal(text(find, "[data-test=board-routine-hygiene] [data-test=board-routine-switch]"), "Couper");
});

test("a routine held by a board that is not empty says why on its line, with no pill", async () => {
  const held = { ...waiting, routine: { ...declared, empty: true }, held: "nonempty", why: "le board compte 1 carte ni finie ni archivée" };
  const { find } = await mount(Routines, props({ routines: [held] }));
  assert.equal(text(find, "[data-test=board-routine-next]"), "le board compte 1 carte ni finie ni archivée");
  assert.equal(find("[data-test=board-routine-held]"), null);
  assert.equal(text(find, "[data-test=board-routine-every]"), "toutes les 30 min · Demande : quota « ok » au pire · 1 place libre · board vide");
});

test("what holds a routine back is its pill and the brick's reason", async () => {
  const held = { ...waiting, held: "quota", why: "le quota dépasse « ok »" };
  const { find } = await mount(Routines, props({ routines: [held] }));
  assert.equal(text(find, "[data-test=board-routine-held]"), "Retenue par le quota");
  assert.equal(text(find, "[data-test=board-routine-why]"), "le quota dépasse « ok »");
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
  assert.ok(findAll(".board-routine__actions button").every((b) => (b as HTMLButtonElement).disabled));
  assert.equal(text(find, "[data-test=board-routine-error]"), "Déjà une carte");
  await set({ busy: false, failure: "" });
  assert.equal(find("[data-test=board-routine-error]"), null);
});

test("470:C6 the routine asked is ringed, the others are not; none asked, none ringed", async () => {
  const { find, set } = await mount(Routines, props({ chosen: "hygiene" }));
  assert.equal(find("[data-test=board-routine-hygiene]")!.hasAttribute("data-chosen"), true);
  assert.equal(find("[data-test=board-routine-vite]")!.hasAttribute("data-chosen"), false);
  await set({ chosen: "retiree" });   // a routine the file no longer declares: nothing is ringed
  assert.equal(find("[data-chosen]"), null);
});
