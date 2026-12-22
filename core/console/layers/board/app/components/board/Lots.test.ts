import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Lots from "./Lots.vue";

const LOTS = [
  { name: "1.9.0", goal: "Met en avant les lots", state: "open", cards: 0 },
  { name: "1.10.0", goal: "Le suivant", state: "open", cards: 3 },
  { name: "1.8.0", goal: "Déjà livré", state: "landed", cards: 0 },
];
const EMPTY = { name: "", goal: "" };
const props = (more = {}) => ({ board: "flux", lots: LOTS, busy: false, failure: "", form: EMPTY, ...more });
const acts = (find: (s: string) => Element | null, name: string) => [...(find(`[data-test="board-lot-${name}"]`)?.querySelectorAll("button") ?? [])].map((b) => b.getAttribute("data-test"));

const rows = (find: (s: string) => Element | null, table: "open" | "filed") => [...(find(`[data-test=board-lots-${table}]`)?.querySelectorAll("tbody tr") ?? [])].map((r) => r.getAttribute("data-test")!.replace("board-lot-", ""));

test("568:C5 647:C1 the table lists the open lots alone, without a state: an open lot offers to land, an empty one to be removed", async () => {
  const { find, findAll } = await mount(Lots, props());
  assert.deepEqual(rows(find, "open"), ["1.9.0", "1.10.0"]);
  assert.doesNotMatch(find("[data-test=board-lots-open]")!.textContent!, /État|ouvert/);
  assert.match(find('[data-test="board-lot-1.9.0"]')!.textContent!, /Met en avant les lots/);
  assert.deepEqual(acts(find, "1.9.0"), ["board-lot-goal", "board-lot-land", "board-lot-remove"]);
  assert.deepEqual(acts(find, "1.10.0"), ["board-lot-goal", "board-lot-land"]);
  assert.equal(findAll("thead").length, 2);
});

test("647:C1 647:C2 the lots put away wait under « Rangés (n) », closed: name, goal, cards, state and « Rouvrir », which names its lot", async () => {
  const { find, emitted } = await mount(Lots, props({ lots: [...LOTS, { name: "1.7.0", goal: "Laissé", state: "abandoned", cards: 2 }] }));
  const fold = find("[data-test=board-lots-filed]") as HTMLDetailsElement;
  assert.equal(fold.open, false);
  assert.match(fold.querySelector("summary")!.textContent!, /Rangés\s*\(2\)/);
  assert.deepEqual(rows(find, "filed"), ["1.8.0", "1.7.0"]);
  assert.match(find('[data-test="board-lot-1.8.0"]')!.textContent!, /Déjà livré.*0.*atterri.*Rouvrir/s);
  assert.match(find('[data-test="board-lot-1.7.0"]')!.textContent!, /Laissé.*2.*abandonné.*Rouvrir/s);
  assert.deepEqual(acts(find, "1.7.0"), ["board-lot-reopen"]);
  const back = find('[data-test="board-lot-1.7.0"] [data-test=board-lot-reopen]') as HTMLButtonElement;
  assert.match(back.getAttribute("aria-label")!, /^Rouvrir.*1\.7\.0/);
  back.click();
  assert.deepEqual(emitted.reopen, [["1.7.0"]]);
});

test("647:C3 under the open lots, a line says that « Atterrir » puts away, where to abandon, and that both reopen", async () => {
  const { find } = await mount(Lots, props());
  assert.equal(find("[data-test=board-lots-files]")!.textContent!.trim(), "Atterrir range un lot livré dans « Rangés ». Un lot qui ne le sera pas s'abandonne depuis sa page. Les deux se rouvrent.");
});

test("647:C4 without a lot put away there is no fold; without an open lot the screen says so, the line goes and the fold stays", async () => {
  const { find, set } = await mount(Lots, props({ lots: LOTS.slice(0, 2) }));
  assert.equal(find("[data-test=board-lots-filed]"), null);
  await set({ lots: LOTS.slice(2) });
  assert.equal(find("[data-test=board-lots-none]")!.textContent!.trim(), "Aucun lot ouvert : déclarez-en un pour regrouper des cartes en livraison.");
  assert.equal(find("[data-test=board-lots-files]"), null);
  assert.ok(find("[data-test=board-lots-filed]"));
});

test("647 a name already taken is not declared, which would rewrite the old lot's goal; « Changer l'objectif » still sends", async () => {
  const { find, set, emitted } = await mount(Lots, props({ form: { name: " 1.8.0 ", goal: "" } }));
  const send = find("[data-test=board-lot-set]") as HTMLButtonElement;
  assert.equal(send.disabled, true);
  assert.match(find("[data-test=board-lot-taken]")!.textContent!, /1\.8\.0 existe déjà \(atterri\) : rouvrez-le pour réutiliser ce nom, ou choisissez-en un autre/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.set, undefined);
  await set({ form: EMPTY });
  (find('[data-test="board-lot-1.10.0"] [data-test=board-lot-goal]') as HTMLButtonElement).click();
  await set({ form: { name: "1.10.0", goal: "Autre" } });
  assert.equal(find("[data-test=board-lot-taken]"), null);
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.set, [[]]);
});

test("« Atterrir » and « Retirer » ask the page, with the lot's name", async () => {
  const { find, emitted } = await mount(Lots, props());
  (find('[data-test="board-lot-1.9.0"] [data-test=board-lot-land]') as HTMLButtonElement).click();
  (find('[data-test="board-lot-1.9.0"] [data-test=board-lot-remove]') as HTMLButtonElement).click();
  assert.deepEqual([emitted.land, emitted.remove], [[["1.9.0"]], [["1.9.0"]]]);
});

test("a lot is declared from the form once it has a name; « Changer l'objectif » fills the form with the lot", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(Lots, props({ "onUpdate:form": (f: unknown) => forms.push(f) }));
  const send = find("[data-test=board-lot-set]") as HTMLButtonElement;
  assert.equal(send.disabled, true);
  const name = find("[data-test=board-lot-name]") as HTMLInputElement;
  name.value = "2.0.0";
  name.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(forms.at(-1), { name: "2.0.0", goal: "" });
  await set({ form: { name: "2.0.0", goal: "" } });
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.set, [[]]);
  (find('[data-test="board-lot-1.10.0"] [data-test=board-lot-goal]') as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { name: "1.10.0", goal: "Le suivant" });
});

test("without a lot the region says so; a refusal of the domain is shown", async () => {
  const { find } = await mount(Lots, props({ lots: [], failure: "un lot atterri ne se rouvre pas ici" }));
  assert.ok(find("[data-test=board-lots-none]"));
  assert.match(find("[data-test=board-lot-error]")!.textContent!, /un lot atterri/);
});

test("568: a row says how many cards its lot carries", async () => {
  const { find } = await mount(Lots, props());
  const count = (n: string) => find(`[data-test="board-lot-${n}"] [data-test=board-lot-cards]`)!.textContent!.trim();
  assert.deepEqual([count("1.9.0"), count("1.10.0"), count("1.8.0")], ["0", "3", "0"]);
});

test("568: « Changer l'objectif » keeps the name: the form of a lot being changed cannot rename it", async () => {
  const { find, set } = await mount(Lots, props());
  const name = find("[data-test=board-lot-name]") as HTMLInputElement;
  assert.equal(name.disabled, false);
  (find('[data-test="board-lot-1.10.0"] [data-test=board-lot-goal]') as HTMLButtonElement).click();
  await set({ form: { name: "1.10.0", goal: "Le suivant" } });
  assert.equal(name.disabled, true);
  await set({ form: EMPTY });
  assert.equal(name.disabled, false);
});

test("598:C1 the name of each row, landed ones too, is a link to the lot's page", async () => {
  const { findAll } = await mount(Lots, props());
  assert.deepEqual(findAll("a[data-test=board-lot-open]").map((a) => a.getAttribute("href")), ["/boards/flux/lots/1.9.0", "/boards/flux/lots/1.10.0", "/boards/flux/lots/1.8.0"]);
  assert.equal(findAll("a[data-test=board-lot-open]")[0]!.textContent!.trim(), "1.9.0");
});

test("647:C7 the configuration says « abandonné » for an abandoned lot, never « atterri »", async () => {
  const { find } = await mount(Lots, { board: "flux", lots: [{ name: "1.7.0", goal: "", state: "abandoned", cards: 1 }], busy: false, failure: "", form: { name: "", goal: "" } });
  const row = find("[data-test=board-lot-1\\.7\\.0]")!.textContent!;
  assert.match(row, /abandonné/);
  assert.doesNotMatch(row, /atterri/);
});
