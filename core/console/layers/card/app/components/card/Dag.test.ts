import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DAG_NODES, DAG_TALLY } from "../../../test/fixtures.ts";
import Dag from "./Dag.vue";

const props = (more = {}) => ({ nodes: DAG_NODES, tally: DAG_TALLY, deposit: { id: 40 }, type: "plan", version: { n: 3, at: "2026-11-20T09:14:00" }, label: "Le DAG", box: "", busy: false, failure: "", working: false, ...more });
const tick = () => new Promise((r) => setTimeout(r, 0));
const click = async (el: Element | null) => { (el as HTMLElement).click(); await tick(); };

test("in navigation, the head says the version and the count by state, and the DAG is drawn in full", async () => {
  const { find, findAll } = await mount(Dag, props());
  assert.match(find("[data-test=card-dag-head]")!.textContent!, /Le DAG.*v3 · 09:14.*1 traitée.*2 prêtes.*1 bloquée.*1 à préciser/s);
  assert.equal(findAll("[data-test^=card-dag-box-]").length, 5);
  assert.equal(find("[data-test=card-dag-trail]"), null);
  assert.equal(find("[data-test=card-dag-working]"), null);
});

test("while the agent works, the head says so", async () => {
  const { find } = await mount(Dag, props({ working: true }));
  assert.match(find("[data-test=card-dag-working]")!.textContent!, /L'agent travaille/);
});

test("a click on a box enters it; « Prochaine prête → » enters the ready one after it", async () => {
  const { find, emitted } = await mount(Dag, props());
  await click(find("[data-test=card-dag-box-donnees]"));
  await click(find("[data-test=card-dag-next-ready]"));
  assert.deepEqual(emitted["update:box"], [["donnees"], ["canal"]]);   // the next after the one entered
});

test("« Prochaine prête » is not offered when nothing is ready", async () => {
  const done = DAG_NODES.map((n) => ({ ...n, state: n.state === "ready" ? "done" : n.state }));
  const { find } = await mount(Dag, props({ nodes: done, tally: { done: 3, blocked: 1, dashed: 1 } }));
  assert.equal((find("[data-test=card-dag-next-ready]") as HTMLButtonElement).disabled, true);
});

test("in a box, the DAG shrinks to its trail, the box's questions are in the rail, and « ← DAG » goes back", async () => {
  const { find, emitted } = await mount(Dag, props({ box: "donnees" }));
  assert.equal(find("[data-test=card-dag-graph]"), null);
  assert.ok(find("[data-test=card-dag-trail]"));
  assert.match(find("[data-test=card-dag-box]")!.textContent!, /Données.*Question 1 \/ 3/s);
  await click(find("[data-test=card-dag-back]"));
  assert.deepEqual(emitted["update:box"], [[""]]);
});

test("the box sent leaves with the dag's deposit named, and the Director is back at the DAG, which says what was sent", async () => {
  const { find, emitted, set } = await mount(Dag, props({ box: "canal" }));
  await click(find("[data-test=card-answer-canal1-x]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-answer-canal2-x]"));
  await click(find("[data-test=card-next]"));
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[{ answers: [{ artifact: 40, question: "canal1", option: "x", note: "" }, { artifact: 40, question: "canal2", option: "x", note: "" }] }]]);
  const sent = DAG_NODES.map((n) => (n.id === "canal" ? { ...n, state: "done", progress: "sent", questions: n.questions.map((q) => ({ ...q, answer: { option: "x", label: "X", note: "", at: "2026-11-20T09:20:00", actor: "d", actor_name: "d" } })) } : n));
  await set({ nodes: sent, box: "" });
  assert.match(find("[data-test=card-dag-status]")!.textContent!, /« Canal » envoyée à 09:20\./);
  assert.match(find("[data-test=card-dag-box-canal]")!.textContent!, /Envoyée 09:20/);
  assert.match(find("[data-test=card-dag-tracks]")!.textContent!, /Canal.*Envoyée 09:20.*L'agent y travaille.*Prise en compte/s);
});

test("a read that makes a box ready is told, and a new version too", async () => {
  const { find, set } = await mount(Dag, props());
  const after = DAG_NODES.map((n) => (n.id === "stockage" ? { ...n, state: "ready" } : n));
  await set({ nodes: after, version: { n: 4, at: "2026-11-20T09:30:00" } });
  assert.match(find("[data-test=card-dag-status]")!.textContent!, /v4 · 09:30 · « Stockage » devient prête\./);
});

test("a refusal keeps the box open with its reason", async () => {
  const { find } = await mount(Dag, props({ box: "canal", failure: "Boîte réécrite depuis." }));
  assert.match(find("[data-test=card-dag-failure]")!.textContent!, /réécrite/);
  assert.ok(find("[data-test=card-dag-box]"));
});

test("a comment on a box goes up to the buffer with its box, its place and the dag's deposit, and a box with comments says how many", async () => {
  const said = { id: 1, text: "Sans bruit.", mark: null, line: 0, anchor: "", at: "2026-11-20T09:30:00", actor: "director", actor_name: "Directeur" };
  const nodes = DAG_NODES.map((n) => (n.id === "canal" ? { ...n, comments: [said] } : n));
  const { find, emitted } = await mount(Dag, props({ nodes, box: "canal" }));
  const area = find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement;
  area.value = "Un mot.";
  area.dispatchEvent(new Event("input"));
  await tick();
  await click(find("[data-test=card-dag-comment-send]"));
  assert.deepEqual(emitted.buffer, [[{ artifact: 40, type: "plan", version: 3, box: "canal", quote: "Canal", text: "Un mot." }]]);
  const { find: nav } = await mount(Dag, props({ nodes }));
  assert.match(nav("[data-test=card-dag-comments-canal]")!.textContent!, /1/);
});

test("both drawings are in the page, the graph and the list by level, so that the sheet can show either", async () => {
  const { find, findAll } = await mount(Dag, props());
  assert.notEqual(find("[data-test=card-dag-graph]"), null);
  assert.equal(findAll("[data-test^=card-dag-row-]").length, 5);
});

test("the boxes the page marks as new or refined say so, and the arrows' choice is the box marked", async () => {
  const { find } = await mount(Dag, props({ fresh: { rythme: "refined", canal: "new" }, last: "donnees" }));
  assert.equal(find("[data-test=card-dag-fresh-rythme]")!.textContent, "Précisée");
  assert.equal(find("[data-test=card-dag-fresh-canal]")!.textContent, "Nouvelle");
  assert.equal(find("[data-test=card-dag-fresh-donnees]"), null);
  assert.equal(find("[data-test=card-dag-box-donnees]")!.hasAttribute("data-last"), true);
});

test("the box the arrows chose takes the focus, so that Enter on it enters the box", async () => {
  const { set } = await mount(Dag, props({ last: "" }));
  await set({ last: "canal" });
  await tick();
  assert.match(document.activeElement?.getAttribute("data-test") ?? "", /^card-dag-(box|row)-canal$/);   // both drawings are here; the sheet hides one, which cannot take it
});

test("entering a box brings the dag to the top of the page, so that its trail is not left under the card's header", async () => {
  const seen: unknown[] = [];
  (Element.prototype as unknown as { scrollIntoView: (o: unknown) => void }).scrollIntoView = function (o) { seen.push([(this as HTMLElement).dataset.test, o]); };
  const { find, set } = await mount(Dag, props());
  assert.equal(seen.length, 0);
  await set({ box: "donnees" });
  await tick();
  assert.deepEqual(seen, [["card-dag", { block: "start" }]]);
  await set({ box: "" });
  await tick();
  assert.equal(seen.length, 1);   // back to the DAG: the page stays where it is
  assert.ok(find("[data-test=card-dag]"));
});

test("a box comment relays its files to the buffer", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, emitted } = await mount(Dag, props({ box: "canal" }));
  const area = find("[data-test=card-dag-comment] textarea") as HTMLTextAreaElement;
  area.value = "Un mot.";
  area.dispatchEvent(new Event("input"));
  const drop = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(drop, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=card-dag-comment] [data-test=composer]")!.dispatchEvent(drop);
  await tick();
  await click(find("[data-test=card-dag-comment-send]"));
  assert.deepEqual(emitted.buffer, [[{ artifact: 40, type: "plan", version: 3, box: "canal", quote: "Canal", text: "Un mot.", files: [photo] }]]);
});
