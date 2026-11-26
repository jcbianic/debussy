import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StewardLine from "./StewardLine.vue";

const row = (card: number, label: string, tone = "active", more = {}) => ({ card, title: `Carte ${card}`, sub: "", tone, label, outline: true, ...more });
const queue = { current: [row(57, "en cours", "active", { sub: "task-1" })], upcoming: [row(61, "dans 5 min", "active", { sub: "arrêtée depuis 38 min" })], handled: [row(52, "levé", "ok", { outline: false, sub: "dite à 09:05" }), row(58, "remonté au Directeur", "neutral", { outline: false })] };
const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };

test("the queue is three groups, at work, to tell and handled, each row leading to its card with its outcome", async () => {
  const { find, findAll } = await mount(StewardLine, { board: "flux", queue, keeper: "", held: false, kind: "task" });
  assert.match(text(find("[data-test=steward-current]")!), /n° 57 Carte 57 task-1 en cours/);
  assert.match(text(find("[data-test=steward-upcoming]")!), /n° 61 Carte 61 arrêtée depuis 38 min dans 5 min/);
  assert.deepEqual(findAll("[data-test=steward-handled] .pill").map(text), ["levé", "remonté au Directeur"]);
  assert.equal(find("[data-test=steward-handled] .pill")!.getAttribute("data-tone"), "ok");
  assert.equal(find("[data-test=steward-handled] a")!.getAttribute("href"), "/cards/52");
  assert.equal(find("[data-test=steward-filter]"), null);
});

test("an empty group says so, in the words of what it lacks", async () => {
  const { find } = await mount(StewardLine, { board: "flux", queue: { current: [], upcoming: [], handled: [] }, keeper: "", held: false, kind: "task" });
  assert.equal(text(find("[data-test=steward-current]")!), "Rien en cours.");
  assert.equal(text(find("[data-test=steward-upcoming]")!), "Rien à venir connu : la prochaine entrée.");
  assert.equal(text(find("[data-test=steward-handled]")!), "Aucune carte traitée encore.");
});

test("a keeper chosen is said, with a way to let it go; its groups say what is missing for it", async () => {
  const { find, emitted } = await mount(StewardLine, { board: "flux", queue: { current: [], upcoming: [], handled: [] }, keeper: "task-2", held: false, kind: "task" });
  assert.equal(text(find("[data-test=steward-filter]")!), "task-2");
  assert.equal(text(find("[data-test=steward-current]")!), "Rien en cours pour ce steward.");
  assert.match(text(find("[data-test=steward-upcoming]")!), /pas encore de steward/);
  (find("[data-test=steward-unfilter]") as HTMLElement).click();
  assert.equal(emitted.unfilter!.length, 1);
});

test("a suspended post's cards to tell are said held", async () => {
  const { find } = await mount(StewardLine, { board: "flux", queue, keeper: "", held: true, kind: "task" });
  assert.match(text(find("[data-test=steward-line]")!), /À venir · retenues 1/);
});

test("a stage steward's queue has no handled group, a note says where they are; the guard keeps its own", async () => {
  const stage = await mount(StewardLine, { board: "flux", queue, keeper: "", held: false, kind: "stage" });
  assert.equal(stage.find("[data-test=steward-handled]"), null);
  assert.equal(text(stage.find("[data-test=steward-handled-note]")!), "Les cartes traitées sont rangées par relève, plus haut");
  const guard = await mount(StewardLine, { board: "flux", queue, keeper: "", held: false, kind: "task" });
  assert.ok(guard.find("[data-test=steward-handled]"));
  assert.equal(guard.find("[data-test=steward-handled-note]"), null);
});
