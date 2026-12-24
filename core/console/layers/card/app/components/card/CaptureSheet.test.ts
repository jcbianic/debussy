import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureSheet from "./CaptureSheet.vue";

const shot = (id: number, name = "a.png") => ({ id, name });
const tile = (more: Record<string, unknown> = {}) => ({ key: "board", config: "device=desktop", n: 1, label: "Le board", where: "desktop", before: shot(1), after: shot(2), said: false, waiting: false, last: false, mark: undefined, ...more });
const click = (el: Element | null) => (el as HTMLButtonElement).click();
const sheet = (props: Record<string, unknown>) => mount(CaptureSheet, { card: 16, tiles: [], absent: [], ...props });

test("649:C10 a tile says its number, name and config, both sides with a deferred image, and opens its capture", async () => {
  const { find, findAll, emitted } = await sheet({ tiles: [tile()] });
  const t = find("[data-test=capture-tile]")!;
  assert.match(t.textContent!.replace(/\s+/g, " "), /1\. Le board/);
  assert.match(t.getAttribute("aria-label")!, /1\. Le board, desktop : sans avis/);
  assert.deepEqual(findAll("[data-test=capture-tile] img").map((i) => [i.getAttribute("src"), i.getAttribute("loading"), i.getAttribute("decoding")]), [["/api/cards/16/artifacts/1", "lazy", "async"], ["/api/cards/16/artifacts/2", "lazy", "async"]]);
  click(t);
  assert.deepEqual(emitted.open![0]![0], { key: "board", config: "device=desktop" });
});

test("649:C10 the feedback shows on the tile, a missing side says « manque », and the last one seen is marked", async () => {
  const { find } = await sheet({ tiles: [tile({ mark: "adjust", said: true, waiting: true, before: null, last: true })] });
  const t = find("[data-test=capture-tile]")!;
  assert.equal(t.getAttribute("data-mark"), "adjust");
  assert.equal(t.getAttribute("data-pending"), "true");
  assert.equal(t.getAttribute("aria-current"), "true");
  assert.match(t.textContent!, /En attente/);
  assert.match(t.textContent!, /manque/);
  assert.match(t.getAttribute("aria-label")!, /avant manque : à ajuster, commentaire, en attente d'envoi/);
});

test("649:C10 a video stays still: no controls, its duration once known", async () => {
  const { find } = await sheet({ tiles: [tile({ before: shot(1, "a.webm"), after: shot(2, "b.webm") })] });
  const v = find("[data-test=capture-tile] video") as HTMLVideoElement;
  assert.equal(v.getAttribute("preload"), "metadata");
  assert.equal(v.hasAttribute("controls"), false);
  Object.defineProperty(v, "duration", { value: 24 });
  v.dispatchEvent(new Event("loadedmetadata"));
  await Promise.resolve();
  assert.match(find("[data-test=capture-tile]")!.textContent!, /0:24/);
});

test("649:C7 a screen with no capture in the choice is named, and opens in one click", async () => {
  const { find, emitted } = await sheet({ tiles: [tile()], absent: [{ key: "menu", config: "device=mobile", n: 3, label: "Menu" }] });
  assert.match(find("[data-test=capture-absent]")!.textContent!.replace(/\s+/g, " "), /1 écran absent de ce choix : 3\. Menu/);
  click(find("[data-test=capture-absent] button"));
  assert.deepEqual(emitted.open![0]![0], { key: "menu", config: "device=mobile" });
});

test("a choice that keeps no capture says so and offers to show everything", async () => {
  const { find, emitted } = await sheet({});
  assert.match(find("[data-test=capture-sheet]")!.textContent!, /Aucune capture dans ce choix/);
  assert.equal(find("[data-test=capture-tile]"), null);
  click(find("[data-test=capture-sheet-all]"));
  assert.equal(emitted.all!.length, 1);
});
