import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Ceilings from "./Ceilings.vue";

const CEILINGS = { cap: 4, cap_source: "ledger" as const, cap_min: 1, cap_max: 99 };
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
