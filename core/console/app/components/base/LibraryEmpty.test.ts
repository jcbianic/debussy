import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import LibraryEmpty from "./LibraryEmpty.vue";

const elsewhere = [{ to: "/library/personas?q=justesse", label: "Personas", n: 1 }, { to: "/library/boards?q=justesse", label: "Boards", n: 3 }];

test("an empty view says it, and where the results are: a link to each view that answers, with its figure", async () => {
  const { find, findAll } = await mount(LibraryEmpty, { view: "Skills", elsewhere });
  assert.match(find("[data-test=library-empty-none]")!.textContent!, /Rien ne répond dans Skills/);
  assert.deepEqual(findAll("[data-test=library-empty-elsewhere] a").map((a) => [a.getAttribute("href"), a.textContent!.replace(/\s+/g, " ").trim()]),
    [["/library/personas?q=justesse", "Personas 1"], ["/library/boards?q=justesse", "Boards 3"]]);
  assert.equal(find("[data-test=library-empty-all]"), null);
  assert.equal(find("[data-test=library-empty-clear]"), null);
});

test("with nothing elsewhere, it offers all the sources, with what they hold, and to clear the search", async () => {
  const { find, emitted } = await mount(LibraryEmpty, { view: "Skills", elsewhere: [], source: "acme/s", q: "justesse", all: 2 });
  assert.equal(find("[data-test=library-empty-elsewhere]"), null);
  assert.equal(find("[data-test=library-empty-all]")!.textContent!.trim(), "Toutes les sources (2)");
  (find("[data-test=library-empty-all]") as HTMLElement).click();
  (find("[data-test=library-empty-clear]") as HTMLElement).click();
  assert.deepEqual(emitted.source, [[""]]);
  assert.deepEqual(emitted.term, [[""]]);
});

test("all the sources are offered only when a source is chosen and they hold something; clearing only when there is a term", async () => {
  const { find } = await mount(LibraryEmpty, { view: "Skills", elsewhere: [], source: "acme/s", q: "", all: 0 });
  assert.equal(find("[data-test=library-empty-all]"), null);
  assert.equal(find("[data-test=library-empty-clear]"), null);
});
