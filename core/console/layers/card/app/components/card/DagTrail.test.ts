import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import DagTrail from "./DagTrail.vue";

const b = (id: string, label: string, state: string, level: number, needs: string[], unblocks: string[] = []) => ({ id, label, state, level, needs, unblocks, sub: "", bar: [], live: false });
const BOXES = [b("a", "A", "done", 0, [], ["d"]), b("b", "B", "done", 0, [], ["d"]), b("c", "C", "done", 0, [], ["d"]), b("d", "D", "ready", 1, ["a", "b", "c"], ["e", "f", "g"]), b("e", "E", "dashed", 2, ["d"]), b("f", "F", "blocked", 2, ["d"]), b("g", "G", "dashed", 2, ["d"])];
const tick = () => new Promise((r) => setTimeout(r, 0));

test("the trail names the box, what it needs and what it unblocks, two of each and « +n » for the rest", async () => {
  const { find, findAll } = await mount(DagTrail, { boxes: BOXES, current: "d" });
  assert.match(find("[data-test=card-dag-trail]")!.textContent!, /Après.*A.*B.*\+1.*D.*Débloque.*E.*F.*\+1/s);
  assert.deepEqual(findAll("[data-test=card-dag-needs] button").map((x) => x.textContent), ["A", "B"]);
  assert.equal(find("[data-test=card-dag-needs-more]")!.textContent, "+1");
  assert.equal(find("[data-test=card-dag-needs-more]")!.tagName === "BUTTON", false);   // it counts, it leads nowhere
  assert.deepEqual(findAll("[data-test=card-dag-unblocks] button").map((x) => x.textContent), ["E", "F"]);
  assert.match(find("[data-test=card-dag-current]")!.textContent!, /D/);
});

test("a box with none says so, and the miniature tells the level", async () => {
  const { find } = await mount(DagTrail, { boxes: BOXES, current: "a" });
  assert.match(find("[data-test=card-dag-trail]")!.textContent!, /rien : première boîte/);
  const { find: other } = await mount(DagTrail, { boxes: BOXES, current: "g" });
  assert.match(other("[data-test=card-dag-trail]")!.textContent!, /rien : dernière boîte/);
  assert.match(find("[data-test=card-dag-mini]")!.getAttribute("title")!, /Niveau 1 sur 3/);
});

test("« ← DAG » and the miniature lead back, a chip leads to its box, the ready ones before and after are one click away", async () => {
  const { find, emitted } = await mount(DagTrail, { boxes: BOXES, current: "d", before: "x", after: "y", labels: { x: "Avant", y: "Après" } });
  for (const sel of ["[data-test=card-dag-back]", "[data-test=card-dag-mini]"]) { (find(sel) as HTMLElement).click(); await tick(); }
  assert.equal(emitted.back!.length, 2);
  (find("[data-test=card-dag-needs] button") as HTMLElement).click();
  (find("[data-test=card-dag-previous]") as HTMLElement).click();
  (find("[data-test=card-dag-next]") as HTMLElement).click();
  await tick();
  assert.deepEqual(emitted.open, [["a"], ["x"], ["y"]]);
  assert.match(find("[data-test=card-dag-previous]")!.textContent!, /Avant/);
});

test("for the narrow screen the trail adds the strip of marks and one line: the level, what the box comes after, what it unblocks", async () => {
  const { find } = await mount(DagTrail, { boxes: BOXES, current: "d" });
  assert.equal(find("[data-test=card-dag-trail] [data-test=card-dag-strip]") !== null, true);
  assert.equal(find("[data-test=card-dag-level-line]")!.textContent, "Niveau 2 sur 3 · après A, B, C · débloque E, F, G");
});
