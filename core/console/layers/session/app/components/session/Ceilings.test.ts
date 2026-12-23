import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Ceilings from "./Ceilings.vue";

const CEILINGS = { cap: 4, cap_source: "ledger" as const, cap_min: 1, cap_max: 99, budget_usd: null, period: "day" as const, spent: 0, budget_min: 0.01 };
const props = (more = {}) => ({ ceilings: CEILINGS, busy: false, error: "", ...more });
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;

test("the cap is drawn with where it comes from", async () => {
  const { find } = await mount(Ceilings, props());
  assert.match(find("[data-test=ceilings-cap]")!.textContent ?? "", /4/);
  assert.match(find("[data-test=ceilings-source]")!.textContent ?? "", /réglé ici/);
});

test("the plus and the minus ask for the cap one more or one less", async () => {
  const { find, emitted } = await mount(Ceilings, props());
  button(find, "ceilings-more")!.click();
  button(find, "ceilings-less")!.click();
  assert.deepEqual(emitted.set, [[5], [3]]);
});

test("the bounds are the ones the view says: the minus stops at its minimum, the plus at its maximum", async () => {
  const low = await mount(Ceilings, props({ ceilings: { ...CEILINGS, cap: 2, cap_min: 2, cap_max: 8 } }));
  assert.equal(button(low.find, "ceilings-less")!.disabled, true);
  assert.equal(button(low.find, "ceilings-more")!.disabled, false);
  const high = await mount(Ceilings, props({ ceilings: { ...CEILINGS, cap: 8, cap_min: 2, cap_max: 8 } }));
  assert.equal(button(high.find, "ceilings-more")!.disabled, true);
});

test("a busy act holds both buttons", async () => {
  const { find } = await mount(Ceilings, props({ busy: true }));
  assert.equal(button(find, "ceilings-less")!.disabled, true);
  assert.equal(button(find, "ceilings-more")!.disabled, true);
});

test("a cap set here can be handed back to the environment's; one that is not set here has nothing to hand back", async () => {
  const set = await mount(Ceilings, props());
  button(set.find, "ceilings-reset")!.click();
  assert.equal(set.emitted.reset?.length, 1);
  const env = await mount(Ceilings, props({ ceilings: { ...CEILINGS, cap_source: "env" } }));
  assert.equal(button(env.find, "ceilings-reset"), null);
  assert.match(env.find("[data-test=ceilings-source]")!.textContent ?? "", /environnement/);
});

test("a refusal is shown as the gateway worded it", async () => {
  const { find } = await mount(Ceilings, props({ error: "REFUSED: seul le Directeur règle les plafonds" }));
  assert.match(find("[data-test=ceilings-error]")!.textContent ?? "", /seul le Directeur/);
  const none = await mount(Ceilings, props());
  assert.equal(none.find("[data-test=ceilings-error]"), null);
});

const type = (el: Element, value: string) => { (el as HTMLInputElement).value = value; el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true })); };

test("a budget typed with its period is asked; the period is 24 h, 7 j or 30 j", async () => {
  const { find, findAll, emitted } = await mount(Ceilings, props());
  assert.deepEqual(findAll("[data-test=ceilings-period] option").map((o) => o.textContent), ["24 h", "7 j", "30 j"]);
  type(find("[data-test=ceilings-budget]")!, "12.5");
  type(find("[data-test=ceilings-period]")!, "week");
  await new Promise((r) => setTimeout(r));
  button(find, "ceilings-budget-set")!.click();
  assert.deepEqual(emitted.budget, [[12.5, "week"]]);
});

test("a budget below the least, or none typed, is not asked", async () => {
  const { find } = await mount(Ceilings, props());
  assert.equal(button(find, "ceilings-budget-set")!.disabled, true);
  type(find("[data-test=ceilings-budget]")!, "0");
  await new Promise((r) => setTimeout(r));
  assert.equal(button(find, "ceilings-budget-set")!.disabled, true);
});

test("a budget in force is drawn in its field, and can be lifted with « Sans budget »; with none there is nothing to lift", async () => {
  const set = await mount(Ceilings, props({ ceilings: { ...CEILINGS, budget_usd: 20, period: "month", spent: 3 } }));
  assert.equal((set.find("[data-test=ceilings-budget]") as HTMLInputElement).value, "20");
  assert.equal((set.find("[data-test=ceilings-period]") as HTMLSelectElement).value, "month");
  button(set.find, "ceilings-no-budget")!.click();
  assert.equal(set.emitted["no-budget"]?.length, 1);
  const none = await mount(Ceilings, props());
  assert.equal(button(none.find, "ceilings-no-budget"), null);
});

test("a busy act holds the budget's buttons", async () => {
  const { find } = await mount(Ceilings, props({ busy: true, ceilings: { ...CEILINGS, budget_usd: 20 } }));
  assert.equal(button(find, "ceilings-budget-set")!.disabled, true);
  assert.equal(button(find, "ceilings-no-budget")!.disabled, true);
});

test("a poll that only changes what was spent leaves the typed budget alone; one that changes the budget replaces it", async () => {
  const m = await mount(Ceilings, props({ ceilings: { ...CEILINGS, budget_usd: 10, spent: 1 } }));
  type(m.find("[data-test=ceilings-budget]")!, "25");
  type(m.find("[data-test=ceilings-period]")!, "month");
  await m.set({ ceilings: { ...CEILINGS, budget_usd: 10, spent: 2 } });
  assert.equal((m.find("[data-test=ceilings-budget]") as HTMLInputElement).value, "25");
  assert.equal((m.find("[data-test=ceilings-period]") as HTMLSelectElement).value, "month");
  await m.set({ ceilings: { ...CEILINGS, budget_usd: 30, period: "week", spent: 2 } });
  assert.equal((m.find("[data-test=ceilings-budget]") as HTMLInputElement).value, "30");
  assert.equal((m.find("[data-test=ceilings-period]") as HTMLSelectElement).value, "week");
});

test("a budget emptied or below the least is never asked, even by Enter; a budget lifted empties the field", async () => {
  const m = await mount(Ceilings, props({ ceilings: { ...CEILINGS, budget_usd: 10 } }));
  type(m.find("[data-test=ceilings-budget]")!, "");
  await new Promise((r) => setTimeout(r));
  m.find("[data-test=ceilings-budget-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(m.emitted.budget, undefined);
  await m.set({ ceilings: { ...CEILINGS, budget_usd: null } });
  assert.equal((m.find("[data-test=ceilings-budget]") as HTMLInputElement).value, "");
});

test("a refused budget is shown by the same notice as a refused cap", async () => {
  const { find } = await mount(Ceilings, props({ error: "INVALID: le budget est d'au moins 0,01 $" }));
  assert.match(find("[data-test=ceilings-error]")!.textContent ?? "", /au moins 0,01/);
});

test("« valeur de l'environnement » says which, in a tooltip, in both languages; a cap set here needs none", async () => {
  const said = async () => (await mount(Ceilings, props({ ceilings: { ...CEILINGS, cap_source: "env" } }))).find("[data-test=ceilings-source]")!.getAttribute("title");
  assert.equal(await said(), "celle de DEBUSSY_CAP au démarrage");
  assert.equal(await inLanguage("en", said), "the one DEBUSSY_CAP gave at the start");
  const { find } = await mount(Ceilings, props());
  assert.equal(find("[data-test=ceilings-source]")!.getAttribute("title"), null);
  assert.equal(button(find, "ceilings-reset")!.getAttribute("title"), "celle de DEBUSSY_CAP au démarrage");
});
