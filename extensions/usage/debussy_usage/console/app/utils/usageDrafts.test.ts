import { test } from "node:test";
import assert from "node:assert/strict";
import "../../../../../../core/console/test/window.mjs";
import { usageDraftField, usageDrafts, type UsageDraft } from "./usageDrafts.ts";

type Field = { el: object; surface: string; form: object | null; page: string; empty: () => boolean; gone: () => boolean };
const setup = () => {
  const out: UsageDraft[] = [];
  const drafts = usageDrafts((d) => out.push(d));
  const value = { text: "" };
  const form = {};
  const field: Field = { el: {}, surface: "card-handler", form, page: "cards-id", empty: () => value.text === "", gone: () => false };
  const type = (at: number, text = "x") => { value.text = text; drafts.input(field, at); };
  return { out, drafts, value, form, field, type };
};

test("a draft sent by the Composer says its files, and the most recent open draft of its surface is the one", () => {
  const { out, drafts, field, type } = setup();
  drafts.focus(field.el, 0);
  type(1000);
  drafts.compose("card-handler", "sent", 2, 2000);
  assert.deepEqual(out, [{ type: "draft", page: "cards-id", surface: "card-handler", outcome: "sent", reword: "none", first_ms: 1000, active_ms: 0, files: 2 }]);
  drafts.compose("card-handler", "sent", 0, 3000);   // nothing is open: nothing more
  assert.equal(out.length, 1);
});

test("a send of several steps sends the drafts of its surface whose field the page took away, and no other", () => {
  const { out, drafts, field, type } = setup();
  const step = (surface: string, gone: boolean): Field => ({ ...field, el: {}, surface, gone: () => gone });
  const note = step("answers", true), kept = step("answers", false), elsewhere = step("reply", true), closing = step("answers", false);
  for (const [n, f] of [note, kept, elsewhere, closing].entries()) drafts.input({ ...f, empty: () => false }, 1000 + n);
  type(2000);
  drafts.compose("answers", "sent", 1, 3000);
  assert.deepEqual(out.map((d) => [d.surface, d.outcome, d.files]), [["answers", "sent", 1], ["answers", "sent", 0]], "the closing word with the files, then the note of a step left");
  drafts.end();
  assert.deepEqual(out.slice(2).map((d) => [d.surface, d.outcome]).sort(), [["answers", "abandoned"], ["card-handler", "abandoned"], ["reply", "abandoned"]]);
});

test("a draft sent by its form is sent, with no file", () => {
  const { out, drafts, field, form, type } = setup();
  type(100);
  drafts.submit(form);
  assert.deepEqual([out[0].outcome, out[0].files], ["sent", 0]);
  drafts.submit(form);
  assert.equal(out.length, 1);
});

test("a draft the page emptied, with no keystroke that did, is sent, found at the next focus", () => {
  const { out, drafts, field, value, type } = setup();
  type(100);
  drafts.check();
  assert.equal(out.length, 0, "still not empty");
  value.text = "";
  drafts.focus({}, 5000);
  assert.deepEqual([out[0].outcome, out[0].files], ["sent", 0]);
});

test("a draft the page emptied is also found when the page ends", () => {
  const { out, drafts, value, type } = setup();
  type(100);
  value.text = "";
  drafts.end();
  assert.deepEqual(out.map((d) => d.outcome), ["sent"]);
});

test("a keystroke that empties the field abandons the draft, and typing again opens another", () => {
  const { out, drafts, field, value, type } = setup();
  drafts.focus(field.el, 0);
  type(1000);
  type(1500, "");
  assert.deepEqual(out.map((d) => d.outcome), ["abandoned"]);
  type(4000);
  drafts.submit(field.form!);
  assert.deepEqual(out.map((d) => d.outcome), ["abandoned", "sent"]);
  assert.equal(out[1].first_ms, 2500, "from the abandon, not from the focus");
  assert.equal(value.text, "x");
});

test("leaving the page with the field not empty abandons the draft", () => {
  const { out, drafts, type } = setup();
  type(100);
  drafts.end();
  assert.deepEqual(out.map((d) => d.outcome), ["abandoned"]);
  drafts.end();
  assert.equal(out.length, 1);
});

test("rewording asked, then accepted, then sent: the strongest is kept; asked alone is asked", () => {
  const a = setup();
  a.type(100);
  a.drafts.compose("card-handler", "reword-asked", 0, 200);
  a.drafts.compose("card-handler", "reword-accepted", 0, 300);
  a.drafts.compose("card-handler", "reword-asked", 0, 400);
  a.drafts.compose("card-handler", "sent", 1, 500);
  assert.equal(a.out[0].reword, "accepted");
  const b = setup();
  b.type(100);
  b.drafts.compose("card-handler", "reword-asked", 0, 200);
  b.drafts.end();
  assert.deepEqual([b.out[0].reword, b.out[0].outcome], ["asked", "abandoned"]);
});

test("the first keystroke comes after the focus; active time sums the gaps under 5 s and ignores a gap of 6 s", () => {
  const { out, drafts, field, type } = setup();
  drafts.focus(field.el, 1000);
  type(1800);
  type(2300);    // 500
  type(8300);    // 6000: ignored
  type(9300);    // 1000
  drafts.end();
  assert.deepEqual([out[0].first_ms, out[0].active_ms], [800, 1500]);
});

test("no key carries the text nor its length: the event has its eight keys, all words or numbers of the code", () => {
  const { out, drafts, value, type } = setup();
  type(100, "ornithorynque ornithorynque");
  type(200, "ornithorynque ornithorynque!");
  drafts.end();
  assert.deepEqual(Object.keys(out[0]).sort(), ["active_ms", "files", "first_ms", "outcome", "page", "reword", "surface", "type"]);
  assert.ok(!JSON.stringify(out).includes("ornithorynque"));
});

test("the durations are whole numbers, kept under a day", () => {
  const { out, drafts, field, type } = setup();
  drafts.focus(field.el, 0);
  type(200_000_000.5);
  drafts.end();
  assert.equal(out[0].first_ms, 86_400_000);
});

test("a field under a surface is found from an event's target; others, and a composer's own form, are not", () => {
  document.body.innerHTML = '<form id="f"><div data-surface="card-handler"><textarea id="t"></textarea></div></form><input id="o"><div data-surface="Bad Surface!"><textarea id="bad"></textarea></div>'
    + '<form data-surface="draft-note" id="c"><textarea id="ct"></textarea></form><div data-surface="x"><input type="checkbox" id="chk"><input id="in" type="text"></div>';
  const at = (s: string) => document.querySelector(s)!;
  const field = usageDraftField(at("#t"), "cards-id")!;
  assert.deepEqual([field.surface, field.page, field.form === at("#f"), field.empty()], ["card-handler", "cards-id", true, true]);
  (at("#t") as HTMLTextAreaElement).value = "hello";
  assert.equal(field.empty(), false);
  assert.equal(field.gone(), false);
  at("#f").remove();
  assert.equal(field.gone(), true, "the page took the field away");
  assert.equal(usageDraftField(at("#o"), "p"), null);
  assert.equal(usageDraftField(at("#bad"), "p"), null);
  assert.equal(usageDraftField(null, "p"), null);
  assert.equal(usageDraftField(at("#chk"), "p"), null);
  assert.equal(usageDraftField(at("#in"), "p")!.surface, "x");
  assert.equal(usageDraftField(at("#ct"), "p")!.form, null, "the composer's own form is told by its compose event");
});
