import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { About } from "../../utils/instance.ts";
import Rail from "./Rail.vue";

const about: About = {
  debussy: "0.1.0", checkout: "/home/me/src/debussy", commit: "4853a38", runtime: "/home/me/.local/state/debussy/demo", dev: null, updatable: true, extensions: [], claude_dir: null, vibe_dir: null, pinned: null,
  instance: { folder: "/home/me/src/demo", id: "demo", name: "Démo", version: "0.3.0", icon: null, language: "fr", product: "acme/demo", ports: { gateway: 3151, console: 3150 }, former: [] },
};

test("the repository, the engine and the state, the long paths short and whole on hover", async () => {
  const update = { by: "tag", channel: "stable", running: "0.1.0", latest: "0.1.0", behind: [], up_to_date: true, source: "origin/v5", checked_at: "2026-11-08T11:59:30Z" };
  const { find } = await mount(Rail, { about, upkeep: { paused: true, attention: [] }, update, now: Date.parse("2026-11-08T12:00:00Z") });
  assert.match(find("[data-test=rail-repo]")!.textContent!, /Iddemo[\s\S]*…\/src\/demo/);
  assert.equal(find("[data-test=rail-repo] [title]")!.getAttribute("title"), "/home/me/src/demo");
  assert.match(find("[data-test=rail-engine]")!.textContent!, /Debussy0\.1\.0\+4853a38[\s\S]*Tournecheckout[\s\S]*Suitorigin\/v5[\s\S]*Vérifiéà l'instant/);
  assert.match(find("[data-test=rail-state]")!.textContent!, /…\/debussy\/demo[\s\S]*Pauseoui/);
});

test("bare, installed, not checked: only what is known", async () => {
  const { find } = await mount(Rail, { about: { ...about, instance: null, checkout: null, commit: null, runtime: null }, upkeep: null, update: null, now: 0 });
  assert.equal(find("[data-test=rail-repo]"), null);
  assert.doesNotMatch(find("[data-test=rail-engine]")!.textContent!, /Checkout|Suit/);
  assert.match(find("[data-test=rail-state]")!.textContent!, /Pausenon/);
});
