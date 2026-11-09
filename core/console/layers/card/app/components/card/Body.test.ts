import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Body from "./Body.vue";

const detail = (brief: string, more: Partial<CardDetail> = {}): CardDetail => ({
  card: { id: 1, title: "T", brief, state: "todo", state_at: "", board: "flux", requester: "director", requester_name: "director", created_at: "", updated_at: "", archived_at: null, type: "" },
  activity: { word: "manual", since: "", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, deposited: [], progress: "", progress_at: "" },
  journal: [{ id: 1, at: "2026-11-08T10:00:00Z", actor: "director", actor_name: "director", kind: "created", text: "T", label: "" }],
  sessions: [], moves: [], orchestrator: null, type: null, writable: [], artifacts: [], decisions: [], awaited: [],
  ...more,
});

const validation = {
  id: "validation", label: "Validation", on: ["demo"], by: "director",
  options: [{ id: "ok", label: "Validé", green: true, note: false }, { id: "fix", label: "Corriger", green: false, note: true }],
};

test("a card shows what is asked, or that nothing is, and its journal", async () => {
  const { find, set } = await mount(Body, { detail: detail("Une page.") });
  assert.equal(find("[data-test=card-brief]")!.textContent, "Une page.");
  assert.match(find("[data-test=card-journal]")!.textContent!, /a créé la carte « T »/);
  await set({ detail: detail("") });
  assert.equal(find("[data-test=card-brief]"), null);
});

test("a journal line by a session names it, not its id", async () => {
  const line = { id: 2, at: "2026-11-08T10:01:00Z", actor: "id-1", actor_name: "card-1", kind: "state", text: "build", label: "" };
  const { find } = await mount(Body, { detail: detail("", { journal: [...detail("").journal, line] }) });
  assert.match(find("[data-test=card-journal]")!.textContent!, /card-1 a passé l'état à build/);
  assert.doesNotMatch(find("[data-test=card-journal]")!.textContent!, /id-1/);
});

test("a card shows the decisions it awaits, and what the Director chose", async () => {
  const { find, emitted, set } = await mount(Body, { detail: detail("", { awaited: [validation] }), busy: false, failure: "" });
  assert.match(find("[data-decision=validation]")!.textContent!, /Validation sur demo/);
  const fix = find("[data-test=card-option-validation-fix]") as HTMLButtonElement;
  assert.equal(fix.disabled, true); // « Corriger » asks for a note
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide, [[{ decision: "validation", option: "ok", note: "" }]]);
  const note = find("[data-test=card-note-validation]") as HTMLTextAreaElement;
  note.value = " Trop lent. ";
  note.dispatchEvent(new Event("input"));
  await set({});
  assert.equal(fix.disabled, false);
  fix.click();
  assert.deepEqual(emitted.decide![1], [{ decision: "validation", option: "fix", note: "Trop lent." }]);
  await set({ detail: detail("", { awaited: [validation], card: { ...detail("").card, archived_at: "2026-11-09T10:00:00Z" } }) });
  assert.equal(find("[data-test=card-decisions]"), null); // an archived card awaits nothing
});

test("a card on a board shows its artifacts, an image drawn; a card on no board has none", async () => {
  const demo = { id: 7, type: "demo", label: "La démo", name: "demo.gif", at: "2026-11-09T10:00:00Z", actor: "id-1", actor_name: "card-1" };
  const notes = { ...demo, id: 8, type: "framing", label: "Le cadrage", name: "cadrage.md" };
  const { find, findAll, set } = await mount(Body, { detail: detail("", { artifacts: [demo, notes] }) });
  assert.deepEqual(findAll("[data-test=card-artifacts] a").map((a) => a.getAttribute("href")), ["/api/cards/1/artifacts/7", "/api/cards/1/artifacts/8"]);
  assert.equal(findAll("[data-test=card-artifacts] img").length, 1);
  assert.match(find("[data-test=card-artifacts]")!.textContent!, /La démo.*demo\.gif/);
  assert.match(find("[data-test=card-artifacts]")!.textContent!, /card-1/); // the session that deposited it, by its name
  assert.doesNotMatch(find("[data-test=card-artifacts]")!.textContent!, /id-1/);
  await set({ detail: detail("", { artifacts: [] }) });
  assert.match(find(".card-section:nth-of-type(2)")!.textContent!, /Rien n'est déposé/);
  await set({ detail: detail("", { card: { ...detail("").card, board: "" } }) });
  assert.equal(find("[data-test=card-artifacts]"), null);
});
