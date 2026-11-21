import { afterEach, test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { AWAITED, detail, QUESTIONS_DONE } from "../../../test/fixtures.ts";
import DecidePanel from "./DecidePanel.vue";

const framing = { ...AWAITED.deposits[0]!, id: 5, type: "framing", name: "cadrage.md" };
const awaiting = detail({ awaited: [{ ...AWAITED, id: "framing", label: "Verdict de cadrage", on: ["framing"], deposits: [framing] }] });
const answers = QUESTIONS_DONE.versions[0]!.deposits[0]!.questions;
const base = { open: true, detail: awaiting, pieces: [framing], texts: { 5: "# Le cadrage\n\nTrier par activité." }, answers, left: 0, busy: false, failure: "" };
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("the panel is the card's: its title, its board and number, and a way to its page", async () => {
  const { find } = await mount(DecidePanel, base);
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Le tri");
  assert.equal(find("[data-description]")!.textContent, "Self · n° 1");
  assert.equal(find("[data-test=card-decide-page]")!.getAttribute("href"), "/cards/1");
});

test("above the verdict, the piece it is taken on, read as markdown", async () => {
  const { find } = await mount(DecidePanel, base);
  const piece = find("[data-test=card-decide-piece]")!;
  assert.equal(text(piece.querySelector("[data-test=card-decide-piece-name]")), "cadrage.md");
  assert.match(text(piece.querySelector(".md"))!, /Trier par activité\./);   // formatted, not its source
});

test("with a piece and answers, two tabs: the piece first, the answers on a click, the verdict still there", async () => {
  const { find, findAll } = await mount(DecidePanel, base);
  const tabs = findAll("[data-test=card-decide-tabs] button");
  assert.deepEqual(tabs.map((t) => text(t)), ["cadrage.md", "Réponses"]);
  assert.equal(tabs[0]!.getAttribute("aria-pressed"), "true");
  assert.equal(find("[data-test=card-decide-read] [data-test=card-decide-piece]") !== null, true);
  assert.equal(findAll("[data-test^=card-answered-]").length, 0);
  (tabs[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(findAll("[data-test=card-decide-read] [data-test^=card-answered-]").length, 2);
  assert.equal(find("[data-test=card-decide-piece]"), null);
  assert.equal(find("[data-test=card-decide-foot] [data-test=card-decisions]") !== null, true);
});

test("a single piece with no answers has no tab bar", async () => {
  const { find } = await mount(DecidePanel, { ...base, answers: [] });
  assert.equal(find("[data-test=card-decide-tabs]"), null);
  assert.match(text(find("[data-test=card-decide-read] .md"))!, /Trier par activité\./);
});

test("two pieces: a click on the second tab shows the second piece", async () => {
  const plan = { ...framing, id: 6, type: "plan", name: "plan.md" };
  const { find, findAll } = await mount(DecidePanel, { ...base, answers: [], pieces: [framing, plan], texts: { 5: "# Le cadrage", 6: "# Le plan" } });
  assert.equal(text(find("[data-test=card-decide-piece-name]")), "cadrage.md");
  (findAll("[data-test=card-decide-tabs] button")[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(text(find("[data-test=card-decide-piece-name]")), "plan.md");
  assert.match(text(find("[data-test=card-decide-read] .md"))!, /Le plan/);
});

test("another card brings the panel back to its first tab", async () => {
  const { find, findAll, set } = await mount(DecidePanel, base);
  (findAll("[data-test=card-decide-tabs] button")[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(find("[data-test=card-decide-piece]"), null);
  await set({ detail: detail({ card: { ...awaiting.card, id: 2 }, awaited: awaiting.awaited }) });
  assert.equal(find("[data-test=card-decide-piece]") !== null, true);
});

test("the verdict, its failure, « Carte suivante » and the notice stand in the foot, outside the reading zone", async () => {
  const { find } = await mount(DecidePanel, { ...base, left: 1, failure: "non" });
  for (const t of ["card-decisions", "card-decide-failure", "card-decide-next"]) {
    assert.equal(find(`[data-test=card-decide-foot] [data-test=${t}]`) !== null, true, t);
    assert.equal(find(`[data-test=card-decide-read] [data-test=${t}]`), null, t);
  }
  const done = detail({ awaited: [] });
  const m = await mount(DecidePanel, { ...base, detail: done, pieces: [], answers: [] });
  assert.equal(m.find("[data-test=card-decide-foot] [data-test=card-decide-nothing]") !== null, true);
});

test("a verdict chosen goes up with the card's decision and option", async () => {
  const { find, emitted } = await mount(DecidePanel, base);
  (find("[data-test=card-option-framing-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide, [[{ decision: "framing", option: "ok", note: "" }]]);
});

test("a verdict already taken says so, with no options", async () => {
  const done = detail({ awaited: [], decisions: [{ id: 6, decision: "framing", option: "go", text: "Verdict de cadrage : Go", green: true, note: "", at: "2026-11-19T12:50:31Z", actor: "director", actor_name: "director" }] });
  const { find } = await mount(DecidePanel, { ...base, detail: done, pieces: [], answers: [] });
  assert.equal(text(find("[data-test=card-decide-nothing]")), "Déjà tranchée : Go, 12:50");
  assert.equal(find("[data-test=card-decisions]"), null);
});

test("a card whose handler owes a deposit offers nothing to decide, and says what it owes", async () => {
  const due = detail({ awaited: [], activity: { ...detail().activity, word: "idle", waits_for: "handler", waits_on: "redéposer « Le cadrage »" } });
  const { find } = await mount(DecidePanel, { ...base, detail: due, pieces: [], answers: [] });
  assert.equal(text(find("[data-test=card-decide-nothing]")), "Rien à trancher : son handler doit redéposer « Le cadrage »");
  assert.equal(find("[data-test=card-decisions]"), null);
});

test("a verdict that fails says why, in red, once", async () => {
  const { find, findAll } = await mount(DecidePanel, { ...base, failure: "le verdict est déjà pris" });
  assert.equal(text(find("[data-test=card-decide-failure]")), "le verdict est déjà pris");
  assert.equal(findAll("[data-tone=bad]").length, 1);
});

test("« Carte suivante » says how many are left, and asks for the next; with none left it is not offered", async () => {
  const { find, emitted, set } = await mount(DecidePanel, { ...base, left: 2 });
  assert.equal(text(find("[data-test=card-decide-next]")), "Carte suivante (2 restantes)");
  (find("[data-test=card-decide-next]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.skip, [[]]);
  await set({ left: 0 });
  assert.equal(find("[data-test=card-decide-next]"), null);
});

test("the card is read before it is drawn", async () => {
  const { find } = await mount(DecidePanel, { ...base, detail: null });
  assert.match(text(find("[data-test=card-decide-reading]"))!, /se lit/);
});

const other = (n: number) => detail({ card: { ...awaiting.card, id: n, title: `Carte ${n}` }, awaited: awaiting.awaited });
const win = window as unknown as Record<string, unknown>;
const original = win.matchMedia;
afterEach(() => { win.matchMedia = original; });   // one process runs every file: the stub leaves nothing behind
const later = (ms = 40) => new Promise((r) => setTimeout(r, ms));
const foot = (find: (s: string) => Element | null) => [find("[data-test=card-option-framing-ok]"), find("[data-test=card-decide-next]")] as (HTMLButtonElement | null)[];

test("the first opening is not an arrival: no focus move, no announcement, no mark", async () => {
  const { find } = await mount(DecidePanel, { ...base, left: 1 });
  await later();
  assert.equal(text(find("[data-test=card-decide-live]")), "");
  assert.equal(find("[data-arrived]"), null);
  assert.notEqual(document.activeElement, find("[data-test=card-decide-title]"));
  assert.deepEqual(foot(find).map((b) => b?.disabled), [false, false]);
});

test("another card slides in: the foot is inactive while it does, then the focus is on the title, the card is announced and its number marked", async () => {
  win.matchMedia = (q: string) => ({ matches: false, media: q });
  const { find, set } = await mount(DecidePanel, { ...base, left: 1 });
  await set({ detail: other(2) });
  assert.deepEqual(foot(find).map((b) => b?.disabled), [true, true]);   // entering
  await later();
  assert.deepEqual(foot(find).map((b) => b?.disabled), [false, false]);
  assert.equal(document.activeElement, find("[data-test=card-decide-title]"));
  assert.equal(text(find("[data-test=card-decide-live]")), "Carte #2 : Carte 2");
  assert.equal(find("[data-description] [data-arrived]") !== null, true);
});

test("with reduced motion, the new card is drawn and the foot active at once, with no transition to wait for", async () => {
  win.matchMedia = (q: string) => ({ matches: q === "(prefers-reduced-motion: reduce)", media: q });
  const { find, set } = await mount(DecidePanel, { ...base, left: 1 });
  await set({ detail: other(2) });
  assert.equal(text(find("[data-test=card-decide-title]")), "Carte 2");
  assert.deepEqual(foot(find).map((b) => b?.disabled), [false, false]);
});
