import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Tools from "./Tools.vue";
import { boardTabs } from "../../utils/boardAddress.ts";
import { tongueOf } from "../../../../../test/i18n.ts";

const turns = { capacity: 3, active: [1, 2], queue: [], paused: false };
const props = (more = {}) => ({ turns, awaiting: [], presets: [{ id: "cadrage", label: "Cadrage" }], preset: "", modified: false, busy: false, tab: "cards", tabs: boardTabs(tongueOf("fr")), dense: false, problem: false, search: "", ...more });

test("the state of the board is on the left, the tools of its view on the right", async () => {
  const { find } = await mount(Tools, props());
  const bar = find("[data-test=board-tools]")!;
  assert.equal(bar.getAttribute("role"), "toolbar");
  const [state, view] = [...bar.children];
  assert.ok(state!.querySelector("[data-test=board-capacity]") && state!.querySelector("[data-test=board-presets]"));
  assert.ok(view!.querySelector("[data-test=board-search]") && view!.querySelector("[data-test=board-dense]") && view!.querySelector("[data-test=board-tab]"));
});

test("what is asked comes out: a capacity, a pause, a preset, a view, folding the cards", async () => {
  const { find, emitted } = await mount(Tools, props());
  (find("[data-test=board-capacity-more]") as HTMLButtonElement).click();
  (find("[data-test=board-capacity-pause]") as HTMLButtonElement).click();
  (find("[data-test=board-preset-cadrage]") as HTMLButtonElement).click();
  (find("[data-test=board-dense]") as HTMLButtonElement).click();
  ([...find("[data-test=board-tab]")!.querySelectorAll("button")].find((b) => b.textContent === "Journal") as HTMLButtonElement).click();
  assert.deepEqual([emitted.set, emitted.pause, emitted.apply, emitted.fold, emitted.tab], [[[4]], [[true]], [["cadrage"]], [[]], [["journal"]]]);
});

test("the delivered keeps the search, which narrows its clusters, but has no folding and no agent chip", async () => {
  const { find } = await mount(Tools, props({ tab: "delivered", agent: { agent: "farrenc", agent_name: "Farrenc", has_face: false, cards: 3 } }));
  assert.ok(find("[data-test=board-search]"));
  assert.equal(find("[data-test=board-dense]"), null);
  assert.equal(find("[data-test=board-agent-chip]"), null);
});

test("the journal has no search and no folding, only the views", async () => {
  const { find } = await mount(Tools, props({ tab: "journal" }));
  assert.equal(find("[data-test=board-search]"), null);
  assert.equal(find("[data-test=board-dense]"), null);
  assert.ok(find("[data-test=board-tab]"));
  assert.ok(find("[data-test=board-capacity]"));
});

test("folding says what it will do, with no label", async () => {
  const { find, set } = await mount(Tools, props());
  assert.equal(find("[data-test=board-dense]")!.getAttribute("aria-label"), "Replier les cartes");
  await set({ dense: true });
  assert.equal(find("[data-test=board-dense]")!.getAttribute("aria-label"), "Déplier les cartes");
});

test("a board whose definition does not read has only its views", async () => {
  const { find } = await mount(Tools, props({ problem: true }));
  assert.equal(find("[data-test=board-capacity]"), null);
  assert.equal(find("[data-test=board-presets]"), null);
  assert.equal(find("[data-test=board-search]"), null);
  assert.ok(find("[data-test=board-tab]"));
});

test("a chip names the agent whose cards are shown, with their number, and its cross removes the filter", async () => {
  const none = await mount(Tools, props());
  assert.equal(none.find("[data-test=board-agent-chip]"), null);
  const { find, emitted } = await mount(Tools, props({ agent: { agent: "farrenc", agent_name: "Farrenc", has_face: false, cards: 3 } }));
  const chip = find("[data-test=board-agent-chip]")!;
  assert.equal(chip.textContent!.replace(/\s+/g, " ").trim(), "FCartes de Farrenc · 3");
  (find("[data-test=board-agent-clear]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.clear, [[]]);
});

test("the journal has no chip: the filter is of the cards", async () => {
  const { find } = await mount(Tools, props({ tab: "journal", agent: { agent: "farrenc", agent_name: "Farrenc", has_face: false, cards: 3 } }));
  assert.equal(find("[data-test=board-agent-chip]"), null);
});

test("476:C7 on the clone the search is of its branches, cards are not folded, and the four views come from the page", async () => {
  const { find } = await mount(Tools, props({ tab: "clone", tabs: boardTabs(tongueOf("fr"), true) }));
  assert.equal(find("[data-test=board-search]")!.getAttribute("placeholder"), "Branche, chemin, carte, agent…");
  assert.equal(find("[data-test=board-dense]"), null);
  assert.deepEqual([...find("[data-test=board-tab]")!.querySelectorAll("button")].map((b) => b.textContent!.trim()), ["Cartes", "Livré", "Journal", "Clone"]);
});

test("597:C9 without the lots' switch the board has none, and with it the switch says whether the lanes are on", async () => {
  const none = await mount(Tools, props());
  assert.equal(none.find("[data-test=board-by-lot]"), null);
  const { find, set, emitted } = await mount(Tools, props({ byLot: false }));
  assert.equal(find("[data-test=board-by-lot]")!.getAttribute("aria-pressed"), "false");
  (find("[data-test=board-by-lot]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.byLot, [[]]);
  await set({ byLot: true });
  assert.equal(find("[data-test=board-by-lot]")!.getAttribute("aria-pressed"), "true");
  await set({ tab: "journal" });
  assert.equal(find("[data-test=board-by-lot]"), null);
});
