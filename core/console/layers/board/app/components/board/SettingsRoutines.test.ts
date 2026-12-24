import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsRoutines from "./SettingsRoutines.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const routine = (id: string, more = {}) => ({ id, label: id.toUpperCase(), every: 90, title: "Ménage", type: "", brief: "Rangez", quota: "", places: 0, empty: false, on: true, ...more });
const state = (r: ReturnType<typeof routine>, more = {}) => ({ routine: r, on: true, card: 0, last_at: "", next_at: "", held: "", why: "", ...more });
const RA = routine("hygiene", { quota: "ok", places: 2, type: "m" });
const RB = routine("audit", { every: 1440 });
const PLACES = { "routines[0]": 56, "routines[0].every": 57, "routines[0].when": 60, "routines[0].when.quota": 61, "routines[1]": 64 };
const mounted = (props = {}) => mount(SettingsRoutines, { board: { id: "b", routines: [RA, RB] }, routines: [state(RA), state(RB, { on: false, held: "off", why: "coupée sur cette machine" })], places: PLACES, linked: true, ...props });
const item = (find: (s: string) => Element | null, id: string) => find(`[data-test=board-settings-routine-${id}]`)!;
const cell = (r: Element, key: string) => text(r.querySelector(`[data-key='${key}']`)!);

test("a routine says its interval, its type, its title, its brief and its conditions, as the view says them", async () => {
  const { find } = await mounted();
  const r = item(find, "hygiene");
  assert.match(cell(r, "routines.every"), /1 h 30|90 min/);
  assert.match(cell(r, "routines.type"), /m/);
  assert.match(cell(r, "routines.title"), /Ménage/);
  assert.match(cell(r, "routines.brief"), /Rangez/);
  assert.match(cell(r, "routines.when.quota"), /ok/);
  assert.match(cell(r, "routines.when.places"), /2/);
});

test("a routine that asks an empty board says when it opens, and one that does not says no condition", async () => {
  const RE = routine("arm", { empty: true });
  const { find } = await mounted({ board: { id: "b", routines: [RA, RE] }, routines: [state(RA), state(RE)] });
  assert.match(cell(item(find, "arm"), "routines.when.empty"), /ne part que si toutes les cartes sont finies ou archivées/);
  assert.match(cell(item(find, "hygiene"), "routines.when.empty"), /aucune condition|défaut/);
});

test("a board that is not empty holds a routine in a neutral pill, the quota in a warning one", async () => {
  const held = (h: string) => mounted({ routines: [state(RA, { held: h, why: "raison" }), state(RB)] });
  const pill = async (h: string) => (await held(h)).find("[data-test=board-routine-held]")!;
  assert.match(text(await pill("nonempty")), /Board non vide : raison/);
  assert.equal((await pill("nonempty")).getAttribute("data-tone"), null);
  assert.equal((await pill("quota")).getAttribute("data-tone"), "warn");
});

test("a routine with no condition says none of them, by default", async () => {
  const { find } = await mounted();
  assert.match(cell(item(find, "audit"), "routines.when.quota"), /défaut/);
});

test("each key has its own line, and a key the file does not write says « défaut » though another of its table is written", async () => {
  const { find } = await mounted();
  const r = item(find, "hygiene");
  assert.match(cell(r, "routines.when.quota"), /L61/);
  assert.match(cell(r, "routines.when.places"), /défaut/);
  assert.match(cell(r, "routines.type"), /défaut/);
  assert.match(cell(r, "routines.every"), /L57/);
});

test("the switch is this machine's, read only: « coupée sur cette machine », with a link to the board's page", async () => {
  const { find } = await mounted();
  const off = item(find, "audit").querySelector("[data-test=board-routine-switch]")!;
  assert.match(text(off), /coupée/);
  assert.match(text(off), /machine/);
  assert.equal(off.querySelector("a")!.getAttribute("href"), "/boards/b");
  assert.match(text(off.querySelector("a")!), /se coupe sur la page du board/);
  assert.match(text(item(find, "hygiene").querySelector("[data-test=board-routine-switch]")!), /active/);
  assert.equal(item(find, "hygiene").querySelector("button:not([data-test=board-setting-reveal])"), null);
});

test("a routine says whether its file declares it switched off", async () => {
  const RC = routine("relance", { on: false });
  const { find } = await mounted({ board: { id: "b", routines: [RA, RC] }, routines: [state(RA), state(RC, { on: false, held: "off", why: "jamais allumée : son fichier la déclare coupée" })] });
  assert.match(cell(item(find, "relance"), "routines.on"), /déclarée coupée/);
  assert.match(text(item(find, "relance").querySelector("[data-test=board-routine-held]")!), /jamais allumée/);
  assert.match(cell(item(find, "hygiene"), "routines.on"), /allumée.*défaut|défaut/);
});

test("what holds a routine back is the brick's reason", async () => {
  const { find } = await mounted({ routines: [state(RA, { held: "quota", why: "le quota est à plein" }), state(RB)] });
  assert.match(text(item(find, "hygiene").querySelector("[data-test=board-routine-held]")!), /le quota est à plein/);
  assert.equal(item(find, "audit").querySelector("[data-test=board-routine-held]"), null);
});

test("the line of a routine, and of its conditions, reveals it while the editor shows this file", async () => {
  const { find, set, emitted } = await mounted();
  (item(find, "hygiene").querySelector("[data-key='routines.every'] [data-test=board-setting-reveal]") as HTMLElement).click();
  (item(find, "hygiene").querySelector("[data-key='routines.when.quota'] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[57], [61]]);
  await set({ linked: false });
  assert.equal(item(find, "hygiene").querySelector("[data-test=board-setting-reveal]"), null);
});

test("a routine that arms says from which group and into which type, one that does not says it arms nothing", async () => {
  const RC = routine("arm", { arms: { group: "framed", type: "auto" } });
  const { find } = await mounted({ board: { id: "b", routines: [RA, RC] }, routines: [state(RA), state(RC)] });
  assert.match(cell(item(find, "arm"), "routines.arms.group"), /framed/);
  assert.match(cell(item(find, "arm"), "routines.arms.type"), /auto/);
  assert.equal(item(find, "hygiene").querySelector("[data-key='routines.arms.group']"), null);
  assert.ok(item(find, "hygiene").querySelector("[data-key='routines.arms']"));
});
