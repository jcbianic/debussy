// A card's page (its dashboard) in English: the words are the catalogue's, the data (titles, names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { GROUPS, PR, detail } from "../../../test/fixtures.ts";
import Dashboard from "./Dashboard.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("a card's page draws its description, its totals and its panels in English", async () => {
  const props = { detail: detail({ groups: GROUPS.map((g) => ({ ...g, types: g.types.map((t) => ({ ...t, open: 0 })) })) }), focus: null, now: Date.parse("2026-11-09T10:17:00Z"), texts: {}, lines: [] };
  await inLanguage("en", async () => {
    const demo = await mount(Dashboard, { ...props, tab: "demo" });
    assert.match(text(demo.find, "[data-test=card-brief-toggle]"), /Description/);
    assert.match(text(demo.find, "[data-test=card-totals]"), /Time 1 d 20 hDirector's wait 4 h 09 \+ 1 h 12 ongoingSessions 0/);
    assert.match(text(demo.find, "[data-test=card-panel]"), /La démo1 version · 2 files/);
    assert.match(text((await mount(Dashboard, { ...props, tab: "pr", detail: detail({ groups: [{ label: "Revue", types: [PR] }] }) })).find, "[data-test=card-panel]"), /1 version · 2 links/);
    assert.match(text((await mount(Dashboard, { ...props, tab: "questions", detail: detail() })).find, "[data-test=card-panel]"), /Questions1 version · 1 file · 1 open question/);
    const talk = await mount(Dashboard, { ...props, tab: "echange" });
    assert.match(text(talk.find, "[data-test=card-panel]"), /TalkThe conversation with the card's handler\..*No handler: if its board gives one, the first message starts it\./);
    assert.equal(talk.find("[data-test=card-tell]")!.getAttribute("data-test"), "card-tell");
    assert.match(text((await mount(Dashboard, { ...props, tab: "diff" })).find, "[data-test=card-panel]"), /^DiffWhat the card changed: a file on the left, its diff on the right\./);
    assert.match(text((await mount(Dashboard, { ...props, tab: "journal", focus: "validation" })).find, "[data-test=card-focus]"), /during “À valider”/);
    assert.match(text((await mount(Dashboard, { ...props, tab: "timeline" })).find, "[data-test=card-panel]"), /^TimelineThe card's journal told through time, state by state\..*Reading the timeline…/);
  });
});
