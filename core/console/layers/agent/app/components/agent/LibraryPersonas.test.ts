import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { PersonaView } from "../../utils/assignments.ts";
import LibraryPersonas from "./LibraryPersonas.vue";

const personas = [
  { word: "farrenc", name: "Farrenc", face: "avatars/farrenc.png", avatar: "farrenc.png", personality: "Rigoureuse.", agent: "", agent_name: "", state: "pulled", source: "acme/s", version: "abc1234", update: "" },
  { word: "clara", name: "Clara", face: "avatars/clara.png", avatar: "clara.png", personality: "Vive.", agent: "", agent_name: "", state: "offered", source: "acme/s", version: "", update: "" },
  { word: "poulenc", name: "Poulenc", face: "", avatar: "", personality: "", agent: "", agent_name: "", state: "pulled", source: "acme/s", version: "abc1234", update: "def5678" },
] as PersonaView[];

test("each persona is shown by its face (the instance's when pulled, the source's while offered), its name, its state and its source", async () => {
  const { findAll } = await mount(LibraryPersonas, { personas });
  const [farrenc, clara, poulenc] = findAll("[data-test=library-persona]");
  assert.equal(farrenc!.querySelector("img")!.getAttribute("src"), "/api/avatars/farrenc.png");
  assert.equal(clara!.querySelector("img")!.getAttribute("src"), "/api/avatars/clara.png/upstream");
  assert.equal(farrenc!.querySelector("img")!.getAttribute("alt"), "Farrenc", "the face is named for who does not see it");
  assert.equal(poulenc!.querySelector("img"), null, "no face, no image");
  assert.equal(poulenc!.querySelector("[data-test=library-persona-initial]")!.textContent!.trim(), "P", "no face: the initial of the name");
  assert.equal(farrenc!.querySelector("[data-test=library-persona-initial]"), null);
  assert.match(farrenc!.textContent!, /Farrenc[\s\S]*Tirée[\s\S]*acme\/s/);
  assert.match(clara!.textContent!, /Clara[\s\S]*À tirer[\s\S]*acme\/s/);
  assert.ok(poulenc!.querySelector("[data-test=library-persona-update]"), "a changed file says so, the choice being in the updates");
  assert.equal(farrenc!.querySelector("[data-test=library-persona-update]"), null);
});

test("the personality is always read, in a text clamped to two lines, and says when none is written", async () => {
  const { findAll } = await mount(LibraryPersonas, { personas });
  const [farrenc, , poulenc] = findAll("[data-test=library-persona]");
  const text = farrenc!.querySelector("[data-test=library-persona-personality]")!;
  assert.match(text.textContent!, /Rigoureuse\./);
  assert.equal(farrenc!.querySelector("details"), null, "nothing to unfold");
  assert.match(poulenc!.querySelector("[data-test=library-persona-personality]")!.textContent!, /Pas de personnalité/);
  assert.equal(poulenc!.querySelector("[data-test=library-persona-personality]")!.hasAttribute("data-none"), true);
});

test("only an offered persona is pulled, from here, by its word", async () => {
  const { findAll, emitted } = await mount(LibraryPersonas, { personas });
  assert.equal(findAll("[data-test=library-persona-pull]").length, 1);
  (findAll("[data-test=library-persona-pull]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.pull, [["clara"]]);
});

test("no persona says how to get some", async () => {
  const { find } = await mount(LibraryPersonas, { personas: [] });
  assert.match(find("[data-test=library-personas]")!.textContent!, /Aucune persona/);
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibraryPersonas, { personas });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/s"]]);
});

test("a face that does not load gives way to the initial, its neighbour keeping its own", async () => {
  const { findAll } = await mount(LibraryPersonas, { personas });
  const [farrenc, clara] = findAll("[data-test=library-persona]");
  farrenc!.querySelector("img")!.dispatchEvent(new Event("error"));
  await nextTick();
  assert.equal(farrenc!.querySelector("img"), null);
  assert.equal(farrenc!.querySelector("[data-test=library-persona-initial]")!.textContent!.trim(), "F");
  assert.ok(clara!.querySelector("img"));
});
