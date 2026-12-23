import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureKeys from "./CaptureKeys.vue";
import { cardCaptureKeyRows } from "../../utils/cardCaptures.ts";

const rowsOf = (n: number) => cardCaptureKeyRows(Array.from({ length: n * 2 }, (_, i) => ({
  pos: i, n: Math.floor(i / 2) + 1, config: "", aside: false, key: `k${Math.floor(i / 2)}`, keyLabel: `Clé ${Math.floor(i / 2) + 1}`, where: "x",
  state: { mark: i === 0 ? ("conform" as const) : i === 1 ? ("adjust" as const) : undefined, pending: i === 1, note: false },
})));
const props = (n: number) => ({ keys: rowsOf(n), current: "k1" });
const press = (el: Element | null, key: string) => el!.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));

test("no filter under 9 keys, a filter from 9", async () => {
  const eight = await mount(CaptureKeys, props(8));
  assert.equal(eight.find("[data-test=card-keys-filter]"), null);
  assert.equal(eight.findAll("[data-test^=card-keys-row-]").length, 8);
  const nine = await mount(CaptureKeys, props(9));
  assert.ok(nine.find("[data-test=card-keys-filter]"));
});

test("typing in the filter narrows the keys, and says so when none matches", async () => {
  const { find, findAll } = await mount(CaptureKeys, props(12));
  const filter = find("[data-test=card-keys-filter]") as HTMLInputElement;
  filter.value = "clé 11";
  filter.dispatchEvent(new Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(findAll("[data-test^=card-keys-row-]").length, 1);
  filter.value = "zzz";
  filter.dispatchEvent(new Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.match(find("[data-test=card-keys-none]")!.textContent!, /Aucune clé ne contient « zzz »/);
});

test("↑ ↓ move the active row, Enter emits go, Escape closes", async () => {
  const { find, emitted } = await mount(CaptureKeys, props(3));
  const root = find("[data-test=card-keys]");
  assert.equal(find("[data-active]")!.getAttribute("data-test"), "card-keys-row-k1", "starts on the current key");
  press(root, "ArrowDown");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-active]")!.getAttribute("data-test"), "card-keys-row-k2");
  press(root, "ArrowUp");
  press(root, "ArrowUp");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-active]")!.getAttribute("data-test"), "card-keys-row-k0");
  press(root, "Enter");
  assert.deepEqual(emitted.go, [[0]], "the reference config of the key");
  press(root, "Escape");
  assert.equal(emitted.close!.length, 1);
});

test("a click chooses a key; the current key is aria-current and each config has its dot", async () => {
  const { find, findAll, emitted } = await mount(CaptureKeys, props(3));
  assert.equal(find("[data-test=card-keys-row-k1]")!.getAttribute("aria-current"), "true");
  assert.equal(find("[data-test=card-keys-row-k0]")!.getAttribute("aria-current"), null);
  const dots = findAll("[data-test=card-keys-row-k0] .card-keys__dots i");
  assert.equal(dots.length, 2);
  assert.equal(dots[0]!.getAttribute("data-mark"), "conform");
  assert.equal(dots[1]!.getAttribute("data-mark"), "adjust");
  assert.equal(dots[1]!.getAttribute("data-pending"), "true");
  assert.match(find("[data-test=card-keys-row-k0]")!.textContent!, /1\s*Clé 1\s*2\/2/);
  (find("[data-test=card-keys-row-k2]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.go, [[4]]);
});
