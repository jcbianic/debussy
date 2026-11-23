import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CAPTURES, CAPTURES_AT_COMMITS } from "../../../test/fixtures.ts";
import Captures from "./Captures.vue";

const props = { shelf: CAPTURES, card: 16, busy: false, failure: "" };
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
const sendButton = (find: (s: string) => Element | null) => find("[data-test=card-feedback-send]") as HTMLButtonElement;

test("a config is validated or commented into a queue, counted, and Send emits one batch, then the queue empties once sent", async () => {
  const { find, findAll, emitted, set } = await mount(Captures, props);
  assert.equal(sendButton(find).disabled, true);
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /^0\b/);
  click(find("[data-test=card-validate]"));
  await type(find("[data-test=card-note]"), " Trop sombre. ");
  click(findAll(".card-config")[1]!); // another config of the key: its own draft, on its only capture (the after, line 23)
  await Promise.resolve();
  await type(find("[data-test=card-note]"), "Le bandeau manque.");
  click(find("[data-test=card-key-card]"));
  await Promise.resolve();
  assert.equal((find("[data-test=card-validate]") as HTMLButtonElement).disabled, true); // no capture to give a verdict on
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /^2\b/);
  click(sendButton(find));
  assert.deepEqual(emitted.comment, [[[{ artifact: 22, text: "Trop sombre.", validated: true }, { artifact: 23, text: "Le bandeau manque.", validated: false }]]]);
  assert.equal(emitted.comment!.length, 1);
  await set({ busy: true });
  await set({ busy: false });
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /^0\b/);
  assert.equal(sendButton(find).disabled, true);
});

test("a refused send keeps the queue, and a validated draft can be taken back", async () => {
  const { find, emitted, set } = await mount(Captures, props);
  click(find("[data-test=card-validate]"));
  click(find("[data-test=card-validate]"));
  await Promise.resolve();
  assert.equal(sendButton(find).disabled, true);
  click(find("[data-test=card-validate]"));
  await Promise.resolve();
  click(sendButton(find));
  await set({ busy: true });
  await set({ busy: false, failure: "refusé" });
  assert.equal(emitted.comment!.length, 1);
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /^1\b/);
});

test("what was sent is shown, not editable: a validated state, the version's count, and the comments of both sides", async () => {
  const shelf = structuredClone(CAPTURES);
  const v = shelf.versions[0]!;
  v.validated = 1;
  v.proofs[0]!.validated = true;
  v.proofs[0]!.after!.comments = [{ text: "Le bandeau déborde.", validated: false, at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", line: 0, anchor: "" }];
  const { find } = await mount(Captures, { ...props, shelf });
  assert.match(find("[data-test=card-validated]")!.textContent!, /validée/i);
  assert.match(find("[data-test=card-validated-count]")!.textContent!, /1 \/ 3/);
  assert.match(find("[data-test=card-comments]")!.textContent!, /director · .* — Le bandeau déborde\./);
  assert.ok(find("[data-test=card-comments] textarea") === null);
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

test("draft comes from props: what was queued is shown again by a page that is given it", async () => {
  const first = await mount(Captures, props);
  await type(first.find("[data-test=card-note]"), "Le bandeau manque.");
  click(first.find("[data-test=card-validate]"));
  await Promise.resolve();
  const queue = first.emitted["update:queue"]!.at(-1)![0] as Record<string, unknown>;
  assert.equal(Object.keys(queue).length, 1);
  const again = await mount(Captures, { ...props, queue });
  assert.equal((again.find("[data-test=card-note]") as HTMLTextAreaElement).value, "Le bandeau manque.");
  assert.equal(sendButton(again.find).textContent!.replace(/\s+/g, " ").trim(), "Envoyer (1)");
  assert.equal((again.find("[data-test=card-validate]") as HTMLButtonElement).getAttribute("aria-pressed"), "true");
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

test("in full screen the keys still step, « n / N » follows, Validate queues, and leaving keeps the key, the config and the mode", async () => {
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
  click(find("[data-test=card-validate]"));
  await Promise.resolve();
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /1 retour/);
  const shown = find("[data-test=card-shots]")!.getAttribute("data-mode");
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  assert.equal(find("[data-test=card-captures]")!.hasAttribute("data-full"), false);
  assert.equal(find("[data-test=viewer-count]")!.textContent, "1 / 2");
  assert.equal(find("[data-test=card-shots]")!.getAttribute("data-mode"), shown);
  assert.match(find("[data-test=card-feedback-count]")!.textContent!, /1 retour/);
});

test("a file dropped on a config's note goes with its comment in the batch", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, emitted } = await mount(Captures, props);
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=card-note]")!.closest("[data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  await type(find("[data-test=card-note]"), "Voir.");
  click(sendButton(find));
  assert.deepEqual(emitted.comment, [[[{ artifact: 22, text: "Voir.", validated: false, files: [photo] }]]]);
});
