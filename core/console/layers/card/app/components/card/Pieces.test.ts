import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { CardPieceGroup, CardPieceLine } from "../../utils/cardPieces.ts";
import Pieces from "./Pieces.vue";

const line = (type: string, more: Partial<CardPieceLine> = {}): CardPieceLine => ({ type, label: type, form: "file", version: 1, open: 0, state: "deposited", awaits: "", verdict: null, asked: "", ask: false, require: null, held: "", ...more });
const group = (label: string, lines: CardPieceLine[], offers: CardPieceGroup["offers"] = []): CardPieceGroup => ({ label, lines, offers });
const none = { version: 0, state: "expected" as const, ask: true };
const TEN = [
  line("v4", { version: 4 }),
  line("fresh"),
  line("decide", { awaits: "decision" }),
  line("answer", { awaits: "answer", open: 1 }),
  line("go", { state: "decided", verdict: { label: "Cadrage", option: "Go", green: true } }),
  line("expected", none),
  line("asked", { ...none, asked: "optional", ask: false, require: { state: "s", label: "Revue" } }),
  line("required", { ...none, asked: "required", ask: false }),
  line("missing", { ...none, held: "missing" }),
  line("stale", { held: "feedback" }),
];
const props = (more = {}) => ({ groups: [group("Cadrage", TEN)], tab: "", count: 7, fresh: ["fresh"], ...more });
const said = (find: (s: string) => Element | null, type: string) => find(`[data-test=card-line-${type}]`)!.getAttribute("aria-label");

test("650:C4 each of the ten states of a line is said in words", async () => {
  const { find } = await mount(Pieces, props());
  assert.deepEqual(TEN.map((l) => said(find, l.type)), [
    "v4, déposée, v4", "fresh, nouvelle", "decide, à trancher", "answer, 1 question ouverte", "go, Cadrage : Go",
    "expected, attendue", "asked, demandée", "required, exigée", "missing, manquante : bloque la suite", "stale, déposée avant vos retours",
  ]);
  assert.equal(find("[data-test=card-line-go] .card-chip")!.textContent!.trim(), "Go");
  assert.equal(find("[data-test=card-line-expected]")!.hasAttribute("data-ghost"), true);
  assert.equal(find("[data-test=card-line-v4]")!.hasAttribute("data-ghost"), false);
});

test("670: a framing nobody read, taken by no verdict, is said new", async () => {
  const { find } = await mount(Pieces, props({ groups: [group("Cadrage", [line("framing")])], fresh: ["framing"] }));
  assert.equal(said(find, "framing"), "framing, nouvelle");
});

test("650:C4 a piece with nothing deposited that a decision awaits is said expected, not deposited", async () => {
  const { find } = await mount(Pieces, props({ groups: [group("", [line("demo", { version: 0, state: "expected" })])] }));
  assert.equal(said(find, "demo"), "demo, attendue");
});

test("650:C4 a decision that is not green says its option with no tick", async () => {
  const { find } = await mount(Pieces, props({ groups: [group("", [line("framing", { verdict: { label: "Cadrage", option: "Réviser", green: false } })])] }));
  const chip = find("[data-test=card-line-framing] .card-chip")!;
  assert.deepEqual([chip.getAttribute("data-k"), chip.textContent!.trim(), chip.querySelector("svg, .iconify")], ["no", "Réviser", null]);
});

test("650:C11 « Autres » is titled beside a named group only", async () => {
  const titles = async (groups: CardPieceGroup[]) => (await mount(Pieces, props({ groups }))).findAll("[data-test=card-group] h2").map((h) => h.textContent!.trim());
  assert.deepEqual(await titles([group("", [line("a")])]), []);
  assert.deepEqual(await titles([group("Revue", [line("a")]), group("", [line("b", { version: 0 })])]), ["Revue1", "Autres0"]);
});

test("a click on a line opens its piece, marks the open one and folds the index back", async () => {
  const { find, emitted, set } = await mount(Pieces, props());
  const fold = find("[data-test=card-fold]") as HTMLElement;
  assert.equal(fold.textContent!.replace(/\s+/g, " ").trim(), "Pièces 7");
  fold.click();
  await nextTick();
  assert.equal(fold.getAttribute("aria-expanded"), "true");
  (find("[data-test=card-line-go]") as HTMLElement).click();
  await nextTick();
  assert.equal(fold.getAttribute("aria-expanded"), "false");
  assert.deepEqual(emitted.tab, [["go"]]);
  await set({ tab: "go" });
  assert.equal(find("[data-test=card-line-go]")!.getAttribute("aria-current"), "true");
  assert.equal(find("[data-test=card-line-go]")!.getAttribute("data-tab"), "go", "the dashboard keeps it under the pointer");
});

test("536:C2 the hand asks a wish, the lock requires before its step; a gesture awaited is not sent twice", async () => {
  const { find, emitted, set } = await mount(Pieces, props());
  (find("[data-test=card-ask-expected]") as HTMLElement).click();
  const lock = find("[data-test=card-require-asked]") as HTMLElement;
  assert.equal(lock.getAttribute("aria-label"), "Exiger « asked » avant « Revue »");
  lock.click();
  assert.deepEqual([emitted.ask, emitted.require], [[["expected"]], [["asked", "s"]]]);
  await set({ asking: { type: "asked", busy: true, failure: "" } });
  lock.click();
  assert.equal(emitted.require!.length, 1);
  assert.equal(lock.getAttribute("aria-disabled"), "true");
});

const OFFERS = [{ type: "architecture", label: "L'architecture", form: "file" }, { type: "report", label: "Le rapport", form: "link" }];
const key = (k: string) => { const e = new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }); document.activeElement!.dispatchEvent(e); return e; };

test("536:C3 the little line at the foot of its group: ← → move along it, the icon pointed is said beside it, a click asks", async () => {
  const { find, findAll, emitted, set } = await mount(Pieces, props({ groups: [group("Plan", [], OFFERS)] }));
  const tray = find("[data-test=card-tray]")!;
  assert.equal(tray.getAttribute("role"), "toolbar");
  assert.equal(find("[data-test=card-group] h2")!.textContent!.trim(), "Plan0", "a group with only pieces to ask is drawn");
  const icons = findAll("[data-test=card-tray] button") as HTMLElement[];
  assert.deepEqual(icons.map((b) => b.getAttribute("data-type")), ["architecture", "report"]);
  icons[0]!.focus();
  icons[0]!.dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
  await set({});
  assert.equal(find("[data-test=card-tray-say]")!.textContent, "L'architecture");
  assert.equal(key("ArrowRight").defaultPrevented, true);
  assert.equal(document.activeElement, icons[1]);
  icons[1]!.click();
  assert.deepEqual(emitted.ask, [["report"]]);
});

test("536 a refusal is written under its line, or under the little line, and × lets it go; once answered the focus goes to the line asked", async () => {
  const groups = [group("Plan", [line("plan", none)], OFFERS)];
  const { find, emitted, set } = await mount(Pieces, props({ groups, asking: { type: "plan", busy: true, failure: "" } }));
  await set({ asking: { type: "plan", busy: false, failure: "Refusé." } });
  const refusal = find("[role=alert]")!;
  assert.match(refusal.textContent!, /Refusé/);
  assert.ok(refusal.previousElementSibling!.querySelector("[data-test=card-line-plan]"), "under its line");
  (refusal.querySelector("button") as HTMLElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
  await set({ asking: { type: "report", busy: false, failure: "Non." } });
  assert.ok(find("[role=alert]")!.previousElementSibling!.querySelector("[data-test=card-tray]"));
  await set({ asking: { type: "plan", busy: true, failure: "" } });
  await set({ asking: { type: "plan", busy: false, failure: "" } });
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(document.activeElement, find("[data-test=card-line-plan]"));
});
