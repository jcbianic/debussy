import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CHANGES } from "../../../test/fixtures.ts";
import Changes from "./Changes.vue";

test("the files are stacked on the left, the diff of the open one is on the right with no unfolding, and no session or run is named", async () => {
  const { findAll, find } = await mount(Changes, { files: CHANGES });
  const files = findAll("[data-test=card-change]");
  assert.equal(files.length, 2);
  assert.match(files[0]!.textContent!, /tri\.py.*core.*\+1.*−1/);
  assert.match(files[1]!.textContent!, /notes\.md.*\+2.*−0/);
  assert.doesNotMatch(find("[data-test=card-changes]")!.textContent!, /run \d|card-1|aide/);
  assert.equal(files[0]!.getAttribute("aria-current"), "true");   // the first by default
  assert.equal(files[1]!.getAttribute("aria-current"), null);
  assert.match(find("[data-test=card-diff]")!.textContent!, /core\/tri\.py/);
  assert.deepEqual([...findAll(".diff--rows [data-kind]")].map((s) => s.getAttribute("data-kind")), ["hunk", "ctx", "del", "add"]);
});

test("each row draws its two numbers, left empty where the brick gave none, and a cut file says so", async () => {
  const { findAll, find } = await mount(Changes, { files: CHANGES });
  const numbers = [...findAll(".diff--rows [data-kind]")].map((s) => [...s.querySelectorAll(".diff__n")].map((n) => n.textContent));
  assert.deepEqual(numbers, [["", ""], ["4", "4"], ["5", ""], ["", "5"]]);
  assert.equal(find("[data-test=card-diff-cut]"), null);
  const cut = await mount(Changes, { files: [{ ...CHANGES[0]!, truncated: true }] });
  assert.match(cut.find("[data-test=card-diff-cut]")!.textContent!, /tronqué/);
});

test("the chosen file is the one lit and the one whose diff is drawn; a click asks for another", async () => {
  const { findAll, find, emitted } = await mount(Changes, { files: CHANGES, selected: CHANGES[1] });
  const files = findAll("[data-test=card-change]");
  assert.equal(files[1]!.getAttribute("aria-current"), "true");
  assert.match(find("[data-test=card-diff]")!.textContent!, /notes\.md/);
  assert.deepEqual([...findAll(".diff--rows [data-kind]")].map((s) => s.getAttribute("data-kind")), ["hunk", "add", "add"]);
  (files[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.select, [["core/tri.py"]]);
});

test("nothing read, nothing changed and a failed read each say so", async () => {
  assert.match((await mount(Changes, { files: null })).find("[data-test=card-changes]")!.textContent!, /Le diff n'est pas lu/);
  assert.match((await mount(Changes, { files: null, busy: true })).find("[data-test=card-changes]")!.textContent!, /Lecture du diff/);
  assert.match((await mount(Changes, { files: [], branch: "card-42" })).find("[data-test=card-changes]")!.textContent!, /Aucun fichier modifié sur la branche/);
  assert.match((await mount(Changes, { files: [], branch: "" })).find("[data-test=card-changes]")!.textContent!, /Pas de branche : rien à relire\./);
  assert.match((await mount(Changes, { files: null, failure: "Carte introuvable" })).find("[data-test=card-changes]")!.textContent!, /Carte introuvable/);
});

const SENT = { line: 5, side: "new" as const, text: "Pourquoi trier ?", at: "2026-11-10T10:00:00Z", actor: "director", actor_name: "Directeur", anchor: "return sorted(xs)", outdated: false };

test("the margin's plus opens a field under its row, and Ctrl+Enter emits the comment on that line and side, the field closing", async () => {
  const { findAll, find, emitted, set } = await mount(Changes, { files: CHANGES });
  const adds = findAll("[data-test=card-comment-add]");
  assert.equal(adds.length, 3, "a hunk's header has no plus");
  (adds[1] as HTMLButtonElement).click();   // the removed line: its old side
  await Promise.resolve();
  const ta = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  assert.ok(ta);
  ta.value = "  Pourquoi ?  ";
  ta.dispatchEvent(new Event("input"));
  await set({});
  (find("[data-test=card-comment-queue]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, side: "old", text: "Pourquoi ?" }]]);
  await Promise.resolve();
  assert.equal(find("[data-test=card-composer]"), null);
});

test("an empty field emits nothing", async () => {
  const { findAll, find, emitted } = await mount(Changes, { files: CHANGES });
  (findAll("[data-test=card-comment-add]")[0] as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal((find("[data-test=card-comment-queue]") as HTMLButtonElement).disabled, true);
  (find("[data-test=card-composer]") as HTMLFormElement).dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.comment, undefined);
});

test("the composer's buttons are in a row that `.diff span` (block, no gap) cannot reach, so the CSS' gap spaces them", async () => {
  const { find } = await mount(Changes, { files: CHANGES });
  (find("[data-test=card-comment-add]") as HTMLButtonElement).click();
  await Promise.resolve();
  const row = find("[data-test=card-composer] .card-composer__row")!;
  assert.ok(row.closest(".diff"), "the row is inside the diff, whose `span` rule would flatten it");
  assert.notEqual(row.tagName, "SPAN");
  assert.deepEqual([...row.querySelectorAll("button")].map((b) => b.textContent), ["Mettre en file", "Annuler"]);
});

test("sent comments sit under their line, queued ones too, and a file's badge counts its queue", async () => {
  const queue = [{ path: "core/tri.py", line: 5, side: "new" as const, text: "À revoir" }, { path: "notes.md", line: 1, side: "new" as const, text: "ok" }];
  const { findAll, find } = await mount(Changes, { files: [{ ...CHANGES[0]!, comments: [SENT] }, CHANGES[1]!], queue });
  assert.match(find("[data-test=card-note-sent]")!.textContent!, /Directeur.*Pourquoi trier \?/);
  assert.match(find("[data-test=card-note-sent]")!.textContent!, /Directeur · 10\/11 11:00/);   // the date as the console writes one, not the ledger's stamp
  assert.doesNotMatch(find("[data-test=card-note-sent]")!.textContent!, /2026-11-10T/);
  assert.match(find("[data-test=card-note-queued]")!.textContent!, /En file.*À revoir/);
  assert.equal(findAll("[data-test=card-change-pending]").map((b) => b.textContent).join(), "1,1");
  const rows = findAll("[data-test=card-row]");
  assert.equal(rows[3]!.nextElementSibling!.getAttribute("data-test"), "card-notes");   // under the added line 5
  assert.equal(rows[2]!.nextElementSibling!.getAttribute("data-test"), "card-row");
});

test("a comment whose line left the diff closes the file, with the line it was made on; a queued one with no row too", async () => {
  const gone = { ...SENT, line: 99, outdated: true };
  const { find } = await mount(Changes, { files: [{ ...CHANGES[0]!, comments: [gone] }], queue: [{ path: "core/tri.py", line: 77, side: "new", text: "perdu" }] });
  assert.match(find("[data-test=card-note-old]")!.textContent!, /ancienne version.*ligne 99.*return sorted/);
  assert.match(find("[data-test=card-note-lost]")!.textContent!, /ligne 77, absente du diff lu.*perdu/);
});

test("the queue lists what waits, with Retirer, Modifier and Envoyer le lot; it says what the gateway refused", async () => {
  const queue = [{ path: "a.py", line: 3, side: "new" as const, text: "un" }, { path: "b.py", line: 4, side: "old" as const, text: "deux" }];
  const { findAll, find, emitted, set } = await mount(Changes, { files: CHANGES, queue, sendFailure: "Fichier absent du diff" });
  assert.match(find("[data-test=card-queue-title]")!.textContent!, /En attente \(2\)/);
  assert.equal(find("[data-test=card-queue]")!.classList.contains("card-queue"), false, "`.card-queue` is the captures' footer: the review's queue has a class of its own");
  const items = findAll("[data-test=card-queued]");
  assert.match(items[1]!.textContent!, /b\.py:4.*deux/);
  assert.match(find("[data-test=card-queue]")!.textContent!, /Fichier absent du diff/);
  (items[0]!.querySelector("[data-test=card-queued-discard]") as HTMLButtonElement).click();
  (items[1]!.querySelector("[data-test=card-queued-edit]") as HTMLButtonElement).click();
  await Promise.resolve();
  const ta = find("[data-test=card-queued] textarea") as HTMLTextAreaElement;
  assert.equal(ta.value, "deux");
  ta.value = "deux, mieux";
  ta.dispatchEvent(new Event("input"));
  (find("[data-test=card-queued-save]") as HTMLButtonElement).click();
  (find("[data-test=card-queue-send]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.discard, [[0]]);
  assert.deepEqual(emitted.amend, [[1, "deux, mieux", []]]);
  assert.equal(emitted.send!.length, 1);
  await set({ sending: true });
  assert.equal((find("[data-test=card-queue-send]") as HTMLButtonElement).disabled, true);
  await set({ queue: [] });
  assert.match(find("[data-test=card-queue]")!.textContent!, /En attente \(0\).*Rien n'est envoyé/);
  assert.equal((find("[data-test=card-queue-send]") as HTMLButtonElement).disabled, true);
});

const photo = new File(["x"], "photo.png", { type: "image/png" });
const drop = async (el: Element | null) => {
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  el?.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
};

test("a file dropped on the field of a row goes up with the comment, and the queue names the files of a comment", async () => {
  const { findAll, find, emitted, set } = await mount(Changes, { files: CHANGES });
  (findAll("[data-test=card-comment-add]")[1] as HTMLButtonElement).click();
  await Promise.resolve();
  await drop(find("[data-test=card-composer] [data-test=composer]"));
  const ta = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  ta.value = "Voir.";
  ta.dispatchEvent(new Event("input"));
  await set({});
  (find("[data-test=card-comment-queue]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, side: "old", text: "Voir.", files: [photo] }]]);
  await set({ queue: [{ path: "core/tri.py", line: 5, side: "old" as const, text: "Voir.", files: [photo] }] });
  assert.match(find("[data-test=card-queued-files]")!.textContent!, /photo\.png/);
});

test("a queued comment is reworded with its files: they are the field's, and go up with the new text", async () => {
  const queue = [{ path: "a.py", line: 3, side: "new" as const, text: "un", files: [photo] }];
  const { find, emitted } = await mount(Changes, { files: CHANGES, queue });
  (find("[data-test=card-queued-edit]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.match(find("[data-test=card-queued] [data-test=chip]")!.textContent!, /photo\.png/);
  (find("[data-test=card-queued-save]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.amend, [[0, "un", [photo]]]);
});
