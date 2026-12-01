// The configuration page's banner, grid and sections in English: the words are the catalogue's, the data stays as the instance wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { BoardHealth } from "../../utils/boardSettings.ts";
import { boardSettings } from "../../utils/boardSettings.ts";
import Settings from "./Settings.vue";
import SettingsHealth from "./SettingsHealth.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();
const health = (more: Partial<BoardHealth> = {}): BoardHealth => ({ tone: "ok", status: "same", problem: "", refused: "", draft: false, stale: false, migration: "", former: [], ...more });

test("the banner says the file's state, the draft and the former forms in English", async () => {
  await inLanguage("en", async () => {
    const ok = await mount(SettingsHealth, { health: health(), updated: "2026-11-08T13:05:00Z", busy: false });
    assert.match(text(ok.find, "[data-test=board-health]"), /^The file reads: the active definition is its own\. Active definition of 08\/11/);
    const warn = await mount(SettingsHealth, { health: health({ tone: "warn", draft: true, former: [{ place: "types[0].legacy", now: "handler" }] }), updated: "", busy: false });
    assert.match(text(warn.find, "[data-test=board-health-draft]"), /^Draft not saved: the view shows the active definition, not the draft\.\s*Save\s*Back to the file$/);
    assert.equal(text(warn.find, "[data-test=board-health-former]"), "types[0].legacy — former form, to write: handler");
  });
});

test("the tiles, the contents and the sections say their labels, statuses and defaults in English", async () => {
  await inLanguage("en", async () => {
    const board = { post: false, problem: "", migration: "", former: [], states: [{ id: "a", label: "A", sources: null, when: "", demandable: [], end: "", fold: false, start: true, steward: null }], columns: [], state_capacity: {}, state_pause: {}, types: [], repositories: [], recipes: [], routines: [], presets: [], issues: [], watch: null };
    const families = boardSettings({ board, clones: [] } as never, { board: 1, "states[0]": 3 }, [], []);
    const { find } = await mount(Settings, { detail: { board, clones: [] }, families, places: { board: 1, "states[0]": 3 }, linked: true, recruits: [] });
    assert.equal(find("[data-test=board-tile-states]")!.getAttribute("aria-label"), "States: 1 state, set");
    assert.equal(find("[data-test=board-tile-watch]")!.getAttribute("aria-label"), "Watch: —, default");
    assert.equal(find("[data-test=board-toc]")!.getAttribute("aria-label"), "Settings contents");
    assert.equal(text(find, "[data-test=board-settings-watch] [data-test=board-settings-none]"), "not declared No watch: nobody is told of a card that stopped.");
  });
});

test("the banner counts the families in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(SettingsHealth, { health: health(), updated: "", busy: false, tally: { families: 13, set: 4, default: 9 } });
    assert.match(text(find, "[data-test=board-health-tally]"), /13 families · 4 set · 9 by default/);
  });
});

test("the banner says in English why there is no link into the file", async () => {
  await inLanguage("en", async () => {
    const bad = await mount(SettingsHealth, { health: health({ tone: "bad", problem: "x" }), updated: "2026-11-08T13:05:00Z", busy: false });
    assert.match(text(bad.find, "[data-test=board-health-nolink]"), /^No link into the file: its definition does not read\.$/);
    const refused = await mount(SettingsHealth, { health: health({ tone: "warn", refused: "agent: zz is no longer declared" }), updated: "2026-11-08T13:05:00Z", busy: false });
    assert.match(text(refused.find, "[data-test=board-health-nolink]"), /check is refused \(agent: zz is no longer declared\): no link into the file/);
  });
});
