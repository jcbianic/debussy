// The rest of the instance's presenters in English: the steward, the header's pill, the extensions and the shortcuts.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Rail from "./Rail.vue";
import Sessions from "./Sessions.vue";
import Extensions from "./Extensions.vue";
import ShortcutsPanel from "./ShortcutsPanel.vue";
import ShortcutsRail from "./ShortcutsRail.vue";
import ShortcutTable from "./ShortcutTable.vue";
import StewardPanel from "./StewardPanel.vue";
import StewardPill from "./StewardPill.vue";
import UpdatePill from "./UpdatePill.vue";

const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

const NOW = Date.parse("2026-11-08T12:00:00Z");
const instance = { folder: "/src/demo", id: "demo", name: "Demo", version: "0.3.0", icon: null, language: "en", product: "acme/demo", ports: { gateway: 3151, console: 3150 } };
const about = { debussy: "0.2.0", checkout: null, commit: null, runtime: "/r/demo", updatable: true, extensions: [], claude_dir: null, vibe_dir: null, pinned: "0.2.0",
  instance } as never;
const update = { by: "tag", channel: "stable", running: "0.2.0", latest: "0.2.2", behind: ["0.2.1", "0.2.2"], up_to_date: false, source: "pypi", checked_at: "2026-11-08T11:55:00Z" } as never;
const session = { id: "s1", name: "alpha", title: "", status: "running", pending: 2, started_at: "2026-11-08T11:00:00Z", ended_at: null, owner: "o" } as never;

test("the sessions, the rail, the steward's panel and pill say their words in English", async () => {
  await inLanguage("en", async () => {
    const s = await mount(Sessions, { sessions: [session], busy: false, failure: "", clock: () => NOW, modelValue: "" });
    assert.match(text(s.find("[data-test=instance-session-row]")), /alpha · 1 h ago · \+2 waiting/);
    assert.equal(text((await mount(Sessions, { sessions: [], busy: false, failure: "", clock: () => NOW, modelValue: "" })).find("h2")), "The instance's sessions");
    const rail = await mount(Rail, { about, upkeep: { paused: true, attention: [] }, update, clock: () => NOW });
    assert.match(text(rail.find("[data-test=rail-engine]")), /Runsinstalled, pinned to v0\.2\.0.*Followspypi.*Channelstable.*Checked5 min ago/);
    assert.match(text(rail.find("[data-test=rail-state]")), /Pauseyes: nothing new starts/);
    const pop = await mount(StewardPanel, { sessions: [], busy: false, failure: "", now: NOW, modelValue: "" });
    assert.equal(text(pop.find("[data-test=steward-none]")), "The instance's agent is born with the first subject: open one.");
    assert.match(text(pop.find("[data-test=steward-link]")), /^The Instance page/);
    const pill = await mount(StewardPill, { sessions: [session], persona: null, busy: false, failure: "", clock: () => NOW, modelValue: "" });
    assert.equal(pill.find("[data-test=steward-text]")!.textContent, "1 running · 2 waiting");
    assert.equal(pill.find("[data-test=steward-pill]")!.getAttribute("aria-label"), "Instance: 1 running · 2 waiting");
  });
});

test("the header's Debussy pill says its words in English", async () => {
  await inLanguage("en", async () => {
    const pill = await mount(UpdatePill, { about, update, upkeep: { ledger: 3, reads: 2, attention: [{ kind: "ledger_mismatch", tone: "bad", act: "", ledger: 3, reads: 2, changes: [], unfilled: [] }] }, clock: () => NOW, checking: false, checkError: "", applying: false, applyError: "" });
    assert.equal(pill.find("[data-test=update-pill]")!.getAttribute("aria-label"), "Debussy 0.2.0: Debussy 0.2.2 available · ledger ahead of the code");
  });
});

test("the extensions and the shortcuts say their words in English", async () => {
  await inLanguage("en", async () => {
    const ext = { name: "voice", state: "off", why: "" } as never;
    const e = await mount(Extensions, { extensions: [ext], talking: "voice", busy: false, failure: "", modelValue: "" });
    assert.equal(text(e.find("[data-test=extension-voice-state]")), "off");
    assert.equal(text(e.find("[data-test=extension-voice-why]")), "Off in debussy.toml (enabled = false).");
    assert.equal(text(e.find("[data-test=extension-voice-talk]")), "Discuss");
    assert.equal(text(e.find("[data-test=extension-close]")), "Close");
    assert.equal(text(e.find("[data-test=extensions-general-talk]")), "Discuss the extensions (install, compare, troubleshoot…)");
    assert.equal(text((await mount(Extensions, { extensions: [], talking: undefined, busy: false, failure: "", modelValue: "" })).find("[data-test=extensions-none]")), "The instance declares no extension.");
    const sp = await mount(ShortcutsPanel, { shortcuts: { chosen: {}, problem: "" } });
    assert.equal(text(sp.find("h2")), "Keyboard shortcuts");
    assert.equal(text(sp.find("[data-test=instance-shortcuts-link]")), "See and edit");
    const rail = await mount(ShortcutsRail, { busy: false, failure: "", modelValue: "" });
    assert.match(text(rail.find("[data-test=shortcuts-grammar]")), /^One key.*A chord.*Two keys.*Several.*None.*Defaultthe empty field$/);
    const table = await mount(ShortcutTable, { sections: [{ title: "Go", entries: [{ id: "go.x", label: "X", icon: "", keys: [], own: [], chosen: true, page: "" }] }], draft: {} });
    assert.equal(text(table.find("[data-test=shortcut-keys]")), "noneinstance");
    assert.equal(table.find("[data-test=shortcut-none-go\\.x]")!.getAttribute("title"), "No shortcut");
    assert.equal(table.find("[data-test=shortcut-field-go\\.x]")!.getAttribute("aria-label"), "Shortcuts: X");
  });
});
