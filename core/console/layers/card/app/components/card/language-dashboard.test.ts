// A card's page (its dashboard) in English: the words are the catalogue's, the data (titles, names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { GROUPS, PR, detail } from "../../../test/fixtures.ts";
import Dashboard from "./Dashboard.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("a card's page draws its description and its panels in English", async () => {
  const props = { detail: detail({ groups: GROUPS.map((g) => ({ ...g, types: g.types.map((t) => ({ ...t, open: 0 })) })) }), clock: () => Date.parse("2026-11-09T10:17:00Z"), reading: { texts: {} }, lines: [] };
  await inLanguage("en", async () => {
    const demo = await mount(Dashboard, { ...props, tab: "demo" });
    assert.equal(demo.find("[data-test=card-brief]"), null, "the description is the rail's");
    assert.equal(demo.find("[data-test=card-totals]"), null, "the totals are the rail's");
    assert.match(text(demo.find, "[data-test=card-panel]"), /by card-1decision awaitedOpen full page/);
    assert.match(text((await mount(Dashboard, { ...props, tab: "pr", detail: detail({ groups: [{ label: "Revue", types: [PR] }] }) })).find, "[data-test=card-panel]"), /2 links/);
    assert.match(text((await mount(Dashboard, { ...props, tab: "questions", detail: detail() })).find, "[data-test=card-panel]"), /Questions1 version · 1 file · 1 open question/);
    const talk = await mount(Dashboard, { ...props, tab: "echange" });
    assert.match(text(talk.find, "[data-test=card-panel]"), /No handler: if its board gives one, the first message starts it\./);
    assert.equal(talk.find("[data-test=card-tell]")!.getAttribute("data-test"), "card-tell");
    const handled = await mount(Dashboard, { ...props, tab: "echange", lecture: "relations", detail: detail({ handler: { id: "s1", name: "card-42", status: "idle" } as never }) });
    assert.match(text(handled.find, "[data-test=card-talk-view]"), /Conversation.*Tree.*Star/);
    assert.match(text((await mount(Dashboard, { ...props, tab: "diff" })).find, "[data-test=card-panel]"), /^DiffWhat the card changed: a file on the left, its diff on the right\./);
    assert.match(text((await mount(Dashboard, { ...props, tab: "metrics" })).find, "[data-test=card-panel]"), /^MetricsThe card's measure: what it changed, and where the repository stands\.CostNo run has cost anything yet\.TimeReading the timeline…Measurenot measured yet/);
    assert.match(text((await mount(Dashboard, { ...props, tab: "timeline" })).find, "[data-test=card-panel]"), /^TimelineThe card's journal told through time, state by state\..*Reading the timeline…/);
  });
});
