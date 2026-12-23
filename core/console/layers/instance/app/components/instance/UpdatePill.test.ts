import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { About, Attention, UpdateCheck } from "../../utils/instance.ts";
import UpdatePill from "./UpdatePill.vue";

const NOW = Date.parse("2026-11-09T12:00:00Z");
const dev: About = {
  debussy: "0.1.0", checkout: "/src/debussy", commit: "4853a38", runtime: "/s", updatable: true, extensions: [], claude_dir: null, vibe_dir: null, pinned: null,
  instance: { folder: "/dev", id: "dev", name: "Dev", version: "0.1.0", icon: null, language: "fr", product: null, ports: { gateway: 3151, console: 3150 } },
};
const behind: UpdateCheck = {
  by: "tag", channel: "stable", running: "0.1.0", latest: "0.1.2", behind: ["0.1.1", "0.1.2"], up_to_date: false, source: "u", checked_at: "2026-11-09T11:57:00Z",
};
const alert: Attention = { kind: "ledger_mismatch", tone: "bad", act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], connectors: [], agents: [], names: [], window: "", until: "", ledger: 75, reads: 74, command: "" };
const props = (o: Record<string, unknown> = {}) => ({
  about: dev, update: behind, upkeep: { ledger: 74, reads: 74, attention: [] }, clock: () => NOW, checking: false, checkError: "", applying: false, applyError: "", ...o,
});
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("the pill says which Debussy runs, and how far it lags, in versions", async () => {
  const { find } = await mount(UpdatePill, props());
  const pill = find("[data-test=update-pill]")!;
  assert.equal(text(pill.querySelector(".instance-pill__version")), "0.1.0+4853a38");
  assert.equal(pill.getAttribute("data-tone"), "warn");
  assert.equal(pill.getAttribute("aria-label"), "Debussy 0.1.0+4853a38 : Debussy 0.1.2 disponible");
  assert.equal(text(find("[data-test=update-lag]")), "2");
});

test("up to date, or not checked: it is there all the same", async () => {
  const { find, set } = await mount(UpdatePill, props({ update: { ...behind, latest: "0.1.0", behind: [], up_to_date: true } }));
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
  assert.equal(text(find("[data-test=update-verdict]")), "2 versions en retard : 0.1.1, 0.1.2.");
  assert.deepEqual(findAll(".instance-pop .instance-track li").map((li) => li.textContent), ["0.1.0", "0.1.1", "0.1.2"]);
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
  const installed: About = { ...dev, checkout: null, commit: null };
  const tags: UpdateCheck = { ...behind, by: "tag", running: "0.1.0", latest: "0.3.0", behind: ["0.2.0", "0.3.0"], source: "https://x/d.git" };
  const { find, emitted } = await mount(UpdatePill, props({ about: installed, update: tags }));
  (find("[data-test=apply]") as HTMLButtonElement).click();
  await Promise.resolve();
  const pick = find("[data-test=apply-version]") as HTMLSelectElement;
  assert.equal(pick.value, "0.3.0");
  (find("[data-test=apply-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.apply, [["0.3.0"]]);
});

test("its popover says the ledger's version and the code's, and the pill keeps quiet while they agree", async () => {
  const { find } = await mount(UpdatePill, props());
  assert.equal(text(find("[data-test=update-ledger]")), "Ledger v74 · le code lit jusqu'à v74");
  assert.equal(find("[data-test=update-ledger-alert]"), null);
  assert.equal(find("[data-test=update-pill]")!.getAttribute("data-tone"), "warn");
});

test("a ledger ahead of the code turns the pill bad over the verdict, keeps the lag, and says the attention's words", async () => {
  const { find, set } = await mount(UpdatePill, props({ upkeep: { ledger: 75, reads: 74, attention: [alert] } }));
  const pill = find("[data-test=update-pill]")!;
  assert.equal(pill.getAttribute("data-tone"), "bad");
  assert.equal(text(find("[data-test=update-lag]")), "2");
  assert.equal(pill.getAttribute("aria-label"), "Debussy 0.1.0+4853a38 : Debussy 0.1.2 disponible · ledger en avance sur le code");
  assert.equal(text(find("[data-test=update-ledger]")), "Ledger v75 · le code lit jusqu'à v74");
  assert.equal(text(find("[data-test=update-ledger-alert]")), "Les données de l'instance viennent d'un Debussy plus récent que celui qui tourne. Le ledger est en v75, ce Debussy lit jusqu'à v74 : redémarrez sur le plus récent avant de laisser travailler l'instance.");
  await set({ upkeep: { ledger: 73, reads: 74, attention: [alert] } });
  assert.match(pill.getAttribute("aria-label")!, /· ledger en retard sur le code$/);
});

test("before the upkeep is read, the popover has no ledger line", async () => {
  const { find } = await mount(UpdatePill, props({ upkeep: null }));
  assert.equal(find("[data-test=update-ledger]"), null);
});

test("567:C1 a dead start turns the pill bad, shows its words with the command in the popover, and goes with the next reading", async () => {
  const taker: Attention = { ...alert, kind: "no_taker", command: "debussy start", ledger: 0, reads: 0 };
  const { find, set, emitted } = await mount(UpdatePill, props({ upkeep: { ledger: 74, reads: 74, attention: [taker] } }));
  const pill = find("[data-test=update-pill]")!;
  assert.equal(pill.getAttribute("data-tone"), "bad");
  assert.match(text(find("[data-test=update-taker-alert]")), /^Rien ne prend vos demandes.*debussy start$/);
  assert.equal(find("[data-test=update-ledger-alert]"), null);
  const command = find("[data-test=update-taker-command]")!;   // its own line under the words, with its copy button, never a flex column of the notice's
  assert.equal(text(command.querySelector("code")), "debussy start");
  command.querySelector("button")!.click();
  assert.deepEqual(emitted.copy, [["debussy start"]]);   // the pill emits, the layout copies
  assert.equal(command.parentElement, find("[data-test=update-taker-alert]"));
  await set({ upkeep: { ledger: 74, reads: 74, attention: [] } });
  assert.equal(find("[data-test=update-taker-alert]"), null);
  assert.equal(pill.getAttribute("data-tone"), "warn");
});

test("567:C1 a refused click opens the popover again on the refusal, where the click was", async () => {
  const { find, set } = await mount(UpdatePill, props());
  const pop = find("[data-popover]")!;
  (find("[data-test=apply]") as HTMLButtonElement).click();
  await Promise.resolve();
  (find("[data-test=apply-confirm]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(pop.hasAttribute("data-open"), false, "the click closes the window");
  await set({ applyError: "rien ne prend les demandes" });
  assert.equal(pop.hasAttribute("data-open"), true);
  assert.match(text(find("[data-test=update-pop]")), /rien ne prend les demandes/);
});
