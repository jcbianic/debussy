// A card's relations views in English: the words are the catalogue's, the data (names, personas, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import Relations from "./Relations.vue";
import RelationsInstruments from "./RelationsInstruments.vue";
import RelationsReplay from "./RelationsReplay.vue";
import RelationsSummary from "./RelationsSummary.vue";

const { card, instruments, T } = relationsFixture;
const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("the star says its crumbs, its keys, its legend and its states in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
    assert.equal(find("nav")!.getAttribute("aria-label"), "Breadcrumb");
    assert.match(text(find, ".card-rel__keys"), /^click the exchange · double-click \/ Enter centre · ⌫ Esc go up · ⇧ click \/ ⇧ Enter their conversation$/);
    assert.match(text(find, "[data-test=relations-legend]"), /Director.*① order of entryarea = costline = volume of exchangedepositstacked bubble: several missionsfixed ring: activefaded \+ ✓: done$/);
    assert.equal(find("svg")!.getAttribute("aria-label"), "Relations of the agent at the centre");
    assert.match(find("[data-test=relations-node][data-key=director]")!.getAttribute("aria-label") ?? find("[data-key=director]")!.outerHTML, /Space: the exchange|Director/);
  });
});

test("the centre's summary, the panel of tools and the replay frieze say their words in English", async () => {
  await inLanguage("en", async () => {
    const summary = await mount(RelationsSummary, { relations: card(2), centre: "assignment:1" });
    assert.equal(text(summary.find, "[data-test=summary-state]"), "done");
    assert.equal(text(summary.find, "[data-test=summary-runs]"), "2 runs · 11:00–…");
    assert.match(text(summary.find, "[data-test=relations-summary]"), /at the centre.*State.*Runs.*Cost.*Sessions.*Its exchanges, in order \(/);
    assert.equal(text(summary.find, "[data-test=relations-hint]"), "A click on a bubble or a line opens the exchange, word for word.");
    const tools = await mount(RelationsInstruments, { name: "card-42", kind: "tools", read: instruments(), command: "sed", tool: null });
    assert.equal(text(tools.find, "[data-test=instruments-head]"), "card-42's tools");
    assert.match(text(tools.find, "[data-test=instruments-tool][data-tool=Bash]"), /Bash5 calls/);
    assert.match(text(tools.find, "[data-test=instruments-tool][data-tool=Bash]"), /run 1/);
    assert.match(text(tools.find, "header"), /filter: sed/);
    const frieze = await mount(RelationsReplay, { relations: card(2), at: null, end: Date.parse(T(59)) });
    assert.equal(text(frieze.find, "[data-test=replay-play]"), "▶ Replay");
    assert.match(text(frieze.find, "[data-test=replay-time]"), /snapshot · \d+\/\d+ agents/);
  });
});
