// A card's page presenters in English: the words are the catalogue's, the data (titles, names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { GROUPS } from "../../../test/fixtures.ts";
import Filters from "./Filters.vue";
import Pause from "./Pause.vue";
import RailAgents from "./RailAgents.vue";
import State from "./State.vue";
import Tabs from "./Tabs.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("the agents of the rail count their interventions in English, at 1 and at 2, and say when none came", async () => {
  const agent = (n: number) => ({ id: "id-1", name: "card-42", status: "done", interventions: n, has_face: false });
  const props = { busy: false, failure: "", told: "" };
  await inLanguage("en", async () => {
    assert.match(text((await mount(RailAgents, { ...props, agents: [agent(1)] })).find, "[data-test=rail-agents]"), /id-1 · 1 intervention/);
    assert.match(text((await mount(RailAgents, { ...props, agents: [agent(2)] })).find, "[data-test=rail-agents]"), /id-1 · 2 interventions/);
    assert.equal(text((await mount(RailAgents, { ...props, agents: [] })).find, "[data-test=rail-no-agent]"), "No agent has intervened on this card yet.");
  });
});

test("the tabs, the pause, the state and the filters say their words in English", async () => {
  await inLanguage("en", async () => {
    const tabs = await mount(Tabs, { groups: GROUPS, active: "journal", journal: 3, diff: 2 });
    assert.match(text(tabs.find, "[data-test=card-tabs]"), /Handler.*Talk.*Observability.*Diff2.*Journal3.*Timeline/);
    assert.equal(tabs.find("[data-test=card-tabs]")!.getAttribute("aria-label"), "Card views");
    const pause = await mount(Pause, { paused: true, reason: "", busy: false, failure: "" });
    assert.equal(text(pause.find, "[data-test=card-paused]"), "Paused");
    assert.equal(text(pause.find, "[data-test=card-resume]"), "Resume");
    assert.equal(text((await mount(State, { state: "" })).find, "[data-test=card-state]"), "no state");
    assert.equal(text((await mount(Filters, { shown: "current" })).find, "[data-test=card-filters]"), "ActiveYoursArchived");
  });
});

