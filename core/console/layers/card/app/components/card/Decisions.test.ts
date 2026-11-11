import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { AWAITED, detail } from "../../../test/fixtures.ts";
import Decisions from "./Decisions.vue";

const BASE = { decisions: [AWAITED], busy: false, failure: "", card: detail().card, boardIcon: "rocket" };

test("the band says whose decisions they are: the card's number and title, with its board's icon", async () => {
  const { find, set } = await mount(Decisions, { ...BASE });
  const card = detail().card;
  assert.equal(find("[data-test=card-decisions-card]")!.textContent!.replace(/\s+/g, " ").trim(), `n° ${card.id} · ${card.title}`);
  assert.equal(find("[data-test=card-decisions-card] [data-icon]")!.getAttribute("data-icon"), "i-lucide-rocket");
  await set({ boardIcon: "" });
  assert.equal(find("[data-test=card-decisions-card] [data-icon]"), null);
  assert.match(find("[data-test=card-decisions-card]")!.textContent!, /n° /);
});

test("a decision awaited says on which deposits and since when; a deposit opens its tab", async () => {
  const { find, findAll, emitted } = await mount(Decisions, { ...BASE });
  assert.match(find("[data-decision=validation]")!.textContent!, /Validation\s*sur\s*avant\.png\s*apres\.png.*attendue depuis 1 h 12.*du Directeur/);
  (findAll(".card-decision__on")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.open?.at(-1), ["demo"]);
});

test("an option that asks for a note is chosen once it is written, and the choice goes up with its note", async () => {
  const { find, emitted, set } = await mount(Decisions, { ...BASE });
  const fix = find("[data-test=card-option-validation-fix]") as HTMLButtonElement;
  assert.ok(fix.disabled);
  assert.equal(find("[data-test=card-note-validation]")!.getAttribute("rows"), "3");
  const note = find("[data-test=card-note-validation]") as HTMLTextAreaElement;
  note.value = "Trop lent.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  (find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Trop lent." }]);
  await set({ decisions: [{ ...AWAITED, deposits: [], since: "" }], failure: "refusé" });
  assert.match(find("[data-decision=validation]")!.textContent!, /sur demo/);
  assert.match(find("[data-test=card-decisions]")!.textContent!, /refusé/);
});

test("the main button is the green option until a note is written, then the one that sends the card back", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  const solid = (id: string) => find(`[data-test=card-option-validation-${id}]`)!.getAttribute("variant") === "solid";
  assert.ok(solid("ok") && !solid("fix"));
  const note = find("[data-test=card-note-validation]") as HTMLTextAreaElement;
  note.value = "Trop lent.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  await Promise.resolve();
  assert.ok(solid("fix") && !solid("ok"));
});
