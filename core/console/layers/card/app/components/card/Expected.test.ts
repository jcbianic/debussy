import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Expected from "./Expected.vue";

const SHELVES = [{ type: "questions", label: "Questions", open: 3 }];
const read = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();

test("the line says what is awaited and how many questions are open, and nothing the header says already (UX 35)", async () => {
  const { find, emitted } = await mount(Expected, { shelves: SHELVES });
  const line = find("[data-test=card-expected]")!;
  assert.equal(read(line.querySelector("[data-expected=questions] .card-expected__text")!), "Réponse attendue : Questions · 3 questions ouvertes");
  assert.doesNotMatch(line.textContent!, /n° |—/);
  assert.equal(line.querySelector("[data-expected=questions]")!.lastElementChild!.getAttribute("data-test"), "card-expected-open-questions", "the button ends the line");
  (find("[data-test=card-expected-open-questions]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["questions"]]);
});

test("awaited from another Director it says from whom, and only offers to look", async () => {
  const { find } = await mount(Expected, { shelves: SHELVES, other: "Camille" });
  assert.match(read(find("[data-test=card-expected]")!), /^Réponse attendue de Camille : Questions · 3 questions ouvertes/);
});
