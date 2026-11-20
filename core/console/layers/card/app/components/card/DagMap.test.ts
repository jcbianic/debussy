import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import DagMap from "./DagMap.vue";

const b = (id: string, label: string, state: string, level: number, needs: string[], sub = "", bar: boolean[] = []) => ({ id, label, state, level, needs, unblocks: [], sub, bar, live: false });
const BOXES = [b("a", "Périmètre", "done", 0, [], "Envoyée 09:12", [true, true]), b("b", "Données", "ready", 1, ["a"], "3 questions", [false, false, false]), b("c", "Stockage", "blocked", 2, ["b"], "après : Données"), b("d", "Rythme", "dashed", 2, ["b"], "après : Données")];
const tick = () => new Promise((r) => setTimeout(r, 0));

test("each box is a button that tells its state, its title, its line and how many questions are answered", async () => {
  const { find, findAll } = await mount(DagMap, { boxes: BOXES });
  const boxes = findAll("[data-test^=card-dag-box-]");
  assert.deepEqual(boxes.map((x) => x.getAttribute("data-state")), ["done", "ready", "blocked", "dashed"]);
  assert.equal(boxes.every((x) => x.tagName === "BUTTON"), true);
  const a = find("[data-test=card-dag-box-a]")!;
  assert.match(a.textContent!, /Traitée.*Périmètre.*Envoyée 09:12/s);
  assert.deepEqual([...a.querySelectorAll(".card-dag__bar i")].map((i) => i.hasAttribute("data-on")), [true, true]);
  assert.match(find("[data-test=card-dag-box-c]")!.textContent!, /Bloquée.*après : Données/s);
  assert.match(find("[data-test=card-dag-box-d]")!.textContent!, /À préciser/);
  assert.match(a.getAttribute("aria-label")!, /^Périmètre\. Traitée\. Envoyée 09:12\. Entrer dans la boîte$/);
});

test("the positions are CSS properties for both drawings, and the sheet shows one of the two", async () => {
  const { find } = await mount(DagMap, { boxes: BOXES });
  const style = find("[data-test=card-dag-box-b]")!.getAttribute("style")!;
  assert.match(style, /--sk-dag-hx:\s*\d+(\.\d+)?px/);
  assert.match(style, /--sk-dag-vy:\s*\d+(\.\d+)?px/);
  assert.match(find("[data-test=card-dag-graph]")!.getAttribute("style")!, /--sk-dag-hw:.*--sk-dag-vh:/s);
});

test("the links are curves, dashed towards a dashed box, tinted when their need is done", async () => {
  const { findAll } = await mount(DagMap, { boxes: BOXES });
  const links = findAll("[data-orient=h] path");
  assert.equal(links.length, 3);
  assert.deepEqual(links.map((p) => [p.hasAttribute("data-dashed"), p.hasAttribute("data-done")]), [[false, true], [false, false], [true, false]]);
  assert.equal(findAll("[data-orient=v] path").length, 3);
});

test("a click on a box says which, and the last one entered is marked", async () => {
  const { find, emitted, set } = await mount(DagMap, { boxes: BOXES });
  (find("[data-test=card-dag-box-b]") as HTMLElement).click();
  await tick();
  assert.deepEqual(emitted.open, [["b"]]);
  assert.equal(find("[data-test=card-dag-box-b]")!.hasAttribute("data-last"), false);
  await set({ last: "b" });
  assert.equal(find("[data-test=card-dag-box-b]")!.hasAttribute("data-last"), true);
});

test("the miniature draws the same boxes without their words, the current one marked", async () => {
  const { find, findAll } = await mount(DagMap, { boxes: BOXES, mini: true, current: "b" });
  assert.equal(find("button"), null);
  assert.deepEqual(findAll("rect").map((r) => r.getAttribute("data-state")), ["done", "ready", "blocked", "dashed"]);
  assert.deepEqual(findAll("rect[data-current]").length, 1);
  assert.equal(find("svg")!.textContent, "");
});

test("a box carries the bubble of its comments and « nouvelle » or « précisée » once the page says so", async () => {
  const boxes = [{ ...BOXES[1]!, comments: 2, fresh: "new" as const }, { ...BOXES[3]!, fresh: "refined" as const }];
  const { find } = await mount(DagMap, { boxes });
  assert.match(find("[data-test=card-dag-comments-b]")!.textContent!, /2/);
  assert.equal(find("[data-test=card-dag-comments-b]")!.getAttribute("title"), "2 commentaires");
  assert.equal(find("[data-test=card-dag-fresh-b]")!.textContent, "Nouvelle");
  assert.equal(find("[data-test=card-dag-fresh-d]")!.textContent, "Précisée");
  assert.match(find("[data-test=card-dag-box-b]")!.getAttribute("aria-label")!, /Nouvelle.*2 commentaires/);
});

test("focusing a box tells the page, so that the arrows go on from it", async () => {
  const { find, emitted } = await mount(DagMap, { boxes: BOXES });
  (find("[data-test=card-dag-box-b]") as HTMLElement).dispatchEvent(new Event("focus"));
  assert.deepEqual(emitted.focus, [["b"]]);
});
