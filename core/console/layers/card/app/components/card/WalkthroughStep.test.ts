import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { cardWalkthrough } from "../../utils/cardWalkthrough.ts";
import { CHANGES, WALKTHROUGH, WALKTHROUGH_OUTDATED } from "../../../test/fixtures.ts";
import type { CardDiff } from "../../utils/cards.ts";
import WalkthroughStep from "./WalkthroughStep.vue";

const dep = WALKTHROUGH.versions[0]!.deposits[0]!;
const steps = (outdated: CardDiff["outdated"] = []) => cardWalkthrough(dep, { card: 42, branch: "b", files: CHANGES, sources: [], outdated } as CardDiff).steps;
const props = (at: number, open: number[] = [], outdated: CardDiff["outdated"] = []) => ({ step: steps(outdated)[at]!, at, of: 2, open, commit: "abc1234def" });

test("457:C4 a step is its story (why, point of attention, pills, context folded) on one side and the rows its anchors designate on the other", async () => {
  const { find, findAll } = await mount(WalkthroughStep, props(0));
  const order = [...find("[data-test=walk-step]")!.children].map((c) => c.getAttribute("data-test") ?? c.tagName.toLowerCase());
  assert.deepEqual(order, ["walk-story", "walk-diffs"]);
  assert.deepEqual([...find("[data-test=walk-story]")!.children].map((c) => c.getAttribute("data-test") ?? c.tagName.toLowerCase()), ["header", "walk-said", "ol", "walk-actions"]);
  assert.deepEqual([...find("[data-test=walk-said]")!.children].map((c) => c.getAttribute("data-test")), ["walk-why", "walk-attention"]);
  assert.deepEqual([...find("[data-test=walk-diffs]")!.children].map((c) => c.getAttribute("data-test") ?? c.tagName.toLowerCase()).at(-1), "walk-contexts", "458:C2 the contexts follow the anchors, on the diff's side");
  assert.match(find("[data-test=walk-why]")!.innerHTML, /<strong>garde<\/strong>/);
  assert.deepEqual(findAll("[data-test=walk-row]").map((r) => r.getAttribute("data-kind")), ["ctx", "del", "add"]);
  assert.match(find("[data-test=walk-anchor-lines]")!.textContent!, /:4–5/);
  assert.equal(find("[data-test=walk-context-body]"), null, "folded");
  assert.equal(find("[data-test=walk-context-head]")!.getAttribute("aria-expanded"), "false");
});

test("457:C4 a click on a context asks to unfold it, and an unfolded one draws its lines numbered", async () => {
  const folded = await mount(WalkthroughStep, props(0));
  (folded.find("[data-test=walk-context-head]") as HTMLButtonElement).click();
  assert.deepEqual(folded.emitted.toggle, [[0]]);
  const { find, findAll } = await mount(WalkthroughStep, props(0, [0]));
  assert.equal(findAll("[data-test=walk-context-body] [data-kind]").length, 2);
  assert.match(find("[data-test=walk-context-body]")!.textContent!, /1.*def f\(\).*2.*pass/s);
});

test("457:C5 an outdated step says « périmée », keeps its why, and replaces the anchor that moved by a notice naming the commit", async () => {
  const { find, findAll } = await mount(WalkthroughStep, props(1, [], WALKTHROUGH_OUTDATED));
  assert.match(find("[data-test=walk-outdated]")!.textContent!, /périmée/);
  assert.match(find("[data-test=walk-why]")!.textContent!, /On le dit/);
  assert.match(find("[data-test=walk-anchor-outdated]")!.textContent!, /abc1234/);
  assert.doesNotMatch(find("[data-test=walk-anchor-outdated]")!.textContent!, /abc1234d/);
  assert.equal(findAll("[data-test=walk-anchor-missing]").length, 0);
  assert.equal(findAll("[data-test=walk-anchor-rows]").length, 1, "the other anchor still shows its rows");
});

test("a fresh step carries no mention", async () => {
  const { find } = await mount(WalkthroughStep, props(0));
  assert.equal(find("[data-test=walk-outdated]"), null);
});

test("527:C2 a step says its figures: its files and its + and −", async () => {
  const { find } = await mount(WalkthroughStep, props(1));
  assert.match(find("[data-test=walk-step-figures]")!.textContent!, /2 fichiers · \+3\s*−1/);
});

test("527:C4 while a validation goes, its buttons are disabled", async () => {
  const { find } = await mount(WalkthroughStep, { ...props(0), marking: true });
  assert.equal(find("[data-test=walk-seen]")!.hasAttribute("disabled"), true);
});

test("527:C3 the files are a numbered list: the number, the path, the + and −, a link to the first anchor of the path", async () => {
  const { findAll } = await mount(WalkthroughStep, { ...props(1), reading: 1 });
  const files = findAll("[data-test=walk-file]");
  assert.equal(files.length, 2);
  assert.match(files[0]!.textContent!, /1\s*notes\.md\s*\+2\s*−0/);
  assert.match(files[1]!.textContent!, /2\s*core\/tri\.py\s*\+1\s*−1/);
  assert.match(files[0]!.querySelector("a")!.getAttribute("href")!, /#etape-2-ancre-1$/);
  assert.match(files[1]!.querySelector("a")!.getAttribute("href")!, /#etape-2-ancre-2$/);
  assert.deepEqual(files.map((f) => f.hasAttribute("data-reading")), [false, true]);
  assert.deepEqual(findAll("[data-test=walk-anchor]").map((a) => a.id), ["etape-2-ancre-1", "etape-2-ancre-2"]);
});

test("527:C3 a click on a file asks to go to it", async () => {
  const { find, emitted } = await mount(WalkthroughStep, props(1));
  (find("[data-test=walk-file] a") as HTMLElement).click();
  assert.deepEqual(emitted.go, [[0]]);
});

test("527:C3 the hover of a file lights the file on the other side, and the reverse", async () => {
  const { findAll } = await mount(WalkthroughStep, props(1));
  const lit = () => [...findAll("[data-test=walk-file]"), ...findAll("[data-test=walk-anchor]")].map((e) => e.hasAttribute("data-linked"));
  assert.deepEqual(lit(), [false, false, false, false]);
  findAll("[data-test=walk-file]")[1]!.dispatchEvent(new Event("mouseenter"));
  await Promise.resolve(); await Promise.resolve();
  assert.deepEqual(lit(), [false, true, false, true]);
  findAll("[data-test=walk-anchor] header")[0]!.dispatchEvent(new Event("mouseenter"));
  await Promise.resolve(); await Promise.resolve();
  assert.deepEqual(lit(), [true, false, true, false]);
  findAll("[data-test=walk-anchor] header")[0]!.dispatchEvent(new Event("mouseleave"));
  await Promise.resolve(); await Promise.resolve();
  assert.deepEqual(lit(), [false, false, false, false]);
});

test("458:C8 the figures of an outdated anchor are not counted", async () => {
  const { find } = await mount(WalkthroughStep, props(1, [], WALKTHROUGH_OUTDATED));
  assert.doesNotMatch(find("[data-test=walk-file]")!.textContent!, /\+|−/);
});

test("527:C4 « Valider l'étape » validates, « Validée » reopens, « Valider et passer » validates then asks for the next step", async () => {
  const open = await mount(WalkthroughStep, props(0));
  assert.match(open.find("[data-test=walk-seen]")!.textContent!, /Valider l'étape/);
  (open.find("[data-test=walk-seen]") as HTMLElement).click();
  (open.find("[data-test=walk-seen-next]") as HTMLElement).click();
  assert.deepEqual(open.emitted.mark, [[true], [true]]);
  assert.equal(open.emitted.next?.length, 1);
  const done = await mount(WalkthroughStep, { ...props(0), step: { ...props(0).step, validated: true } });
  assert.match(done.find("[data-test=walk-seen]")!.textContent!, /Validée/);
  (done.find("[data-test=walk-seen]") as HTMLElement).click();
  assert.deepEqual(done.emitted.mark, [[false]]);
  assert.equal(done.find("[data-test=walk-seen-next]"), null, "a validated step offers no more than its reopening");
});

test("527:C4 a validated step says so in its header", async () => {
  const { find } = await mount(WalkthroughStep, { ...props(0), step: { ...props(0).step, validated: true } });
  assert.match(find("[data-test=walk-validated]")!.textContent!, /Validée/);
});

const anchor = (path: string, line: number, legend = "", end = line, side = "new") => ({ path, side, line, end, legend });
const pieces = (outdated: CardDiff["outdated"] = []) => cardWalkthrough({ ...dep, steps: [{ ...dep.steps![0]!, anchors: [anchor("core/tri.py", 4, "Le verrou saute.", 5), anchor("notes.md", 1, "Une note."), anchor("core/tri.py", 5), anchor("core/tri.py", 4, "", 4, "old")] }] }, { card: 42, branch: "b", files: CHANGES, sources: [], outdated } as CardDiff).steps[0]!;
const many = (more: Record<string, unknown> = {}, outdated: CardDiff["outdated"] = []) => ({ step: pieces(outdated), at: 0, of: 1, open: [], commit: "abc1234def", ...more });
const text = (e: Element) => e.textContent!.replace(/\s+/g, " ").trim();

test("624:C1 a file of several anchors lists each of them, by its lines and its legend; a file of one stays as it was", async () => {
  const { findAll, emitted } = await mount(WalkthroughStep, many());
  const [tri, notes] = findAll("[data-test=walk-file]");
  const links = [...tri!.querySelectorAll("[data-test=walk-chunk]")];
  assert.deepEqual(links.map(text), ["4–5Le verrou saute.", "5", "4 avant"]);
  assert.deepEqual(links.map((l) => [l.id, l.getAttribute("href")!.split("#")[1]]), [["etape-1-lien-1", "etape-1-ancre-1"], ["etape-1-lien-3", "etape-1-ancre-3"], ["etape-1-lien-4", "etape-1-ancre-4"]]);
  assert.deepEqual(links.map((l) => l.parentElement!.hasAttribute("data-legend")), [true, false, false]);
  assert.equal(notes!.querySelector("[data-test=walk-chunk]"), null);
  assert.equal(text(notes!.querySelector("[data-test=walk-legend]")!), "Une note.");
  assert.equal(tri!.querySelector("[data-test=walk-legend]"), null, "its legends are its anchors'");
  (links[1] as HTMLElement).click();
  assert.deepEqual(emitted.go, [[2]]);
});

test("624:C3 one link only is the current place, the anchor's or the single file's, and its file is read", async () => {
  const { findAll, set } = await mount(WalkthroughStep, many({ reading: 2 }));
  const current = () => findAll("[aria-current=location]").map((e) => e.id);
  const read = () => findAll("[data-test=walk-file]").map((f) => f.hasAttribute("data-reading"));
  assert.deepEqual(current(), ["etape-1-lien-3"]);
  assert.deepEqual(read(), [true, false]);
  await set({ reading: 1 });
  assert.deepEqual(current(), ["etape-1-lien-2"]);
  assert.deepEqual(read(), [false, true]);
  await set({ reading: undefined });
  assert.deepEqual(current(), []);
});

test("624:C3 the anchor read changing draws no anchor again", async () => {
  const { set, updates } = await mount(WalkthroughStep, many({ reading: 0 }));
  updates();
  await set({ reading: 2 });
  assert.equal(updates().WalkthroughAnchor, undefined);
});

test("624:C1 the hover of an anchor in the list lights it alone, of its file all of them", async () => {
  const { findAll } = await mount(WalkthroughStep, many());
  const lit = () => findAll("[data-test=walk-anchor]").map((e) => e.hasAttribute("data-linked"));
  const over = async (el: Element, type = "mouseenter") => { el.dispatchEvent(new Event(type)); await Promise.resolve(); await Promise.resolve(); };
  const file = findAll("[data-test=walk-file]")[0]!;
  const second = file.querySelectorAll("[data-test=walk-chunk]")[1]!.parentElement!;
  await over(file);
  assert.deepEqual(lit(), [true, false, true, true]);
  await over(second);
  assert.deepEqual(lit(), [false, false, true, false]);
  await over(second, "mouseleave");
  assert.deepEqual(lit(), [true, false, true, true]);
});

test("624:C7 an outdated anchor stays a link, marked, and its notice stays on the diff's side", async () => {
  const { findAll, find } = await mount(WalkthroughStep, many({}, [{ artifact: 21, step: 1, anchor: 3 }]));
  const links = findAll("[data-test=walk-chunk]");
  assert.deepEqual(links.map((l) => l.getAttribute("data-state")), [null, "outdated", null]);
  assert.equal(links[1]!.getAttribute("title"), "Lignes changées depuis le dépôt");
  assert.match(find("#etape-1-ancre-3 [data-test=walk-anchor-outdated]")!.textContent!, /Lignes changées depuis le dépôt/);
});

test("624:C1 the header of an anchor names its lines as the list does", async () => {
  const { findAll } = await mount(WalkthroughStep, many());
  assert.deepEqual(findAll("[data-test=walk-anchor-lines]").map(text), [":4–5", ":1", ":5", ":4 avant"]);
});
