import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount as mountWith } from "../../../../../test/mount.ts";
import CaptureProgress from "./CaptureProgress.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const rows = [
  { pos: 0, n: 1, key: "board", keyLabel: "Le board", where: "mobile · dark", config: "", aside: false, state: { mark: "conform", pending: false, note: false } },
  { pos: 1, n: 1, key: "board", keyLabel: "Le board", where: "desktop · light", config: "", aside: false, state: { mark: "adjust", pending: true, note: false } },
  { pos: 2, n: 2, key: "card", keyLabel: "La carte", where: "sans axe", config: "", aside: false, state: { pending: false, note: false } },
];
const props = { rows, pos: 1, tally: { conform: 1, adjust: 1, none: 1, pending: 1 }, aside: 0 };
/** The bar leaves the review's send a slot: a stand-in fills it here (the real region is FeedbackRegion). */
const mount = (component: Parameters<typeof mountWith>[0], p: Record<string, unknown> = props) => mountWith(component, p, { finish: () => h("button", { "data-test": "review-finish" }, "Terminer la revue") });

test("the bar says where one is, groups the segments by key, ends on the review, and marks each config's state", async () => {
  const { find, findAll } = await mount(CaptureProgress, props);
  assert.equal(find("[data-test=card-progress-pos]")!.textContent, "config 2 sur 3");
  assert.match(find("[data-test=card-progress-where]")!.textContent!, /Le board\s*desktop · light/);
  assert.equal(findAll(".card-progress__group").length, 3, "a group per key, then the end step");
  assert.equal(find("[data-test=card-seg-0]")!.getAttribute("data-mark"), "conform");
  assert.equal(find("[data-test=card-seg-0]")!.getAttribute("data-pending"), null, "sent: full");
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("data-mark"), "adjust");
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("data-pending"), "true", "waiting to be sent: hatched");
  assert.equal(find("[data-test=card-seg-2]")!.getAttribute("data-mark"), null);
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("aria-current"), "step");
  assert.match(find("[data-test=card-seg-1]")!.getAttribute("aria-label")!, /2\. Le board · desktop · light — à ajuster, en attente d'envoi/);
  assert.equal(find("[data-test=card-seg-end]")!.getAttribute("aria-current"), "false");
});

test("the count follows those states and says how many wait to be sent", async () => {
  const { find } = await mount(CaptureProgress, props);
  assert.match(find("[data-test=card-tally]")!.textContent!.replace(/\s+/g, " "), /1 conforme · 1 à ajuster · 1 sans avis · 1 en attente d'envoi/);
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

test("the review's send is whatever fills the `finish` slot, at the end of the bar", async () => {
  const { find } = await mount(CaptureProgress, props);
  assert.equal(find(".card-progress__finish [data-test=review-finish]")?.textContent, "Terminer la revue");
});

test("the groups carry no label and the bar is one row", async () => {
  const { find, findAll } = await mount(CaptureProgress, props);
  assert.equal(find(".card-progress__key"), null);
  assert.equal(find("[data-test=card-feedback-count]"), null, "the review button already carries the count");
  assert.equal(findAll(".card-progress > *").length, 5, "nav, where, track, tally, finish: on one flex row");
  assert.equal(find("[data-test=card-progress-list]")!.getAttribute("data-icon"), "i-lucide-list");
  const seen = await mount(CaptureProgress, { ...props, pos: 3 });
  assert.match(seen.find("[data-test=card-progress-where]")!.textContent!, /Tout vu/);
});

test("the list button opens the keys and choosing one emits go to its reference config", async () => {
  const { find, emitted } = await mount(CaptureProgress, props);
  assert.equal(find("[data-test=card-progress-list]")!.getAttribute("aria-label"), "Liste des clés");
  assert.equal(find("[data-test=card-keys]"), null, "drawn once opened");
  find("[data-popover]")!.dispatchEvent(new MouseEvent("mouseenter"));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=card-keys-row-board]")!.getAttribute("aria-current"), "true");
  click(find("[data-test=card-keys-row-card]"));
  assert.deepEqual(emitted.go, [[2]]);
});

test("one capture has no progress to show: the foot is what ends the review, alone (UX 44)", async () => {
  const { find } = await mount(CaptureProgress, { rows: [props.rows[0]!], pos: 0 });
  assert.ok(!find("[data-test=card-progress-next]") && !find(".card-progress__track") && !find("[data-test=card-tally]"));
  assert.ok(find(".card-progress__finish"));
});

test("649:C5 with configs set aside the end is « Choix vu », and one open among them has no place and no segment", async () => {
  const { find, findAll, set } = await mount(CaptureProgress, { ...props, aside: 2, pos: 1, rows: [rows[0]!, { ...rows[1]!, aside: true }, rows[2]!] });
  assert.equal(find("[data-test=card-progress-pos]")!.textContent, "config – sur 2");
  assert.equal(findAll("[data-test=card-progress] .card-seg").length, 3);
  assert.match(find("[data-test=card-seg-2]")!.getAttribute("aria-label")!, /^2\. La carte/);
  assert.match(find("[data-test=card-seg-end]")!.getAttribute("aria-label")!, /Choix vu/);
  await set({ pos: 3, rows: [rows[0]!, rows[2]!] });
  assert.match(find("[data-test=card-progress-where]")!.textContent!, /Choix vu/);
  await set({ aside: 0 });
  assert.match(find("[data-test=card-progress-where]")!.textContent!, /Tout vu/);
});
