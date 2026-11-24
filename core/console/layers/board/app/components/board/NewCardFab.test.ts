import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import NewCardFab from "./NewCardFab.vue";

const type = (id: string, label: string) => ({ id, label, artifacts: [], decisions: [], journal: [], handler: null });
const board = (id: string, name: string, birth: string, types = [type("card", "Carte")]) => ({
  id, name, types, states: [{ id: "a", label: "Ailleurs", start: false }, { id: "b", label: birth, start: true }],
});
const props = (more: Record<string, unknown> = {}) => ({
  boards: [board("self", "Self", "Cadrage"), board("flux", "Flux", "À faire", [type("idea", "Idée"), type("fix", "Correction")])],
  busy: false, error: "", open: false, board: "self", form: { title: "", brief: "", type: "" }, ...more,
});

test("with no board that can take a card, there is no button", async () => {
  const { find } = await mount(NewCardFab, props({ boards: [] }));
  assert.equal(find("[data-test=card-fab]"), null);
});

test("the button opens the form", async () => {
  const opened: unknown[] = [];
  const { find } = await mount(NewCardFab, props({ "onUpdate:open": (o: unknown) => opened.push(o) }));
  (find("[data-test=card-fab]") as HTMLButtonElement).click();
  assert.deepEqual(opened, [true]);
});

test("the form has a tab per board, the one chosen pressed, each by its name with its id beside it in monospace", async () => {
  const { find, findAll } = await mount(NewCardFab, props({ open: true }));
  assert.deepEqual(findAll("[data-test=card-fab-boards] button").map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Selfself", "true"], ["Fluxflux", "false"]]);
  assert.deepEqual(findAll("[data-test=card-fab-boards] .segmented__tag.mono").map((t) => t.textContent), ["self", "flux"]);
  assert.ok(find("[data-test=board-new-card-title]"));
});

test("the form follows the board chosen: its birth state, and its types when it has several", async () => {
  const { find, findAll, set } = await mount(NewCardFab, props({ open: true }));
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /dans l'état « Cadrage »/);
  assert.equal(find("[data-test=board-new-card-type]"), null);   // one type: nothing to choose
  await set({ board: "flux" });
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /dans l'état « À faire »/);
  assert.deepEqual(findAll("[data-test=board-new-card-type] button").map((b) => b.textContent), ["Idée", "Correction"]);
  assert.ok(find("[data-test=card-fab-boards]")!.compareDocumentPosition(find("[data-test=board-new-card-type]")!) & Node.DOCUMENT_POSITION_FOLLOWING);
});

test("a tab chosen is told to the page, and the form sent is emitted", async () => {
  const chosen: unknown[] = [];
  const { find, findAll, emitted } = await mount(NewCardFab, props({ open: true, form: { title: "Une idée", brief: "", type: "" }, "onUpdate:board": (b: unknown) => chosen.push(b) }));
  (findAll("[data-test=card-fab-boards] button")[1] as HTMLButtonElement).click();
  assert.deepEqual(chosen, ["flux"]);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});
