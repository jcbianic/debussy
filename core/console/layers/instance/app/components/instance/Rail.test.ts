import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { About, InstanceRepository } from "../../utils/instance.ts";
import Rail from "./Rail.vue";

const about: About = {
  debussy: "0.1.0", checkout: "/home/me/src/debussy", commit: "4853a38", runtime: "/home/me/.local/state/debussy/demo", updatable: true, extensions: [], claude_dir: null, vibe_dir: null, pinned: null,
  instance: { folder: "/home/me/src/demo", id: "demo", name: "Démo", version: "0.3.0", icon: null, language: "fr", product: "acme/demo", ports: { gateway: 3151, console: 3150 } },
};

test("the repository, the engine and the state, the long paths short and whole on hover", async () => {
  const update = { by: "tag", channel: "stable", running: "0.1.0", latest: "0.1.0", behind: [], up_to_date: true, source: "origin/v5", checked_at: "2026-11-08T11:59:30Z" };
  const { find } = await mount(Rail, { about, upkeep: { paused: true, attention: [] }, update, clock: () => Date.parse("2026-11-08T12:00:00Z") });
  assert.match(find("[data-test=rail-repo]")!.textContent!, /Iddemo[\s\S]*…\/src\/demo/);
  assert.equal(find("[data-test=rail-repo] [title]")!.getAttribute("title"), "/home/me/src/demo");
  assert.match(find("[data-test=rail-engine]")!.textContent!, /Debussy0\.1\.0\+4853a38[\s\S]*Tournecheckout[\s\S]*Suitorigin\/v5[\s\S]*Vérifiéà l'instant/);
  assert.match(find("[data-test=rail-state]")!.textContent!, /…\/debussy\/demo[\s\S]*Pauseoui/);
});

test("the pause is not said before it is read", async () => {
  const { find, set } = await mount(Rail, { about, upkeep: null, update: null, clock: () => 0 });
  assert.match(find("[data-test=rail-state]")!.textContent!, /Pause…$/);
  await set({ upkeep: { paused: false, attention: [] } });
  assert.match(find("[data-test=rail-state]")!.textContent!, /Pausenon$/);
});

test("bare, installed, not checked: only what is known", async () => {
  const { find } = await mount(Rail, { about: { ...about, instance: null, checkout: null, commit: null, runtime: null }, upkeep: { paused: false, attention: [] }, update: null, clock: () => 0 });
  assert.equal(find("[data-test=rail-repo]"), null);
  assert.doesNotMatch(find("[data-test=rail-engine]")!.textContent!, /Checkout|Suit/);
  assert.match(find("[data-test=rail-state]")!.textContent!, /Pausenon/);
});

const NOW = Date.parse("2026-11-09T12:00:00Z");
const repo = (o: Partial<InstanceRepository> = {}): InstanceRepository => ({
  state: "tracked", folder: "/home/me/src/demo", commit: "7afe0e8", branch: "main", upstream: "origin/main", behind: 0, ahead: 0, modified: 0, incoming: [], command: "", gap: "",
  fetched_at: "2026-11-09T11:56:00Z", checked_at: "2026-11-09T11:56:00Z", failed: false, read_at: "", ...o,
});
const rail = (r: InstanceRepository | null) => mount(Rail, { about, upkeep: null, update: null, repository: r, clock: () => NOW });
const squash = (el: Element | null) => el!.textContent!.replace(/\s+/g, "");

test("343:C2 an up-to-date repository says À jour and its commit", async () => {
  const { find } = await rail(repo());
  assert.match(squash(find("[data-test=rail-repo]")), /Commit7afe0e8·main[\s\S]*Suitorigin\/main[\s\S]*PositionÀjour[\s\S]*Vérifiéilya4min/);
  assert.equal(find("[data-test=instance-rail-repo] .num"), null);
});

test("343:C4 one modified file is said in the rail", async () => {
  const { find } = await rail(repo({ modified: 1 }));
  assert.match(squash(find("[data-test=rail-repo]")), /Modifiés1fichier/);
});

test("343:C9 a gone upstream is said, no badge; so are a detached HEAD, no upstream and no repository", async () => {
  const { find, set } = await rail(repo({ state: "gone", gap: "" }));
  assert.match(squash(find("[data-test=rail-repo]")), /Branchesuiviesupprimée/);
  assert.equal(find("[data-test=instance-rail-repo] .num"), null);
  await set({ repository: repo({ state: "detached", branch: "" }) });
  assert.match(squash(find("[data-test=rail-repo]")), /Commit7afe0e8·HEADdétachée/);
  assert.doesNotMatch(squash(find("[data-test=rail-repo]")), /Suit/);
  await set({ repository: repo({ state: "untracked", upstream: "" }) });
  assert.match(squash(find("[data-test=rail-repo]")), /Aucunebranchesuivie/);
  await set({ repository: repo({ state: "none", commit: "", branch: "" }) });
  assert.match(squash(find("[data-test=rail-repo]")), /Pasundépôtgit/);
  await set({ repository: null });
  assert.doesNotMatch(squash(find("[data-test=rail-repo]")), /Commit|Position/);
});

test("while git answers, its facts keep their place; when it does not, they are not said", async () => {
  const update = { by: "tag", channel: "stable", running: "0.1.0", latest: "0.1.0", behind: [], up_to_date: true, source: "origin/v5", checked_at: "2026-11-09T11:59:30Z" };
  const { findAll, set } = await mount(Rail, { about, upkeep: null, clock: () => NOW });
  const facts = () => findAll("[data-test=rail-repo] dt, [data-test=rail-engine] dt").map((dt) => dt.textContent);
  const place = facts();
  assert.deepEqual(findAll("[data-test=rail-repo] dd").slice(2).map((dd) => dd.textContent), ["…", "…", "…", "…"]);
  await set({ update, repository: repo() });
  assert.deepEqual(facts(), place);
  await set({ update: null, repository: null });
  assert.deepEqual(facts(), ["Id", "Dossier", "Debussy", "Tourne", "Checkout"]);
});

test("343:C1 a gap puts its figure on the fold's header, kept when the fold is closed", async () => {
  const { find } = await rail(repo({ gap: "both", behind: 3, ahead: 1 }));
  assert.match(squash(find("[data-test=rail-repo]")), /Position↓3àtirer·↑1nonpoussé/);
  assert.equal(squash(find("[data-test=instance-rail-repo] .num")), "↓3");
});
