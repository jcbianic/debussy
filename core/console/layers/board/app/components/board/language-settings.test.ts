// The configuration page's banner in English: the words are the catalogue's, the data stays as the instance wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { BoardHealth } from "../../utils/boardSettings.ts";
import SettingsHealth from "./SettingsHealth.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();
const health = (more: Partial<BoardHealth> = {}): BoardHealth => ({ tone: "ok", status: "same", problem: "", draft: false, migration: "", former: [], ...more });

test("the banner says the file's state, the draft and the former forms in English", async () => {
  await inLanguage("en", async () => {
    const ok = await mount(SettingsHealth, { health: health(), updated: "2026-11-08T13:05:00Z", busy: false });
    assert.match(text(ok.find, "[data-test=board-health]"), /^The file reads: the active definition is its own\. Active definition of 08\/11/);
    const warn = await mount(SettingsHealth, { health: health({ tone: "warn", draft: true, former: [{ place: "types[0].orchestrator", now: "handler" }] }), updated: "", busy: false });
    assert.match(text(warn.find, "[data-test=board-health-draft]"), /^Draft not saved: the view shows the active definition, not the draft\.\s*Save\s*Back to the file$/);
    assert.equal(text(warn.find, "[data-test=board-health-former]"), "types[0].orchestrator — former form, to write: handler");
  });
});
