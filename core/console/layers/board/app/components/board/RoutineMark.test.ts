import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mount } from "../../../../../test/mount.ts";
import RoutineMark from "./RoutineMark.vue";

test("470:C5 the mark says the routine's label and leads to the routines of its board", async () => {
  const { find } = await mount(RoutineMark, { label: "Hygiène d'architecture", to: "/boards/flux?rail=routines&routine=hygiene" });
  const mark = find("[data-test=card-routine-mark]")!;
  assert.equal(mark.tagName, "A");
  assert.equal(mark.getAttribute("href"), "/boards/flux?rail=routines&routine=hygiene");
  assert.equal(mark.getAttribute("title"), "Née de la routine « Hygiène d'architecture »");
  assert.equal(mark.getAttribute("aria-label"), "Née de la routine « Hygiène d'architecture »");
});

test("670: the card a routine armed is marked with its issue, its full name said even where only the icon shows", async () => {
  const { find } = await mount(RoutineMark, { label: "Relance", to: "/boards/flux", issue: "jcbianic/debussy#1493" });   // the reference a card keeps
  const mark = find("[data-test=card-routine-mark]")!;
  assert.equal(mark.textContent!.trim(), "#1493");
  assert.equal(mark.getAttribute("aria-label"), "Armée par la routine « Relance », issue 1493");
  assert.equal(mark.getAttribute("title"), "Armée par la routine « Relance », issue 1493");
  const css = readFileSync(new URL("../../../../../app/assets/css/components/base.css", import.meta.url), "utf8");
  assert.match(css, /\.cardtile\[data-folded\] \.cardtile__mark b \{ display: none; \}/, "a folded tile keeps the icon alone");
  const born = await mount(RoutineMark, { label: "Relance", to: "/boards/flux", issue: "" });
  assert.equal(born.find("[data-test=card-routine-mark]")!.textContent!.trim(), "", "a card the routine opened to pick keeps its mark");
});
