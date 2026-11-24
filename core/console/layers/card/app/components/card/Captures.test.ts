import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CAPTURES, CAPTURES_AT_COMMITS } from "../../../test/fixtures.ts";
import Captures from "./Captures.vue";

const props = { shelf: CAPTURES, card: 16, count: 2, to: "", busy: false, failure: "" };
const click = (el: Element | null) => (el as HTMLButtonElement).click();

test("the first key is open with what to expect, its configs, its two sides under their refs, and what is paired", async () => {
  const { find, findAll } = await mount(Captures, props);
  assert.match(find("[data-test=card-expect]")!.textContent!, /À attendre : La colonne Activité tient sans déborder\./);
  assert.deepEqual(findAll(".card-key").map((k) => k.textContent!.replace(/\s+/g, " ").trim()), ["Le board 1/2", "La page d'une carte 0/1"]);
  assert.deepEqual(findAll(".card-config").map((c) => c.textContent), ["mobile · dark", "desktop · light"]);
  assert.match(find("[data-test=card-band-before]")!.textContent!, /Avant\s*v5/);
  assert.match(find("[data-test=card-band-after]")!.textContent!, /Après\s*card-8/);
  assert.equal(find("[data-test=card-shot-before] img")!.getAttribute("src"), "/api/cards/16/artifacts/21");
  assert.equal(find("[data-test=card-shot-before]")!.getAttribute("data-side"), "before");
});

test("a key, a config and the arrows change what is shown; a missing side says so", async () => {
  const { find, findAll } = await mount(Captures, props);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  assert.equal(find("[data-test=card-shot-before]")!.getAttribute("data-missing"), "true");
  assert.match(find("[data-test=card-band-before]")!.textContent!, /manque/);
  assert.match(find("[data-test=card-shot-before]")!.textContent!, /pas encore déposée/);
  click(find("[data-test=card-key-card]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /Le bandeau de verdict/);
  click(find("[data-test=viewer-next]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /La colonne Activité/);
  find("[data-test=card-captures]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
  await Promise.resolve();
  assert.match(find("[data-test=card-expect]")!.textContent!, /Le bandeau de verdict/);
});

test("the bar offers three modes and no superposition", async () => {
  const { find, findAll } = await mount(Captures, props);
  assert.ok(button(findAll, "Superposition") === null);
  assert.ok(button(findAll, "Avant") === null);
  assert.ok(find(".card-overlay") === null);
  assert.ok(find("[data-mix]") === null);
  assert.doesNotMatch(find("[data-test=card-captures]")!.outerHTML, /card-overlay|data-mix/);
});

test("zoom steps in and out with the buttons and the keys, and goes back to 100 %", async () => {
  const { find } = await mount(Captures, props);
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
const lead = (find: (s: string) => Element | null) => find("[data-test=review-finish-pop] .card-review-pop__lead")!.textContent;

test("a config is marked 👍 or 👎 or commented, each put in the buffer in one click, one item each, and the footer sends the buffer", async () => {
  const { find, findAll, emitted, set } = await mount(Captures, { ...props, count: 0, to: "Vivaldi" });
  assert.equal(sendButton(find).disabled, true);
  assert.equal((find("[data-test=card-buffer-add]") as HTMLButtonElement).disabled, true, "the text alone needs a text");
  assert.equal(find("[data-test=card-validate]"), null, "no switch any more");
  click(find("[data-test=card-mark-conform]"));   // a mark with no text goes at once
  await Promise.resolve();
  assert.deepEqual(emitted.buffer![0]![0], { artifact: 22, type: "screens", version: 1, quote: "Le board · mobile · dark", text: "", mark: "conform" });
  await type(find("[data-test=card-note]"), " Trop sombre. ");
  assert.equal((find("[data-test=card-buffer-add]") as HTMLButtonElement).disabled, false);
  click(find("[data-test=card-mark-adjust]"));   // a mark with its text
  await Promise.resolve();
  assert.deepEqual(emitted.buffer![1]![0], { artifact: 22, type: "screens", version: 1, quote: "Le board · mobile · dark", text: "Trop sombre.", mark: "adjust" });
  assert.equal((find("[data-test=card-note]") as HTMLTextAreaElement).value, "", "the draft is emptied");
  assert.equal((find("[data-test=card-buffer-add]") as HTMLButtonElement).disabled, true);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  await type(find("[data-test=card-note]"), "Le bandeau manque.");
  click(find("[data-test=card-buffer-add]"));   // the text alone: no mark
  assert.deepEqual(emitted.buffer![2]![0], { artifact: 23, type: "screens", version: 1, quote: "Le board · desktop · light", text: "Le bandeau manque." });
  await set({ count: 3 });
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));   // « Envoyer la revue », in the popover
  assert.deepEqual(emitted.send, [[""]]);
});

test("the three buttons sit on one row under the field, 👍 in success tone, 👎 in warning tone, the field above them", async () => {
  const { find, findAll } = await mount(Captures, props);
  const acts = find("[data-test=card-acts]")!;
  assert.deepEqual([...acts.querySelectorAll("button")].map((b) => b.getAttribute("data-test")), ["card-mark-conform", "card-mark-adjust", "card-buffer-add"]);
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
  const { find, emitted } = await mount(Captures, props);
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
  const { find, findAll } = await mount(Captures, { ...props, pending: waiting });
  const line = find("[data-test=card-waiting]")!;
  assert.match(line.textContent!, /En attente/);
  assert.match(line.textContent!, /à ajuster · Trop sombre\./);
  assert.doesNotMatch(line.textContent!, /Autre type|conforme/);
  assert.equal(findAll(".card-config")[0]!.hasAttribute("data-pending"), true);
  assert.equal(findAll(".card-config")[1]!.hasAttribute("data-pending"), true, "the other config has its own waiting item");
  assert.equal(find("[data-test=card-key-card]")!.querySelector("[data-pending]"), null);
  const none = await mount(Captures, props);
  assert.equal(none.find("[data-test=card-waiting]"), null);
  assert.equal(none.findAll(".card-config")[0]!.hasAttribute("data-pending"), false);
});

test("what was sent is shown, not editable: the mark on the pill and a line, the history with the replaced marks struck, the comments of both sides", async () => {
  const shelf = structuredClone(CAPTURES);
  const v = shelf.versions[0]!;
  v.conform = 0;
  v.adjust = 1;
  v.proofs[0]!.mark = "adjust";
  v.proofs[0]!.before!.comments = [{ id: 1, text: "Vu.", mark: "conform", at: "2026-11-09T09:00:00Z", actor: "director", actor_name: "director", line: 0, end_line: 0, anchor: "" }];
  v.proofs[0]!.after!.comments = [
    { id: 2, text: "Le bandeau déborde.", mark: "adjust", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", line: 0, end_line: 0, anchor: "" },
    { id: 3, text: "Sans avis.", mark: null, at: "2026-11-09T10:30:00Z", actor: "director", actor_name: "director", line: 0, end_line: 0, anchor: "" },
  ];
  const { find, findAll } = await mount(Captures, { ...props, shelf });
  assert.match(find("[data-test=card-marked]")!.textContent!, /Marquée à ajuster à ce commit/);
  assert.equal(find("[data-test=card-marked]")!.getAttribute("data-mark"), "adjust");
  assert.equal(find("[data-test=card-config-0]")!.getAttribute("data-mark"), "adjust");
  assert.equal(find("[data-test=card-config-0] [data-icon]")!.getAttribute("data-icon"), "i-lucide-thumbs-down");
  assert.equal(find("[data-test=card-config-1]")!.hasAttribute("data-mark"), false);
  const notes = findAll("[data-test=card-comments] .card-line__note");
  assert.match(notes[0]!.textContent!, /director · .* — .*conforme · Vu\./);
  assert.match(notes[1]!.textContent!, /à ajuster · Le bandeau déborde\./);
  assert.match(notes[2]!.textContent!, /— Sans avis\./);
  assert.deepEqual(notes.map((n) => n.hasAttribute("data-superseded")), [true, false, false], "only the older mark is replaced; a comment with no mark replaces nothing");
  assert.ok(find("[data-test=card-comments] textarea") === null);
});

test("with no mark on the config, no « Marquée » line", async () => {
  const { find } = await mount(Captures, props);
  assert.equal(find("[data-test=card-marked]"), null);
});

test("the foot counts the configs of the version from its counters, then the pending comments", async () => {
  const shelf = structuredClone(CAPTURES);
  shelf.versions[0]!.conform = 1;
  shelf.versions[0]!.adjust = 1;
  const { find } = await mount(Captures, { ...props, shelf });
  assert.equal(find("[data-test=card-tally]")!.textContent, "1 conforme · 1 à ajuster · 1 sans avis");
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /^2 commentaires en attente/);
  const more = await mount(Captures, { ...props, shelf: { ...shelf, versions: [{ ...shelf.versions[0]!, conform: 2, adjust: 0 }] } });
  assert.equal(more.find("[data-test=card-tally]")!.textContent, "2 conformes · 0 à ajuster · 1 sans avis");
  assert.doesNotMatch(find("[data-test=card-acts]")!.textContent! + find("[data-test=card-queue] [data-test=card-tally]")!.textContent!, /valid|verdict/i);
});

test("the footer counts the buffer and names whom it sends to; empty, it cannot send", async () => {
  const { find, set } = await mount(Captures, { ...props, count: 3, to: "Vivaldi" });
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /^3\b/);
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "3");
  assert.equal(lead(find), "3 commentaires en attente, envoyés ensemble à Vivaldi.");
  assert.equal(sendButton(find).disabled, false);
  await set({ to: "" });
  assert.equal(lead(find), "3 commentaires en attente, envoyés ensemble.");
  await set({ count: 0 });
  assert.equal(sendButton(find).disabled, true);
});


test("with no capture deposited it says so, and a refusal is shown", async () => {
  const { find } = await mount(Captures, { ...props, shelf: { ...CAPTURES, versions: [] }, failure: "pas de capture" });
  assert.match(find("[data-test=card-captures]")!.textContent!, /Aucune capture n.est encore déposée/);
  const withPlan = await mount(Captures, { ...props, failure: "pas de capture" });
  assert.match(withPlan.find("[data-test=card-captures]")!.textContent!, /pas de capture/);
});

const two = { ...props, shelf: CAPTURES_AT_COMMITS };
const button = (findAll: (s: string) => Element[], label: string) => findAll(".segmented button").find((b) => b.textContent === label) ?? null;

test("the frame leaves the focus where it was on opening (the line of the frieze that was clicked), and counts the keys it steps through", async () => {
  const before = document.createElement("button");
  document.body.append(before);
  before.focus();
  const { find } = await mount(Captures, props);
  assert.ok(document.activeElement === before, "the focus stays on the line clicked");
  assert.ok(document.activeElement !== find("[data-test=card-captures]"));
  before.remove();
  assert.equal(find("[data-test=viewer-count]")!.textContent, "1 / 2");
  click(find("[data-test=viewer-next]"));
  await Promise.resolve();
  assert.equal(find("[data-test=viewer-count]")!.textContent, "2 / 2");
});

test("a commit declared with no date is said without one", async () => {
  const undated = { ...CAPTURES_AT_COMMITS, versions: CAPTURES_AT_COMMITS.versions.map((v) => ({ ...v, commit_at: "" })) };
  const { findAll } = await mount(Captures, { ...props, shelf: undated });
  assert.deepEqual(findAll("[aria-label=Version] button").map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Version 2 · 9f8e7d6", "Version 1 · a1b2c3d"]);
});

test("the versions say their commit, short, and its date; the key and the config are kept from one version to the other", async () => {
  const { find, findAll } = await mount(Captures, two);
  const versions = () => findAll("[aria-label=Version] button");
  assert.deepEqual(versions().map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Version 2 · 9f8e7d6 · 10/11 17:30", "Version 1 · a1b2c3d · 09/11 11:00"]);
  click(findAll(".card-config")[1]!);
  await Promise.resolve();
  click(versions()[1]!);
  await Promise.resolve();
  assert.equal(find(".card-config[aria-pressed=true]")!.getAttribute("data-test"), "card-config-1");
  assert.match(find("[data-test=card-band-after]")!.textContent!, /card-8/);
  click(find("[data-test=card-key-card]"));
  click(versions()[0]!);
  await Promise.resolve();
  assert.equal(find(".card-key[aria-pressed=true]")!.getAttribute("data-test"), "card-key-card");
});

test("between commits shows the same key and config of two versions, on the side chosen", async () => {
  const { find, findAll } = await mount(Captures, two);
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
  click(find("[data-test=card-key-card]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-shot-after]")!.textContent!, /pas encore déposée/);
});

test("between commits is offered only when there are two versions", async () => {
  const { findAll } = await mount(Captures, props);
  assert.ok(button(findAll, "Entre commits") === null);
});

const RECT = { left: 0, top: 0, width: 200, height: 100, right: 200, bottom: 100, x: 0, y: 0, toJSON() {} };
const pointer = (el: Element, type: string, init: Record<string, unknown>) => {
  const e = new MouseEvent(type, { bubbles: true, ...init });
  Object.assign(e, { pointerId: 1, pointerType: init.pointerType ?? "mouse" });
  el.dispatchEvent(e);
};
async function sweeping() {
  const m = await mount(Captures, props);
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
  const { find, findAll } = await mount(Captures, props);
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
  pointer(frame, "pointermove", { clientX: 20 });   // released: no longer follows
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
  click(find("[data-test=viewer-next]"));   // the other key has no after: it is shown side by side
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
  assert.notEqual(document.activeElement, range);   // a click never gives the curtain the focus
});


test("a key opens on its config of reference, the other configs apart under « Autres configs »", async () => {
  const swapped = structuredClone(CAPTURES);
  const [first, second] = swapped.versions.at(-1)!.proofs;
  first!.reference = false;
  second!.reference = true;
  const { find } = await mount(Captures, { ...props, shelf: swapped });
  assert.equal(find(".card-config[aria-pressed=true]")!.textContent, "desktop · light");   // the reference first, whatever its place
  assert.equal(find("[data-test=card-configs-apart] summary")!.textContent, "Autres configs (1)");
  assert.equal(find("[data-test=card-configs-apart]")!.hasAttribute("open"), false);
  click(find("[data-test=card-configs-apart] .card-config"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-configs-apart]")!.hasAttribute("open"), true);   // a config apart in view: its fold is open
});

test("in full screen the keys still step, « n / N » follows, the footer keeps the count and the send, and leaving keeps the key, the config and the mode", async () => {
  const { find, findAll } = await mount(Captures, props);
  click(findAll(".card-config")[1]!);   // the config chosen: the one with no before
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-captures]")!.hasAttribute("data-full"), true);
  click(find("[data-test=viewer-next]"));
  await Promise.resolve();
  assert.equal(find("[data-test=viewer-count]")!.textContent, "2 / 2");
  click(find("[data-test=viewer-prev]"));
  await Promise.resolve();
  click(find("[data-test=card-mark-conform]"));
  await Promise.resolve();
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "2");   // the footer is still there, full screen
  const shown = find("[data-test=card-shots]")!.getAttribute("data-mode");
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-captures]")!.hasAttribute("data-full"), false);
  assert.equal(find("[data-test=viewer-count]")!.textContent, "1 / 2");
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mode"), shown);
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /2 commentaires/);
});

test("a file dropped on a config's note goes with its item in the buffer", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, emitted } = await mount(Captures, props);
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=card-note]")!.closest("[data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  await type(find("[data-test=card-note]"), "Voir.");
  click(find("[data-test=card-buffer-add]"));
  assert.equal((emitted.buffer![0]![0] as { text: string }).text, "Voir.");
  assert.deepEqual([...(emitted.buffer![0]![0] as { files: File[] }).files], [photo]);
});
