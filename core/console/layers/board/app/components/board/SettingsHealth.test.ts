import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardHealth } from "../../utils/boardSettings.ts";
import SettingsHealth from "./SettingsHealth.vue";

const health = (more: Partial<BoardHealth> = {}): BoardHealth => ({ tone: "ok", status: "same", problem: "", refused: "", draft: false, stale: false, migration: "", former: [], ...more });
const props = (more = {}) => ({ health: health(), updated: "2026-11-08T13:05:00Z", busy: false, ...more });

test("a file that reads says so, with the date of the active definition, and offers no act", async () => {
  const { find } = await mount(SettingsHealth, props());
  const banner = find("[data-test=board-health]")!;
  assert.equal(banner.getAttribute("data-tone"), "ok");
  assert.match(banner.textContent!, /Le fichier se lit/);
  assert.match(banner.textContent!, /08\/11/);
  assert.equal(find("[data-test=board-health-save]"), null);
});

test("the tone follows the health: a file edited by hand warns, an invalid one is bad and says why", async () => {
  const { find, set } = await mount(SettingsHealth, props({ health: health({ tone: "warn", status: "changed" }) }));
  assert.equal(find("[data-test=board-health]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=board-health]")!.textContent!, /modifié à la main/);
  await set({ health: health({ tone: "bad", status: "invalid", problem: "states[1].from : inconnu" }) });
  assert.equal(find("[data-test=board-health]")!.getAttribute("data-tone"), "bad");
  assert.match(find("[data-test=board-health]")!.textContent!, /states\[1\]\.from : inconnu/);
});

test("a draft not saved says the view shows the active definition, and offers to save or to go back to the file", async () => {
  const { find, emitted } = await mount(SettingsHealth, props({ health: health({ tone: "warn", draft: true }) }));
  assert.match(find("[data-test=board-health-draft]")!.textContent!, /[Bb]rouillon non enregistré.*définition active/);
  (find("[data-test=board-health-save]") as HTMLButtonElement).click();
  (find("[data-test=board-health-reset]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.save, [[]]);
  assert.deepEqual(emitted.reset, [[]]);
});

test("a file that changed under a draft says so, and offers to take the file back", async () => {
  const { find, emitted } = await mount(SettingsHealth, props({ health: health({ tone: "warn", draft: true, stale: true }) }));
  assert.match(find("[data-test=board-health-stale]")!.textContent!, /fichier a changé pendant votre édition/);
  (find("[data-test=board-health-resume]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.resume, [[]]);
  await mount(SettingsHealth, props({ health: health({ tone: "warn", draft: true }) })).then(({ find: f }) => assert.equal(f("[data-test=board-health-stale]"), null));
});

test("a migration and the former forms are listed, each with what replaces it", async () => {
  const { find } = await mount(SettingsHealth, props({ health: health({ tone: "warn", migration: "[[repositories]]\nid = \"app\"", former: [{ place: "types[0].legacy", now: "handler" }, { place: "types[1].old", now: "" }] }) }));
  assert.match(find("[data-test=board-health-migration]")!.textContent!, /\[\[repositories\]\]/);
  const former = find("[data-test=board-health-former]")!.textContent!;
  assert.match(former, /types\[0\]\.legacy.*handler/);
  assert.match(former, /types\[1\]\.old/);
});

test("an active definition that no longer reads says why in the banner itself, once, and does not send to a notice above or below", async () => {
  const { find, findAll } = await mount(SettingsHealth, props({ health: health({ tone: "bad", problem: "decisions : se déclare dans un type de carte" }) }));
  const text = find("[data-test=board-health]")!.textContent!;
  assert.match(text, /ne se lit plus \(decisions : se déclare dans un type de carte\)/);
  assert.doesNotMatch(text, /plus haut|plus bas/);
  assert.equal(findAll("[data-test=board-health-status]").length, 1);
});

test("an unreadable definition says there is no link into the file, and why", async () => {
  const { find } = await mount(SettingsHealth, props({ health: health({ tone: "bad", problem: "x" }) }));
  assert.match(find("[data-test=board-health-nolink]")!.textContent!, /aucun lien vers le fichier : sa définition ne se lit pas/i);
});

test("the reason an active definition does not read stays said when the file is missing, changed or invalid", async () => {
  for (const status of ["missing", "changed", "invalid"] as const) {
    const { find } = await mount(SettingsHealth, props({ health: health({ tone: "bad", status, problem: "states[1].from : inconnu" }) }));
    assert.match(find("[data-test=board-health]")!.textContent!, /states\[1\]\.from : inconnu/);
  }
});

test("a check refused on a definition that reads says its reason, and that there is no link into the file", async () => {
  const { find } = await mount(SettingsHealth, props({ health: health({ tone: "warn", refused: "agent : « zz » n'est plus déclaré" }) }));
  const text = find("[data-test=board-health-nolink]")!.textContent!;
  assert.match(text, /agent : « zz » n'est plus déclaré/);
  assert.match(text, /aucun lien vers le fichier/i);
});

test("a definition that reads and checks has no such line", async () => {
  const { find } = await mount(SettingsHealth, props());
  assert.equal(find("[data-test=board-health-nolink]"), null);
});

test("the banner counts the families of the file, those set and those by default", async () => {
  const { find } = await mount(SettingsHealth, props({ tally: { families: 13, set: 4, default: 9 } }));
  assert.match(find("[data-test=board-health-tally]")!.textContent!, /13 familles · 4 réglées · 9 par défaut/);
});

test("a former form leads to the section of its family", async () => {
  const former = [{ place: "types[0].legacy", now: "handler" }, { place: "elsewhere", now: "" }];
  const { find, findAll, emitted } = await mount(SettingsHealth, props({ health: health({ tone: "warn", former }) }));
  assert.equal(findAll("[data-test=board-health-former] a").length, 1);
  (find("[data-test=board-health-former] a") as HTMLElement).click();
  assert.deepEqual(emitted.goto, [["types"]]);
});

test("the date and the count are two words apart, not one run together", async () => {
  const { find } = await mount(SettingsHealth, props({ tally: { families: 13, set: 13, default: 0 } }));
  assert.match(find("[data-test=board-health-status]")!.textContent!, /\d\d\/\d\d \d\d:\d\d\s+13 familles/);
});

const alerts = [{ family: "repositories" as const, status: "warn" as const, kind: "clone" as const, place: "docs" }, { family: "routines" as const, status: "warn" as const, kind: "routine" as const, place: "routines" }];

test("each alert of a family is a button of the banner that says it and leads to its section", async () => {
  const { find, findAll, emitted } = await mount(SettingsHealth, props({ health: health({ tone: "warn" }), alerts }));
  const buttons = findAll("[data-test=board-health-alert]");
  assert.deepEqual(buttons.map((b) => b.textContent!.trim()), ["Dépôt docs : aucun clone sur cette machine", "Une routine est retenue"]);
  assert.equal(buttons[0]!.getAttribute("data-status"), "warn");
  (buttons[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.goto, [["routines"]]);
  assert.ok(find("[data-test=board-health-alerts]"));
});

test("a banner with no alert has no list of them", async () => {
  const { find } = await mount(SettingsHealth, props());
  assert.equal(find("[data-test=board-health-alerts]"), null);
});
