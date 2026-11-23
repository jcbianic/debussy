import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { FRAMING } from "../../../test/fixtures.ts";
import ArtifactSource from "./ArtifactSource.vue";

const LINES = ["# Cadrage", "", "- un", "- deux"];
const sent = { text: "Pourquoi deux ?", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", validated: false, line: 4, anchor: "- deux" };
const of = (more = {}) => ({ form: "file", deposit: FRAMING.versions[1]!.deposits[0]!, lines: LINES, ...more });
const rows = (findAll: (s: string) => Element[]) => findAll("[data-test=source-row]");
const click = async (el: Element | null) => { (el as HTMLElement).click(); await new Promise((r) => setTimeout(r, 0)); };

test("a row opens a field under it, and the comment is emitted for its line", async () => {
  const { find, findAll, emitted } = await mount(ArtifactSource, of());
  assert.equal(rows(findAll).length, 4);
  assert.equal(rows(findAll)[2]!.querySelector(".source__n")!.textContent, "3");
  assert.ok(find("[data-test=source-composer]") === null);
  await click(rows(findAll)[2]!.querySelector("[data-test=source-add]"));
  const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
  assert.ok(field !== null);
  field.value = "Et le trois ?";
  field.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(!(find("[data-test=source-queue]") as HTMLButtonElement).disabled, "a text enables the queue");
  find("[data-test=source-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.comment, [[{ artifact: 5, line: 3, quote: "- un", text: "Et le trois ?" }]]);
  assert.ok(find("[data-test=source-composer]") === null, "the field closes once the comment is queued");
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
  assert.match(notes[0]!.previousElementSibling!.textContent!, /- deux/);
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
  assert.deepEqual(rows(findAll).map((r) => r.getAttribute("data-kind")), ["hunk", "del", "add", null]);
});

test("each row is an anchor, L<n>, so that the buffer can lead to its line", async () => {
  const { findAll } = await mount(ArtifactSource, of());
  assert.deepEqual(rows(findAll).map((r) => r.id), ["L1", "L2", "L3", "L4"]);
});
