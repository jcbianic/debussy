import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Line from "./Line.vue";

const wait = (card: number, title: string, reason: string, rank = 0) => ({ card, title, reason, rank, since: "2026-11-10T09:00:00Z" });

test("what waits is grouped by reason, each card a link to its card with its place when it has one", async () => {
  const { find, findAll } = await mount(Line, {
    board: "flux",
    cards: [wait(7, "Une garde", "gate"), wait(4, "Une carte", "capacity", 1), wait(5, "Une autre", "capacity", 2), wait(6, "Prête", "start")],
  });
  const groups = findAll("[data-test=board-line] section");
  assert.deepEqual(groups.map((g) => g.querySelector("h4")!.textContent), ["Board plein", "Démarrage à venir", "Retenue par une gate"]);
  const items = groups[0]!.querySelectorAll("li");
  assert.deepEqual([...items].map((li) => li.querySelector(".num")?.textContent ?? ""), ["n° 1", "n° 2"]);
  assert.equal(items[0]!.querySelector("a")!.getAttribute("href"), "/boards/flux/cards/4");
  assert.equal(groups[1]!.querySelector(".num"), null);   // a card with no place in line shows none
  assert.match(items[0]!.querySelector("small")!.textContent!, /^depuis /);
  assert.equal(find("[data-test=board-line-none]"), null);
});

test("an empty line says nothing waits", async () => {
  const { find } = await mount(Line, { board: "flux", cards: [] });
  assert.equal(find("[data-test=board-line-none]")!.textContent, "Rien n'attend.");
});
