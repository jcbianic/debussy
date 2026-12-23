import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { PersonaView } from "../../utils/assignments.ts";
import PersonaPick from "./PersonaPick.vue";

const p = (word: string, name: string, agent = "", agent_name = ""): PersonaView => ({ word, name, face: "", avatar: "", personality: "", agent, agent_name, state: "own", source: "", version: "", update: "" });
const personas = [p("farrenc", "Farrenc", "lead", "Farrenc"), p("clara", "Clara"), p("ravel", "Ravel", "other", "Ravel-le-chef")];

test("it offers the current persona, the free ones and none; a persona another agent plays is dimmed with that agent's name and cannot be chosen", async () => {
  const { find, findAll } = await mount(PersonaPick, { agent: "lead", personas, current: "farrenc" });
  assert.match(find("[data-test=persona-farrenc]")!.textContent!, /Farrenc[\s\S]*Actuelle/);
  assert.match(find("[data-test=persona-clara]")!.textContent!, /libre/);
  assert.match(find("[data-test=persona-ravel] [data-test=persona-held]")!.textContent!, /Ravel-le-chef/);
  assert.equal((find("[data-test=persona-ravel] [data-test=persona-choose]") as HTMLButtonElement).disabled, true);
  assert.equal((find("[data-test=persona-farrenc] [data-test=persona-choose]") as HTMLButtonElement).disabled, true);
  assert.equal(findAll("[data-test=persona-choose]").length, 3);
});

test("choosing emits the word, none emits an empty one, and creating and editing emit their own events", async () => {
  const { find, emitted } = await mount(PersonaPick, { agent: "lead", personas, current: "farrenc" });
  (find("[data-test=persona-clara] [data-test=persona-choose]") as HTMLElement).click();
  (find("[data-test=persona-none]") as HTMLElement).click();
  (find("[data-test=persona-create]") as HTMLElement).click();
  (find("[data-test=persona-clara] [data-test=persona-edit]") as HTMLElement).click();
  assert.deepEqual(emitted.cast, [["clara"], [""]]);
  assert.equal(emitted.create!.length, 1);
  assert.deepEqual(emitted.edit, [["clara"]]);
});

test("a refusal is shown as the brick said it", async () => {
  const { find } = await mount(PersonaPick, { agent: "lead", personas, current: "", error: "Ravel joue déjà cette persona" });
  assert.equal(find("[data-test=persona-error]")!.textContent!.trim(), "Ravel joue déjà cette persona");
});
