import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CHANGES, SOURCE } from "../../../test/fixtures.ts";
import { cardDiffContents } from "../../utils/cardDiffContents.ts";
import Changes from "./Changes.vue";

test("the files are stacked on the left, the diff of the open one is on the right with no unfolding, and no session or run is named", async () => {
  const { findAll, find } = await mount(Changes, { files: CHANGES, sources: [SOURCE] });
  const files = findAll("[data-test=card-change]");
  assert.equal(files.length, 2);
  assert.match(files[0]!.textContent!, /core.*tri\.py.*\+1.*−1/);
  assert.match(files[1]!.textContent!, /notes\.md.*\+2.*−0/);
  assert.doesNotMatch(find("[data-test=card-changes]")!.textContent!, /run \d|card-1|aide/);
  assert.equal(files[0]!.getAttribute("aria-current"), "true");
  assert.equal(files[1]!.getAttribute("aria-current"), null);
  assert.match(find("[data-test=card-diff]")!.textContent!, /core\/tri\.py/);
  assert.deepEqual([...findAll(".diff--rows [data-kind]")].map((s) => s.getAttribute("data-kind")), ["hunk", "ctx", "del", "add"]);
});

test("each row draws its two numbers, left empty where the brick gave none, and a cut file says so", async () => {
  const { findAll, find } = await mount(Changes, { files: CHANGES, sources: [SOURCE] });
  const numbers = [...findAll(".diff--rows [data-kind]")].map((s) => [...s.querySelectorAll(".diff__n")].map((n) => n.textContent));
  assert.deepEqual(numbers, [["", ""], ["4", "4"], ["5", ""], ["", "5"]]);
  assert.equal(find("[data-test=card-diff-cut]"), null);
  const cut = await mount(Changes, { files: [{ ...CHANGES[0]!, truncated: true }], sources: [SOURCE] });
  assert.match(cut.find("[data-test=card-diff-cut]")!.textContent!, /tronqué/);
});

test("the chosen file is the one lit and the one whose diff is drawn; a click asks for another", async () => {
  const { findAll, find, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE], selected: CHANGES[1] });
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
  assert.match((await mount(Changes, { files: [], sources: [{ ...SOURCE, files: 0 }] })).find("[data-test=card-changes]")!.textContent!, /Aucun changement/);
  assert.match((await mount(Changes, { files: [], sources: [] })).find("[data-test=card-changes]")!.textContent!, /Carte sur aucun board/);
  assert.match((await mount(Changes, { files: null, failure: "Carte introuvable" })).find("[data-test=card-changes]")!.textContent!, /Carte introuvable/);
});

const SENT = { line: 5, side: "new" as const, text: "Pourquoi trier ?", at: "2026-11-10T10:00:00Z", actor: "director", actor_name: "Directeur", anchor: "return sorted(xs)", outdated: false };

test("the margin's plus opens a field under its row, and Ctrl+Enter emits the comment on that line and side, the field closing", async () => {
  const { findAll, find, emitted, set } = await mount(Changes, { files: CHANGES, sources: [SOURCE] });
  const adds = findAll("[data-test=card-comment-add]");
  assert.equal(adds.length, 3, "a hunk's header has no plus");
  (adds[1] as HTMLButtonElement).click();
  await Promise.resolve();
  const ta = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  assert.ok(ta);
  ta.value = "  Pourquoi ?  ";
  ta.dispatchEvent(new Event("input"));
  await set({});
  (find("[data-test=review-form-add]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, side: "old", text: "Pourquoi ?" }]]);
  await Promise.resolve();
  assert.equal(find("[data-test=card-composer]"), null);
});

test("an empty field emits nothing", async () => {
  const { findAll, find, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE] });
  (findAll("[data-test=card-comment-add]")[0] as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal((find("[data-test=review-form-add]") as HTMLButtonElement).disabled, true);
  (find("[data-test=card-composer]") as HTMLFormElement).dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.comment, undefined);
});

test("332:C6 the field's buttons are the review's: « Annuler » and « Ajouter à la revue », no « Mettre en file » and no help text", async () => {
  const { find } = await mount(Changes, { files: CHANGES, sources: [SOURCE] });
  (find("[data-test=card-comment-add]") as HTMLButtonElement).click();
  await Promise.resolve();
  const form = find("[data-test=card-composer]")!;
  assert.ok(form.closest(".diff"));
  const names = [...form.querySelectorAll("button")].map((b) => b.textContent!.trim().split(/\s/)[0]!);
  assert.deepEqual(names.filter((n) => /^[A-Za-zÀ-ÿ]/.test(n)), ["Annuler", "Ajouter"]);
  assert.doesNotMatch(form.textContent!, /Mettre en file|Ctrl\+Entrée met en file/);
});

test("332:C6 a discard or an amend from the note in the diff goes up as the queue's own do", async () => {
  const queue = [{ path: "core/tri.py", line: 5, side: "new" as const, text: "À revoir" }];
  const { find, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE], queue });
  (find("[data-test=card-note-queued] [data-test=review-note-delete]") as HTMLElement).click();
  assert.deepEqual(emitted.discard, [[0]]);
  (find("[data-test=card-note-queued] [data-test=review-note-edit]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const ta = find("[data-test=review-note-editing] textarea") as HTMLTextAreaElement;
  ta.value = "Mieux";
  ta.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  (find("[data-test=review-note-save]") as HTMLElement).click();
  assert.deepEqual(emitted.amend, [[0, "Mieux", []]]);
});

test("sent comments sit under their line, queued ones too, and a file's badge counts its queue", async () => {
  const queue = [{ path: "core/tri.py", line: 5, side: "new" as const, text: "À revoir" }, { path: "notes.md", line: 1, side: "new" as const, text: "ok" }];
  const { findAll, find } = await mount(Changes, { files: [{ ...CHANGES[0]!, comments: [SENT] }, CHANGES[1]!], sources: [SOURCE], queue });
  assert.match(find("[data-test=card-note-sent]")!.textContent!, /Directeur.*Pourquoi trier \?/);
  assert.match(find("[data-test=card-note-sent]")!.textContent!, /Directeur.*10\/11 11:00/);   // the date as the console writes one, not the ledger's stamp
  assert.doesNotMatch(find("[data-test=card-note-sent]")!.textContent!, /2026-11-10T/);
  assert.match(find("[data-test=card-note-queued]")!.textContent!, /En attente.*À revoir/);
  assert.equal(findAll("[data-test=card-change-pending]").map((b) => b.textContent).join(), "1,1");
  const rows = findAll("[data-test=card-row]");
  assert.equal(rows[3]!.nextElementSibling!.getAttribute("data-test"), "card-notes");
  assert.equal(rows[2]!.nextElementSibling!.getAttribute("data-test"), "card-row");
});

test("a comment whose line left the diff closes the file, with the line it was made on; a queued one with no row too", async () => {
  const gone = { ...SENT, line: 99, outdated: true };
  const { find } = await mount(Changes, { files: [{ ...CHANGES[0]!, comments: [gone] }], sources: [SOURCE], queue: [{ path: "core/tri.py", line: 77, side: "new", text: "perdu" }] });
  assert.match(find("[data-test=card-note-old]")!.textContent!, /ancienne version.*ligne 99.*return sorted/);
  assert.match(find("[data-test=card-note-lost]")!.textContent!, /ligne 77, absente du diff lu.*perdu/);
});

test("the queue lists what waits, with Retirer, Modifier and Envoyer le lot; it says what the gateway refused", async () => {
  const queue = [{ path: "a.py", line: 3, side: "new" as const, text: "un" }, { path: "b.py", line: 4, side: "old" as const, text: "deux" }];
  const { findAll, find, emitted, set } = await mount(Changes, { files: CHANGES, sources: [SOURCE], queue, sendFailure: "Fichier absent du diff" });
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
  const { findAll, find, emitted, set } = await mount(Changes, { files: CHANGES, sources: [SOURCE] });
  (findAll("[data-test=card-comment-add]")[1] as HTMLButtonElement).click();
  await Promise.resolve();
  await drop(find("[data-test=card-composer] [data-test=composer]"));
  const ta = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  ta.value = "Voir.";
  ta.dispatchEvent(new Event("input"));
  await set({});
  (find("[data-test=review-form-add]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, side: "old", text: "Voir.", files: [photo] }]]);
  await set({ queue: [{ path: "core/tri.py", line: 5, side: "old" as const, text: "Voir.", files: [photo] }] });
  assert.match(find("[data-test=card-queued-files]")!.textContent!, /photo\.png/);
});

test("a queued comment is reworded with its files: they are the field's, and go up with the new text", async () => {
  const queue = [{ path: "a.py", line: 3, side: "new" as const, text: "un", files: [photo] }];
  const { find, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE], queue });
  (find("[data-test=card-queued-edit]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.match(find("[data-test=card-queued] [data-test=chip]")!.textContent!, /photo\.png/);
  (find("[data-test=card-queued-save]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.amend, [[0, "un", [photo]]]);
});

test("the head says the total over every repository, then the selector and the filter, which ask the reading", async () => {
  const api = { ...SOURCE, repository: "api" };
  const files = [CHANGES[0]!, { ...CHANGES[1]!, path: "api/notes.md", repository: "api", added: 5 }];
  const { find, findAll, emitted, set } = await mount(Changes, { files, sources: [SOURCE, api] });
  assert.match(find("[data-test=card-summary-total]")!.textContent!, /2 fichiers.*\+6.*−1/);
  assert.deepEqual([...findAll(".segmented button")].map((b) => b.textContent), ["Module", "Nature", "Dossier"]);
  assert.equal(find(".segmented [aria-pressed=true]")!.textContent, "Module");
  (findAll(".segmented button")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.act, [[{ by: "nature" }]]);
  const input = find("[data-test=card-summary-filter]") as HTMLInputElement;
  input.value = "tri";
  input.dispatchEvent(new Event("input"));
  await set({});
  assert.deepEqual(emitted.act!.at(-1), [{ filter: "tri" }]);
});

test("a filter that empties every group says so, with the way to clear it", async () => {
  const contents = cardDiffContents(CHANGES, [SOURCE], { by: "module", filter: "zzz", toggled: new Set(), queue: [], seen: () => false });
  const { find, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE], reading: { contents, by: "module", filter: "zzz" } });
  assert.match(find("[data-test=card-summary-none]")!.textContent!, /Aucun fichier ne correspond/);
  assert.equal(find("[data-test=card-change]"), null);
  (find("[data-test=card-summary-clear]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.act, [[{ filter: "" }]]);
});

test("a group per repository, each under its own head, its files below it", async () => {
  const api = { ...SOURCE, repository: "api", base: "origin/main", head: "fix/4575" };
  const files = [CHANGES[0]!, { ...CHANGES[1]!, path: "api/notes.md", repository: "api" }];
  const { findAll } = await mount(Changes, { files, sources: [SOURCE, api] });
  assert.deepEqual(findAll("[data-test=card-repo]").map((e) => e.getAttribute("data-repo")), ["app", "api"]);
  assert.equal(findAll("[data-test=card-files]").length, 2);
  assert.equal(findAll("[data-test=card-files]")[1]!.querySelectorAll("[data-test=card-change]").length, 1);
});

test("a default repository the card did not touch is not drawn: only the one with files, under its own head", async () => {
  const none = { ...SOURCE, missing: "head" as const, missing_from: "default" as const, files: 0 };
  const templates = { ...SOURCE, repository: "templates", repository_name: "acme/templates" };
  const { findAll } = await mount(Changes, { files: [{ ...CHANGES[0]!, repository: "templates" }], sources: [none, templates] });
  assert.deepEqual(findAll("[data-test=card-repo]").map((e) => e.getAttribute("data-repo")), ["templates"]);
});

test("no repository touched: the default's block alone, with its notice", async () => {
  const none = (repository: string) => ({ ...SOURCE, repository, missing: "head" as const, missing_from: "default" as const, looked: ["card-42*"], files: 0 });
  const { find, findAll } = await mount(Changes, { files: [], sources: [none("app"), none("templates")] });
  assert.deepEqual(findAll("[data-test=card-repo]").map((e) => e.getAttribute("data-repo")), ["app"]);
  assert.ok(find("[data-test=card-repo-notice]"));
});

test("what is not drawn does not say there is nothing to compare: only a block shown can lack", async () => {
  const merged = { ...SOURCE, pull: 7, pull_url: "https://github.com/a/b/pull/7", pull_state: "merged", files: 0 };
  const hidden = { ...SOURCE, repository: "templates", missing: "head" as const, missing_from: "default" as const, files: 0 };
  const { find } = await mount(Changes, { files: [], sources: [merged, hidden] });
  assert.doesNotMatch(find("[data-test=card-changes]")!.textContent!, /Rien à comparer/);
});

test("a repository whose base is missing shows no file list, and the right pane says why the diff does not read when no file is shown", async () => {
  const lost = { ...SOURCE, missing: "base" as const, missing_from: "default" as const, looked: ["refs/remotes/origin/HEAD"], files: 0 };
  const { find, findAll, emitted } = await mount(Changes, { files: [], sources: [lost] });
  assert.equal(findAll("[data-test=card-files]").length, 0);
  assert.doesNotMatch(find("[data-test=card-changes]")!.textContent!, /Rien à comparer/);
  assert.equal(find("[data-test=card-changes-why]")!.textContent, "Le diff ne se lit pas : sa base manque dans ce clone");
  assert.equal(!!find("[data-test=card-changes-pull]"), false, "no pull request to read it on");
  (find("[data-test=card-repo-reread]") as HTMLButtonElement).click();
  assert.equal(emitted.reread?.length, 1);
});

test("a head missing though it has a pull request does not read as an empty diff: no zero, no tick, and the way out (UX 33)", async () => {
  const gone = { ...SOURCE, missing: "head" as const, missing_from: "default" as const, looked: ["refs/heads/card-42"], files: 0, added: 0, removed: 0, pull: 464, pull_url: "https://github.com/acme/app/pull/464", pull_state: "merged" };
  const { find, emitted } = await mount(Changes, { files: [], sources: [gone] });
  assert.equal(find("[data-test=card-summary-total] b")!.textContent, "— fichiers");
  assert.equal(!!find("[data-test=card-summary-seen]"), false);
  assert.doesNotMatch(find("[data-test=card-summary-total]")!.textContent!, /0/);
  const blind = find("[data-test=card-changes-blind]")!;
  assert.equal(blind.getAttribute("data-tone"), "warn");
  assert.equal(blind.querySelector("[data-test=card-changes-why]")!.textContent, "Le diff ne se lit pas : la tête de la branche manque dans ce clone");
  const pull = find("[data-test=card-changes-pull]")!;
  assert.equal(pull.getAttribute("href"), "https://github.com/acme/app/pull/464");
  assert.match(pull.textContent!, /Lire le diff sur la PR #464/);
  (find("[data-test=card-changes-reread]") as HTMLButtonElement).click();
  assert.equal(emitted.reread?.length, 1);
});

test("a branch not pushed yet has nothing to compare, and no tick for zero file seen over zero", async () => {
  const unborn = { ...SOURCE, missing: "head" as const, missing_from: "default" as const, looked: ["card-42"], files: 0 };
  const { find } = await mount(Changes, { files: [], sources: [unborn] });
  assert.match(find("[data-test=card-changes]")!.textContent!, /Rien à comparer/);
  assert.equal(!!find("[data-test=card-changes-blind]") || !!find("[data-test=card-summary-seen]"), false);
});

test("with files shown, nothing says there is nothing to compare, even when another repository lacks its base", async () => {
  const lost = { ...SOURCE, repository: "api", missing: "base" as const, missing_from: "pull" as const, looked: ["refs/heads/x"], files: 0 };
  const { find } = await mount(Changes, { files: CHANGES, sources: [SOURCE, lost] });
  assert.doesNotMatch(find("[data-test=card-changes]")!.textContent!, /Rien à comparer/);
  assert.ok(find("[data-test=card-diff]"));
});

test("the head counts the files seen over all of them, with no filter nor fold, and is marked done when all are", async () => {
  const seen = (c: { path: string }) => c.path === "notes.md";
  const reading = (filter: string) => ({ contents: cardDiffContents(CHANGES, [SOURCE], { by: "module", filter, toggled: new Set(), queue: [], seen }), by: "module" as const, filter });
  const part = await mount(Changes, { files: CHANGES, sources: [SOURCE], reading: reading("tri") });
  assert.equal(part.find("[data-test=card-summary-seen]")!.textContent!.trim(), "1/2", "the filter leaves the count whole");
  assert.equal(part.find("[data-test=card-summary-seen]")!.hasAttribute("data-done"), false);
  const all = await mount(Changes, { files: CHANGES, sources: [SOURCE], reading: { ...reading(""), contents: cardDiffContents(CHANGES, [SOURCE], { by: "module", filter: "", toggled: new Set(), queue: [], seen: () => true }) } });
  assert.equal(all.find("[data-test=card-summary-seen]")!.hasAttribute("data-done"), true);
});

test("the foot of the diff marks the open file seen and goes on, naming the next unseen file; the mark of the head asks the same turn-over", async () => {
  const { find, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE] });
  assert.match(find("[data-test=card-diff-next]")!.textContent!, /Vu → suivant/);
  assert.match(find("[data-test=card-diff-foot]")!.textContent!, /notes\.md/);
  (find("[data-test=card-diff-next]") as HTMLButtonElement).click();
  (find("[data-test=card-diff-seen]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.act, [[{ move: { unseen: true } }], [{ seen: "core/tri.py", on: true }]]);
});

test("the head of the diff says the open file's rank in the order shown, a dash when the filter hides it", async () => {
  const contents = (filter: string) => cardDiffContents(CHANGES, [SOURCE], { by: "module", filter, toggled: new Set(), queue: [], seen: () => false });
  const rank = (m: { find: (s: string) => Element | null }) => m.find("[data-test=card-diff-rank]")!.textContent!.trim();
  const all = await mount(Changes, { files: CHANGES, sources: [SOURCE], selected: CHANGES[1], reading: { contents: contents(""), by: "module", filter: "" } });
  assert.equal(rank(all), "2/2");
  const hidden = await mount(Changes, { files: CHANGES, sources: [SOURCE], selected: CHANGES[1], reading: { contents: contents("tri"), by: "module", filter: "tri" } });
  assert.equal(rank(hidden), "–/1");
});

test("a click on the queue's entry asks to go to its comment; the entry of a file out of the diff cannot be clicked", async () => {
  const queue = [{ path: "notes.md", line: 2, side: "new" as const, text: "un" }, { path: "gone.py", line: 4, side: "new" as const, text: "deux" }];
  const { findAll, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE], queue });
  const goto = findAll("[data-test=card-queued-goto]") as HTMLButtonElement[];
  assert.deepEqual(goto.map((b) => b.disabled), [false, true]);
  goto[0]!.click();
  assert.deepEqual(emitted.act, [[{ move: { queued: 0 } }]]);
});

test("332:C1 a comment on a file and a comment on lines wait in one queue and go in one batch", async () => {
  const queue = [{ path: "core/tri.py", line: 0, side: "new" as const, text: "le fichier" }, { path: "core/tri.py", line: 5, side: "new" as const, text: "la ligne" }];
  const { findAll, find, emitted } = await mount(Changes, { files: CHANGES, sources: [SOURCE], queue });
  assert.deepEqual(findAll("[data-test=card-queued-goto]").map((b) => b.textContent!.trim()), ["core/tri.py", "core/tri.py:5"]);
  assert.match(find("[data-test=card-diff] [data-test=card-file-notes]")!.textContent!, /le fichier/);
  (find("[data-test=card-queue-send]") as HTMLButtonElement).click();
  assert.equal(emitted.send!.length, 1);
});

const THREE = [
  { artifact: 7, number: 412, url: "u/412", state: "merged", title: "Le tri", read: false },
  { artifact: 9, number: 418, url: "u/418", state: "closed", title: "Le tri, bis", read: false },
  { artifact: 12, number: 421, url: "u/421", state: "open", title: "Le tri, ter", read: true },
];

test("the head of the summary names, for each repository with a selector, the pull request read: its state and number, and nothing for a repository of one", async () => {
  const api = { ...SOURCE, repository: "api", repository_name: "acme/api" };
  const many = { ...SOURCE, pull: 421, pulls: THREE };
  const files = [CHANGES[0]!, { ...CHANGES[1]!, path: "api/notes.md", repository: "api" }];
  const { findAll } = await mount(Changes, { files, sources: [many, api] });
  const pulls = findAll(".card-summary__head .card-summary__pull");
  assert.equal(pulls.length, 1);
  assert.match(pulls[0]!.textContent!, /acme\/app/);
  assert.match(pulls[0]!.textContent!, /#421/);
  assert.equal(pulls[0]!.querySelector("[data-state]")!.getAttribute("data-state"), "open");
  assert.equal(pulls[0]!.getAttribute("aria-label"), "PR lue dans acme/app : #421, ouverte. Afficher la liste des fichiers pour en choisir une autre");
  assert.equal((await mount(Changes, { files, sources: [SOURCE, api] })).find(".card-summary__pulls"), null);
});

test("folded, a click on that entry unfolds the list", async () => {
  const many = { ...SOURCE, pull: 421, pulls: THREE };
  const { find } = await mount(Changes, { files: CHANGES, sources: [many] });
  const fold = find("[data-test=card-summary-fold]")!;
  (fold as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(fold.getAttribute("aria-expanded"), "false");
  assert.equal(find(".card-summary__head")!.getAttribute("data-shut"), "true");
  (find(".card-summary__pull") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(fold.getAttribute("aria-expanded"), "true");
  assert.equal(find(".card-summary__head")!.getAttribute("data-shut"), null);
});
