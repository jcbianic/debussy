import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, reset } from "../../../../../test/nuxt.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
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

test("UX 2: the button's tooltip names what it makes, and the dialog says what goes elsewhere, in French and in English", async () => {
  const { find } = await mount(NewCardFab, props({ open: true }));
  assert.equal(find("[data-test=card-fab]")!.closest("[data-tip]")!.getAttribute("data-tip"), "Nouvelle carte");
  assert.match(find("[data-test=card-fab-when]")!.textContent!, /changer un board ou un agent, passez par « Demande au steward »/);
  assert.equal(find("[data-test=board-new-card-brief] textarea, textarea[data-test=board-new-card-brief]")!.getAttribute("placeholder"), "Le résultat attendu, en une ou deux phrases");
  await inLanguage("en", async () => {
    const en = await mount(NewCardFab, props({ open: true }));
    assert.equal(en.find("[data-test=card-fab]")!.closest("[data-tip]")!.getAttribute("data-tip"), "New card");
    assert.match(en.find("[data-test=card-fab-when]")!.textContent!, /To change a board or an agent, use “Ask a steward”/);
  });
});

test("UX 2: with no board chosen none is pressed, the dialog asks for one, and nothing is sent until it is", async () => {
  const { find, findAll, set } = await mount(NewCardFab, props({ open: true, board: "", form: { title: "Une idée", brief: "", type: "" } }));
  assert.deepEqual(findAll("[data-test=card-fab-boards] button").map((b) => b.getAttribute("aria-pressed")), ["false", "false"]);
  assert.ok(find("[data-test=card-fab-choose]"));
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
  await set({ board: "flux" });
  assert.equal(find("[data-test=card-fab-choose]"), null);
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, false);
});

test("the form has a tab per board, the one chosen pressed, each by its name alone, its id nowhere", async () => {
  const { find, findAll } = await mount(NewCardFab, props({ open: true }));
  assert.deepEqual(findAll("[data-test=card-fab-boards] button").map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Self", "true"], ["Flux", "false"]]);
  assert.equal(find("[data-test=card-fab-boards] .segmented__tag"), null);
  assert.doesNotMatch(find("[data-test=card-fab-boards]")!.textContent ?? "", /self|flux/);
  assert.ok(find("[data-test=board-new-card-title]"));
});

test("the choice of the board has a visible label, the name of its group, and no help speaks of a handler (UX 116)", async () => {
  const { find } = await mount(NewCardFab, props({ open: true }));
  const group = find("[data-test=card-fab-boards]")!;
  assert.ok(group.closest("[data-label=Board]"), "the group stands under its label");
  assert.equal(group.getAttribute("aria-label"), "Board");
  assert.equal(find("[data-label=Titre]")!.getAttribute("help"), "Laissez vide : l'agent proposera un titre. La carte naît dans l'état « Cadrage ».");
});

test("the form follows the board chosen: its birth state, and its types when it has several", async () => {
  const { find, findAll, set } = await mount(NewCardFab, props({ open: true }));
  assert.match(find("[data-label=Titre]")!.getAttribute("help")!, /dans l'état « Cadrage »/);
  assert.equal(find("[data-test=board-new-card-type]"), null);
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

const TUNED = {
  harness: "claude", harness_from: "agent", model: "opus", model_from: "agent", effort: "high", effort_from: "agent", cleared: [], unheld: [],
  harnesses: [{ harness: "claude", name: "Claude Code", default: true, models: true, why: "" }],
};
const tunable = { ...type("card", "Carte"), handler: { agent: "e3vfdd", agent_name: "Ravel", function: "", tunable: true } as never };

test("353:C2 the tuning is offered on a board whose type offers it, and not on another; changing board empties what was chosen", async () => {
  reset();
  gateway.on("GET /api/cards/tuning", TUNED);
  const boards = [board("self", "Self", "Cadrage", [tunable]), board("flux", "Flux", "À faire")];
  const { find, set, emitted } = await mount(NewCardFab, props({ boards, open: true, form: { title: "", brief: "", type: "", tuning: { model: "sonnet" } } }));
  for (let i = 0; i < 40 && !find("[data-test=board-new-card-tuning]"); i++) await new Promise((r) => setTimeout(r, 10));
  assert.ok(find("[data-test=board-new-card-tuning]"));
  assert.equal(gateway.to("GET /api/cards/tuning")[0]!.query!.board, "self");
  await set({ board: "flux" });
  assert.equal(find("[data-test=board-new-card-tuning]"), null);
  const forms = emitted["update:form"]!.map((a) => a[0] as Record<string, unknown>);
  assert.equal("tuning" in forms.at(-1)!, false);
});
