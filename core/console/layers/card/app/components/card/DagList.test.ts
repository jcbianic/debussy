import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import DagList from "./DagList.vue";

const b = (id: string, label: string, state: string, level: number, needs: string[], sub = "", bar: boolean[] = [], more = {}) => ({ id, label, state, level, needs, unblocks: [], sub, bar, live: false, ...more });
const BOXES = [
  b("a", "Périmètre", "done", 0, [], "Envoyée 09:12", [true, true]),
  b("b", "Données", "ready", 1, ["a"], "3 questions", [false, false, false], { comments: 1 }),
  b("c", "Canal", "ready", 1, ["a"], "2/2 répondues · pas encore envoyée", [true, true], { fresh: "new" }),
  b("d", "Stockage", "blocked", 2, ["b", "c"], "2 questions · après : Données, Canal", [false, false]),
  b("e", "Rythme", "dashed", 3, ["d"], "après : Stockage"),
];
const tick = () => new Promise((r) => setTimeout(r, 0));

test("the boxes are listed by level, the first one « d'abord », a box to a line", async () => {
  const { findAll } = await mount(DagList, { boxes: BOXES });
  assert.deepEqual(findAll("[data-test^=card-dag-level-]").map((x) => x.querySelector("h3")!.textContent), ["Niveau 1 · d'abord", "Niveau 2", "Niveau 3", "Niveau 4"]);
  assert.deepEqual(findAll("[data-test^=card-dag-row-]").map((x) => x.getAttribute("data-state")), ["done", "ready", "ready", "blocked", "dashed"]);
  assert.equal(findAll("[data-test^=card-dag-row-]").every((x) => x.tagName === "BUTTON"), true);
});

test("a line says in plain words what the box needs, and carries its state, its marks, its comments and what is new", async () => {
  const { find } = await mount(DagList, { boxes: BOXES });
  const stockage = find("[data-test=card-dag-row-d]")!.textContent!;
  assert.match(stockage, /Bloquée.*Stockage.*après : Données, Canal/s);
  assert.match(find("[data-test=card-dag-row-e]")!.textContent!, /À préciser.*Rythme.*après : Stockage/s);
  assert.match(find("[data-test=card-dag-row-c]")!.textContent!, /Nouvelle/);
  assert.match(find("[data-test=card-dag-row-b]")!.textContent!, /1/);
  assert.equal(find("[data-test=card-dag-row-b] .card-dag__bar")!.children.length, 3);
});

test("a line is a target of 44 px, by its class, and a tap enters the box", async () => {
  const { find, emitted } = await mount(DagList, { boxes: BOXES });
  assert.equal(find("[data-test=card-dag-row-b]")!.classList.contains("card-dag__row"), true);
  (find("[data-test=card-dag-row-b]") as HTMLElement).click();
  await tick();
  assert.deepEqual(emitted.open, [["b"]]);
});

test("the strip above shows a mark per box, level by level", async () => {
  const { find } = await mount(DagList, { boxes: BOXES });
  const strip = find("[data-test=card-dag-strip]")!;
  assert.equal(strip.querySelectorAll("i").length, 5);
  assert.equal(strip.querySelectorAll(".card-dag__lv").length, 4);
});
