import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CAPTURES, detail } from "../../../test/fixtures.ts";
import Dashboard from "./Dashboard.vue";

const NOW = Date.parse("2026-11-09T10:17:00Z");
const props = (more = {}) => ({ detail: detail(), tab: "demo", focus: null, now: NOW, texts: {}, lines: [], ...more });

test("a card's page draws what is asked, its course, its totals, its tabs, the open type and, at its foot, what it awaits", async () => {
  const { find } = await mount(Dashboard, props());
  assert.equal(find("[data-test=card-brief]")!.textContent, "Trier par activité.");
  assert.ok(find("[data-test=card-course]"));
  assert.match(find("[data-test=card-totals]")!.textContent!, /Temps 1 j 20 h.*Attente du Directeur 4 h 09 \+ 1 h 12 en cours.*Sessions 0/);
  assert.match(find("[data-test=card-panel]")!.textContent!, /La démo\s*1 version · 2 fichiers/);
  assert.ok(find("[data-test=card-versions]"));
  assert.ok(find("[data-test=card-decisions] [data-decision=validation]"));
});

test("a questionnaire's tab draws its questions; the journal's tab, the journal and the state put forward", async () => {
  const { find, set, emitted } = await mount(Dashboard, props({ tab: "questions" }));
  assert.match(find("[data-test=card-panel]")!.textContent!, /Questions\s*1 version · 1 fichier · 1 question ouverte/);
  assert.ok(find("[data-test=card-questionnaire]"));
  await set({ tab: "journal", focus: "validation" });
  assert.match(find("[data-test=card-focus]")!.textContent!, /pendant « À valider »/);
  assert.ok(find("[data-test=card-journal]"));
  (find("[data-test=card-focus] button") as HTMLButtonElement).click();
  assert.deepEqual(emitted.focus?.at(-1), [null]);
});

test("an archived card awaits nothing, and a card with no board has no course to draw", async () => {
  const { find } = await mount(Dashboard, props({ detail: detail({ card: { ...detail().card, archived_at: "x" }, course: [] }) }));
  assert.equal(find("[data-test=card-decisions]"), null);
  assert.equal(find("[data-test=card-course]"), null);
});

test("a captures type's tab draws its captures, not its files, and a comment on one is passed on", async () => {
  const { find, emitted } = await mount(Dashboard, props({ tab: "screens", detail: detail({ groups: [{ label: "", types: [CAPTURES] }] }) }));
  assert.ok(find("[data-test=card-captures]"));
  assert.equal(find("[data-test=card-versions]"), null);
  const note = find("[data-test=card-comment-before]") as HTMLTextAreaElement;
  note.value = "Trop sombre.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  (find("[data-test=card-comment-send-before]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.comment, [[{ artifact: 21, text: "Trop sombre." }]]);
});
