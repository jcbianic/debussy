import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { FRAMING } from "../../../test/fixtures.ts";
import ArtifactSource from "./ArtifactSource.vue";
import { select, textIn, unselect } from "../../../../../test/selection.ts";
import { cardFeedbackAdded } from "../../utils/cardFeedback.ts";

const LINES = ["# Cadrage", "", "- un", "- deux"];
const sent = { id: 1, text: "Pourquoi deux ?", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", mark: null, line: 4, anchor: "- deux" };
const of = (more = {}) => ({ form: "file", deposit: FRAMING.versions[1]!.deposits[0]!, lines: LINES, ...more });
const rows = (findAll: (s: string) => Element[]) => findAll("[data-test=source-row]");
const click = async (el: Element | null) => { (el as HTMLElement).click(); await new Promise((r) => setTimeout(r, 0)); };

test("a row opens a field under it, and the comment is emitted for its line", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of());
  assert.equal(rows(findAll).length, 4);
  assert.equal(rows(findAll)[2]!.querySelector(".source__n")!.textContent!.trim(), "3");
  assert.ok(find("[data-test=source-composer]") === null);
  await click(rows(findAll)[2]!.querySelector("[data-test=source-add]"));
  const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
  assert.ok(field !== null);
  field.value = "Et le trois ?";
  field.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(!(find("[data-test=review-form-add]") as HTMLButtonElement).disabled, "a text enables the queue");
  find("[data-test=source-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "- un", text: "Et le trois ?" }]]);
  assert.ok(find("[data-test=source-composer]") === null, "the field closes once the comment is added to the review");
});

test("a file dropped on the field goes up with the comment on its line", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, findAll, emitted } = await mount(ArtifactSource, of());
  await click(rows(findAll)[2]!.querySelector("[data-test=source-add]"));
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=source-composer] [data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
  field.value = "Voir.";
  field.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  find("[data-test=source-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "- un", text: "Voir.", files: [photo] }]]);
});

test("sent comments show under their line, the pending ones are at the rail", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [sent, { ...sent, text: "Sur le fichier entier.", line: 0, anchor: "" }] };
  const { find, findAll } = await mount(ArtifactSource, of({ deposit, queued: [{ artifact: 5, line: 4, text: "À envoyer." }, { artifact: 6, line: 4, text: "D'un autre fichier." }] }));
  const notes = findAll("[data-test=source-notes]");
  assert.equal(notes.length, 1, "only line 4 has notes");
  assert.match(notes[0]!.closest(".source__inset")!.previousElementSibling!.textContent!, /- deux/);
  assert.match(notes[0]!.querySelector("[data-test=source-note-sent]")!.textContent!, /Pourquoi deux \?/);
  assert.ok(notes[0]!.querySelector("[data-test=source-note-queued]") === null, "a pending thread is at the rail");
  assert.ok(!notes[0]!.textContent!.includes("autre fichier"));
  assert.ok(!find("[data-test=source]")!.textContent!.includes("fichier entier"), "a comment of the artifact as a whole is not a line's");
});

test("a sent comment whose line no longer says what it did is drawn at the end, as of an older version", async () => {
  const gone = { ...sent, text: "Ligne changée.", line: 3, anchor: "- trois" };
  const past = { ...sent, text: "Ligne disparue.", line: 9, anchor: "- neuf" };
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [sent, gone, past] };
  const { findAll } = await mount(ArtifactSource, of({ deposit }));
  const here = findAll("[data-test=source-note-sent]");
  assert.equal(here.length, 1, "only the comment whose line is as it was stays under it");
  assert.match(here[0]!.textContent!, /Pourquoi deux/);
  const old = findAll("[data-test=source-note-old]");
  assert.deepEqual(old.map((o) => /ligne (\d+)/.exec(o.textContent!)![1]), ["3", "9"]);
  assert.match(old[0]!.textContent!, /ancienne version/);
  assert.match(old[0]!.textContent!, /- trois/);
});

test("the Formatted view is a page to read: the root and each unit's text carry md--page", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ formatted: true }));
  assert.ok(find(".md-units.md--page"), "the root is a page");
  assert.ok(findAll(".md-units .md").length > 0 && findAll(".md-units .md").every((e) => e.classList.contains("md--page")));
});

test("the Formatted view says its first and its last unit, whose outer margins the sheet drops; a thread under the last one keeps its own", async () => {
  const ends = (findAll: (s: string) => Element[]) => findAll(".md-units .md").map((e) => [e.hasAttribute("data-first"), e.hasAttribute("data-last")]);
  assert.deepEqual(ends((await mount(ArtifactSource, of({ formatted: true }))).findAll), [[true, false], [false, false], [false, true]]);
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [sent] };
  assert.deepEqual(ends((await mount(ArtifactSource, of({ formatted: true, deposit }))).findAll), [[true, false], [false, false], [false, false]]);
});

test("a capture has no margin: the rows are read, none is commentable", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ form: "captures" }));
  assert.equal(rows(findAll).length, 4);
  assert.ok(find("[data-test=source-add]") === null);
});

test("a diff is tinted by what its lines begin with", async () => {
  const { findAll } = await mount(ArtifactSource, of({ diff: true, lines: ["@@ -1 +1 @@", "-ancien", "+nouveau", " tel quel"] }));
  assert.deepEqual(rows(findAll).map((r) => r.getAttribute("data-kind")), ["hunk", "del", "add", null]);
});

test("a .py deposit is drawn in colour in the Source view, and marking a row works as before", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, name: "core/x.py" };
  const { findAll, emitted } = await mount(ArtifactSource, of({ deposit, lines: ["def f():", "    return None", ""] }));
  assert.ok(rows(findAll)[0]!.querySelector("code [data-tok=keyword]"));
  assert.deepEqual(rows(findAll).map((r) => r.querySelector("code")!.textContent), ["def f():", "    return None", " "]);
  assert.ok(rows(findAll).every((r) => r.getAttribute("data-kind") === null));
  await click(rows(findAll)[1]!.querySelector("[data-test=source-add]"));
  assert.equal(findAll("[data-test=source-composer]").length, 1);
  assert.equal(emitted.comment, undefined);
});

test("each row is an anchor, L<n>, so that the buffer can lead to its line", async () => {
  const { findAll } = await mount(ArtifactSource, of());
  assert.deepEqual(rows(findAll).map((r) => r.id), ["L1", "L2", "L3", "L4"]);
});

const tick = () => new Promise((r) => setTimeout(r, 0));
const press = async (el: Element, type: string, init: MouseEventInit = {}) => {
  el.dispatchEvent(new MouseEvent(type, { bubbles: type !== "pointerleave", cancelable: true, button: 0, ...init }));
  await tick();
};
const shiftClick = async (el: Element | null) => { el!.dispatchEvent(new MouseEvent("click", { bubbles: true, shiftKey: true, cancelable: true })); await tick(); };
const write = async (find: (s: string) => Element | null, text: string) => {
  const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
  field.value = text;
  field.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=source-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
};
const MD = ["# Cadrage", "", "Un para", "graphe.", "", "- un", "- deux"];
const blocks = (findAll: (s: string) => Element[]) => findAll("[data-view=formatted] [data-test=source-row]");

test("shift-click on a second « + » marks a range of lines, and the comment carries line and end_line", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of());
  await click(rows(findAll)[0]!.querySelector("[data-test=source-add]"));
  await shiftClick(rows(findAll)[2]!.querySelector("[data-test=source-add]"));
  assert.equal(findAll("[data-range]").length, 3);
  assert.equal(find("[data-test=source-span]")!.textContent, "lignes 1–3");
  await write(find, "Tout ça.");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 1, end_line: 3, quote: "# Cadrage", text: "Tout ça." }]]);
});

test("a drag that starts on a « + » marks the lines it goes over; pressing on the text starts nothing", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of());
  assert.equal((await (async () => { const e = new MouseEvent("pointerdown", { bubbles: true, cancelable: true, button: 0 }); rows(findAll)[1]!.querySelector("code")!.dispatchEvent(e); await tick(); return e; })()).defaultPrevented, false);
  await press(rows(findAll)[1]!.querySelector("[data-test=source-add]")!, "pointerdown");
  await press(rows(findAll)[3]!.querySelector("code")!, "pointerover");
  await press(rows(findAll)[3]!, "pointerup");
  assert.equal(find("[data-test=source-span]")!.textContent, "lignes 2–4");
  await write(find, "Ces lignes.");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 2, end_line: 4, quote: "", text: "Ces lignes." }]]);
});

test("a drag ending on its first line is a click's, and leaving the text puts back what was marked", async () => {
  const { findAll, find } = await mount(ArtifactSource, of());
  await press(rows(findAll)[1]!.querySelector("[data-test=source-add]")!, "pointerdown");
  await press(rows(findAll)[1]!, "pointerup");
  assert.equal(findAll("[data-range]").length, 0);
  await press(rows(findAll)[1]!.querySelector("[data-test=source-add]")!, "pointerdown");
  await press(rows(findAll)[3]!, "pointerover");
  await press(find("[data-test=source]")!, "pointerleave");
  assert.equal(findAll("[data-range]").length, 0);
});

test("the − and + of the field shorten and lengthen the range by a unit, for a touch screen", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of());
  await click(rows(findAll)[1]!.querySelector("[data-test=source-add]"));
  assert.ok((find("[data-test=source-shrink]") as HTMLButtonElement).disabled);
  await click(find("[data-test=source-grow]"));
  await click(find("[data-test=source-grow]"));
  assert.equal(find("[data-test=source-span]")!.textContent, "lignes 2–4");
  assert.ok((find("[data-test=source-grow]") as HTMLButtonElement).disabled, "the last line is the end");
  await click(find("[data-test=source-shrink]"));
  await write(find, "Deux.");
  assert.deepEqual(emitted.comment?.[0]?.[0], { artifact: 5, line: 2, end_line: 3, quote: "", text: "Deux." });
});

test("a note shows under the unit that holds its last line, the same in both views", async () => {
  const range = { ...sent, line: 3, end_line: 4, anchor: "- un", text: "Sur le bloc." };
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [{ ...range, anchor: "Un para" }] };
  const asSource = await mount(ArtifactSource, of({ deposit, lines: MD }));
  const inSource = asSource.findAll("[data-test=source-row],[data-test=source-notes]").map((e) => e.getAttribute("data-test") + ":" + (e.textContent ?? "").slice(0, 12));
  assert.match(inSource[4]!, /^source-notes/, "under line 4");
  assert.equal(inSource[3]!.startsWith("source-row"), true);
  const asMarkdown = await mount(ArtifactSource, of({ deposit, lines: MD, formatted: true }));
  const para = blocks(asMarkdown.findAll).find((b) => b.getAttribute("data-from") === "3")!;
  assert.match(para.nextElementSibling?.textContent ?? "", /Sur le bloc\./);
  assert.match(para.nextElementSibling?.textContent ?? "", /lignes 3 à 4/);
  assert.equal(asSource.find("[data-test=source-notes]")!.textContent, para.nextElementSibling!.textContent);
});

test("a file with no margin has no « + » in either view: its numbers are read, none is a gesture", async () => {
  for (const formatted of [false, true]) {
    const bare = await mount(ArtifactSource, of({ form: "link", lines: MD, formatted }));
    assert.equal(bare.find("[data-test=source-add]"), null);
    assert.equal(bare.find("[data-test=source-n]"), null);
    assert.equal(bare.find("[data-test=source-hint]"), null);
    assert.equal(bare.findAll(".source__n").length, formatted ? 0 : 7, "the Source view reads its numbers, the Formatted one has none");
    assert.equal(bare.findAll("[data-test=source-row]").length, formatted ? 4 : 7);
    bare.unmount();
  }
});

test("the Formatted view has no gutter and no hint to hover; the Source view keeps its numbers, its « + » and its hint", async () => {
  const lines = await mount(ArtifactSource, of({ lines: MD }));
  const doc = await mount(ArtifactSource, of({ lines: MD, formatted: true }));
  assert.deepEqual(lines.findAll("[data-test=source-n]").map((n) => n.textContent!.trim()), ["1", "2", "3", "4", "5", "6", "7"]);
  assert.equal(lines.findAll("[data-test=source-add]").length, 7);
  assert.equal(doc.findAll("[data-test=source-n]").length, 0);
  assert.equal(doc.findAll("[data-test=source-add]").length, 0);
  assert.equal(doc.find(".source__n"), null);
  assert.deepEqual(blocks(doc.findAll).map((b) => [b.getAttribute("data-from"), b.getAttribute("data-to")]), [["1", "1"], ["3", "4"], ["6", "6"], ["7", "7"]]);
  assert.equal(lines.find("[data-test=source-hint]")!.textContent, "Survolez et cliquez sur + · Maj+clic ou glisser pour une plage · ou sélectionnez un passage");
  assert.equal(doc.find("[data-test=source-hint]"), null);
  assert.equal(doc.find("[data-test=source-row] h3")!.textContent, "Cadrage");
  assert.equal(doc.findAll("[data-test=source-row] ul li").length, 2);
  assert.equal((lines.find("[data-test=source]") as HTMLElement).style.getPropertyValue("--sk-source-digits"), "3");
  assert.equal((doc.find("[data-test=source]") as HTMLElement).style.getPropertyValue("--sk-source-digits"), "");
  lines.unmount();
  doc.unmount();
});

test("an address #L4 brings the Formatted view to the block 3–4", async () => {
  const seen: string[] = [];
  const proto = Element.prototype as unknown as { scrollIntoView?: () => void };
  const old = proto.scrollIntoView;
  Object.defineProperty(proto, "scrollIntoView", { configurable: true, writable: true, value: function (this: Element) { seen.push(this.id); } });
  const hash = location.hash;
  location.hash = "#L4";
  const { unmount } = await mount(ArtifactSource, of({ lines: MD, formatted: true }));
  location.hash = hash;
  proto.scrollIntoView = old;
  assert.deepEqual(seen, ["L3"]);
  unmount();
});

test("a click on a number marks its line, shift-click on another marks the range, and a « + » inside it opens the field on it all", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of());
  const number = (i: number) => rows(findAll)[i]!.querySelector("[data-test=source-n]");
  await click(number(0));
  assert.equal(findAll("[data-range]").length, 1);
  assert.equal(find("[data-test=source-composer]"), null, "a number points, it opens nothing");
  await shiftClick(number(2));
  assert.equal(findAll("[data-range]").length, 3);
  assert.equal(find("[data-test=source-composer]"), null);
  await click(rows(findAll)[1]!.querySelector("[data-test=source-add]"));
  assert.equal(find("[data-test=review-form-head]")!.textContent, "Commenter les lignes 1 à 3");
  await write(find, "Ces trois.");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 1, end_line: 3, quote: "# Cadrage", text: "Ces trois." }]]);
  await click(number(3));
  await click(number(3));
  assert.equal(findAll("[data-range]").length, 0, "a second click on the one line marked unmarks it");
});

const reviewing = (items: object[], numbers: number[], focus: number | null = null) => {
  const said: { hover: (number | null)[]; reveal: number[] } = { hover: [], reveal: [] };
  const review = (f: number | null, target: { index: number } | null = null) => ({ items, numbers, focus: f, target, hover: (i: number | null) => { said.hover.push(i); }, reveal: (i: number) => { said.reveal.push(i); } });
  return { review: review(focus), said, give: (f: number | null, target: { index: number } | null = null) => review(f, target) };
};

test("415:C10 a pending thread is no longer drawn under its line, its number is", async () => {
  const queued = [{ artifact: 6, line: 1, text: "D'un autre fichier.", type: "framing", version: 1 }, { artifact: 5, line: 3, end_line: 4, text: "À reprendre.", type: "framing", version: 1 }];
  const { find, findAll } = await mount(ArtifactSource, of({ queued, review: reviewing(queued, [7, 3]).review }));
  assert.ok(find("[data-test=source-note-queued]") === null);
  assert.ok(find("[data-test=source-notes]") === null, "nothing is inserted under a unit for a pending thread");
  assert.equal(find("[data-test=source-waiting]")!.textContent, "1 en attente");
  const tags = findAll("[data-test=source-tag]");
  assert.deepEqual(tags.map((t) => t.textContent), ["3"], "the number of the item, at the end of its unit, none for another file's");
  assert.equal(tags[0]!.closest("[data-test=source-row]")!.getAttribute("data-from"), "4", "at the end of the passage");
  assert.deepEqual(findAll("[data-pending]").map((e) => e.getAttribute("data-from")), ["3", "4"], "the whole passage is tinted");
});

test("415:C10 focus from the rail tints the passage ; hovering the passage emits its items", async () => {
  const queued = [{ artifact: 5, line: 3, text: "À reprendre.", type: "framing", version: 1 }, { artifact: 5, line: 3, text: "Et ça.", type: "framing", version: 1 }, { artifact: 5, line: 4, text: "Autre.", type: "framing", version: 1 }];
  const r = reviewing(queued, [1, 2, 3]);
  const { findAll, set } = await mount(ArtifactSource, of({ queued, review: r.review }));
  assert.equal(findAll("[data-focus]").length, 0);
  await set({ review: r.give(1) });
  assert.deepEqual(findAll("[data-focus]").map((e) => e.getAttribute("data-from")), ["3"]);
  rows(findAll)[2]!.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
  assert.deepEqual(r.said.hover, [0], "the first item of the passage");
  rows(findAll)[0]!.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
  assert.deepEqual(r.said.hover, [0, null]);
  await click(findAll("[data-test=source-tag]")[0]!);
  assert.deepEqual(r.said.reveal, [0]);
});

test("415:C10 the rail asking for an item brings its unit up, and a band that holds it unfolds", async () => {
  const lines = Array.from({ length: 30 }, (_, i) => `ligne ${i + 1}`);
  const revision = { against: 1, added: 1, removed: 0, rows: lines.map((text, i) => ({ kind: i === 0 ? "add" : "ctx", old: i === 0 ? null : i, new: i + 1, text, words: [] })) };
  const queued = [{ artifact: 5, line: 15, text: "Là.", type: "framing", version: 2 }];
  const r = reviewing(queued, [1]);
  const { find, findAll, set } = await mount(ArtifactSource, of({ lines, queued, revision, version: 2, review: r.review }));
  assert.ok(findAll("[data-test=source-fold]").length > 0, "the unchanged lines are folded");
  assert.ok(find("#L15") === null);
  await set({ review: r.give(null, { index: 0 }) });
  await new Promise((res) => setTimeout(res, 0));
  assert.ok(find("#L15") !== null, "the band is unfolded");
  assert.equal(find("#L15")!.getAttribute("data-pulse"), "true");
});

const ask = (find: (s: string) => Element | null) => find("[data-test=source-ask]") as HTMLButtonElement | null;
/** The bar is a direct child of the root, outside the table: no row's CSS moves it. */
const assertBarOnRoot = (find: (s: string) => Element | null, button: Element) => {
  const bar = button.closest(".source__bar") as HTMLElement;
  assert.ok(bar, "the buttons sit in the bar");
  assert.ok(bar.parentElement === find("[data-test=source]"), "the bar is a child of the root");
  assert.equal(find(".source__table")!.contains(bar), false, "the bar is outside the table");
  assert.match(bar.style.left, /^-?\d+(\.\d+)?px$/);
  assert.match(bar.style.top, /^-?\d+(\.\d+)?px$/);
};
const SEL = ["# Cadrage", "", "Un para", "graphe.", "", "- un", "- deux", "- trois"];
const cellOf = (findAll: (s: string) => Element[], from: string) => findAll("[data-view=formatted] [data-test=source-row]").find((b) => b.getAttribute("data-from") === from)!;

test("a selection from the middle of a paragraph to a list item offers « Commenter les lignes 3 à 7 », and a click opens the field under that item", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  assert.equal(ask(find), null);
  await select(textIn(cellOf(findAll, "3"), "Un para"), 3, textIn(cellOf(findAll, "7"), "deux"), 2);
  const button = ask(find)!;
  assert.ok(button, "the button appears");
  assert.match(button.textContent!, /Commenter/);
  assert.equal(button.getAttribute("aria-label"), "Commenter les lignes 3 à 7");
  assert.equal(find("[data-test=source-composer]"), null, "a selection alone opens nothing");
  assert.equal(cellOf(findAll, "3").hasAttribute("data-range"), true);
  assertBarOnRoot(find, button);
  await click(button);
  assert.ok(find("[data-test=source-composer]"));
  assert.equal(cellOf(findAll, "7").nextElementSibling!.contains(find("[data-test=source-composer]")), true);
  assert.equal(ask(find), null, "the button goes once used");
  await write(find, "Du para à l'item.");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, end_line: 7, quote: "Un para", text: "Du para à l'item.", excerpt: "paragraphe.\nun\nde" }]]);
});

test("the next block taken at offset 0 by a triple-click is not taken", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  await select(textIn(cellOf(findAll, "1"), "Cadrage"), 0, textIn(cellOf(findAll, "3"), "Un para"), 0);
  assert.equal(ask(find)!.getAttribute("aria-label"), "Commenter la ligne 1");
});

test("in the Source view the selection of lines 2 to 4 gives line 2, end_line 4", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: ["a", "bb", "cc", "dd", "e"] }));
  await select(textIn(rows(findAll)[1]!, "bb"), 0, textIn(rows(findAll)[3]!, "dd"), 2);
  assertBarOnRoot(find, ask(find)!);
  await click(ask(find));
  await write(find, "Trois lignes.");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 2, end_line: 4, quote: "bb", text: "Trois lignes.", excerpt: "bb\ncc\ndd" }]]);
});

test("Escape, or a selection that ends, takes the button away", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  await select(textIn(cellOf(findAll, "3"), "Un para"), 0, textIn(cellOf(findAll, "3"), "graphe"), 3);
  assert.ok(ask(find));
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(ask(find), null);
  assert.equal(cellOf(findAll, "3").hasAttribute("data-range"), false);
  await select(textIn(cellOf(findAll, "3"), "Un para"), 0, textIn(cellOf(findAll, "3"), "Un para"), 2);
  assert.ok(ask(find));
  await unselect();
  assert.equal(ask(find), null);
});

test("a selection outside the table, or in a thread, offers nothing, and neither does a file with no margin", async () => {
  const outside = await mount(ArtifactSource, of({ lines: SEL }));
  await select(outside.find(".source__name")!.firstChild!, 0, outside.find(".source__name")!.firstChild!, 3);
  assert.equal(ask(outside.find), null);
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [{ ...sent, line: 4, anchor: "graphe." }] };
  const thread = await mount(ArtifactSource, of({ deposit, lines: SEL, formatted: true }));
  const note = thread.find("[data-test=source-note-sent]")!;
  await select(note.firstChild!, 0, note.lastChild!, 1);
  assert.equal(ask(thread.find), null);
  const bare = await mount(ArtifactSource, of({ form: "link", lines: SEL, formatted: true }));
  await select(textIn(cellOf(bare.findAll, "3"), "Un para"), 0, textIn(cellOf(bare.findAll, "3"), "graphe"), 3);
  assert.equal(ask(bare.find), null);
});

test("the button's pointerdown is default-prevented, so the selection survives until the click", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  await select(textIn(cellOf(findAll, "3"), "Un para"), 0, textIn(cellOf(findAll, "3"), "graphe"), 3);
  const down = new Event("pointerdown", { bubbles: true, cancelable: true });
  ask(find)!.dispatchEvent(down);
  assert.equal(down.defaultPrevented, true);
});

test("a mouse press on the table hides the button until the pointer is up; a touch press then pointercancel does not lock it", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  const table = find("[data-view=formatted] .source__table, .source__table")!;
  const press = (type: string, pointerType: string) => { const e = new Event(type, { bubbles: true, cancelable: true }); Object.assign(e, { pointerType, button: 0 }); (type === "pointerdown" ? cellOf(findAll, "3") : document).dispatchEvent(e); };
  await select(textIn(cellOf(findAll, "3"), "Un para"), 0, textIn(cellOf(findAll, "3"), "graphe"), 3);
  press("pointerdown", "mouse");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(ask(find), null, "hidden while the mouse is down");
  await select(textIn(cellOf(findAll, "3"), "Un para"), 0, textIn(cellOf(findAll, "6"), "un"), 1);
  assert.equal(ask(find), null, "nothing recomputed until the pointer is up");
  press("pointerup", "mouse");
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(ask(find)!.getAttribute("aria-label"), "Commenter les lignes 3 à 6");
  assert.ok(table);
  await unselect();
  press("pointerdown", "touch");
  press("pointercancel", "touch");
  await select(textIn(cellOf(findAll, "7"), "deux"), 0, textIn(cellOf(findAll, "7"), "deux"), 2);
  assert.ok(ask(find), "a long touch press is not blocked");
});

test("the − and + of the field adjust a range opened by selection", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  await select(textIn(cellOf(findAll, "3"), "Un para"), 0, textIn(cellOf(findAll, "6"), "un"), 1);
  await click(ask(find));
  assert.equal(find("[data-test=source-span]")!.textContent, "lignes 3–6");
  await click(find("[data-test=source-grow]"));
  assert.equal(find("[data-test=source-span]")!.textContent, "lignes 3–7");
});

test("Formatted: a selection, « Commenter », 👎 and Échap emit the passage with its mark alone", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  await select(textIn(cellOf(findAll, "3"), "Un para"), 3, textIn(cellOf(findAll, "7"), "deux"), 2);
  await click(ask(find));
  await click(find("[data-test=review-form-adjust]"));
  find("[data-test=source-composer] textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, end_line: 7, quote: "Un para", text: "", mark: "adjust", excerpt: "paragraphe.\nun\nde" }]]);
});

test("Source: « + » then 👍 emits the line with its mark at once", async () => {
  const { findAll, find, emitted } = await mount(ArtifactSource, of());
  await click(rows(findAll)[2]!.querySelector("[data-test=source-add]"));
  await click(find("[data-test=review-form-conform]"));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "- un", text: "", mark: "conform" }]]);
});

test("a diff, and a text that is not markdown, offer no 👍 👎", async () => {
  const diff = await mount(ArtifactSource, of({ diff: true }));
  await click(rows(diff.findAll)[2]!.querySelector("[data-test=source-add]"));
  assert.ok(diff.find("[data-test=source-composer]"));
  assert.equal(diff.find("[data-test=review-form-conform]"), null);
  const plain = await mount(ArtifactSource, of({ deposit: { ...FRAMING.versions[1]!.deposits[0]!, name: "notes.txt" } }));
  await click(rows(plain.findAll)[2]!.querySelector("[data-test=source-add]"));
  assert.ok(plain.find("[data-test=source-composer]"));
  assert.equal(plain.find("[data-test=review-form-adjust]"), null);
});

test("a sent mark on a line says « validée » in the text, a waiting one is at the rail", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [{ ...sent, text: "", mark: "conform" }] };
  const { findAll } = await mount(ArtifactSource, of({ deposit, queued: [{ artifact: 5, line: 4, text: "", mark: "adjust" }] }));
  const words = findAll(".card-thread__mark").map((m) => m.textContent!.trim());
  assert.deepEqual(words, ["validée"]);
});

const PROPOSED = ["# Cadrage", "", "- [P1] un", "- [P2] deux", "- [P3] trois"];
const proposals = [{ id: "P1", line: 3, text: "un", mark: null }, { id: "P2", line: 4, text: "deux", mark: null }, { id: "P3", line: 5, text: "trois", mark: null }];
const proposed = (more = {}, marks: Record<string, "conform" | "adjust"> = {}) =>
  of({ lines: PROPOSED, deposit: { ...FRAMING.versions[1]!.deposits[0]!, proposals: proposals.map((p) => ({ ...p, mark: marks[p.id] ?? null })) }, ...more });
const judge = (el: Element, mark: "conform" | "adjust") => el.querySelector(`[data-test=proposal-${mark}]`);

test("a text with proposals says how many there are and how many are left to settle", async () => {
  const { find } = await mount(ArtifactSource, proposed());
  assert.match(find("[data-test=source-tally]")!.textContent!, /3.*3/);
  const some = await mount(ArtifactSource, proposed({ queued: [{ artifact: 5, line: 3, text: "", mark: "conform" }] }, { P2: "adjust" }));
  assert.match(some.find("[data-test=source-tally]")!.textContent!, /3.*1/, "a mark in the deposit and one waiting both settle");
});

test("a text with no proposal has no tally and no ✓ ✗", async () => {
  const { find, findAll } = await mount(ArtifactSource, of());
  assert.equal(find("[data-test=source-tally]"), null);
  assert.equal(findAll("[data-test=proposal-conform]").length, 0);
});

test("✓ on a proposal puts its mark in the buffer at once", async () => {
  const { findAll, emitted } = await mount(ArtifactSource, proposed());
  await click(judge(rows(findAll)[3]!, "conform"));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 4, quote: "- [P2] deux", text: "", mark: "conform" }]]);
  assert.equal(judge(rows(findAll)[1]!, "conform"), null, "a line that is no proposal has none");
});

test("a second ✓ on a waiting ✓ takes it out of the buffer", async () => {
  const { findAll, emitted } = await mount(ArtifactSource, proposed({ queued: [{ artifact: 5, line: 4, text: "", mark: "conform" }] }));
  await click(judge(rows(findAll)[3]!, "conform"));
  assert.deepEqual(emitted.discard, [[0]]);
  assert.equal(emitted.comment, undefined);
});

test("✗ opens the field with « invalidée » armed", async () => {
  const { findAll, find, emitted } = await mount(ArtifactSource, proposed());
  await click(judge(rows(findAll)[4]!, "adjust"));
  assert.ok(find("[data-test=review-form-armed]"), "the mark is armed");
  find("[data-test=source-composer] textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 5, quote: "- [P3] trois", text: "", mark: "adjust" }]]);
});

test("a settled proposal is tinted by its mark, waiting or held", async () => {
  const { findAll } = await mount(ArtifactSource, proposed({ queued: [{ artifact: 5, line: 5, text: "", mark: "adjust" }] }, { P1: "conform" }));
  const states = rows(findAll).map((r) => r.getAttribute("data-proposal"));
  assert.deepEqual(states, [null, null, "conform", "open", "adjust"]);
});

test("a proposal that keeps its mark says the version it comes from", async () => {
  const kept = of({ lines: PROPOSED, deposit: { ...FRAMING.versions[1]!.deposits[0]!, proposals: [{ ...proposals[0]!, mark: "conform", version: 1 }, proposals[1]!, proposals[2]!] } });
  const { findAll, find } = await mount(ArtifactSource, kept);
  assert.equal(rows(findAll)[2]!.querySelector("[data-test=proposal-carry]")!.textContent!.trim(), "v1");
  assert.match(find("[data-test=source-tally]")!.textContent!, /3.*2/);
});

test("a reworded proposal is to be judged again and recalls the earlier mark and its reason", async () => {
  const again = of({ lines: PROPOSED, deposit: { ...FRAMING.versions[1]!.deposits[0]!, proposals: [{ ...proposals[0]!, was: "adjust", version: 1, note: "pas de courriel" }, proposals[1]!, proposals[2]!] } });
  const { findAll } = await mount(ArtifactSource, again);
  const carry = rows(findAll)[2]!.querySelector("[data-test=proposal-carry]")!;
  assert.match(carry.textContent!, /à rejuger/);
  assert.match(carry.textContent!, /v1.*invalidée.*pas de courriel/);
});

const BULLETS = ["- a", "- b", "  - c"];
const group = (findAll: (s: string) => Element[], from: number) => rows(findAll).find((r) => r.getAttribute("data-from") === String(from))!;
const gesture = (el: Element, which: "conform" | "adjust" | "talk") => el.querySelector(`[data-test=${which === "talk" ? "source-talk" : `proposal-${which}`}]`);
const pressed = (el: Element, which: "conform" | "adjust") => gesture(el, which)!.getAttribute("aria-pressed");
const bulleted = (lines: string[], more = {}) => of({ lines, formatted: true, ...more });
async function page(props: Record<string, unknown>) {
  const m = await mount(ArtifactSource, props);
  let queued = [...((props.queued as never[]) ?? [])] as Parameters<typeof cardFeedbackAdded>[0];
  let comments = 0, discards = 0;
  const sync = async () => {
    for (const [c] of (m.emitted.comment ?? []).slice(comments)) queued = cardFeedbackAdded(queued, { type: "framing", version: 1, ...(c as object) } as never);
    for (const [i] of (m.emitted.discard ?? []).slice(discards)) queued = queued.filter((_, at) => at !== i);
    comments = m.emitted.comment?.length ?? 0;
    discards = m.emitted.discard?.length ?? 0;
    await m.set({ queued });
  };
  const hit = async (el: Element | null) => { await click(el); await sync(); };
  const escape = async () => { m.find("[data-test=source-composer] textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); await tick(); await sync(); };
  return { ...m, hit, escape, buffer: () => queued };
}

test("329:C1 every bullet, sub-items too, carries ✓ ✗ 💬; ✓ puts its mark in the buffer, and a second ✓ takes it out", async () => {
  const { findAll, hit, emitted } = await page(bulleted(BULLETS));
  assert.deepEqual(rows(findAll).map((r) => [r.getAttribute("data-from"), !!gesture(r, "conform"), !!gesture(r, "adjust"), !!gesture(r, "talk")]), [["1", true, true, true], ["2", true, true, true], ["3", true, true, true]]);
  await hit(gesture(group(findAll, 3), "conform"));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "  - c", text: "", mark: "conform" }]]);
  assert.equal(pressed(group(findAll, 3), "conform"), "true");
  await hit(gesture(group(findAll, 3), "conform"));
  assert.deepEqual(emitted.discard, [[0]]);
  assert.equal(pressed(group(findAll, 3), "conform"), "false");
});

test("329:C1 an item on several lines emits its whole span", async () => {
  const { findAll, hit, emitted } = await page(bulleted(["- a", "  suite", "- b"]));
  await hit(gesture(group(findAll, 1), "conform"));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 1, end_line: 2, quote: "- a", text: "", mark: "conform" }]]);
});

test("329:C2 ✓ then ✗ leaves one mark, ✗ ; ✗ then ✓ leaves ✓ ; a comment with no mark stays, and nothing is discarded", async () => {
  const talk = { artifact: 5, line: 2, text: "Pourquoi ?", type: "framing", version: 1 };
  const one = await page(bulleted(BULLETS, { queued: [talk] }));
  await one.hit(gesture(group(one.findAll, 2), "conform"));
  await one.hit(gesture(group(one.findAll, 2), "adjust"));
  await one.escape();
  assert.deepEqual(one.buffer().map((i) => [i.text, i.mark ?? null]), [["Pourquoi ?", null], ["", "adjust"]]);
  assert.equal(one.emitted.discard, undefined);
  assert.deepEqual([pressed(group(one.findAll, 2), "conform"), pressed(group(one.findAll, 2), "adjust")], ["false", "true"]);
  const two = await page(bulleted(BULLETS, { queued: [talk] }));
  await two.hit(gesture(group(two.findAll, 2), "adjust"));
  await two.escape();
  await two.hit(gesture(group(two.findAll, 2), "conform"));
  assert.deepEqual(two.buffer().map((i) => [i.text, i.mark ?? null]), [["Pourquoi ?", null], ["", "conform"]]);
  assert.equal(two.emitted.discard, undefined);
  assert.deepEqual([pressed(group(two.findAll, 2), "conform"), pressed(group(two.findAll, 2), "adjust")], ["true", "false"]);
});

test("329:C2 ✗ over a mark already sent replaces it on screen: red, ✗ alone pressed", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [{ ...sent, text: "", mark: "conform", line: 2, anchor: "- b" }] };
  const { findAll, hit, escape } = await page(bulleted(BULLETS, { deposit }));
  assert.equal(group(findAll, 2).getAttribute("data-mark"), "conform");
  await hit(gesture(group(findAll, 2), "adjust"));
  await escape();
  assert.equal(group(findAll, 2).getAttribute("data-mark"), "adjust");
  assert.deepEqual([pressed(group(findAll, 2), "conform"), pressed(group(findAll, 2), "adjust")], ["false", "true"]);
});

test("329:C3 ✗ opens the field with « invalidée » armed and Échap emits the mark alone; 💬 opens it with no mark, even right after ✗", async () => {
  const { find, findAll, hit, escape, emitted } = await page(bulleted(BULLETS));
  await hit(gesture(group(findAll, 2), "adjust"));
  assert.ok(find("[data-test=review-form-armed]"), "the mark is armed");
  await hit(gesture(group(findAll, 2), "talk"));
  assert.equal(find("[data-test=review-form-armed]"), null, "💬 after ✗ does not leave the field armed");
  assert.match(find("[data-test=source-span]")!.textContent!, /ligne 2/);
  assert.equal(emitted.comment, undefined, "nothing is emitted by 💬");
  await hit(gesture(group(findAll, 2), "adjust"));
  await escape();
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 2, quote: "- b", text: "", mark: "adjust" }]]);
});

test("329:C4 a mark already sent tints its line, and without a [Pn] there is no tally", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [{ ...sent, text: "", mark: "adjust", line: 2, anchor: "- b" }] };
  const { find, findAll } = await mount(ArtifactSource, bulleted(BULLETS, { deposit }));
  assert.deepEqual(rows(findAll).map((r) => r.getAttribute("data-mark")), [null, "adjust", null]);
  assert.equal(rows(findAll).filter((r) => r.hasAttribute("data-proposal")).length, 0, "data-proposal stays for [Pn]");
  assert.equal(find("[data-test=source-tally]"), null);
});

test("329:C5 only [Pn] is counted: ✓ on a plain bullet leaves the tally, ✓ on the proposal settles it", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, proposals: [{ id: "P1", line: 1, text: "x", mark: null }] };
  const { find, findAll, hit } = await page(bulleted(["- [P1] x", "- y"], { deposit }));
  assert.equal(find("[data-test=source-tally] .source__margin-word")!.textContent, "1 à trancher");
  await hit(gesture(group(findAll, 2), "conform"));
  assert.equal(find("[data-test=source-tally] .source__margin-word")!.textContent, "1 à trancher");
  await hit(gesture(group(findAll, 1), "conform"));
  assert.equal(find("[data-test=source-tally] .source__margin-word")!.textContent, "0 à trancher");
});

test("329:C6 the gestures sit outside the text, reachable by Tab, and a selection of the whole line still says its line", async () => {
  const { find, findAll } = await mount(ArtifactSource, bulleted(["# T", "", "- un", "- deux"]));
  const row = group(findAll, 4);
  assert.equal(row.querySelector(".source__cell .source__judge"), null, "the group is not in the selection's cell");
  assert.ok(row.querySelector(":scope > .source__judge"));
  assert.equal(row.querySelectorAll(".source__judge button[tabindex]").length, 0, "no button leaves the tab order");
  await select(textIn(row, "deux"), 0, row, row.childNodes.length);
  assert.equal(ask(find)!.getAttribute("aria-label"), "Commenter la ligne 4");
});

test("329:C7 the item that follows a fenced block is still a bullet with its gestures", async () => {
  const V1 = ["# Plan", "", "- un", "  suite de un", "  - sous", "- deux", "", "1. Lancer :", "   ```bash", "   pnpm test", "", "   pnpm lint", "   ```", "2. Vérifier", "", "Fin."];
  const { findAll } = await mount(ArtifactSource, bulleted(V1));
  const ends = rows(findAll).map((r) => [r.getAttribute("data-from"), r.getAttribute("data-to")]);
  assert.deepEqual(ends.slice(-3), [["8", "13"], ["14", "14"], ["16", "16"]]);
  for (const from of [8, 14]) assert.ok(gesture(group(findAll, from), "talk"), `the item at ${from} has its group`);
  assert.equal(gesture(group(findAll, 16), "talk"), null, "a paragraph has none");
});

test("329:C11 ✗ pressed on the bullet whose field holds a draft arms it and keeps the draft, in the same field", async () => {
  const { find, findAll, hit, escape, emitted } = await page(bulleted(BULLETS));
  await hit(gesture(group(findAll, 2), "talk"));
  const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
  field.value = "Pourquoi deux ?";
  field.dispatchEvent(new Event("input"));
  await tick();
  await hit(gesture(group(findAll, 2), "adjust"));
  assert.ok(find("[data-test=review-form-armed]"), "the mark is armed");
  assert.ok(find("[data-test=source-composer] textarea") === field, "the field is not made again");
  assert.equal((find("[data-test=source-composer] textarea") as HTMLTextAreaElement).value, "Pourquoi deux ?");
  await escape();
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 2, quote: "- b", text: "Pourquoi deux ?", mark: "adjust" }]]);
});

test("329:C11 a gesture on another bullet leaves the field open elsewhere as it is", async () => {
  const { find, findAll, hit } = await page(bulleted(BULLETS, { queued: [{ artifact: 5, line: 3, text: "À corriger." }] }));
  await hit(gesture(group(findAll, 1), "talk"));
  const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
  field.value = "En cours.";
  field.dispatchEvent(new Event("input"));
  await tick();
  await hit(gesture(group(findAll, 1), "adjust"));
  assert.equal(findAll("[data-test=source-composer]").length, 1, "the field open elsewhere stays");
});

test("329:C12 ✓ on a bullet whose ✓ is already sent adds nothing; over a waiting ✗ it still replaces it", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [{ ...sent, text: "", mark: "conform", line: 2, anchor: "- b" }] };
  const held = await page(bulleted(BULLETS, { deposit }));
  await held.hit(gesture(group(held.findAll, 2), "conform"));
  assert.equal(held.emitted.comment, undefined);
  assert.equal(held.emitted.discard, undefined);
  assert.equal(pressed(group(held.findAll, 2), "conform"), "true");
  const over = await page(bulleted(BULLETS, { deposit, queued: [{ artifact: 5, line: 2, text: "", mark: "adjust" }] }));
  await over.hit(gesture(group(over.findAll, 2), "conform"));
  assert.equal(over.emitted.comment?.length, 1, "a ✓ over a waiting ✗ is a new mark");
});

test("329:C10 the group of a proposal that recalls an earlier mark is beside the text, not in its cell", async () => {
  const again = bulleted(["- [P1] x"], { deposit: { ...FRAMING.versions[1]!.deposits[0]!, proposals: [{ id: "P1", line: 1, text: "x", mark: null, was: "adjust", version: 1, note: "pas de courriel" }] } });
  const { findAll } = await mount(ArtifactSource, again);
  const row = group(findAll, 1);
  assert.ok(row.querySelector(":scope > .source__judge [data-test=proposal-carry]"), "the label is in the group, a child of the row");
  assert.equal(row.querySelector(".source__cell [data-test=proposal-carry]"), null);
});

const NEW = ["# Cadrage", "- un", "- DEUX", "- trois"];
const REVISION = {
  against: 1, added: 1, removed: 1,
  rows: [
    { kind: "ctx", old: 1, new: 1, text: "# Cadrage" },
    { kind: "ctx", old: 2, new: 2, text: "- un" },
    { kind: "del", old: 3, new: null, text: "- deux" },
    { kind: "add", old: null, new: 3, text: "- DEUX" },
    { kind: "ctx", old: 4, new: 4, text: "- trois" },
  ],
};
const changed = (more = {}) => of({ lines: NEW, revision: REVISION, version: 2, ...more });
const all = (findAll: (s: string) => Element[]) => findAll("[data-view=changes] [role=row][data-kind]");

test("415:C2 rows carry + and − and their kind, a double number and the header says v1 → v2", async () => {
  const { find, findAll } = await mount(ArtifactSource, changed());
  assert.match(find("[data-test=source-head-changes]")!.textContent!, /v1\s*→\s*v2/);
  assert.deepEqual(all(findAll).map((r) => r.getAttribute("data-kind")), ["ctx", "ctx", "del", "add", "ctx"]);
  assert.deepEqual(all(findAll).map((r) => [r.querySelector(".source__o")!.textContent!.trim(), r.querySelector(".source__n")!.textContent!.trim()]), [["1", "1"], ["2", "2"], ["3", ""], ["", "3"], ["4", "4"]]);
  assert.deepEqual(all(findAll).map((r) => r.querySelector(".source__sign")!.textContent!.trim()), ["", "", "−", "+", ""]);
});

test("415:C7 a removed row offers no + nor ✓ ✗ ; an added row comments on its v2 line", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, changed({ lines: NEW }));
  const removed = findAll("[data-kind=del]")[0]!;
  assert.ok(removed.querySelector("[data-test=source-add]") === null && removed.querySelector("[data-test=proposal-conform]") === null);
  assert.equal(removed.getAttribute("data-from"), null, "no gesture reads it");
  await click(findAll("[data-kind=add]")[0]!.querySelector("[data-test=source-add]"));
  await write(find, "Pourquoi en majuscules ?");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "- DEUX", text: "Pourquoi en majuscules ?" }]]);
});

test("415:C4 no change says so and offers to read v2 formatted", async () => {
  const { find, emitted } = await mount(ArtifactSource, changed({ revision: { against: 1, added: 0, removed: 0, rows: NEW.map((text, i) => ({ kind: "ctx", old: i + 1, new: i + 1, text })) } }));
  assert.match(find("[data-test=source-nochange]")!.textContent!, /v1/);
  assert.ok(find("[data-test=source-row]") === null);
  (find("[data-test=source-nochange] button") as HTMLElement).click();
  assert.deepEqual(emitted.formatted, [[]]);
});

const LONG = [...Array.from({ length: 12 }, (_, i) => `a${i + 1}`), "CHANGED", ...Array.from({ length: 12 }, (_, i) => `b${i + 1}`)];
const LONG_REVISION = {
  against: 1, added: 1, removed: 0,
  rows: LONG.map((text, i) => ({ kind: text === "CHANGED" ? "add" : "ctx", old: text === "CHANGED" ? null : i + 1 - (i > 12 ? 1 : 0), new: i + 1, text })),
};
const folded = (more = {}) => changed({ lines: LONG, revision: LONG_REVISION, ...more });
const drawn = (findAll: (s: string) => Element[]) => findAll("[data-view=changes] [data-test=source-row]").map((r) => r.getAttribute("data-from"));

test("415:C2 a band folds the unchanged lines beyond 3 of context, and says how many", async () => {
  const { find, findAll } = await mount(ArtifactSource, folded());
  assert.deepEqual(drawn(findAll), ["10", "11", "12", "13", "14", "15", "16"]);
  const bands = findAll("[data-test=source-fold]");
  assert.equal(bands.length, 2);
  assert.match(bands[0]!.textContent!, /9/);
  assert.ok(find("[data-test=source-fold-all]") !== null);
});

test("415:C2 a click unfolds a band, « Tout déplier » all of them, and again folds them", async () => {
  const { find, findAll } = await mount(ArtifactSource, folded());
  await click(findAll("[data-test=source-fold]")[0]!);
  assert.equal(drawn(findAll).length, 7 + 9);
  assert.equal(findAll("[data-test=source-fold]").length, 1);
  await click(find("[data-test=source-fold-all]"));
  assert.equal(drawn(findAll).length, 25);
  await click(find("[data-test=source-fold-all]"));
  assert.equal(drawn(findAll).length, 7);
});

test("415:C2 a band that holds the line the address names is unfolded", async () => {
  globalThis.location.hash = "#L3";
  try {
    const { findAll } = await mount(ArtifactSource, folded());
    assert.ok(drawn(findAll).includes("3"));
    assert.equal(findAll("[data-test=source-fold]").length, 1);
  } finally { globalThis.location.hash = ""; }
});

test("415:T4 the changed words of a pair are marked, the rest is not", async () => {
  const revision = { against: 1, added: 1, removed: 1, rows: [
    { kind: "del", old: 1, new: null, text: "le chat dort", words: [[3, 7]] },
    { kind: "add", old: null, new: 1, text: "le chien dort", words: [[3, 8]] },
  ] };
  const { findAll } = await mount(ArtifactSource, changed({ lines: ["le chien dort"], revision }));
  assert.deepEqual(findAll("[data-changed]").map((e) => e.textContent), ["chat", "chien"]);
  assert.equal(findAll("[data-kind=add] .source__cell code")[0]!.textContent, "le chien dort");
});

test("415:C2 the passage in focus unfolds the band that holds it, and the band folds back when the focus goes", async () => {
  const lines = Array.from({ length: 30 }, (_, i) => `ligne ${i + 1}`);
  const revision = { against: 1, added: 1, removed: 0, rows: lines.map((text, i) => ({ kind: i === 0 ? "add" : "ctx", old: i === 0 ? null : i, new: i + 1, text, words: [] })) };
  const queued = [{ artifact: 5, line: 15, text: "Là.", type: "framing", version: 2 }];
  const r = reviewing(queued, [1]);
  const { find, set } = await mount(ArtifactSource, of({ lines, queued, revision, version: 2, review: r.review }));
  assert.ok(find("#L15") === null, "folded");
  await set({ review: r.give(0) });
  assert.ok(find("#L15") !== null, "the focus unfolds its band");
  await set({ review: r.give(null) });
  assert.ok(find("#L15") === null, "and it folds back");
});

// The CSS Custom Highlight API, reduced to what the text asks of it: happy-dom has none, so a test brings its own.
class FakeHighlight { ranges: Range[]; constructor(...ranges: Range[]) { this.ranges = ranges; } }
const withHighlights = async (run: (registry: Map<string, FakeHighlight>) => Promise<void>) => {
  const g = globalThis as Record<string, unknown>;
  const [css, highlight] = [g.CSS, g.Highlight];
  const registry = new Map<string, FakeHighlight>();
  g.CSS = Object.assign(Object.create(css ?? null), { highlights: registry });
  g.Highlight = FakeHighlight;
  try { await run(registry); } finally { g.CSS = css; g.Highlight = highlight; }
};
const waiting = (extra = {}) => ({ artifact: 5, line: 3, quote: "- un", text: "Pourquoi ?", type: "framing", version: 2, ...extra });
const settled = () => new Promise((r) => setTimeout(r, 0));

test("415:T7 the words cited are highlighted in the text, and the unit is no longer tinted as a whole", async () => {
  await withHighlights(async (registry) => {
    const { find, findAll } = await mount(ArtifactSource, of({ queued: [waiting({ excerpt: "un" })] }));
    await settled();
    assert.deepEqual(registry.get("card-excerpt-comment")!.ranges.map((r) => r.toString()), ["un"]);
    assert.equal(rows(findAll)[2]!.hasAttribute("data-words"), true);
    assert.equal(find("[data-test=source-row][data-pending]") !== null, true, "its number stays");
  });
});

test("415:T7 a mark is highlighted in its own colour; an excerpt that cannot be found tints the whole unit, as before", async () => {
  await withHighlights(async (registry) => {
    const queued = [waiting({ excerpt: "deux", line: 4, quote: "- deux", mark: "adjust" }), waiting({ excerpt: "introuvable" })];
    const { findAll } = await mount(ArtifactSource, of({ queued }));
    await settled();
    assert.deepEqual(registry.get("card-excerpt-adjust")!.ranges.map((r) => r.toString()), ["deux"]);
    assert.equal(registry.has("card-excerpt-comment"), false);
    assert.equal(rows(findAll)[3]!.hasAttribute("data-words"), true);
    assert.equal(rows(findAll)[2]!.hasAttribute("data-words"), false);
    assert.equal(rows(findAll)[2]!.hasAttribute("data-pending"), true);
  });
});

test("415:T7 without the highlight API, or without an excerpt, the whole unit is tinted", async () => {
  const none = await mount(ArtifactSource, of({ queued: [waiting({ excerpt: "un" })] }));
  await settled();
  assert.equal(rows(none.findAll)[2]!.hasAttribute("data-words"), false);
  await withHighlights(async (registry) => {
    const { findAll } = await mount(ArtifactSource, of({ queued: [waiting()] }));
    await settled();
    assert.equal(registry.size, 0);
    assert.equal(rows(findAll)[2]!.hasAttribute("data-words"), false);
  });
});

const strikeBtn = (find: (s: string) => Element | null) => find("[data-test=source-strike-sel]") as HTMLButtonElement | null;

test("415:C11 Supprimer on a selection buffers a strike on the selected words, with no field opened", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  assert.equal(strikeBtn(find), null);
  await select(textIn(cellOf(findAll, "3"), "Un para"), 3, textIn(cellOf(findAll, "7"), "deux"), 2);
  assert.match(strikeBtn(find)!.textContent!, /Supprimer/);
  await click(strikeBtn(find));
  assert.equal(find("[data-test=source-composer]"), null, "the reason is asked at the rail, not here");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, end_line: 7, quote: "Un para", text: "", excerpt: "paragraphe.\nun\nde", strike: true }]]);
  assert.equal(strikeBtn(find), null, "the bar goes once used");
});

test("488:C2 no line of the Source view carries a Supprimer; a struck line keeps its tint", async () => {
  const queued = [{ artifact: 5, line: 3, text: "", quote: "- un", excerpt: "- un", strike: true, type: "framing", version: 1 }];
  const fresh = await mount(ArtifactSource, of());
  assert.equal(fresh.findAll("[data-test=source-strike]").length, 0);
  const struck = await mount(ArtifactSource, of({ queued }));
  assert.equal(struck.findAll("[data-test=source-strike]").length, 0);
  assert.equal(rows(struck.findAll)[2]!.getAttribute("data-strike"), "true", "the passage is struck");
});

test("488:C2 no line of the Changes view carries a Supprimer", async () => {
  const { findAll } = await mount(ArtifactSource, changed());
  assert.equal(findAll("[data-test=source-strike]").length, 0);
});

test("488:C2 a [Pn] line of the Source view keeps ✓ ✗ and draws no ⌫", async () => {
  const { findAll } = await mount(ArtifactSource, proposed());
  assert.equal(findAll("[data-test=proposal-conform]").length, 3);
  assert.equal(findAll("[data-test=proposal-adjust]").length, 3);
  assert.equal(findAll("[data-test=source-strike]").length, 0);
});

test("488:C3 in the Source view, Supprimer on a selection of lines buffers a strike on those lines", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: ["a", "bb", "cc", "dd", "e"] }));
  await select(textIn(rows(findAll)[1]!, "bb"), 0, textIn(rows(findAll)[3]!, "dd"), 2);
  await click(strikeBtn(find));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 2, end_line: 4, quote: "bb", text: "", excerpt: "bb\ncc\ndd", strike: true }]]);
  assert.equal(strikeBtn(find), null, "the bar goes once used");
});

test("415:C11 a bullet of the Formatted view gains ⌫ with its ✓ ✗ 💬, and a file with no margin offers none", async () => {
  const bullets = await mount(ArtifactSource, bulleted(BULLETS));
  assert.ok(group(bullets.findAll, 1).querySelector("[data-test=source-strike]"));
  const plain = await mount(ArtifactSource, of({ form: "capture" }));
  assert.equal(plain.find("[data-test=source-strike]"), null);
});

test("415:C11 a strike's number is magenta at the end of its unit", async () => {
  const queued = [{ artifact: 5, line: 3, text: "", strike: true, type: "framing", version: 1 }];
  const { find } = await mount(ArtifactSource, of({ queued, review: reviewing(queued, [1]).review }));
  assert.equal(find("[data-test=source-tag]")!.getAttribute("data-kind"), "strike");
});

test("415:C11 a selection gives the page an act that strikes it (⌫), and gives it back when the selection goes", async () => {
  const acts: (null | (() => void))[] = [];
  const r = reviewing([], []);
  const review = { ...r.review, pick: (a: null | (() => void)) => { acts.push(a); } };
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: SEL, formatted: true, review }));
  await select(textIn(cellOf(findAll, "3"), "Un para"), 3, textIn(cellOf(findAll, "7"), "deux"), 2);
  assert.equal(typeof acts.at(-1), "function");
  acts.at(-1)!();
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, end_line: 7, quote: "Un para", text: "", excerpt: "paragraphe.\nun\nde", strike: true }]]);
  await unselect();
  assert.equal(acts.at(-1), null);
  assert.equal(strikeBtn(find), null);
});

test("415:B1 two texts of one version highlight their words side by side: one's paint or leaving never wipes the other's", async () => {
  await withHighlights(async (registry) => {
    const first = await mount(ArtifactSource, of({ queued: [waiting({ excerpt: "un" })] }));
    const second = await mount(ArtifactSource, of({ queued: [waiting({ excerpt: "deux", line: 4, quote: "- deux" })] }));
    const bare = await mount(ArtifactSource, of());
    await settled();
    assert.deepEqual(registry.get("card-excerpt-comment")!.ranges.map((r) => r.toString()).sort(), ["deux", "un"]);
    second.unmount();
    assert.deepEqual(registry.get("card-excerpt-comment")!.ranges.map((r) => r.toString()), ["un"]);
    first.unmount();
    bare.unmount();
    assert.equal(registry.has("card-excerpt-comment"), false);
  });
});

test("524:C1 « Commenter » on some words highlights those words alone: no line is tinted", async () => {
  await withHighlights(async (registry) => {
    const { find, findAll } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
    await select(textIn(cellOf(findAll, "7"), "deux"), 0, textIn(cellOf(findAll, "7"), "deux"), 4);
    await click(ask(find));
    await settled();
    assert.ok(find("[data-test=source-composer]"));
    assert.deepEqual(registry.get("card-excerpt-draft")!.ranges.map((r) => r.toString()), ["deux"]);
    assert.equal(findAll("[data-range]").length, 0, "the block has no tint");
  });
});

const TWICE = ["# Cadrage", "", "très bien, très largement"];
const thread = (more = {}) => ({ ...sent, id: 2, text: "Trop.", line: 3, anchor: "très bien, très largement", ...more });
const depositWith = (comments: unknown[]) => ({ ...FRAMING.versions[1]!.deposits[0]!, comments });
const sentWords = (registry: Map<string, FakeHighlight>) => registry.get("card-excerpt-sent")?.ranges ?? [];

test("524:C9 a selection on the second « très » is emitted with its rank, highlighted while the field is open, then underlined once sent", async () => {
  await withHighlights(async (registry) => {
    const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: TWICE, formatted: true }));
    const text = textIn(cellOf(findAll, "3"), "très bien");
    await select(text, 11, text, 15);
    await click(ask(find));
    await settled();
    const [draft] = registry.get("card-excerpt-draft")!.ranges;
    assert.deepEqual([draft!.toString(), draft!.startOffset], ["très", 11]);
    const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
    field.value = "Trop.";
    field.dispatchEvent(new Event("input"));
    await settled();
    find("[data-test=source-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
    await settled();
    assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "très bien, très largement", text: "Trop.", excerpt: "très", nth: 2 }]]);
  });
});

test("524:C9 a selection on the first occurrence, or a strike, carries its rank only past the first", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: TWICE, formatted: true }));
  const text = textIn(cellOf(findAll, "3"), "très bien");
  await select(text, 0, text, 4);
  await click(find("[data-test=source-strike-sel]"));
  await select(text, 11, text, 15);
  await click(find("[data-test=source-strike-sel]"));
  assert.deepEqual(emitted.comment!.map((c) => [(c[0] as { excerpt: string }).excerpt, (c[0] as { nth?: number }).nth]), [["très", undefined], ["très", 2]]);
});

test("524:C8 a thread sent with its words has them underlined, at its occurrence; one written before the rank says none and is the first", async () => {
  await withHighlights(async (registry) => {
    const deposit = depositWith([thread({ excerpt: "très", nth: 2 }), thread({ id: 3, excerpt: "bien" })]);
    await mount(ArtifactSource, of({ lines: TWICE, formatted: true, deposit }));
    await settled();
    assert.deepEqual(sentWords(registry).map((r) => [r.toString(), r.startOffset]), [["très", 11], ["bien", 5]]);
    const first = depositWith([thread({ excerpt: "très" })]);
    await mount(ArtifactSource, of({ lines: TWICE, formatted: true, deposit: first }));
    await settled();
    assert.ok(sentWords(registry).some((r) => r.toString() === "très" && r.startOffset === 0));
  });
});

test("524:C10 a selection from one block to the next is one comment on its lines, highlighted then underlined over both pieces", async () => {
  await withHighlights(async (registry) => {
    const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
    await select(textIn(cellOf(findAll, "3"), "Un para"), 3, textIn(cellOf(findAll, "7"), "deux"), 2);
    await click(ask(find));
    await settled();
    const [draft] = registry.get("card-excerpt-draft")!.ranges;
    assert.match(draft!.startContainer.textContent!, /Un para/);
    assert.match(draft!.endContainer.textContent!, /deux/);
    const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
    field.value = "Lien ?";
    field.dispatchEvent(new Event("input"));
    await settled();
    find("[data-test=source-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
    await settled();
    assert.equal(emitted.comment!.length, 1);
    const { excerpt } = emitted.comment![0]![0] as { excerpt: string };
    assert.deepEqual(emitted.comment![0]![0], { artifact: 5, line: 3, end_line: 7, quote: "Un para", text: "Lien ?", excerpt });
    const deposit = depositWith([thread({ line: 3, end_line: 7, anchor: "Un para", excerpt })]);
    const after = await mount(ArtifactSource, of({ lines: SEL, formatted: true, deposit }));
    await settled();
    const [under] = sentWords(registry);
    assert.match(under!.startContainer.textContent!, /Un para/);
    assert.match(under!.endContainer.textContent!, /deux/);
    const note = after.findAll("[data-test=source-notes]");
    assert.equal(note.length, 1);
    assert.match(note[0]!.closest(".source__inset")!.previousElementSibling!.textContent!, /deux/, "the thread is under the last block");
  });
});

test("524:C12 words taken in the Source view (`**très**`) that the Formatted view does not hold leave the thread with its margin alone, without error", async () => {
  await withHighlights(async (registry) => {
    const lines = ["# Cadrage", "", "un **très** bien"];
    const deposit = depositWith([thread({ anchor: "un **très** bien", excerpt: "**très**" })]);
    const { findAll } = await mount(ArtifactSource, of({ lines, formatted: true, deposit }));
    await settled();
    assert.equal(registry.has("card-excerpt-sent"), false);
    assert.equal(findAll("[data-noted]").length > 0, true, "the thread keeps its rule");
  });
});

test("524:C7 an old thread without words keeps its rule and adds no highlight", async () => {
  await withHighlights(async (registry) => {
    const { findAll } = await mount(ArtifactSource, of({ lines: TWICE, formatted: true, deposit: depositWith([thread()]) }));
    await settled();
    assert.equal(registry.size, 0);
    assert.equal(findAll("[data-noted]").length > 0, true);
  });
});

test("524:C9 a selection that starts on an element (a triple-click) is the first occurrence", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: TWICE, formatted: true }));
  const text = textIn(cellOf(findAll, "3"), "très bien");
  await select(text.parentElement!, 0, text, 25);
  await click(find("[data-test=source-strike-sel]"));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "très bien, très largement", text: "", excerpt: "très bien, très largement", strike: true }]]);
});

const BULLETS537 = ["# Cadrage", "", "Un para", "", "- un", "- deux", "- trois"];
const queuedNote = (find: (s: string) => Element | null) => find("[data-test=source-note-queued]");

test("537:C3 a pending item on a bullet is a read-only note in the inset after its line, with its number, its tint and « En attente »; a deletion shows its struck words", async () => {
  const queued = [
    { artifact: 5, line: 6, text: "Préciser.", type: "framing", version: 1 },
    { artifact: 5, line: 7, text: "", strike: true, excerpt: "trois", type: "framing", version: 1 },
  ];
  const { findAll } = await mount(ArtifactSource, of({ lines: BULLETS537, formatted: true, queued, review: reviewing(queued, [4, 2]).review }));
  const notes = findAll("[data-test=source-note-queued]");
  assert.equal(notes.length, 2);
  const first = notes[0]!;
  assert.equal(first.closest(".source__inset")!.previousElementSibling!.getAttribute("data-from"), "6", "in the inset that follows its line");
  assert.equal(first.querySelector("[data-test=review-note-n]")!.textContent!.trim(), "4", "the number of the rail");
  assert.equal(first.querySelector("[data-test=review-note-n]")!.getAttribute("data-kind"), "comment");
  assert.ok(first.querySelector("[data-test=review-note-pending]"));
  assert.equal(first.querySelector("[data-test=review-note-menu]"), null, "read only: no menu");
  const second = notes[1]!;
  assert.equal(second.querySelector("[data-test=review-note-n]")!.getAttribute("data-kind"), "strike");
  assert.equal(second.querySelector("[data-test=review-note-struck]")!.textContent!.trim(), "trois");
});

test("537:C4 hovering a note in the margin lights its item at the rail; the item in focus gives its note data-focus", async () => {
  const queued = [{ artifact: 5, line: 6, text: "Préciser.", type: "framing", version: 1 }];
  const r = reviewing(queued, [1]);
  const { find, set } = await mount(ArtifactSource, of({ lines: BULLETS537, formatted: true, queued, review: r.review }));
  assert.equal(queuedNote(find)!.hasAttribute("data-focus"), false);
  queuedNote(find)!.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
  assert.deepEqual(r.said.hover, [0]);
  await set({ review: r.give(0) });
  assert.equal(queuedNote(find)!.hasAttribute("data-focus"), true);
});

test("537:C5 an item taken out of the buffer leaves the margin; the Source view never draws it there", async () => {
  const queued = [{ artifact: 5, line: 6, text: "Préciser.", type: "framing", version: 1 }];
  const r = reviewing(queued, [1]);
  const { find, set } = await mount(ArtifactSource, of({ lines: BULLETS537, formatted: true, queued, review: r.review }));
  assert.ok(queuedNote(find));
  await set({ queued: [], review: reviewing([], []).review });
  assert.equal(queuedNote(find), null);
  const source = await mount(ArtifactSource, of({ lines: BULLETS537, queued, review: r.review }));
  assert.equal(queuedNote(source.find), null, "the Source view keeps them at the rail");
});

const THREADS = ["# T", "", "un", "", "deux", "", "trois", ""];
const threaded = () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [
    { ...sent, id: 1, line: 3, end_line: 5, anchor: "un", text: "Un." },
    { ...sent, id: 2, line: 7, anchor: "trois", text: "Trois." },
  ] };
  return of({ deposit, lines: THREADS, formatted: true });
};
const pulsed = (findAll: (s: string) => Element[]) => findAll("[data-test=source-row][data-pulse]").map((r) => r.getAttribute("data-from"));

test("543:C5 a click on a docked line makes the passage of its thread pulse, all of it", async () => {
  const { find, findAll, set } = await mount(ArtifactSource, threaded());
  const inset = findAll(".source__inset")[0]!;
  inset.setAttribute("data-docked", "down");
  inset.setAttribute("data-rank", "1");
  await click(inset);
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(pulsed(findAll), ["3", "5"]);
  assert.ok(find("[data-test=source-row][data-from='7']")!.getAttribute("data-pulse") === null);
  void set;
});

test("543:C3 in the Formatted view, the rail's target makes the passage of the thread that holds it pulse", async () => {
  const queued = [{ artifact: 5, line: 7, text: "À envoyer.", type: "framing", version: 2 }];
  const r = reviewing(queued, [1]);
  const { findAll, set } = await mount(ArtifactSource, { ...threaded(), queued, review: r.review });
  await set({ review: r.give(null, { index: 0 }) });
  await new Promise((res) => setTimeout(res, 0));
  assert.deepEqual(pulsed(findAll), ["7"]);
});

test("543:C2 no bar without a thread, nor in the Source view; one pending thread is enough in the Formatted view", async () => {
  const none = await mount(ArtifactSource, of({ formatted: true }));
  assert.equal(none.find("[data-test=margin-bar]"), null);
  const source = await mount(ArtifactSource, of({ deposit: { ...FRAMING.versions[1]!.deposits[0]!, comments: [sent] } }));
  assert.equal(source.find("[data-test=margin-bar]"), null);
  const queued = [{ artifact: 5, line: 4, text: "À envoyer.", type: "framing", version: 1 }];
  const waiting = await mount(ArtifactSource, of({ formatted: true, queued, review: reviewing(queued, [1]).review }));
  assert.match(waiting.find("[data-test=margin-bar]")!.textContent!.replace(/\s+/g, " ").trim(), /1 fil|sur 1/);
});

test("543:C4 the text gives the page its stepping act in the Formatted view with a thread, and takes it back with none or when it goes", async () => {
  const given: ((null | ((by: 1 | -1) => void)))[] = [];
  const r = reviewing([], []);
  const review = { ...r.review, steps: (a: null | ((by: 1 | -1) => void), own?: unknown) => { given.push(a ?? (own ? null : undefined as never)); } };
  const none = await mount(ArtifactSource, of({ formatted: true, review }));
  assert.equal(given.some((a) => typeof a === "function"), false);
  none.unmount();
  given.length = 0;
  const queued = [{ artifact: 5, line: 4, text: "À envoyer.", type: "framing", version: 1 }];
  const withThread = await mount(ArtifactSource, of({ formatted: true, queued, review: { ...reviewing(queued, [1]).review, steps: review.steps } }));
  assert.equal(typeof given.at(-1), "function");
  withThread.unmount();
  assert.equal(given.at(-1), null);
});

test("627 the Formatted view has no header; the Source view keeps its own", async () => {
  assert.equal((await mount(ArtifactSource, of({ formatted: true }))).find(".source__head"), null);
  assert.ok((await mount(ArtifactSource, of())).find(".source__head .source__name"));
});

test("627 in the Formatted view, proposals with no thread still have their bar, with the counts", async () => {
  const { find } = await mount(ArtifactSource, proposed({ formatted: true }));
  assert.equal(find("[data-test=margin-bar] [data-test=source-tally] .source__margin-word")!.textContent, "3 à trancher");
  assert.equal(find("[data-test=margin-bar-next]"), null);
});

test("without a hover the hint is the finger's, in both views and both languages; the style shows one or the other (UX 59)", async () => {
  const said = async (formatted: boolean) => (await mount(ArtifactSource, of({ lines: MD, formatted }))).find("[data-test=source-hint-touch]")!.textContent;
  assert.deepEqual([await said(true), await said(false)], ["Touchez une ligne pour la commenter", "Touchez une ligne pour la commenter"]);
  await inLanguage("en", async () => { assert.equal(await said(true), "Tap a line to comment on it"); });
});

test("a tap on a line opens its field, as the hint says; a mouse's click does not (UX 59)", async () => {
  const click = (el: Element, pointerType: string) => { const e = new Event("click", { bubbles: true }); Object.defineProperty(e, "pointerType", { value: pointerType }); el.dispatchEvent(e); return new Promise((r) => setTimeout(r)); };
  const { find, findAll } = await mount(ArtifactSource, of({ lines: MD, formatted: true }));
  const p = findAll("[data-test=source-row]")[1]!.querySelector(".source__cell")!;
  await click(p, "mouse");
  assert.equal(find("[data-test=source-composer]"), null);
  await click(p, "touch");
  assert.ok(find("[data-test=source-composer]"));
});
