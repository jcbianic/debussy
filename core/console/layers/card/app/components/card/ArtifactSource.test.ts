import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { FRAMING } from "../../../test/fixtures.ts";
import ArtifactSource from "./ArtifactSource.vue";
import { select, textIn, unselect } from "../../../../../test/selection.ts";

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

test("sent comments show under their line, queued ones apart from them", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [sent, { ...sent, text: "Sur le fichier entier.", line: 0, anchor: "" }] };
  const { find, findAll } = await mount(ArtifactSource, of({ deposit, queued: [{ artifact: 5, line: 4, text: "À envoyer." }, { artifact: 6, line: 4, text: "D'un autre fichier." }] }));
  const notes = findAll("[data-test=source-notes]");
  assert.equal(notes.length, 1, "only line 4 has notes");
  assert.match(notes[0]!.closest(".source__inset")!.previousElementSibling!.textContent!, /- deux/);
  assert.match(notes[0]!.querySelector("[data-test=source-note-sent]")!.textContent!, /Pourquoi deux \?/);
  assert.match(notes[0]!.querySelector("[data-test=source-note-queued]")!.textContent!, /À envoyer\./);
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

test("a capture has no margin: the rows are read, none is commentable", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ form: "captures" }));
  assert.equal(rows(findAll).length, 4);
  assert.ok(find("[data-test=source-add]") === null);
});

test("a diff is tinted by what its lines begin with", async () => {
  const { findAll } = await mount(ArtifactSource, of({ diff: true, lines: ["@@ -1 +1 @@", "-ancien", "+nouveau", " tel quel"] }));
  assert.deepEqual(rows(findAll).map((r) => r.getAttribute("data-kind")), ["hunk", "del", "add", "ctx"]);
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

test("the Formatted view has no gutter and its own hint; the Source view keeps its numbers, its « + » and its hint", async () => {
  const lines = await mount(ArtifactSource, of({ lines: MD }));
  const doc = await mount(ArtifactSource, of({ lines: MD, formatted: true }));
  assert.deepEqual(lines.findAll("[data-test=source-n]").map((n) => n.textContent!.trim()), ["1", "2", "3", "4", "5", "6", "7"]);
  assert.equal(lines.findAll("[data-test=source-add]").length, 7);
  assert.equal(doc.findAll("[data-test=source-n]").length, 0);
  assert.equal(doc.findAll("[data-test=source-add]").length, 0);
  assert.equal(doc.find(".source__n"), null);
  assert.deepEqual(blocks(doc.findAll).map((b) => [b.getAttribute("data-from"), b.getAttribute("data-to")]), [["1", "1"], ["3", "4"], ["6", "6"], ["7", "7"]]);
  assert.match(lines.find("[data-test=source-hint]")!.textContent!, /cliquez sur \+/);
  assert.equal(doc.find("[data-test=source-hint]")!.textContent, "Sélectionnez un passage pour le commenter");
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

test("a pending comment is drawn as a review's, « En attente », and is edited or deleted in place by its place in the buffer", async () => {
  const queued = [{ artifact: 6, line: 1, text: "D'un autre fichier.", type: "framing", version: 1 }, { artifact: 5, line: 3, end_line: 4, text: "À reprendre.", type: "framing", version: 1 }];
  const { find, emitted } = await mount(ArtifactSource, of({ queued, who: { name: "jc", face: null } }));
  const note = find("[data-test=source-note-queued]")!;
  assert.match(note.textContent!, /jc/);
  assert.match(note.querySelector("[data-test=review-note-pending]")!.textContent!, /En attente/);
  assert.match(note.querySelector("[data-test=review-note-span]")!.textContent!, /Commentaire sur les lignes 3 à 4/);
  assert.equal(find("[data-test=source-waiting]")!.textContent, "1 en attente");
  await click(note.querySelector("[data-test=review-note-delete]"));
  assert.deepEqual(emitted.discard, [[1]]);
  await click(note.querySelector("[data-test=review-note-edit]"));
  const field = find("[data-test=review-note-editing] textarea") as HTMLTextAreaElement;
  assert.equal(field.value, "À reprendre.");
  field.value = "À reprendre, vite.";
  field.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=review-note-editing]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.amend, [[1, "À reprendre, vite.", undefined]]);
  assert.equal(find("[data-test=review-note-editing]"), null);
});

// Selecting text: a button « Commenter » near the end of the selection, in both views.
const ask = (find: (s: string) => Element | null) => find("[data-test=source-ask]") as HTMLButtonElement | null;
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
  assert.equal(cellOf(findAll, "7").contains(button), true, "the button sits in the last block touched");
  await click(button);
  assert.ok(find("[data-test=source-composer]"));
  assert.equal(cellOf(findAll, "7").nextElementSibling!.contains(find("[data-test=source-composer]")), true);
  assert.equal(ask(find), null, "the button goes once used");
  await write(find, "Du para à l'item.");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, end_line: 7, quote: "Un para", text: "Du para à l'item." }]]);
});

test("the next block taken at offset 0 by a triple-click is not taken", async () => {
  const { find, findAll } = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
  await select(textIn(cellOf(findAll, "1"), "Cadrage"), 0, textIn(cellOf(findAll, "3"), "Un para"), 0);
  assert.equal(ask(find)!.getAttribute("aria-label"), "Commenter la ligne 1");
});

test("in the Source view the selection of lines 2 to 4 gives line 2, end_line 4", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of({ lines: ["a", "bb", "cc", "dd", "e"] }));
  await select(textIn(rows(findAll)[1]!, "bb"), 0, textIn(rows(findAll)[3]!, "dd"), 2);
  await click(ask(find));
  await write(find, "Trois lignes.");
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 2, end_line: 4, quote: "bb", text: "Trois lignes." }]]);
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
  const outside = await mount(ArtifactSource, of({ lines: SEL, formatted: true }));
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
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, end_line: 7, quote: "Un para", text: "", mark: "adjust" }]]);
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

test("a waiting mark on a line says « invalidée », a sent one too", async () => {
  const deposit = { ...FRAMING.versions[1]!.deposits[0]!, comments: [{ ...sent, text: "", mark: "conform" }] };
  const { findAll } = await mount(ArtifactSource, of({ deposit, queued: [{ artifact: 5, line: 4, text: "", mark: "adjust" }] }));
  const words = findAll(".card-thread__mark").map((m) => m.textContent!.trim());
  assert.deepEqual(words, ["validée", "invalidée"]);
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
