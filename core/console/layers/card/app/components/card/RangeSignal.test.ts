import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardRangeSignal } from "../../utils/cardRange.ts";
import RangeSignal from "./RangeSignal.vue";

const signal = (s: Partial<CardRangeSignal> = {}): CardRangeSignal => ({ out: 0, of: 0, unranged: 0, n: 0, need: 8, ...s });

test("N out says its count in words, with the alert icon, and a screen reader hears all of it", async () => {
  const { find } = await mount(RangeSignal, { signal: signal({ out: 2, of: 9 }) });
  const root = find("[data-test=range-signal]")!;
  assert.equal(root.hasAttribute("data-out"), true);
  assert.equal(root.getAttribute("aria-label"), "2 hors plage, sur 9 chiffres de la carte");
  assert.ok(root.querySelector(".icon-s, [data-test=range-icon]"), "an icon, so that colour never speaks alone");
  assert.equal(find("[data-test=range-head]")!.textContent!.trim(), "2 hors plage");
  assert.equal(find("[data-test=range-sub]")!.textContent!.trim(), "sur 9 chiffres de la carte");
});

test("nothing out says « Dans la plage » with no alert icon and no tone", async () => {
  const { find } = await mount(RangeSignal, { signal: signal({ of: 4 }) });
  const root = find("[data-test=range-signal]")!;
  assert.equal(root.hasAttribute("data-out"), false);
  assert.equal(find("[data-test=range-icon]"), null);
  assert.equal(find("[data-test=range-head]")!.textContent!.trim(), "Dans la plage");
});

test("figures with no range yet are told n out of need, and only then", async () => {
  const { find, set } = await mount(RangeSignal, { signal: signal({ of: 4, unranged: 1, n: 5 }) });
  assert.equal(find("[data-test=range-unranged]")!.textContent!.trim(), "1 sans plage : histoire insuffisante (5/8)");
  await set({ signal: signal({ of: 4 }) });
  assert.equal(find("[data-test=range-unranged]"), null);
});
