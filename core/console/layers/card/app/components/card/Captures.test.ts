import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../../../test/i18n.ts";
import { mount } from "../../../../../test/mount.ts";
import { CAPTURES, CAPTURES_AT_COMMITS, CAPTURES_CLIPS } from "../../../test/fixtures.ts";
import type { CardShelf } from "../../utils/cards.ts";
import { cardCaptureKeys, cardCaptureSteps, cardConfigAll, cardConfigSplit } from "../../utils/cardCaptures.ts";
import Captures from "./Captures.vue";

const props = { shelf: CAPTURES, card: 16 };
/** Mounted with the choice as given (the reference's without one, as the card's page opens), then in large. */
const usual = async (p: { shelf: CardShelf } & Record<string, unknown>) => {
  const m = await mount(Captures, p);
  const tile = m.find("[data-test=capture-tile]");
  if (tile) { click(tile); await Promise.resolve(); }
  return m;
};
/** As `usual`, with every config in the walk; a test of the choice itself takes `usual`. */
const large = (p: { shelf: CardShelf } & Record<string, unknown>) => usual({ choice: all(p.shelf), ...p });
/** Every config of a shelf, as a choice. */
const all = (shelf: CardShelf) => cardConfigAll(cardConfigSplit(cardCaptureSteps(cardCaptureKeys(shelf.versions.flatMap((v) => v.proofs))), {}).axes);
const click = (el: Element | null) => (el as HTMLButtonElement).click();

test("the first key is open with what to expect, its configs, its two sides under their refs, and what is paired", async () => {
  const { find, findAll } = await large(props);
  assert.match(find("[data-test=card-expect]")!.textContent!, /À attendre : La colonne Activité tient sans déborder\./);
  assert.equal(find("[data-test=card-id-name]")!.textContent!.replace(/\s+/g, " ").trim(), "1. Le board");
  assert.deepEqual(findAll(".card-config").map((c) => c.getAttribute("aria-label")), ["mobile · dark (référence) : sans avis", "desktop · light : sans avis"]);
  assert.match(find("[data-test=card-band-before]")!.textContent!, /Avant\s*v5/);
  assert.match(find("[data-test=card-band-after]")!.textContent!, /Après\s*card-8/);
  assert.equal(find("[data-test=card-shot-before] img")!.getAttribute("src"), "/api/cards/16/artifacts/21");
  assert.equal(find("[data-test=card-shot-before]")!.getAttribute("data-side"), "before");
});

test("a key, a config and the arrows change what is shown; a missing side says so", async () => {
  const { find, findAll } = await large(props);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  assert.equal(find("[data-test=card-shot-before]")!.getAttribute("data-missing"), "true");
  assert.match(find("[data-test=card-band-before]")!.textContent!, /manque/);
  assert.match(find("[data-test=card-shot-before]")!.textContent!, /pas encore déposée/);
  click(find("[data-test=card-seg-2]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /Le bandeau de verdict/);
  click(find("[data-test=viewer-prev]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /La colonne Activité/);
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1", "← goes back one config, not one key");
  find("[data-test=card-captures]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
  await Promise.resolve();
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-0");
});

test("the bar offers three modes and no superposition", async () => {
  const { find, findAll } = await large(props);
  assert.ok(button(findAll, "Superposition") === null);
  assert.ok(button(findAll, "Avant") === null);
  assert.ok(find(".card-overlay") === null);
  assert.ok(find("[data-mix]") === null);
  assert.doesNotMatch(find("[data-test=card-captures]")!.outerHTML, /card-overlay|data-mix/);
});

test("zoom steps in and out with the buttons and the keys, and goes back to 100 %", async () => {
  const { find } = await large(props);
  const level = () => find("[data-test=viewer-zoom-level]")!.textContent;
  assert.equal(level(), "100 %");
  click(find("[data-test=viewer-zoom-in]"));
  click(find("[data-test=viewer-zoom-in]"));
  await Promise.resolve();
  assert.equal(level(), "200 %");
  assert.equal(find("[data-test=card-captures]")!.getAttribute("data-zoom"), "200");
  find("[data-test=card-captures]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "-", bubbles: true }));
  await Promise.resolve();
  assert.equal(level(), "150 %");
  click(find("[data-test=viewer-zoom-level]"));
  await Promise.resolve();
  assert.equal(level(), "100 %");
});

const type = async (el: Element | null, value: string) => {
  (el as HTMLTextAreaElement).value = value;
  el!.dispatchEvent(new Event("input"));
  await Promise.resolve();
};
const sendButton = (find: (s: string) => Element | null) => find("[data-test=review-finish]") as HTMLButtonElement;

test("a config is marked 👍 or 👎 or commented, each put in the buffer in one click, one item each, and each one goes on to the next config", async () => {
  const { find, emitted } = await large(props);
  assert.equal(sendButton(find).disabled, true);
  assert.equal(find("[data-test=card-buffer-add]"), null, "the text alone needs a text");
  assert.equal(find("[data-test=card-validate]"), null, "no switch any more");
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  assert.deepEqual(emitted.buffer![0]![0], { artifact: 22, type: "screens", version: 1, quote: "Le board · mobile · dark", text: "", mark: "conform" });
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1", "on to the next config");
  click(find("[data-test=card-config-0]"));
  await Promise.resolve();
  await type(find("[data-test=card-note]"), " Trop sombre. ");
  assert.ok(find("[data-test=card-buffer-add]"));
  click(find("[data-test=card-mark-adjust]"));
  await Promise.resolve();
  assert.deepEqual(emitted.buffer![1]![0], { artifact: 22, type: "screens", version: 1, quote: "Le board · mobile · dark", text: "Trop sombre.", mark: "adjust" });
  click(find("[data-test=card-config-0]"));
  await Promise.resolve();
  assert.equal((find("[data-test=card-note]") as HTMLTextAreaElement).value, "", "the draft is emptied");
  assert.equal(find("[data-test=card-buffer-add]"), null);
  click(find("[data-test=card-config-1]"));
  await Promise.resolve();
  await type(find("[data-test=card-note]"), "Le bandeau manque.");
  click(find("[data-test=card-buffer-add]"));
  assert.deepEqual(emitted.buffer![2]![0], { artifact: 23, type: "screens", version: 1, quote: "Le board · desktop · light", text: "Le bandeau manque." });
});

test("the buttons sit on one row under the field, 👍 in success tone, 👎 in warning tone, the field above them; a text brings « Ajouter à la revue » (UX 44)", async () => {
  const { find, findAll } = await large(props);
  const acts = find("[data-test=card-acts]")!;
  assert.deepEqual([...acts.querySelectorAll("button")].map((b) => b.getAttribute("data-test")), ["card-mark-conform", "card-mark-adjust"]);
  await type(find("[data-test=card-note]"), "Trop sombre.");
  assert.deepEqual(findAll("[data-test=card-acts] button").map((b) => b.textContent!.trim()), ["Conforme", "À ajuster", "Ajouter à la revue"]);
  assert.equal(find("[data-test=card-mark-conform]")!.getAttribute("data-icon"), "i-lucide-thumbs-up");
  assert.equal(find("[data-test=card-mark-adjust]")!.getAttribute("data-icon"), "i-lucide-thumbs-down");
  assert.equal(find("[data-test=card-mark-conform]")!.getAttribute("data-mark"), "conform");
  assert.equal(find("[data-test=card-mark-adjust]")!.getAttribute("data-mark"), "adjust");
  const note = find("[data-test=card-note]")!.closest("[data-test=composer]")!;
  assert.ok(note.compareDocumentPosition(acts) & Node.DOCUMENT_POSITION_FOLLOWING, "the buttons come after the field");
  assert.ok(!note.contains(acts));
});

test("⌘↵ in the field puts the text alone in the buffer", async () => {
  const { find, emitted } = await large(props);
  await type(find("[data-test=card-note]"), "Seul.");
  find("[data-test=card-note]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true, cancelable: true }));
  await Promise.resolve();
  const item = emitted.buffer![0]![0] as { text: string; mark?: string };
  assert.deepEqual([item.text, item.mark], ["Seul.", undefined]);
});

test("what waits in the buffer for the config shown is said under the field with « En attente », and the config's pill has a dot", async () => {
  const waiting = [
    { artifact: 22, type: "screens", version: 1, text: "Trop sombre.", mark: "adjust" as const },
    { artifact: 22, type: "demo", version: 1, text: "Autre type." },
    { artifact: 23, type: "screens", version: 1, text: "", mark: "conform" as const },
  ];
  const { find, findAll } = await large({ ...props, pending: waiting });
  const line = find("[data-test=card-waiting]")!;
  assert.match(line.textContent!, /En attente/);
  assert.match(line.textContent!, /à ajuster · Trop sombre\./);
  assert.doesNotMatch(line.textContent!, /Autre type|conforme/);
  assert.equal(findAll(".card-config")[0]!.hasAttribute("data-pending"), true);
  assert.equal(findAll(".card-config")[1]!.hasAttribute("data-pending"), true, "the other config has its own waiting item");
  assert.equal(find("[data-test=card-seg-2]")!.hasAttribute("data-pending"), false);
  const none = await large(props);
  assert.equal(none.find("[data-test=card-waiting]"), null);
  assert.equal(none.findAll(".card-config")[0]!.hasAttribute("data-pending"), false);
});

test("what was sent is shown, not editable: the mark on the pill and a line, the history with the replaced marks struck, the comments of both sides", async () => {
  const shelf = structuredClone(CAPTURES);
  const v = shelf.versions[0]!;
  v.conform = 0;
  v.adjust = 1;
  v.proofs[0]!.mark = "adjust";
  v.proofs[0]!.before!.comments = [{ id: 1, text: "Vu.", mark: "conform", at: "2026-11-09T09:00:00Z", actor: "director", actor_name: "director", line: 0, end_line: 0, anchor: "", excerpt: "", nth: 1, zone: null }];
  v.proofs[0]!.after!.comments = [
    { id: 2, text: "Le bandeau déborde.", mark: "adjust", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", line: 0, end_line: 0, anchor: "", excerpt: "", nth: 1, zone: null },
    { id: 3, text: "Sans avis.", mark: null, at: "2026-11-09T10:30:00Z", actor: "director", actor_name: "director", line: 0, end_line: 0, anchor: "", excerpt: "", nth: 1, zone: null },
  ];
  const { find, findAll } = await large({ ...props, shelf });
  assert.match(find("[data-test=card-marked]")!.textContent!, /Marquée à ajuster à ce commit/);
  assert.equal(find("[data-test=card-marked]")!.getAttribute("data-mark"), "adjust");
  assert.equal(find("[data-test=card-config-0]")!.getAttribute("data-mark"), "adjust");
  assert.match(find("[data-test=card-config-0]")!.getAttribute("aria-label")!, /à ajuster/);
  assert.equal(find("[data-test=card-config-1]")!.hasAttribute("data-mark"), false);
  const notes = findAll("[data-test=card-comments] .card-line__note");
  assert.match(notes[0]!.textContent!, /director · .* — .*conforme · Vu\./);
  assert.match(notes[1]!.textContent!, /à ajuster · Le bandeau déborde\./);
  assert.match(notes[2]!.textContent!, /— Sans avis\./);
  assert.deepEqual(notes.map((n) => n.hasAttribute("data-superseded")), [true, false, false], "only the older mark is replaced; a comment with no mark replaces nothing");
  assert.ok(find("[data-test=card-comments] textarea") === null);
});

test("with no mark on the config, no « Marquée » line", async () => {
  const { find } = await large(props);
  assert.equal(find("[data-test=card-marked]"), null);
});

test("the bar counts the configs by what the review will say: the marks sent, those waiting replacing them, and how many wait", async () => {
  const shelf = structuredClone(CAPTURES);
  shelf.versions[0]!.proofs[0]!.mark = "conform";
  const { find, set } = await large({ ...props, shelf });
  assert.equal(find("[data-test=card-tally]")!.textContent!.replace(/\s+/g, " ").trim(), "1 conforme · 0 à ajuster · 2 sans avis");
  await set({ pending: [{ artifact: 22, type: "screens", version: 1, text: "", mark: "adjust" }, { artifact: 23, type: "screens", version: 1, text: "Mot." }] });
  assert.equal(find("[data-test=card-tally]")!.textContent!.replace(/\s+/g, " ").trim(), "0 conforme · 1 à ajuster · 2 sans avis · 2 en attente d'envoi", "a waiting mark replaces the sent one");
  assert.equal(find("[data-test=card-config-0]")!.getAttribute("data-mark"), "adjust", "the pill says it too");
  assert.equal(find("[data-test=card-marked]")!.getAttribute("data-mark"), "conform", "but « Marquée … à ce commit » is what was sent");
  assert.doesNotMatch(find("[data-test=card-acts]")!.textContent! + find("[data-test=card-tally]")!.textContent!, /valid|verdict/i);
});

test("the bar's `finish` slot holds the review's region, its button off while nothing waits (what it counts and sends is the region's, FeedbackRegion.test.ts)", async () => {
  const { find } = await large(props);
  assert.equal(sendButton(find).disabled, true);
});

test("with no capture deposited it says so", async () => {
  const { find } = await large({ ...props, shelf: { ...CAPTURES, versions: [] } });
  assert.match(find("[data-test=card-captures]")!.textContent!, /Aucune capture n.est encore déposée/);
});

const two = { ...props, shelf: CAPTURES_AT_COMMITS };
const button = (findAll: (s: string) => Element[], label: string) => findAll(".segmented button").find((b) => b.textContent === label) ?? null;

test("the frame leaves the focus where it was on opening (the line of the frieze that was clicked), and counts the configs it steps through", async () => {
  const before = document.createElement("button");
  document.body.append(before);
  before.focus();
  const { find } = await mount(Captures, { ...props, choice: all(CAPTURES) });
  assert.ok(document.activeElement === before, "the focus stays on the line clicked");
  assert.ok(document.activeElement !== find("[data-test=card-captures]"));
  before.remove();
  click(find("[data-test=capture-tile]"));
  await Promise.resolve();
  assert.equal(find("[data-test=viewer-count]")!.textContent, "capture 1 sur 2", "the key, among the keys");
  click(find("[data-test=viewer-next]"));
  await Promise.resolve();
  assert.equal(find("[data-test=viewer-count]")!.textContent, "capture 1 sur 2");
});

test("a commit declared with no date is said without one", async () => {
  const undated = { ...CAPTURES_AT_COMMITS, versions: CAPTURES_AT_COMMITS.versions.map((v) => ({ ...v, commit_at: "" })) };
  const { findAll } = await large({ ...props, shelf: undated });
  assert.deepEqual(findAll("[aria-label=Version] button").map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Version 2 · 9f8e7d6", "Version 1 · a1b2c3d"]);
});

test("the versions say their commit, short, and its date; the key and the config are kept from one version to the other", async () => {
  const { find, findAll } = await large(two);
  const versions = () => findAll("[aria-label=Version] button");
  assert.deepEqual(versions().map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Version 2 · 9f8e7d6 · 10/11 17:30", "Version 1 · a1b2c3d · 09/11 11:00"]);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  click(versions()[1]!);
  await Promise.resolve();
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1");
  assert.match(find("[data-test=card-band-after]")!.textContent!, /card-8/);
  click(find("[data-test=card-seg-2]"));
  click(versions()[0]!);
  await Promise.resolve();
  assert.match(find("[data-test=card-id-name]")!.textContent!, /^\s*2\. La page d'une carte/);
});

test("between commits shows the same key and config of two versions, on the side chosen", async () => {
  const { find, findAll } = await large(two);
  click(button(findAll, "Entre commits"));
  await Promise.resolve();
  assert.match(find("[data-test=card-band-before]")!.textContent!, /Version 1 · a1b2c3d/);
  assert.match(find("[data-test=card-band-after]")!.textContent!, /Version 2 · 9f8e7d6/);
  assert.equal(find("[data-test=card-shot-before] img")!.getAttribute("src"), "/api/cards/16/artifacts/22");
  assert.equal(find("[data-test=card-shot-after] img")!.getAttribute("src"), "/api/cards/16/artifacts/32");
  click(findAll("[aria-label='Côté comparé'] button")[0]!);
  await Promise.resolve();
  assert.equal(find("[data-test=card-shot-before] img")!.getAttribute("src"), "/api/cards/16/artifacts/21");
  assert.equal(find("[data-test=card-shot-after] img")!.getAttribute("src"), "/api/cards/16/artifacts/31");
  click(find("[data-test=card-seg-2]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-shot-after]")!.textContent!, /pas encore déposée/);
});

test("between commits is offered only when there are two versions", async () => {
  const { findAll } = await large(props);
  assert.ok(button(findAll, "Entre commits") === null);
});

/** The first config's two sides of the first version come from the recipe `demo` (jobs 412 and 413), the others were deposited by hand. */
const MADE = { recipe: "demo", recipe_label: "Parcours de démo, avant et après" };
function madeBy(shelf: CardShelf, version: number, job: number): CardShelf {
  return { ...shelf, versions: shelf.versions.map((v) => v.n !== version ? v : { ...v, proofs: v.proofs.map((p, i) => i !== 0 ? p : {
    ...p, before: { ...p.before!, ...MADE, job, commit: "abcdef0123456789" }, after: { ...p.after!, ...MADE, job, commit: "abcdef0123456789" },
  }) }) };
}
const origin = (find: (s: string) => Element | null, side: string) => find(`[data-test=card-band-${side}] [data-test=card-origin]`)?.textContent!.replace(/\s+/g, " ").trim();

test("each side's band says the recipe, the job and the commit it was made by, the job a link to the queue", async () => {
  const { find } = await large({ ...props, shelf: madeBy(CAPTURES, 1, 412) });
  for (const side of ["before", "after"]) {
    assert.equal(origin(find, side), "par la recette Parcours de démo, avant et après · job #412 · abcdef0");
    assert.equal(find(`[data-test=card-band-${side}] [data-test=artifact-recipe-job]`)!.getAttribute("href"), "/observability/queue?job=412");
  }
});

test("a side deposited by hand says so on its band, with no recipe", async () => {
  const { find } = await large(props);
  for (const side of ["before", "after"]) {
    assert.equal(origin(find, side), "déposée à la main");
    assert.equal(find(`[data-test=card-band-${side}] [data-test=artifact-recipe]`), null);
  }
});

test("between commits, each pane says the origin of its own version's capture", async () => {
  const { find, findAll } = await large({ ...props, shelf: madeBy(CAPTURES_AT_COMMITS, 2, 413) });
  click(button(findAll, "Entre commits"));
  await Promise.resolve();
  assert.equal(origin(find, "before"), "déposée à la main", "version 1 was deposited by hand");
  assert.equal(origin(find, "after"), "par la recette Parcours de démo, avant et après · job #413 · abcdef0");
});

test("a missing side says it is missing, and no origin", async () => {
  const { find, findAll } = await large(props);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  assert.match(find("[data-test=card-band-before]")!.textContent!, /manque/);
  assert.equal(origin(find, "before"), undefined);
  assert.equal(origin(find, "after"), "déposée à la main");
});

const RECT = { left: 0, top: 0, width: 200, height: 100, right: 200, bottom: 100, x: 0, y: 0, toJSON() {} };
const pointer = (el: Element, type: string, init: Record<string, unknown>) => {
  const e = new MouseEvent(type, { bubbles: true, ...init });
  Object.assign(e, { pointerId: 1, pointerType: init.pointerType ?? "mouse" });
  el.dispatchEvent(e);
};
async function sweeping() {
  const m = await large(props);
  click(button(m.findAll, "Balayage"));
  await Promise.resolve();
  const frame = m.find("[data-test=card-sweep-frame]")!;
  frame.getBoundingClientRect = () => RECT;
  return { ...m, frame, sweep: () => frame.getAttribute("style") };
}

test("the sweep puts both sides over each other in a frame that carries the curtain, greyed with why when a side is missing", async () => {
  const { find, findAll, frame } = await sweeping();
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mode"), "sweep");
  assert.equal(findAll("[data-test=card-sweep] img").length, 2);
  assert.ok(findAll("[data-test=card-sweep] img").every((i) => i.getAttribute("draggable") === "false"));
  assert.equal(frame.getAttribute("style"), "--sk-sweep: 50%;");
  assert.ok(find(".card-sweep__line .card-sweep__grip") !== null);
  assert.equal(find(".card-sweep__grip")!.getAttribute("aria-hidden"), "true");
  assert.ok(find("[data-test=card-sweep-why]") === null);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  assert.equal((button(findAll, "Balayage") as HTMLButtonElement).disabled, true);
  assert.ok(find("[data-test=card-sweep]") === null);
  assert.match(find("[data-test=card-sweep-why]")!.textContent!, /Balayage indisponible/);
});

test("the short why shows only when the sweep was asked and replaced", async () => {
  const { find, findAll } = await large(props);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  assert.ok(find("[data-test=card-sweep-why]") === null);
  assert.match(button(findAll, "Balayage")!.getAttribute("title") ?? "", /il manque l'avant ou l'après/);
});

test("with the mouse, a press anywhere puts the curtain and a drag follows it", async () => {
  const { frame, sweep } = await sweeping();
  pointer(frame, "pointerdown", { clientX: 60 });
  await Promise.resolve();
  assert.equal(sweep(), "--sk-sweep: 30%;");
  pointer(frame, "pointermove", { clientX: 150 });
  await Promise.resolve();
  assert.equal(sweep(), "--sk-sweep: 75%;");
  pointer(frame, "pointerup", { clientX: 150 });
  pointer(frame, "pointermove", { clientX: 20 });
  await Promise.resolve();
  assert.equal(sweep(), "--sk-sweep: 75%;");
});

test("with a finger, a press off the grip moves nothing, a tap places the curtain, a drag from the grip moves it", async () => {
  const { find, frame, sweep } = await sweeping();
  pointer(frame, "pointerdown", { clientX: 60, pointerType: "touch" });
  pointer(frame, "pointermove", { clientX: 80, pointerType: "touch" });
  await Promise.resolve();
  assert.equal(sweep(), "--sk-sweep: 50%;");
  frame.dispatchEvent(new MouseEvent("click", { bubbles: true, clientX: 60 }));
  await Promise.resolve();
  assert.equal(sweep(), "--sk-sweep: 30%;");
  const grip = find(".card-sweep__grip")!;
  pointer(grip, "pointerdown", { clientX: 60, pointerType: "touch" });
  pointer(grip, "pointermove", { clientX: 100, pointerType: "touch" });
  await Promise.resolve();
  assert.equal(sweep(), "--sk-sweep: 50%;");
});

test("the curtain keeps its place from one key to the next", async () => {
  const { find, frame } = await sweeping();
  pointer(frame, "pointerdown", { clientX: 60 });
  pointer(frame, "pointerup", { clientX: 60 });
  click(find("[data-test=viewer-next]"));
  await Promise.resolve();
  click(find("[data-test=viewer-prev]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-sweep-frame]")!.getAttribute("style"), "--sk-sweep: 30%;");
});

test("a range carries the curtain for the keyboard and its arrows do not change the key", async () => {
  const { find, frame, sweep } = await sweeping();
  const range = find("[data-test=card-sweep-range]") as HTMLInputElement;
  assert.equal(range.type, "range");
  assert.equal(range.step, "2");
  assert.ok(range.classList.contains("sr-only"));
  assert.ok(range.getAttribute("aria-valuetext"));
  range.value = "30";
  range.dispatchEvent(new Event("input"));
  await Promise.resolve();
  assert.equal(sweep(), "--sk-sweep: 30%;");
  assert.match(find("[data-test=card-expect]")!.textContent!, /La colonne Activité/);
  range.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /La colonne Activité/);
  pointer(frame, "pointerdown", { clientX: 100 });
  assert.notEqual(document.activeElement, range);
});


test("in full screen the keys still step, « n / N » follows, the footer keeps the count and the send, and leaving keeps the key, the config and the mode", async () => {
  const { find, findAll } = await large(props);
  click(findAll(".card-config")[1]!);
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-captures]")!.hasAttribute("data-full"), true);
  click(find("[data-test=viewer-next]"));
  await Promise.resolve();
  assert.equal(find("[data-test=viewer-count]")!.textContent, "capture 2 sur 2");
  click(find("[data-test=viewer-prev]"));
  await Promise.resolve();
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  assert.ok(find("[data-test=review-finish]"), "the footer is still there, full screen");
  const shown = find("[data-test=card-shots]")!.getAttribute("data-mode");
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-captures]")!.hasAttribute("data-full"), false);
  assert.equal(find("[data-test=viewer-count]")!.textContent, "capture 2 sur 2");
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mode"), shown);
  assert.ok(find("[data-test=review-finish]"));
});

test("a file dropped on a config's note goes with its item in the buffer", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, emitted } = await large(props);
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=card-note]")!.closest("[data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  await type(find("[data-test=card-note]"), "Voir.");
  click(find("[data-test=card-buffer-add]"));
  assert.equal((emitted.buffer![0]![0] as { text: string }).text, "Voir.");
  assert.deepEqual([...(emitted.buffer![0]![0] as { files: File[] }).files], [photo]);
});

const where = (find: (s: string) => Element | null) => `${find("[data-test=card-progress-pos]")!.textContent} ${find("[data-test=card-progress-where]")!.textContent}`;
const press = (find: (s: string) => Element | null, key: string) => find("[data-test=card-captures]")!.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));

test("the walk goes key by key, the reference config first, and ends on a step « Revue »", async () => {
  const { find, findAll } = await large(props);
  assert.match(where(find), /^config 1 sur 3 Le board\s*mobile · dark/);
  assert.equal(find("[data-test=card-progress-pos]")!.textContent, "config 1 sur 3");
  assert.equal(find(".card-progress__key"), null, "no label over the groups");
  assert.equal(findAll("[data-test=card-progress] .card-seg").length, 4, "three configs and the review");
  assert.ok(find("[data-test=card-queue]") === null, "the old foot is gone");
});

test("the line under the buttons says that only 👍 and 👎 go on, and that a zone leaves you on the image", async () => {
  const { find } = await large(props);
  assert.equal(find("[data-test=card-then]")!.textContent, "👍 ou 👎 passe à la capture suivante. Une zone vous laisse sur l'image.");
});

test("a feedback on the last config arrives on « Tout vu », which lists the configs; « Revoir » and « Revenir » go back", async () => {
  const { find, findAll, emitted } = await large(props);
  click(find("[data-test=card-seg-1]"));
  await Promise.resolve();
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  assert.match(where(find), /^config 3 sur 3 /);
  assert.equal(emitted.buffer!.length, 1);
  click(find("[data-test=card-progress-next]"));
  await Promise.resolve();
  assert.ok(find("[data-test=card-seen]") !== null);
  assert.match(where(find), /Tout vu/);
  assert.ok(find("[data-test=card-feedback]") === null && find("[data-test=card-shots]") === null, "the config's screen gives way to the summary");
  assert.equal(findAll("[data-test=card-seen] li").length, 3);
  assert.equal(find("[data-test=card-id]"), null, "no key is the one shown: the summary has its own title");
  assert.equal(find("[data-test=card-seg-end]")!.getAttribute("aria-current"), "step");
  assert.equal(find("[data-test=review-finish]"), null, "the send is in the summary");
  click(find("[data-test=card-seen-review-0]"));
  await Promise.resolve();
  assert.ok(find("[data-test=card-seen]") === null);
  assert.match(where(find), /^config 1 sur 3 /);
});

test("« Revenir » after a feedback goes back to the config it left; the line disappears with the next move", async () => {
  const { find } = await large(props);
  click(find("[data-test=card-mark-adjust]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-just]")!.textContent!, /À ajuster : Le board · mobile · dark ajouté à la revue\./);
  click(find("[data-test=card-back]"));
  await Promise.resolve();
  assert.match(where(find), /^config 1 sur 3 /);
  assert.ok(find("[data-test=card-just]") === null);
});

test("« Tout vu » counts the pending marks, and leaves the send to the region in its `send` slot", async () => {
  const pending = [{ artifact: 22, type: "screens", version: 1, text: "", mark: "conform" as const }];
  const { find } = await large({ ...props, pending });
  click(find("[data-test=card-seg-end]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-seen-row-0]")!.textContent!, /conforme\s*En attente/);
  assert.match(find("[data-test=card-seen]")!.textContent!, /Rien en attente/, "the region, with no buffer kept for the card");
});

test("← → walk the configs through the viewer's step, then « Tout vu », and stop there", async () => {
  const { find } = await large(props);
  press(find, "ArrowRight");
  press(find, "ArrowRight");
  await Promise.resolve();
  assert.match(where(find), /^config 3 sur 3 La page d'une carte/);
  press(find, "ArrowRight");
  press(find, "ArrowRight");
  await Promise.resolve();
  assert.match(where(find), /Tout vu/);
  assert.equal(find("[data-test=viewer-count]")!.textContent, "Tout vu");
  press(find, "ArrowLeft");
  await Promise.resolve();
  assert.match(where(find), /^config 3 sur 3 /);
  press(find, "ArrowLeft");
  press(find, "ArrowLeft");
  press(find, "ArrowLeft");
  await Promise.resolve();
  assert.match(where(find), /^config 1 sur 3 /, "and no further back than the first");
});

test("a key goes to its first config, a pill and a segment to theirs, ‹ back by one", async () => {
  const { find } = await large(props);
  click(find("[data-test=card-seg-2]"));
  await Promise.resolve();
  assert.match(where(find), /^config 3 sur 3 /);
  click(find("[data-test=card-progress-prev]"));
  await Promise.resolve();
  assert.match(where(find), /^config 2 sur 3 /);
  click(find("[data-test=card-seg-0]"));
  await Promise.resolve();
  assert.match(where(find), /^config 1 sur 3 /);
  click(find("[data-test=card-config-1]"));
  await Promise.resolve();
  assert.match(where(find), /^config 2 sur 3 /);
});

test("the bar marks the configs: the sent ones full, the waiting ones hatched, the one shown current", async () => {
  const shelf = structuredClone(CAPTURES);
  shelf.versions[0]!.proofs[0]!.mark = "conform";
  const pending = [{ artifact: 23, type: "screens", version: 1, text: "", mark: "adjust" as const }];
  const { find } = await large({ ...props, shelf, pending });
  assert.equal(find("[data-test=card-seg-0]")!.getAttribute("data-mark"), "conform");
  assert.equal(find("[data-test=card-seg-0]")!.getAttribute("data-pending"), null);
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("data-mark"), "adjust");
  assert.equal(find("[data-test=card-seg-1]")!.getAttribute("data-pending"), "true");
  assert.equal(find("[data-test=card-seg-0]")!.getAttribute("aria-current"), "step");
});

test("⇧→ and ⇧← jump from key to key, on its reference config, through Tout vu at the end", async () => {
  const { find } = await large(props);
  const shift = (key: string) => find("[data-test=card-captures]")!.dispatchEvent(new KeyboardEvent("keydown", { key, shiftKey: true, bubbles: true }));
  const pos = () => find("[data-test=card-progress-pos]")!.textContent;
  assert.equal(pos(), "config 1 sur 3");
  shift("ArrowRight");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(pos(), "config 3 sur 3", "the second key");
  shift("ArrowRight");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(pos(), "✓", "Tout vu");
  shift("ArrowLeft");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(pos(), "config 3 sur 3", "the last key");
});

test("above the image there is one identity line: the key and its configs, no key pills, no details", async () => {
  const { find, findAll } = await large(props);
  const id = find("[data-test=card-id]")!;
  assert.equal(findAll("[data-test=card-id]").length, 1);
  assert.equal(id.querySelector("[data-test=card-id-name]")!.getAttribute("title"), "1. Le board");
  assert.equal(id.querySelectorAll(".card-config").length, 2);
  assert.ok(id.querySelector("[data-test=card-expect]") !== null, "the expected sits on the same line");
  assert.equal(find(".card-key"), null);
  assert.equal(find("nav.card-captures__keys"), null);
  assert.equal(find("details"), null);
  assert.equal(find("[data-test=card-config-name]"), null);
});

test("the reference config comes first and a config's pill keeps its mark and its pending dot", async () => {
  const swapped = structuredClone(CAPTURES);
  const [first, second] = swapped.versions.at(-1)!.proofs;
  first!.reference = false;
  second!.reference = true;
  second!.mark = "conform";
  const pending = [{ artifact: 23, type: "screens", version: 1, text: "", mark: "adjust" as const }];
  const { find, findAll } = await large({ ...props, shelf: swapped, pending });
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-0", "the reference first, whatever its place");
  assert.match(findAll(".card-config")[0]!.getAttribute("aria-label")!, /^desktop · light \(référence\) : à ajuster, en attente d'envoi/);
  assert.equal(findAll(".card-config")[0]!.getAttribute("data-mark"), "adjust");
  assert.equal(findAll(".card-config")[0]!.hasAttribute("data-pending"), true);
  assert.equal(findAll(".card-config")[1]!.hasAttribute("data-pending"), false);
  assert.equal(findAll(".card-config")[1]!.getAttribute("title"), findAll(".card-config")[1]!.getAttribute("aria-label"));
  assert.ok(findAll(".card-config")[0]!.querySelector("[data-icon=i-lucide-monitor]") !== null, "a config reads as icons");
});

test("649:C6 +n lists only the configs set aside on this screen, each with its state, and opening one leaves the choice as it is", async () => {
  const shelf = structuredClone(CAPTURES);
  const board = shelf.versions[0]!.proofs.filter((p) => p.key === "board");
  shelf.versions[0]!.proofs.splice(2, 0, { ...board[1]!, config: "device=tablet,theme=dark", mark: "conform" as const });
  const { find, findAll } = await usual({ ...props, shelf });
  const bar = () => findAll("[data-test=card-id] .card-config:not([data-test=card-config-more-button])");
  assert.equal(bar().length, 1);
  assert.equal(find("[data-test=card-config-more-button]")!.textContent!.trim(), "+2");
  find("[data-test=card-config-more] [data-popover]")!.dispatchEvent(new MouseEvent("mouseenter"));
  await new Promise((r) => setTimeout(r, 0));
  const rest = findAll("[data-test=card-config-rest]");
  assert.match(rest[1]!.textContent!, /tablet · dark.*conforme/);
  click(rest[1]!);
  await Promise.resolve();
  assert.equal(find("[data-test=card-aside]")!.textContent, "Écartée");
  assert.equal(bar().length, 2, "the chosen one and the one open");
  assert.equal(find("[data-test=card-config-more-button]")!.textContent!.trim(), "+1");
  assert.match(find("[data-test=capture-choice]")!.getAttribute("aria-label")!, /mobile, dark ; 2 écartées/);
});

test("the expected folds on the line and a click unfolds it", async () => {
  const { find } = await large(props);
  const toggle = find("[data-test=card-expect-toggle]")!;
  assert.equal(toggle.getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=card-expect-full]"), null);
  click(toggle);
  await Promise.resolve();
  assert.match(find("[data-test=card-expect-full]")!.textContent!, /La colonne Activité tient sans déborder\./);
});

const stageOf = (find: (s: string) => Element | null, side: "before" | "after") => find(`[data-test=card-shot-${side}] [data-test=zone-layer]`) as HTMLElement;
const boxed = (layer: HTMLElement) => { layer.getBoundingClientRect = () => ({ left: 100, top: 50, width: 400, height: 200, right: 500, bottom: 250, x: 100, y: 50, toJSON: () => ({}) }) as DOMRect; layer.setPointerCapture = () => {}; return layer; };
const pointerAt = (el: Element, type: string, x: number, y: number, id = 1) => {
  const e = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y });
  Object.defineProperties(e, { pointerId: { value: id }, pointerType: { value: "mouse" } });
  el.dispatchEvent(e);
};
const drag = (layer: HTMLElement, from: [number, number], to: [number, number]) => { pointerAt(layer, "pointerdown", ...from); pointerAt(layer, "pointermove", ...to); pointerAt(layer, "pointerup", ...to); };
const zoneButton = (find: (s: string) => Element | null) => find("[data-test=card-zone]") as HTMLButtonElement;
const enter = (el: Element | null) => el!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));

test("in sweep the Zone button is disabled and says why", async () => {
  const { find, findAll } = await large(props);
  assert.equal(zoneButton(find).disabled, false);
  assert.equal(zoneButton(find).getAttribute("aria-pressed"), "false");
  click(button(findAll, "Balayage"));
  await Promise.resolve();
  assert.equal(zoneButton(find).disabled, true);
  assert.match(zoneButton(find).getAttribute("title") ?? "", /En côte à côte pour désigner une zone/);
  assert.match(find("[data-test=card-zone-why]")!.textContent!, /côte à côte/);
});

test("in zone mode a drag on the after image then Enter buffers a zone on the after artifact and the config shown does not change", async () => {
  const { find, findAll, emitted, set } = await large({ ...props, shelf: sentZone(CAPTURES) });
  click(zoneButton(find));
  await Promise.resolve();
  assert.equal(zoneButton(find).getAttribute("aria-pressed"), "true");
  assert.equal(stageOf(find, "after").getAttribute("data-active"), "true");
  drag(boxed(stageOf(find, "after")), [140, 70], [300, 150]);
  await Promise.resolve();
  assert.match(find("[data-test=zone-chip]")!.textContent!, /Zone 2 · après/, "one zone was already sent on this capture");
  assert.equal(emitted.buffer, undefined, "nothing is buffered before the note");
  const note = find("[data-test=zone-note]") as HTMLTextAreaElement;
  await type(note, " Le bouton déborde. ");
  enter(note);
  await Promise.resolve();
  assert.deepEqual(emitted.buffer![0]![0], { artifact: 22, type: "screens", version: 1, quote: "Le board · mobile · dark", side: "after", text: "Le bouton déborde.", zone: { x: 0.1, y: 0.1, w: 0.4, h: 0.4 } });
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-0", "the config shown is the same");
  assert.match(find("[data-test=card-zone-status]")!.textContent!, /Zone 2 ajoutée au tampon\. Vous restez sur cette capture\./);
  assert.equal(find("[data-test=zone-compose]"), null);
  await set({ pending: [emitted.buffer![0]![0]] });
  assert.equal(findAll("[data-test=zone-row]").length, 2);
});

test("a click on the before image lays a point on the before artifact", async () => {
  const { find, emitted } = await large(props);
  click(zoneButton(find));
  await Promise.resolve();
  const layer = boxed(stageOf(find, "before"));
  pointerAt(layer, "pointerdown", 300, 150);
  pointerAt(layer, "pointerup", 300, 150);
  await Promise.resolve();
  const note = find("[data-test=zone-note]") as HTMLTextAreaElement;
  await type(note, "Ici.");
  enter(note);
  await Promise.resolve();
  assert.deepEqual(emitted.buffer![0]![0], { artifact: 21, type: "screens", version: 1, quote: "Le board · mobile · dark", side: "before", text: "Ici.", zone: { x: 0.5, y: 0.5, w: 0, h: 0 } });
});

test("an empty note is not added and the field says to write first", async () => {
  const { find, emitted } = await large(props);
  click(zoneButton(find));
  await Promise.resolve();
  drag(boxed(stageOf(find, "after")), [140, 70], [300, 150]);
  await Promise.resolve();
  enter(find("[data-test=zone-note]"));
  await Promise.resolve();
  assert.equal(emitted.buffer, undefined);
  assert.match(find("[data-test=zone-empty]")!.textContent!, /Écrivez d'abord ce qui cloche ici/);
});

test("Escape drops a new zone", async () => {
  const { find, emitted } = await large(props);
  click(zoneButton(find));
  await Promise.resolve();
  drag(boxed(stageOf(find, "after")), [140, 70], [300, 150]);
  await Promise.resolve();
  await type(find("[data-test=zone-note]"), "Perdue.");
  find("[data-test=zone-compose]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await Promise.resolve();
  assert.equal(find("[data-test=zone-draft]"), null);
  assert.equal(emitted.buffer, undefined);
});

test("👍 after zones buffers the mark and leaves the zones", async () => {
  const zones = [{ artifact: 22, type: "screens", version: 1, text: "Zone une", zone: { x: 0.1, y: 0.1, w: 0.2, h: 0.2 } }];
  const { find, findAll, emitted } = await large({ ...props, pending: zones });
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  assert.deepEqual(emitted.buffer![0]![0], { artifact: 22, type: "screens", version: 1, quote: "Le board · mobile · dark", text: "", mark: "conform" });
  assert.equal(emitted.discard, undefined);
  assert.equal(findAll("[data-test=zone-row]").length, 0, "on to the next capture, which has no zone");
  click(find("[data-test=card-config-0]"));
  await Promise.resolve();
  assert.equal(findAll("[data-test=zone-row]").length, 1, "the zone is still there, and still pending");
});

test("a text alone no longer moves on", async () => {
  const { find } = await large(props);
  await type(find("[data-test=card-note]"), "Seul.");
  click(find("[data-test=card-buffer-add]"));
  await Promise.resolve();
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-0");
  assert.match(where(find), /^config 1 sur 3 /);
  assert.equal(find("[data-test=card-back]"), null, "nothing to go back to");
});

test("a pending zone is drawn dashed and a sent one neutral, each with its number, the sent ones first", async () => {
  const zones = [{ artifact: 22, type: "screens", version: 1, text: "Dans le tampon", zone: { x: 0.5, y: 0.5, w: 0.1, h: 0.1 } }];
  const { find, findAll } = await large({ ...props, pending: zones, shelf: sentZone(CAPTURES) });
  const drawn = findAll("[data-test=card-shot-after] [data-test=zone]");
  assert.deepEqual(drawn.map((z) => [z.getAttribute("data-state"), z.querySelector(".zone__n")!.textContent]), [["sent", "1"], ["pending", "2"]]);
  assert.equal(findAll("[data-test=card-shot-before] [data-test=zone]").length, 0);
  assert.deepEqual(findAll("[data-test=zone-row]").map((r) => r.getAttribute("data-state")), ["sent", "pending"]);
  assert.doesNotMatch(find("[data-test=card-comments]")!.textContent!, /Envoyée/, "a zone is in the list, not among the comments");
});

test("a click on a pending zone reopens its note; Enter amends it by its place in the buffer", async () => {
  const pending = [{ artifact: 20, type: "demo", version: 1, text: "ailleurs" }, { artifact: 22, type: "screens", version: 1, text: "Avant", zone: { x: 0.5, y: 0.5, w: 0.1, h: 0.1 } }];
  const { find, emitted } = await large({ ...props, pending });
  click(find("[data-test=card-shot-after] [data-test=zone]"));
  await Promise.resolve();
  const note = find("[data-test=zone-note]") as HTMLTextAreaElement;
  assert.equal(note.value, "Avant");
  await type(note, "Après.");
  enter(note);
  await Promise.resolve();
  assert.deepEqual(emitted.amend, [[1, "Après."]]);
  assert.equal(emitted.buffer, undefined);
});

test("the list's pencil and bin reach the buffer by its index", async () => {
  const pending = [{ artifact: 20, type: "demo", version: 1, text: "ailleurs" }, { artifact: 22, type: "screens", version: 1, text: "Z", zone: { x: 0.5, y: 0.5, w: 0.1, h: 0.1 } }];
  const { find, emitted } = await large({ ...props, pending });
  click(find("[data-test=zone-discard]"));
  assert.deepEqual(emitted.discard, [[1]]);
});

test("leaving a capture puts a written draft in the buffer and drops an empty one", async () => {
  const { find, emitted } = await large(props);
  click(zoneButton(find));
  await Promise.resolve();
  drag(boxed(stageOf(find, "after")), [140, 70], [300, 150]);
  await Promise.resolve();
  await type(find("[data-test=zone-note]"), "Écrite.");
  click(find("[data-test=card-config-1]"));
  await Promise.resolve();
  assert.equal(emitted.buffer!.length, 1);
  assert.equal((emitted.buffer![0]![0] as { text: string }).text, "Écrite.");
  assert.equal(find("[data-test=zone-draft]"), null);
  drag(boxed(stageOf(find, "after")), [140, 70], [300, 150]);
  await Promise.resolve();
  click(find("[data-test=card-config-0]"));
  await Promise.resolve();
  assert.equal(emitted.buffer!.length, 1, "an empty draft is dropped");
});

test("leaving zone mode with a written draft buffers it", async () => {
  const { find, emitted } = await large(props);
  click(zoneButton(find));
  await Promise.resolve();
  drag(boxed(stageOf(find, "after")), [140, 70], [300, 150]);
  await Promise.resolve();
  await type(find("[data-test=zone-note]"), "Écrite.");
  click(zoneButton(find));
  await Promise.resolve();
  assert.equal(emitted.buffer!.length, 1);
  assert.equal(stageOf(find, "after").getAttribute("data-active"), null);
});

test("the mode is a model: bound, it follows the page; a side with no image takes no zone", async () => {
  const { find, emitted, set } = await large({ ...props, zoning: true });
  assert.equal(zoneButton(find).getAttribute("aria-pressed"), "true");
  click(zoneButton(find));
  assert.deepEqual(emitted["update:zoning"], [[false]]);
  await set({ zoning: false });
  click(find("[data-test=card-config-1]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-shot-before] [data-test=zone-layer]"), null);
  assert.ok(find("[data-test=card-shot-after] [data-test=zone-layer]") !== null);
});

test("between commits each pane carries the zones of its own artifact", async () => {
  const { find, findAll, emitted } = await large({ ...props, shelf: CAPTURES_AT_COMMITS });
  click(button(findAll, "Entre commits"));
  await Promise.resolve();
  click(zoneButton(find));
  await Promise.resolve();
  drag(boxed(stageOf(find, "before")), [140, 70], [300, 150]);
  await Promise.resolve();
  const note = find("[data-test=zone-note]") as HTMLTextAreaElement;
  await type(note, "Avant le correctif.");
  enter(note);
  await Promise.resolve();
  const item = emitted.buffer![0]![0] as { artifact: number; version: number };
  assert.deepEqual([item.artifact, item.version], [22, 1], "the older version's own artifact");
});

/** The capture's first key has a zone already sent on its after side (comment 5, at 34–54 % × 10–30 %). */
function sentZone(shelf: CardShelf): CardShelf {
  const v = shelf.versions[0]!;
  const proofs = v.proofs.map((p, i) => (i === 0 ? { ...p, after: { ...p.after!, comments: [...p.after!.comments, { id: 5, text: "Envoyée", at: "2026-11-10T10:00:00Z", actor: "director", actor_name: "director", mark: null, zone: { x: 0.34, y: 0.1, w: 0.2, h: 0.2 }, line: 0, end_line: 0, anchor: "" }] } } : p));
  return { ...shelf, versions: [{ ...v, proofs }] } as CardShelf;
}

test("a click on a thumbnail goes to its capture, side by side, zoomed on it, and buffers nothing", async () => {
  const pending = [{ artifact: 23, type: "screens", version: 1, quote: "Le board · desktop · light", side: "after", text: "Ici.", zone: { x: 0.4, y: 0.4, w: 0.2, h: 0.2 } }];
  const { find, findAll, emitted } = await large({ ...props, pending });
  click(button(findAll, "Balayage"));
  for (let i = 0; i < 3; i++) { click(find("[data-test=card-progress-next]")); await Promise.resolve(); }
  click(find("[data-test=card-seen-zone] [data-test=zone-thumb]"));
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(find("[data-test=card-seen]"), null);
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1");
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mode"), "side");
  assert.equal(findAll(".segmented button[aria-checked=true], .segmented button[aria-pressed=true]").some((b) => b.textContent === "Balayage"), false);
  assert.equal(find("[data-test=card-captures]")!.getAttribute("data-zoom"), "300");
  assert.equal(find("[data-test=card-shot-after] [data-test=zone]")!.getAttribute("data-flash"), "true");
  assert.equal(emitted.buffer, undefined);
  assert.equal(emitted.discard, undefined);
  assert.equal(emitted.amend, undefined);
});

test("a thumbnail in the list of a capture zooms on its zone without leaving the capture", async () => {
  const pending = [{ artifact: 22, type: "screens", version: 1, quote: "q", side: "after", text: "Ici.", zone: { x: 0.5, y: 0.5, w: 0.4, h: 0.2 } }];
  const { find } = await large({ ...props, pending });
  click(find("[data-test=zone-row] [data-test=zone-thumb]"));
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-0");
  assert.equal(find("[data-test=card-captures]")!.getAttribute("data-zoom"), "150");
});

test("309:C2 opens the walk at the step its address names", async () => {
  const hash = location.hash;
  location.hash = "#shot=1:board:device%3Ddesktop%2Ctheme%3Dlight";
  const { find, unmount } = await large(props);
  location.hash = hash;
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1");
  unmount();
});

test("309:C2 an address that names the second version opens that one, on its key", async () => {
  const hash = location.hash;
  location.hash = "#shot=1:card:";
  const { find, unmount } = await large({ ...props, shelf: CAPTURES_AT_COMMITS });
  location.hash = hash;
  assert.match(find("[data-test=card-expect]")!.textContent!, /Le bandeau|La page/);
  assert.match(find("[data-test=card-captures]")!.textContent!, /Version 1/);
  unmount();
});

test("507:C1 clips: two videos side by side and no image", async () => {
  const { find, findAll } = await large({ shelf: CAPTURES_CLIPS, card: 16 });
  assert.equal(findAll("[data-test=card-shots] video").length, 2);
  assert.equal(findAll("[data-test=card-shots] img").length, 0);
  assert.equal(find("[data-test=card-shot-before] video")!.getAttribute("src"), "/api/cards/16/artifacts/21");
  assert.match(find("[data-test=card-shot-after] video")!.getAttribute("aria-label")!, /Le board/);
});

test("507:C3 clips: the curtain and the zone are unavailable and say why, with no zone layer over a video", async () => {
  const { find, findAll } = await large({ shelf: CAPTURES_CLIPS, card: 16 });
  const sweep = button(findAll, "Balayage") as HTMLButtonElement;
  assert.equal(sweep.disabled, true);
  assert.match(sweep.title, /vidéo/);
  const zone = find("[data-test=card-zone]") as HTMLButtonElement;
  assert.equal(zone.disabled, true);
  assert.match(zone.title, /vidéo/);
  assert.match(find("[data-test=card-clip-why]")!.textContent!, /Balayage et Zone : indisponibles sur une vidéo/);
  assert.equal(findAll("[data-test=zone-layer]").length, 0);
});

test("507:C6 a GIF keeps the image: the curtain and the zone stay offered", async () => {
  const gif = structuredClone(CAPTURES) as CardShelf;
  for (const p of gif.versions[0]!.proofs) for (const s of [p.before, p.after]) if (s) s.name = "a.gif";
  const { find, findAll } = await large({ shelf: gif, card: 16 });
  assert.equal(findAll("[data-test=card-shots] video").length, 0);
  assert.equal((find("[data-test=card-zone]") as HTMLButtonElement).disabled, false);
  assert.equal(find("[data-test=card-clip-why]"), null);
});

test("507:C3 clips: a mark waits and goes on to the next config, and « Tout vu » is reached", async () => {
  const { find, emitted } = await large({ shelf: CAPTURES_CLIPS, card: 16 });
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1");
  click(find("[data-test=card-mark-adjust]"));
  await Promise.resolve();
  click(find("[data-test=viewer-next]"));
  await Promise.resolve();
  assert.ok(find("[data-test=card-seen]"), "« Tout vu » is reached");
  assert.equal(emitted.buffer?.length, 2);
  assert.deepEqual(emitted.buffer!.map((a) => (a[0] as { mark: string }).mark), ["conform", "adjust"]);
});

/** Gives the clips on screen a length and a stub player, as a browser would once their metadata is read. */
const playable = (els: Element[], durations: number[]) => {
  const log: string[] = [];
  els.forEach((el, i) => {
    const v = el as HTMLVideoElement;
    Object.defineProperties(v, { duration: { value: durations[i], configurable: true }, paused: { value: true, writable: true, configurable: true }, currentTime: { value: 0, writable: true, configurable: true } });
    v.play = () => { log.push(`play${i}`); return Promise.resolve(); };
    v.pause = () => { log.push(`pause${i}`); };
    v.dispatchEvent(new Event("loadedmetadata"));
  });
  return log;
};
const clipsAtCommits = () => {
  const s = structuredClone(CAPTURES_AT_COMMITS) as CardShelf;
  for (const v of s.versions) for (const p of v.proofs) for (const x of [p.before, p.after]) if (x) x.name = x.name.replace(/\.png$/, ".webm");
  return s;
};

test("507:C2 clips: one bar for both sides, no native controls, and its button plays them together", async () => {
  const { find, findAll } = await large({ shelf: CAPTURES_CLIPS, card: 16 });
  assert.equal(findAll("[data-test=card-clip-bar]").length, 1);
  assert.equal(findAll("[data-test=card-shots] video[controls]").length, 0);
  assert.match(find("[data-test=card-clip-bar]")!.textContent!, /Lecture liée des deux côtés/);
  const log = playable(findAll("[data-test=card-shots] video"), [20, 10]);
  click(find("[data-test=card-clip-toggle]"));
  await Promise.resolve();
  assert.deepEqual(log, ["play0", "play1"]);
});

test("507:C2 clips: the bar is there between commits too, and not on images", async () => {
  const { find, findAll } = await large({ shelf: clipsAtCommits(), card: 16 });
  click(button(findAll, "Entre commits"));
  await Promise.resolve();
  assert.equal(findAll("[data-test=card-shots] video").length, 2);
  assert.equal(findAll("[data-test=card-clip-bar]").length, 1);
  const images = await large({ shelf: CAPTURES, card: 16 });
  assert.equal(images.find("[data-test=card-clip-bar]"), null);
  assert.ok(find("[data-test=card-note]"));
});

test("507:C3 clips: the note starts from the instant shown, and a seed alone is no text", async () => {
  const { find, findAll, emitted } = await large({ shelf: CAPTURES_CLIPS, card: 16 });
  const videos = findAll("[data-test=card-shots] video");
  playable(videos, [20, 10]);
  (videos[0] as HTMLVideoElement).currentTime = 12;
  videos[0]!.dispatchEvent(new Event("timeupdate"));
  await Promise.resolve();
  assert.match((find("[data-test=card-note]") as HTMLTextAreaElement).value, /^à 0:12 : $/i);
  assert.equal(find("[data-test=card-buffer-add]"), null, "the seed alone is not a text");
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  assert.equal((emitted.buffer![0]![0] as { text: string }).text, "", "a mark alone goes without the seed");
});

test("507:C3 clips: writing pauses the playback", async () => {
  const { find, findAll } = await large({ shelf: CAPTURES_CLIPS, card: 16 });
  const log = playable(findAll("[data-test=card-shots] video"), [20, 10]);
  click(find("[data-test=card-clip-toggle]"));
  await Promise.resolve();
  log.length = 0;
  await type(find("[data-test=card-note]"), "Le fond saute");
  assert.deepEqual(log, ["pause0", "pause1"]);
});

test("542:C2 the Zone button draws a key only when the console gives one and Zone can be used", async () => {
  const kbds = (m: { find: (s: string) => Element | null }) => m.find("[data-test=card-zone] kbd")?.textContent ?? null;
  const bare = await large(props);
  assert.equal(kbds(bare), null, "mounted as on the card's tab today: no key");
  const keyed = await large({ ...props, zoneKbds: ["X"] });
  assert.equal(kbds(keyed), "X");
  click(button(keyed.findAll, "Balayage"));
  await Promise.resolve();
  assert.equal(kbds(await Promise.resolve(keyed)), null, "swept: the button is off, no key");
});

test("542 zoneable follows the sweep", async () => {
  const m = await large(props);
  assert.deepEqual(m.emitted.zoneable?.at(-1), [true], "off on the sheet, on in large");
  click(button(m.findAll, "Balayage"));
  await Promise.resolve();
  assert.deepEqual(m.emitted.zoneable?.at(-1), [false]);
});

const judged = (green: boolean) => ({ ...props, shelf: { ...CAPTURES, versions: [{ ...CAPTURES.versions[0]!, n: 2, decision: { id: 9, decision: "validation", option: green ? "ok" : "fix", text: "Validation : Validé", green, note: "", at: "2026-12-08T09:00:00Z", actor: "director:ines", actor_name: "Inès Haddad" } }] } });

test("a version that has its verdict says it at its head, by whom and when, in both languages (UX 45)", async () => {
  const said = async (green: boolean) => (await mount(Captures, judged(green))).find("[data-test=card-captures-verdict]")!.textContent!.trim();
  assert.equal(await said(true), "v2 · Validée par Inès Haddad le 08/12");
  assert.equal(await said(false), "v2 · Refusée par Inès Haddad le 08/12");
  await inLanguage("en", async () => { assert.equal(await said(true), "v2 · Approved by Inès Haddad on Dec 8"); });
  assert.equal((await mount(Captures, props)).find("[data-test=card-captures-verdict]"), null, "none, no line");
});

test("on a card that is over the captures are read: no mark, no field, no zone, no tally of what is left to say (UX 45)", async () => {
  const sheet = await mount(Captures, { ...judged(true), closed: true });
  for (const t of ["card-progress", "review-finish", "card-tally"]) assert.equal(sheet.find(`[data-test=${t}]`), null, `${t} on the sheet`);
  const { find } = await large({ ...judged(true), closed: true });
  for (const t of ["card-acts", "card-note", "card-zone", "card-tally", "review-finish"]) assert.equal(find(`[data-test=${t}]`), null, t);
  assert.ok(find("[data-test=card-progress-next]"), "one still walks them");
});

test("649:C2 a value checked changes together the position, the segments and the count", async () => {
  const { find, findAll } = await usual(props);
  const tally = () => find("[data-test=card-tally]")!.textContent!.replace(/\s+/g, " ");
  assert.equal(find("[data-test=card-progress-pos]")!.textContent, "config 1 sur 2");
  assert.equal(find("[data-test=viewer-count]")!.textContent, "capture 1 sur 2");
  assert.equal(findAll("[data-test=card-progress] .card-seg").length, 3);
  assert.match(tally(), /2 sans avis/);
  click(find("[data-test=capture-choice-device-desktop]"));
  await Promise.resolve();
  click(find("[data-test=capture-choice-theme-light]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-progress-pos]")!.textContent, "config 1 sur 3");
  assert.equal(find("[data-test=viewer-count]")!.textContent, "capture 1 sur 2");
  assert.equal(findAll("[data-test=card-progress] .card-seg").length, 4);
  assert.match(tally(), /3 sans avis/);
});

test("649:C5 a mark and a zone on a config set aside are counted on the button, named at the end of the walk, and sent with the rest", async () => {
  const pending = [
    { artifact: 23, type: "screens", version: 1, text: "", mark: "adjust" as const },
    { artifact: 23, type: "screens", version: 1, quote: "Le board · desktop · light", side: "after" as const, text: "Ici.", zone: { x: 0.4, y: 0.4, w: 0.2, h: 0.2 } },
  ];
  const { find, findAll } = await usual({ ...props, pending });
  assert.match(find("[data-test=capture-choice]")!.textContent!, /1 écartée, 1 avec avis/);
  assert.match(find("[data-test=card-tally]")!.textContent!, /1 en attente d'envoi/);
  click(find("[data-test=card-seg-end]"));
  await Promise.resolve();
  const seen = () => find("[data-test=card-seen]")!.textContent!.replace(/\s+/g, " ");
  assert.match(seen(), /Choix vu · 2 configs/);
  assert.match(seen(), /Le board · desktop · light, écartée : partira avec la revue\./);
  assert.match(seen(), /zone en attente/);
  assert.equal(findAll("[data-test=card-seen-zone]").length, 1);
  click(find("[data-test=card-seen-noted-review]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-aside]")!.textContent, "Écartée");
  assert.equal(find("[data-test=card-progress-pos]")!.textContent, "config – sur 2");
});

test("649:C6 an address of a config set aside opens it, marked, without changing the choice; → goes on to the next chosen one", async () => {
  const hash = location.hash;
  location.hash = "#shot=1:board:device%3Ddesktop%2Ctheme%3Dlight";
  const { find, findAll, unmount } = await mount(Captures, props);
  location.hash = hash;
  assert.equal(find("[data-test=card-aside]")!.textContent, "Écartée");
  assert.equal(find("[data-test=viewer-count]")!.textContent, "capture 1 sur 2");
  assert.match(find("[data-test=capture-choice]")!.textContent!, /1 écartée/);
  assert.equal(findAll("[data-test=card-progress] .card-seg").length, 3, "it has no segment");
  press(find, "ArrowRight");
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /Le bandeau de verdict/);
  assert.equal(find("[data-test=card-aside]"), null);
  assert.equal(find("[data-test=card-progress-pos]")!.textContent, "config 2 sur 2");
  unmount();
});

test("649 « Revenir » reopens the config left, even one set aside", async () => {
  const hash = location.hash;
  location.hash = "#shot=1:board:device%3Ddesktop%2Ctheme%3Dlight";
  const { find, unmount } = await mount(Captures, props);
  location.hash = hash;
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  click(find("[data-test=card-back]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-aside]")!.textContent, "Écartée");
  unmount();
});

const key = (el: Element | null, k: string) => el!.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));
const flush = () => new Promise((r) => setTimeout(r, 0));
const tiles = (findAll: (s: string) => Element[]) => findAll("[data-test=capture-tile]");

test("649:C8 two captures or more open on the sheet, a single one in large", async () => {
  const many = await mount(Captures, props);
  assert.ok(many.find("[data-test=capture-sheet]"));
  assert.equal(many.find("[data-test=card-shots]"), null);
  assert.equal(many.find("[data-test=viewer-next]"), null);
  assert.equal(many.find("[data-test=viewer-zoom-in]"), null, "no zoom on the sheet");
  assert.equal(many.find("[data-test=card-zone]"), null);
  const one = await mount(Captures, { ...props, shelf: { ...CAPTURES, versions: [{ ...CAPTURES.versions[0]!, proofs: [CAPTURES.versions[0]!.proofs[0]!] }] } });
  assert.equal(one.find("[data-test=capture-sheet]"), null);
  assert.ok(one.find("[data-test=card-shots]"));
  assert.equal(one.find("[data-test=capture-back]"), null);
});

test("649:C9 a tile opens in large; Escape or « Planche » comes back, the last one seen ringed and focused", async () => {
  const { find, findAll } = await mount(Captures, props);
  click(tiles(findAll)[1]!);
  await flush();
  assert.ok(find("[data-test=card-shots]"));
  assert.equal(find("[data-test=capture-sheet]"), null);
  key(find("[data-test=card-captures]"), "Escape");
  await flush();
  assert.ok(find("[data-test=capture-sheet]"));
  assert.equal(tiles(findAll)[1]!.getAttribute("aria-current"), "true");
  assert.equal(document.activeElement, tiles(findAll)[1]);
  click(tiles(findAll)[0]!);
  await flush();
  click(find("[data-test=capture-back]"));
  await flush();
  assert.equal(tiles(findAll)[0]!.getAttribute("aria-current"), "true");
});

test("649:C9 Escape leaves a field and the choice alone, then the large view, then the full screen", async () => {
  const { find, findAll } = await mount(Captures, props);
  click(tiles(findAll)[0]!);
  await flush();
  key(find("textarea"), "Escape");
  await flush();
  assert.ok(find("[data-test=card-shots]"), "a field keeps its Escape");
  click(find("[data-test=viewer-full]"));
  key(find("[data-test=card-captures]"), "Escape");
  await flush();
  assert.ok(find("[data-test=capture-sheet]"));
  assert.ok(find("[data-test=card-captures][data-full]"));
  key(find("[data-test=card-captures]"), "Escape");
  await flush();
  assert.equal(find("[data-test=card-captures][data-full]"), null);
});

test("on the sheet ← → move the focus from tile to tile, the sheet stays", async () => {
  const { find, findAll } = await mount(Captures, props);
  key(find("[data-test=card-captures]"), "ArrowRight");
  assert.equal(document.activeElement, tiles(findAll)[0]);
  key(tiles(findAll)[0]!, "ArrowRight");
  assert.equal(document.activeElement, tiles(findAll)[1]);
  key(tiles(findAll)[1]!, "ArrowLeft");
  assert.equal(document.activeElement, tiles(findAll)[0]);
  assert.ok(find("[data-test=capture-sheet]"));
});

test("the sheet keeps the count and the send, not the walk's navigation", async () => {
  const { find } = await mount(Captures, props);
  assert.ok(find("[data-test=card-tally]"));
  assert.ok(find("[data-test=review-finish]"));
  assert.equal(find("[data-test=card-progress-pos]"), null);
  assert.equal(find("[data-test=card-seg-0]"), null);
});

test("649:C11 a choice with no capture shows the empty sheet, and « Tout montrer » brings them back", async () => {
  const board = { ...CAPTURES.versions[0]!, proofs: CAPTURES.versions[0]!.proofs.filter((p) => p.key === "board") };
  const { find, emitted } = await mount(Captures, { ...props, shelf: { ...CAPTURES, versions: [board] }, choice: { device: ["mobile"], theme: ["light"] } });
  assert.match(find("[data-test=capture-sheet]")!.textContent!, /Aucune capture dans ce choix/);
  click(find("[data-test=capture-sheet-all]"));
  await flush();
  assert.ok(emitted["update:choice"]);
});

test("649:C5 with captures set aside the head ends on « Choix vu », not « Tout vu »", async () => {
  const { find } = await usual(props);
  click(find("[data-test=card-seg-end]"));
  await flush();
  assert.equal(find("[data-test=viewer-count]")!.textContent, "Choix vu");
});

test("649:C5 « Tout montrer » at the end of the walk leaves it, on the first capture it brings back", async () => {
  for (const from of ["[data-test=card-seen] [data-test=card-seen-all]", "[data-test=capture-choice-all]"]) {
    const { find } = await usual(props);
    click(find("[data-test=card-seg-end]"));
    await flush();
    click(find(from));
    await flush();
    assert.ok(!find("[data-test=card-seen]"), from);
    assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1", "the one that was set aside");
  }
});

test("649:C10 a mark that waits with a text shows its 💬 on the tile, a zone on the before side too", async () => {
  const shelf = structuredClone(CAPTURES);
  for (const p of shelf.versions[0]!.proofs) for (const x of [p.before, p.after]) if (x) x.comments = [];
  const marked = { artifact: 22, type: "screens", version: 1, text: "Trop sombre.", mark: "adjust" as const };
  const zoned = { artifact: 21, type: "screens", version: 1, side: "before" as const, text: "Ici.", zone: { x: 0.4, y: 0.4, w: 0.2, h: 0.2 } };
  for (const pending of [[marked], [zoned]]) {
    const { find } = await mount(Captures, { ...props, shelf, pending });
    assert.ok(find("[data-test=capture-tile] [data-icon=i-lucide-message-square-text]"), pending[0]!.text);
  }
});

test("a sheet the choice empties keeps the send", async () => {
  const board = { ...CAPTURES.versions[0]!, proofs: CAPTURES.versions[0]!.proofs.filter((p) => p.key === "board") };
  const { find } = await mount(Captures, { ...props, shelf: { ...CAPTURES, versions: [board] }, choice: { device: ["mobile"], theme: ["light"] } });
  assert.ok(find("[data-test=review-finish]"));
});
