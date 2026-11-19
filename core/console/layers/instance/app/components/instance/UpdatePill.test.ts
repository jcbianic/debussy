import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { About, UpdateCheck } from "../../utils/instance.ts";
import UpdatePill from "./UpdatePill.vue";

const NOW = Date.parse("2026-11-09T12:00:00Z");
const dev: About = {
  debussy: "0.1.0", checkout: "/src/debussy", commit: "4853a38", runtime: "/s", dev: "/src/debussy", updatable: true, extensions: [], claude_dir: null, pinned: null,
  instance: { folder: "/dev", id: "dev", name: "Dev", version: "0.1.0", icon: null, language: "fr", product: null, ports: { gateway: 3151, console: 3150 } },
};
const behind: UpdateCheck = {
  by: "commit", channel: "stable", running: "4853a38", latest: "b2", behind: ["a1", "b2"], up_to_date: false, source: "origin/v5", checked_at: "2026-11-09T11:57:00Z",
};
const props = (o: Record<string, unknown> = {}) => ({
  about: dev, update: behind, now: NOW, checking: false, checkError: "", applying: false, applyError: "", ...o,
});
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("the pill says which Debussy runs, its commit, and how far it lags", async () => {
  const { find } = await mount(UpdatePill, props());
  const pill = find("[data-test=update-pill]")!;
  assert.equal(text(pill.querySelector(".instance-pill__version")), "0.1.0+4853a38");
  assert.equal(pill.getAttribute("data-tone"), "warn");
  assert.equal(pill.getAttribute("aria-label"), "Debussy 0.1.0+4853a38 : 2 commits à tirer");
  assert.equal(text(find("[data-test=update-lag]")), "2");
});

test("up to date, or not checked: it is there all the same", async () => {
  const { find, set } = await mount(UpdatePill, props({ update: { ...behind, latest: "4853a38", behind: [], up_to_date: true } }));
  assert.equal(find("[data-test=update-pill]")!.getAttribute("data-tone"), "ok");
  assert.equal(find("[data-test=update-lag]"), null);
  await set({ update: null, about: { ...dev, checkout: null, commit: null, updatable: false } });
  assert.equal(find("[data-test=update-pill]")!.getAttribute("data-tone"), "neutral");
  assert.equal(text(find(".instance-pill__version")), "0.1.0");
  assert.equal(text(find("[data-test=update-verdict]")), "Rien n'est vérifié : le dépôt de Debussy n'a pas répondu.");
  await set({ about: null });
  assert.equal(find("[data-test=update-pill]"), null);
});

test("its popover gives the check, when it was made, and the way to the Instance page", async () => {
  const { find, findAll } = await mount(UpdatePill, props());
  assert.equal(text(find("[data-test=update-verdict]")), "2 commits en retard sur origin/v5 (dernier : b2).");
  assert.deepEqual(findAll(".instance-pop .instance-track li").map((li) => li.textContent), ["4853a38", "a1", "b2"]);
  assert.equal(text(find(".instance-pop__hint")), "Vérifié il y a 3 min");
  assert.equal(find("[data-test=update-pop-link]")!.getAttribute("href"), "/instance");
});

test("from any page: check now, and update in two steps", async () => {
  const { find, emitted } = await mount(UpdatePill, props());
  (find("[data-test=check]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.check, [[]]);
  (find("[data-test=apply]") as HTMLButtonElement).click();
  await Promise.resolve();
  (find("[data-test=apply-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.apply, [[]]);
});

test("an installed Debussy is checked from here, not updated", async () => {
  const { find } = await mount(UpdatePill, props({ about: { ...dev, checkout: null, commit: null, updatable: false }, checkError: "le dépôt ne répond pas" }));
  assert.equal(find("[data-test=apply]"), null);
  assert.match(text(find("[data-test=update-pop]")), /le dépôt ne répond pas/);
});

test("an installed Debussy's pill offers the versions of its channel, and the one chosen goes up", async () => {
  const installed: About = { ...dev, checkout: null, commit: null, dev: null };
  const tags: UpdateCheck = { ...behind, by: "tag", running: "0.1.0", latest: "0.3.0", behind: ["0.2.0", "0.3.0"], source: "https://x/d.git" };
  const { find, emitted } = await mount(UpdatePill, props({ about: installed, update: tags }));
  (find("[data-test=apply]") as HTMLButtonElement).click();
  await Promise.resolve();
  const pick = find("[data-test=apply-version]") as HTMLSelectElement;
  assert.equal(pick.value, "0.3.0");
  (find("[data-test=apply-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.apply, [["0.3.0"]]);
});
