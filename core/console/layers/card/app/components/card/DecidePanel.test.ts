import { test } from "node:test";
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
  assert.equal(find("[data-test=card-decide-page]")!.getAttribute("href"), "/boards/self/cards/1");
});

test("above the verdict, the piece it is taken on, read as markdown", async () => {
  const { find } = await mount(DecidePanel, base);
  const piece = find("[data-test=card-decide-piece]")!;
  assert.equal(text(piece.querySelector("[data-test=card-decide-piece-name]")), "cadrage.md");
  assert.match(text(piece.querySelector(".md"))!, /Trier par activité\./);   // formatted, not its source
});

test("under the piece, the answers the Director gave to the questionnaire, then the verdict's options", async () => {
  const { find, findAll } = await mount(DecidePanel, base);
  assert.equal(findAll("[data-test^=card-answered-]").length, 2);
  assert.equal(find("[data-test=card-decisions]") !== null, true);
  const order = [find("[data-test=card-decide-piece]"), find("[data-test=card-answered-mobile]"), find("[data-test=card-decisions]")] as Element[];
  assert.equal(order[0]!.compareDocumentPosition(order[1]!) & Node.DOCUMENT_POSITION_FOLLOWING, Node.DOCUMENT_POSITION_FOLLOWING);
  assert.equal(order[1]!.compareDocumentPosition(order[2]!) & Node.DOCUMENT_POSITION_FOLLOWING, Node.DOCUMENT_POSITION_FOLLOWING);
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

test("a card whose orchestrator owes a deposit offers nothing to decide, and says what it owes", async () => {
  const due = detail({ awaited: [], activity: { ...detail().activity, word: "idle", waits_for: "orchestrator", waits_on: "redéposer « Le cadrage »" } });
  const { find } = await mount(DecidePanel, { ...base, detail: due, pieces: [], answers: [] });
  assert.equal(text(find("[data-test=card-decide-nothing]")), "Rien à trancher : son orchestrateur doit redéposer « Le cadrage »");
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
