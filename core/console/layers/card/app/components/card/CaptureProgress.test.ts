import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureProgress from "./CaptureProgress.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const rows = [
  { pos: 0, key: "board", keyLabel: "Le board", where: "mobile · dark", state: { mark: "conform", pending: false, note: false } },
  { pos: 1, key: "board", keyLabel: "Le board", where: "desktop · light", state: { mark: "adjust", pending: true, note: false } },
  { pos: 2, key: "card", keyLabel: "La carte", where: "sans axe", state: { pending: false, note: false } },
];
const props = { rows, pos: 1, count: 2, to: "Vivaldi", busy: false, failure: "" };

test("the bar says where one is, groups the segments by key, ends on the review, and marks each config's state", async () => {
  const { find, findAll } = await mount(CaptureProgress, props);
  assert.match(find("[data-test=card-progress-where]")!.textContent!, /Config 2 \/ 3\s*2\/3\s*Le board · desktop · light/);
  assert.deepEqual(findAll(".card-progress__key").map((k) => k.textContent), ["Le board", "La carte", "Revue"]);
  assert.equal(find("[data-test=card-seg-0]")!.getAttribute("data-mark"), "conform");
  assert.equal(find("[data-test=card-seg-0]")!.getAttribute("data-pending"), null, "sent: full");
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("data-mark"), "adjust");
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("data-pending"), "true", "waiting to be sent: hatched");
  assert.equal(find("[data-test=card-seg-2]")!.getAttribute("data-mark"), null);
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("aria-current"), "step");
  assert.match(find("[data-test=card-seg-1]")!.getAttribute("aria-label")!, /2\. Le board · desktop · light — à ajuster, en attente d'envoi/);
  assert.equal(find("[data-test=card-seg-end]")!.getAttribute("aria-current"), "false");
});

test("the count follows those states and says how many wait to be sent; the review button counts the buffer", async () => {
  const { find } = await mount(CaptureProgress, props);
  assert.match(find("[data-test=card-tally]")!.textContent!.replace(/\s+/g, " "), /1 conforme · 1 à ajuster · 1 sans avis · 1 en attente d'envoi/);
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "2");
});

test("the arrows, a segment and the end step ask for a step; the first has no previous, the last config's next says Tout vu", async () => {
  const { find, emitted, set } = await mount(CaptureProgress, props);
  click(find("[data-test=card-seg-2]"));
  click(find("[data-test=card-seg-end]"));
  click(find("[data-test=card-progress-prev]"));
  click(find("[data-test=card-progress-next]"));
  assert.deepEqual(emitted.go, [[2], [3], [0], [2]]);
  await set({ pos: 0 });
  assert.equal((find("[data-test=card-progress-prev]") as HTMLButtonElement).disabled, true);
  await set({ pos: 2 });
  assert.match(find("[data-test=card-progress-next]")!.getAttribute("aria-label")!, /Tout vu/);
});

test("on Tout vu the bar names it, the next is off and there is no « Terminer la revue »", async () => {
  const { find } = await mount(CaptureProgress, { ...props, pos: 3 });
  assert.match(find("[data-test=card-progress-where]")!.textContent!, /Tout vu/);
  assert.equal(find("[data-test=card-seg-end]")!.getAttribute("aria-current"), "step");
  assert.equal((find("[data-test=card-progress-next]") as HTMLButtonElement).disabled, true);
  assert.equal(find("[data-test=review-finish]"), null);
});

test("the send of the review goes up with its summary", async () => {
  const { find, emitted } = await mount(CaptureProgress, props);
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.send, [[""]]);
});

test("on a phone the bar is one row of short words: « 2/3 » beside the long « Config 2 / 3 », « Vu » beside « Tout vu », the review button's label apart from its count", async () => {
  const { find } = await mount(CaptureProgress, props);
  assert.equal(find("[data-test=card-progress-short]")!.textContent, "2/3");
  assert.equal(find(".card-progress__long")!.textContent, "Config 2 / 3");
  assert.equal(find("[data-test=review-finish] .card-review-finish__label")!.textContent, "Terminer la revue");
  assert.equal(find("[data-test=review-finish]")!.getAttribute("aria-label"), "Terminer la revue 2");
  const seen = await mount(CaptureProgress, { ...props, pos: 3 });
  assert.equal(seen.find(".card-progress__short")!.textContent, "Vu");
});
