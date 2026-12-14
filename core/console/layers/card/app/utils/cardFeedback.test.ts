import { test } from "node:test";
import assert from "node:assert/strict";
import { cardFeedbackRead, cardFeedbackStore, cardFeedbackAdded, cardFeedbackComment, cardFeedbackReading, cardFeedbackIsBare, cardFeedbackGroups, cardFeedbackNumbers, cardFeedbackByVersion, cardFeedbackBySection, cardFeedbackTo, cardFeedbackPath, cardFeedbackBack, cardFeedbackBackLabel, cardZoneOf, cardZones, cardZoneText, cardZoneValid, cardZoneFrame, cardZoneZoom } from "./cardFeedback.ts";
import * as zonesOfFrames from "./cardFeedback.ts";   // card 460: the tests below were added, nothing above changed
import type { CardShelf } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const fbShelf = (type: string, versions: { n: number; deposits: { id: number; pruned?: boolean }[] }[]) => ({ type, label: type.toUpperCase(), versions }) as unknown as CardShelf;

const fbItem = (artifact: number, extra: object = {}) => ({ artifact, type: "framing", version: 1, text: "x", ...extra });

test("the feedback buffer is read back whole, none if it is not a list", () => {
  assert.deepEqual(cardFeedbackRead(null), []);
  assert.deepEqual(cardFeedbackRead("{"), []);
  assert.deepEqual(cardFeedbackRead('{"a":1}'), []);
  assert.deepEqual(cardFeedbackRead(JSON.stringify([fbItem(1, { line: 2 }), { artifact: 1 }, fbItem(2, { line: 0 })])).map((c) => c.artifact), [1]);
  assert.equal(cardFeedbackStore("42"), "debussy:card:42:feedback");
});

test("an item kept before marks as `validated: true` is read `mark: conform`, an item with a mark keeps it, none stays none", () => {
  const [old, kept, bare, no] = cardFeedbackRead(JSON.stringify([fbItem(1, { validated: true }), fbItem(2, { mark: "adjust" }), fbItem(3), fbItem(4, { validated: false })]));
  assert.equal(old!.mark, "conform");
  assert.equal(kept!.mark, "adjust");
  assert.equal(bare!.mark, undefined);
  assert.equal(no!.mark, undefined);
  assert.equal("validated" in old!, false);
});

test("a second mark on the same capture replaces the first: a bare item goes, one with a text keeps its text and loses its mark", () => {
  const bare = fbItem(7, { text: "", mark: "conform" });
  const worded = fbItem(7, { text: "Trop sombre.", mark: "adjust" });
  const elsewhere = fbItem(8, { text: "", mark: "conform" });
  assert.deepEqual(cardFeedbackAdded([bare, elsewhere], fbItem(7, { text: "", mark: "adjust" })), [elsewhere, fbItem(7, { text: "", mark: "adjust" })]);
  const [kept, next] = cardFeedbackAdded([worded], fbItem(7, { text: "", mark: "conform" }));
  assert.deepEqual([kept, next], [fbItem(7, { text: "Trop sombre." }), fbItem(7, { text: "", mark: "conform" })]);
  assert.equal("mark" in kept!, false);
  const files = [new File(["x"], "a.png")];
  assert.equal(cardFeedbackAdded([fbItem(7, { text: "", mark: "conform", files })], fbItem(7, { text: "", mark: "adjust" })).length, 2, "a file is a content: the item stays");
});

test("a mark holds one place: two lines of a text keep both, a second mark on the same line replaces the first", () => {
  const one = fbItem(7, { text: "", line: 2, mark: "conform" });
  const two = fbItem(7, { text: "", line: 4, mark: "adjust" });
  assert.deepEqual(cardFeedbackAdded([one], two), [one, two]);
  assert.deepEqual(cardFeedbackAdded([one, two], fbItem(7, { text: "", line: 2, mark: "adjust" })), [two, fbItem(7, { text: "", line: 2, mark: "adjust" })]);
  assert.equal(cardFeedbackAdded([fbItem(7, { text: "", mark: "conform" })], fbItem(7, { text: "", line: 2, mark: "adjust" })).length, 2, "a capture's mark and a line's are two places");
});

test("an item with no mark is added as it is, and a mark replaces nothing on another capture or another item", () => {
  const worded = fbItem(7, { text: "Note." });
  assert.deepEqual(cardFeedbackAdded([fbItem(7, { text: "", mark: "conform" })], worded), [fbItem(7, { text: "", mark: "conform" }), worded]);
  assert.deepEqual(cardFeedbackAdded([worded], fbItem(9, { text: "", mark: "adjust" })), [worded, fbItem(9, { text: "", mark: "adjust" })]);
});

test("the feedback is grouped by artifact version in the card's order, each item in the order it was made, what is gone last", () => {
  const groups = [{ types: [fbShelf("framing", [{ n: 1, deposits: [{ id: 1 }] }]), fbShelf("demo", [{ n: 1, deposits: [{ id: 5 }] }, { n: 2, deposits: [{ id: 6 }] }])] }];
  const made = [fbItem(5, { type: "demo", text: "a" }), fbItem(1, { text: "b" }), fbItem(9, { text: "c" }), fbItem(5, { type: "demo", text: "d" }), fbItem(6, { type: "demo", text: "e" })];
  const out = cardFeedbackGroups(made, groups);
  assert.deepEqual(out.map((g) => [g.type, g.version, g.rows.map((r) => r.item.text)]), [["framing", 1, ["b"]], ["demo", 1, ["a", "d"]], ["demo", 2, ["e"]], ["framing", 1, ["c"]]]);
  assert.equal(out[1]!.label, "DEMO");
  assert.deepEqual(out[1]!.rows.map((r) => r.index), [0, 3]);
});

test("an item is marked newer, pruned, gone or lost; the last two but pruned and gone are sent", () => {
  const groups = [{ types: [fbShelf("demo", [{ n: 1, deposits: [{ id: 5 }, { id: 4, pruned: true }] }, { n: 2, deposits: [{ id: 6 }] }])] }];
  const rows = cardFeedbackGroups([fbItem(5, { type: "demo" }), fbItem(4, { type: "demo" }), fbItem(6, { type: "demo" }), fbItem(9), fbItem(6, { type: "demo", attached: ["a.png"] })], groups).flatMap((g) => g.rows);
  const by = (i: number) => rows.find((r) => r.index === i)!;
  assert.deepEqual([by(0).flags, by(0).sendable], [["newer"], true]);
  assert.deepEqual([by(1).flags, by(1).sendable], [["pruned", "newer"], false]);
  assert.deepEqual([by(2).flags, by(2).sendable], [[], true]);
  assert.deepEqual([by(3).flags, by(3).sendable], [["gone"], false]);
  assert.deepEqual([by(4).flags, by(4).sendable], [["lost"], true]);
});

test("the send is addressed to the handler, else the author of the artifact, else nobody", () => {
  assert.equal(cardFeedbackTo({ label: "Vivaldi" }, "Bach"), "Vivaldi");
  assert.equal(cardFeedbackTo(null, "Bach"), "Bach");
  assert.equal(cardFeedbackTo(undefined, ""), "");
});

test("an item of the buffer leads to its version's page, its file and its line", () => {
  assert.equal(cardFeedbackPath({ id: 3 }, { type: "framing", version: 2 }, { artifact: 7, line: 4 }), "/cards/3/artifacts/framing/2?f=7#L4");
  assert.equal(cardFeedbackPath({ id: 3 }, { type: "demo", version: 1 }, { artifact: 8 }), "/cards/3/artifacts/demo/1?f=8");
});

const RECT = { left: 100, top: 50, width: 400, height: 200 };

test("a drag gives a zone in proportions of the image, rounded to 4 decimals, whatever its direction", () => {
  assert.deepEqual(cardZoneOf({ x: 140, y: 70 }, { x: 300, y: 150 }, RECT), { x: 0.1, y: 0.1, w: 0.4, h: 0.4 });
  assert.deepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 140, y: 70 }, RECT), { x: 0.1, y: 0.1, w: 0.4, h: 0.4 }, "dragged up and left");
  assert.deepEqual(cardZoneOf({ x: 101, y: 51 }, { x: 134, y: 117 }, { left: 100, top: 50, width: 300, height: 300 }), { x: 0.0033, y: 0.0033, w: 0.11, h: 0.22 });
  assert.deepEqual(cardZoneOf({ x: 50, y: 20 }, { x: 700, y: 400 }, RECT), { x: 0, y: 0, w: 1, h: 1 }, "a drag out of the image stops at its edge");
});

test("a move under 6 px is a point", () => {
  assert.deepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 300, y: 150 }, RECT), { x: 0.5, y: 0.5, w: 0, h: 0 });
  assert.deepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 303, y: 154 }, RECT), { x: 0.5, y: 0.5, w: 0, h: 0 });
  assert.notDeepEqual(cardZoneOf({ x: 300, y: 150 }, { x: 306, y: 150 }, RECT).w, 0, "6 px is a drag");
});

test("a zone is valid with four numbers in 0..1 that stay in the image", () => {
  assert.equal(cardZoneValid({ x: 0.3, y: 0.1, w: 0.2, h: 0.1 }), true);
  assert.equal(cardZoneValid({ x: 0.5, y: 0.5, w: 0, h: 0 }), true);
  for (const bad of [{ x: 0.9, y: 0, w: 0.2, h: 0 }, { x: 0, y: 0.9, w: 0, h: 0.2 }, { x: -0.1, y: 0, w: 0, h: 0 }, { x: 0, y: 0, w: 1.1, h: 0 }, { x: "0", y: 0, w: 0, h: 0 }, { x: 0, y: 0, w: 0 }, null, 3]) assert.equal(cardZoneValid(bad), false, JSON.stringify(bad));
});

test("a zone reads as zone x–x % × y–y % and a point as point x % × y %, with its side", () => {
  assert.equal(cardZoneText({ x: 0.34, y: 0.12, w: 0.24, h: 0.08 }, "after", FR_TONGUE), "après, zone 34–58 % × 12–20 %");
  assert.equal(cardZoneText({ x: 0.34, y: 0.12, w: 0, h: 0 }, "before", FR_TONGUE), "avant, point 34 % × 12 %");
});

test("zones are numbered sent first in the journal's order, then pending in the buffer's, both sides, the shown artifacts only", () => {
  const z = (x: number) => ({ x, y: 0.1, w: 0.1, h: 0.1 });
  const sent = (id: number, x: number) => ({ id, text: `envoyée ${id}`, zone: z(x), mark: null, at: "", actor: "d", actor_name: "d", line: 0, end_line: 0, anchor: "" });
  const shots = [{ id: 21, side: "before", comments: [sent(9, 0.9)] }, { id: 22, side: "after", comments: [sent(7, 0.7), { ...sent(8, 0.8), zone: null }, sent(3, 0.3)] }];
  const pending = [
    { artifact: 22, type: "screens", version: 1, text: "texte seul" },
    { artifact: 22, type: "screens", version: 1, text: "b", zone: z(0.5) },
    { artifact: 99, type: "screens", version: 1, text: "ailleurs", zone: z(0.2) },
    { artifact: 21, type: "screens", version: 1, text: "a", zone: z(0.6) },
    { artifact: 22, type: "other", version: 1, text: "autre type", zone: z(0.4) },
  ];
  const got = cardZones(shots as never, pending, "screens");
  assert.deepEqual(got.map((e) => [e.n, e.side, e.state, e.text, e.index, e.artifact]), [
    [1, "after", "sent", "envoyée 3", undefined, 22], [2, "after", "sent", "envoyée 7", undefined, 22], [3, "before", "sent", "envoyée 9", undefined, 21],
    [4, "after", "pending", "b", 1, 22], [5, "before", "pending", "a", 3, 21],
  ]);
});

test("a buffer read back keeps a valid zone item and drops a malformed one", () => {
  const item = { artifact: 22, type: "screens", version: 1, text: "ok", zone: { x: 0.1, y: 0.2, w: 0.3, h: 0.1 } };
  const raw = JSON.stringify([item, { ...item, text: "hors image", zone: { x: 0.9, y: 0.2, w: 0.3, h: 0.1 } }, { ...item, text: "mal formée", zone: "0.1,0.2" }, { ...item, text: "sans zone", zone: undefined }]);
  assert.deepEqual(cardFeedbackRead(raw).map((i) => i.text), ["ok", "sans zone"]);
});

test("the frame centres the zone and fits its width", () => {
  const f = cardZoneFrame({ x: 0.4, y: 0.3, w: 0.2, h: 0.1 });
  assert.equal(f["--sk-zt-cx"], "0.5");
  assert.equal(f["--sk-zt-cy"], "0.35");
  assert.equal(f["--sk-zt-s"], "3.125", "the crop is the zone's width plus a margin (0.32), the image is 1 / 0.32 wide");
  assert.deepEqual([f["--sk-zt-x"], f["--sk-zt-y"], f["--sk-zt-w"], f["--sk-zt-h"]], ["40%", "30%", "20%", "10%"]);
});

test("a point gets a frame of its own", () => {
  const f = cardZoneFrame({ x: 0.5, y: 0.5, w: 0, h: 0 });
  assert.equal(f["--sk-zt-s"], "4", "a quarter of the image around it");
  assert.deepEqual([f["--sk-zt-w"], f["--sk-zt-h"]], ["0%", "0%"]);
});

test("a zone at an edge stays framed", () => {
  const f = cardZoneFrame({ x: 0, y: 0, w: 0.1, h: 0.1 });
  assert.equal(f["--sk-zt-cx"], "0.125", "the centre is held at half the crop from the edge");
  assert.equal(f["--sk-zt-cy"], "0.075");
  const g = cardZoneFrame({ x: 1, y: 1, w: 0, h: 0 });
  assert.equal(g["--sk-zt-cx"], "0.875");
  assert.equal(g["--sk-zt-cy"], "0.925");
  assert.equal(cardZoneFrame({ x: 0, y: 0, w: 1, h: 1 })["--sk-zt-s"], "1", "the whole image never needs more");
});

test("a wide zone opens at 100 %, a small one at the zoom that makes it about 70 % of the stage", () => {
  const zooms = [100, 150, 200, 300, 400] as const;
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.8, h: 0.2 }, zooms), 100);
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.4, h: 0.2 }, zooms), 150);
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.2, h: 0.2 }, zooms), 300);
  assert.equal(cardZoneZoom({ x: 0, y: 0, w: 0.05, h: 0.05 }, zooms), 400);
  assert.equal(cardZoneZoom({ x: 0.5, y: 0.5, w: 0, h: 0 }, zooms), 200, "a point is taken as a quarter of the image");
});

test("329:C14 an item is bare when it says nothing but its mark: no words, no file, none attached", () => {
  assert.equal(cardFeedbackIsBare({ text: "" }), true);
  assert.equal(cardFeedbackIsBare({ text: "  " }), true);
  assert.equal(cardFeedbackIsBare({ text: "Pourquoi ?" }), false);
  assert.equal(cardFeedbackIsBare({ text: "", files: [new File(["x"], "a.png")] }), false);
  assert.equal(cardFeedbackIsBare({ text: "", attached: ["a.png"] }), false);
  assert.equal(cardFeedbackIsBare({}), true, "a waiting item with no `text` field says nothing");
});

const OPTS = [{ id: "ok", label: "Valider", green: true, note: false }, { id: "fix", label: "Corriger", green: false, note: true }, { id: "drop", label: "Abandonner", green: false, note: false }];
const awaitedOn = (ids: number[], options = OPTS, id = "validation") => ({ id, label: "Validation", options, deposits: ids.map((i) => ({ id: i })) }) as never;

test("349:C1 an adjust on a capture of the version a decision awaits proposes its way back, « Corriger »", () => {
  const back = cardFeedbackBack([fbItem(5, { mark: "adjust", text: "" })], [awaitedOn([5])]);
  assert.deepEqual(back && { decision: back.decision, option: back.option.id, label: back.option.label }, { decision: "validation", option: "fix", label: "Corriger" });
});

test("349:C5 bare « conform » marks propose nothing, a « conform » with words does", () => {
  assert.equal(cardFeedbackBack([fbItem(5, { mark: "conform", text: "" }), fbItem(5, { mark: "conform", text: "  " })], [awaitedOn([5])]), null);
  assert.equal(cardFeedbackBack([], [awaitedOn([5])]), null);
  assert.equal(cardFeedbackBack([fbItem(5, { mark: "conform", text: "mais le titre" })], [awaitedOn([5])])?.option.id, "fix");
  assert.equal(cardFeedbackBack([fbItem(5, { text: "une question" })], [awaitedOn([5])])?.option.id, "fix", "a comment with no mark says something");
});

test("349:C6 a comment on the framing a « Verdict de cadrage » awaits proposes « Réviser le cadrage »", () => {
  const options = [{ id: "go", label: "Go", green: true, note: false }, { id: "revise", label: "Réviser le cadrage", green: false, note: true }];
  assert.equal(cardFeedbackBack([fbItem(3, { text: "reformule" })], [awaitedOn([3], options, "framing-verdict")])?.option.label, "Réviser le cadrage");
});

test("a comment on another piece, or on an older version, proposes nothing; so does a decision with no way back but green", () => {
  assert.equal(cardFeedbackBack([fbItem(9, { text: "x" })], [awaitedOn([5])]), null);
  assert.equal(cardFeedbackBack([fbItem(5, { text: "x" })], []), null);
  assert.equal(cardFeedbackBack([fbItem(5, { text: "x" })], [awaitedOn([5], [OPTS[0]!, OPTS[2]!])]), null);
});

test("when two decisions await different pieces, the first in the order of `awaited` that is commented wins", () => {
  const two = [awaitedOn([5], OPTS, "a"), awaitedOn([6], OPTS, "b")];
  assert.equal(cardFeedbackBack([fbItem(6, { text: "x" }), fbItem(5, { text: "y" })], two)?.decision, "a");
  assert.equal(cardFeedbackBack([fbItem(6, { text: "x" })], two)?.decision, "b");
});

test("349:C1 the label of the way back goes lower case, except an acronym", () => {
  assert.equal(cardFeedbackBackLabel("Corriger"), "corriger");
  assert.equal(cardFeedbackBackLabel("Réviser le cadrage"), "réviser le cadrage");
  assert.equal(cardFeedbackBackLabel("PR à revoir"), "PR à revoir");
  assert.equal(cardFeedbackBackLabel(""), "");
});

test("415:C10 numbers follow the text: newest version, then line, then order made", () => {
  const made = [fbItem(5, { version: 1, line: 9 }), fbItem(5, { version: 2, line: 7 }), fbItem(5, { version: 2, line: 3 }), fbItem(5, { version: 2, line: 3, text: "later" }), fbItem(5, { version: 2 })];
  // the numbers are by place in the buffer: v2 whole, v2 L3, v2 L3 (made later), v2 L7, then v1 L9
  assert.deepEqual(cardFeedbackNumbers(made), [5, 4, 2, 3, 1]);
  assert.deepEqual(cardFeedbackNumbers([]), []);
});

test("415:C10 a version's chip counts its pending items, those of its type only", () => {
  const made = [fbItem(5, { version: 2 }), fbItem(5, { version: 2, line: 4 }), fbItem(4, { version: 1 }), fbItem(9, { type: "plan", version: 2 })];
  assert.deepEqual(cardFeedbackByVersion(made, "framing"), { 1: 1, 2: 2 });
  assert.deepEqual(cardFeedbackByVersion([], "framing"), {});
});

test("415:C10 a section counts the items on its lines, its sub-sections' too; the whole artifact and other files count nowhere", () => {
  const outline = [{ id: "a", text: "A", from: 3, under: [{ id: "a1", text: "a1", from: 8, under: [] }] }, { id: "b", text: "B", from: 12, under: [] }];
  const made = [fbItem(5, { line: 2 }), fbItem(5, { line: 3 }), fbItem(5, { line: 5, end_line: 6 }), fbItem(5, { line: 9 }), fbItem(5, { line: 12 }), fbItem(5, { line: 40 }), fbItem(5), fbItem(6, { line: 5 })];
  assert.deepEqual(cardFeedbackBySection(made, 5, outline), { a: 3, a1: 1, b: 2 });
});

test("415:T7 the excerpt survives a re-read of the buffer, and one that is no text is dropped", () => {
  const [kept, bad] = cardFeedbackRead(JSON.stringify([fbItem(1, { line: 2, excerpt: "trois choses" }), fbItem(1, { line: 3, excerpt: 7 })]));
  assert.equal(kept!.excerpt, "trois choses");
  assert.equal("excerpt" in bad!, false);
});

test("415:C11 a strike reads « Supprimer “…”. reason », in the console's language, on its lines, and nothing else changes", () => {
  const strike = fbItem(3, { line: 43, end_line: 44, strike: true, excerpt: "trois choses", text: "trop long" });
  assert.equal(cardFeedbackComment(strike, FR_TONGUE).text, "Supprimer “trois choses”. trop long");
  assert.equal(cardFeedbackComment(fbItem(3, { line: 43, strike: true, quote: "la ligne", text: "" }), FR_TONGUE).text, "Supprimer “la ligne”.");
  assert.equal(cardFeedbackComment(fbItem(3, { line: 5, text: "bien" }), FR_TONGUE).text, "bien");
  assert.equal(cardFeedbackComment(fbItem(3, { line: 5, text: "" }), FR_TONGUE).text, "");
});

test("415:C11 a struck line loses its mark, a mark unstrikes it", () => {
  const struck = fbItem(3, { line: 5, strike: true, text: "" });
  assert.deepEqual(cardFeedbackAdded([struck], fbItem(3, { line: 5, text: "", mark: "conform" })), [fbItem(3, { line: 5, text: "", mark: "conform" })]);
  assert.deepEqual(cardFeedbackAdded([fbItem(3, { line: 5, text: "", mark: "adjust" })], struck), [struck]);
  const worded = fbItem(3, { line: 5, strike: true, text: "pourquoi" });
  const [kept, next] = cardFeedbackAdded([worded], fbItem(3, { line: 5, text: "", mark: "conform" }));
  assert.equal(kept!.strike, undefined);
  assert.equal(kept!.text, "pourquoi");
  assert.equal(next!.mark, "conform");
});

test("415:C11 the strike flag survives a re-read of the buffer", () => {
  const [kept, bad] = cardFeedbackRead(JSON.stringify([fbItem(1, { line: 2, strike: true }), fbItem(1, { line: 3, strike: "yes" })]));
  assert.equal(kept!.strike, true);
  assert.equal("strike" in bad!, false);
});

test("415:C11 what the handler will read: each item's place and the very words that go, a bare mark by its word", () => {
  const reading = cardFeedbackReading([
    fbItem(3, { line: 43, strike: true, excerpt: "trois choses", text: "" }),
    fbItem(3, { line: 5, end_line: 7, text: "à revoir" }),
    fbItem(3, { line: 9, text: "", mark: "conform" }),
    fbItem(3, { box: "b1", text: "Boîte" }),
    fbItem(3, { text: "Ensemble" }),
  ], FR_TONGUE);
  assert.deepEqual(reading, [
    { anchor: "L43", text: "sur « trois choses » · Supprimer “trois choses”." },
    { anchor: "L5–7", text: "à revoir" },
    { anchor: "L9", text: "Validée" },
    { anchor: "Boîte b1", text: "Boîte" },
    { anchor: "Sur l'ensemble", text: "Ensemble" },
  ]);
});

// — A zone on a prototype's frame (card 460): no side, and the frame's size in pixels —
const PROTO_ZONE = { x: 0.34, y: 0.12, w: 0.24, h: 0.08 };

test("a zone of a prototype has no side, a zone of a capture keeps its own", () => {
  const sent = { id: 1, text: "ce bouton", zone: PROTO_ZONE, mark: null, at: "", actor: "d", actor_name: "d", line: 0, end_line: 0, anchor: "" };
  const shots = [{ id: 5, side: "", comments: [sent] }, { id: 6, side: "before", comments: [{ ...sent, id: 2 }] }];
  const pending = [{ artifact: 5, type: "proto", version: 1, text: "au tampon", zone: PROTO_ZONE }];
  const got = cardZones(shots as never, pending, "proto");
  assert.deepEqual(got.map((e) => [e.artifact, e.side, e.state]), [[5, undefined, "sent"], [6, "before", "sent"], [5, undefined, "pending"]]);
});

test("a zone without a side is read without one", () => {
  assert.equal(cardZoneText(PROTO_ZONE, undefined, FR_TONGUE), "zone 34–58 % × 12–20 %");
  assert.equal(cardZoneText({ x: 0.34, y: 0.12, w: 0, h: 0 }, undefined, FR_TONGUE), "point 34 % × 12 %");
});

test("where an item of a prototype was made says the frame's size, then the zone", () => {
  const where = (item: object) => zonesOfFrames.cardFeedbackWhere(item as never, FR_TONGUE);
  assert.equal(where({ zone: PROTO_ZONE, frame: { w: 960, h: 480 } }), "cadre 960 × 480 px, zone 34–58 % × 12–20 %");
  assert.equal(where({ zone: PROTO_ZONE }), "zone 34–58 % × 12–20 %");
  assert.equal(where({ zone: PROTO_ZONE, side: "before" }), "avant, zone 34–58 % × 12–20 %");
});

test("a buffer read back keeps a frame of two whole sizes and drops an item whose frame is malformed", () => {
  const item = { artifact: 5, type: "proto", version: 1, text: "ok", zone: PROTO_ZONE, frame: { w: 960, h: 480 } };
  const bad = (frame: unknown) => ({ ...item, text: JSON.stringify(frame), frame });
  const raw = JSON.stringify([item, bad({ w: 0, h: 480 }), bad({ w: 960.5, h: 480 }), bad({ w: "960", h: 480 }), bad({ w: 960 }), bad(12), bad({ w: 10001, h: 1 })]);
  const kept = cardFeedbackRead(raw);
  assert.deepEqual(kept.map((i) => i.text), ["ok"]);
  assert.deepEqual(kept[0]?.frame, { w: 960, h: 480 });
});

test("a buffer read back drops a frame that has no zone, which the brick would refuse as a whole batch", () => {
  const item = { artifact: 5, type: "proto", version: 1, text: "sans zone", frame: { w: 960, h: 480 } };
  assert.deepEqual(cardFeedbackRead(JSON.stringify([item, { ...item, text: "avec", zone: PROTO_ZONE }])).map((i) => i.text), ["avec"]);
});

test("524:C4 the excerpt goes with a comment on a line when it is whole: not blank, no mark, no longer than the brick keeps", () => {
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "très largement", text: "trop long" }), FR_TONGUE), { text: "trop long", excerpt: "très largement" });
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "très", mark: "adjust", text: "non" }), FR_TONGUE), { text: "non" });
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "   ", text: "non" }), FR_TONGUE), { text: "non" });
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "m".repeat(2001), text: "non" }), FR_TONGUE), { text: "non" });
  assert.equal(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "m".repeat(2000), text: "ok" }), FR_TONGUE).excerpt?.length, 2000);
});

test("524:C4 « Ce que X lira » says the words an item is on, and none when a mark refuses them", () => {
  const reading = cardFeedbackReading([
    fbItem(3, { line: 12, excerpt: "très  largement", text: "trop long" }),
    fbItem(3, { line: 12, excerpt: "très", mark: "adjust", text: "non" }),
    fbItem(3, { line: 43, strike: true, excerpt: "très largement", text: "" }),
  ], FR_TONGUE);
  assert.deepEqual(reading, [
    { anchor: "L12", text: "sur « très largement » · trop long" },
    { anchor: "L12", text: "non" },
    { anchor: "L43", text: "sur « très largement » · Supprimer “très largement”." },
  ]);
});

test("524:C9 the rank goes with the excerpt past the first occurrence, and never alone", () => {
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "très", nth: 2, text: "x" }), FR_TONGUE), { text: "x", excerpt: "très", nth: 2 });
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "très", nth: 1, text: "x" }), FR_TONGUE), { text: "x", excerpt: "très" });
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "très", nth: 2, mark: "adjust", text: "x" }), FR_TONGUE), { text: "x" });
  assert.deepEqual(cardFeedbackComment(fbItem(3, { line: 12, excerpt: "m".repeat(2001), nth: 2, text: "x" }), FR_TONGUE), { text: "x" });
  assert.deepEqual(cardFeedbackReading([fbItem(3, { line: 12, excerpt: "très", nth: 2, text: "x" })], FR_TONGUE), [{ anchor: "L12", text: "sur « très » · x" }]);
});

test("524:C11 a buffer read back keeps a rank that is a whole number from 1, and drops any other", () => {
  const item = { artifact: 5, type: "doc", version: 1, text: "x", line: 2, excerpt: "très" };
  const read = (nth: unknown) => cardFeedbackRead(JSON.stringify([{ ...item, nth }]))[0]!;
  assert.equal(read(2).nth, 2);
  for (const bad of [0, "2", 1.5, -1, null]) assert.equal("nth" in read(bad), false);
});
