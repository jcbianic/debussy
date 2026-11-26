import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { boardStewardFor, type BoardStewardState } from "../../utils/boardStewards.ts";
import StageMark from "./StageMark.vue";

const stage = (more: Partial<BoardStewardState> = {}) => ({
  id: "stage:landing", kind: "stage", state: "landing", post: { function: "lander", agents: [{ agent: "k7m2qx", agent_name: "lander", weight: 1, share: 100 }] }, brief: "", after: 0, archiving: false,
  stalled: 0, pool: 0, agents: [], status: "unborn", in_charge: 2, cards: [], next_card: 0, next_at: "", ...more,
}) as unknown as BoardStewardState;
const STATE = { id: "landing", label: "Atterrissage" };
const flat = (el: Element): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el); return out.filter(Boolean).join(" "); };
const text = (find: (s: string) => Element | null, s: string) => flat(find(s)!);

test("a watched state shows its stage steward as a button: its agent, how many cards are in its charge, its status", async () => {
  const { find, emitted } = await mount(StageMark, { state: STATE, steward: stage() });
  const mark = find("[data-test=board-stage-mark]") as HTMLButtonElement;
  assert.equal(mark.tagName, "BUTTON");
  assert.equal(mark.getAttribute("data-watched"), "true");
  assert.equal(text(find, "[data-test=board-stage-mark] b"), "lander");
  assert.match(mark.textContent!, /2 en charge/);
  assert.doesNotMatch(mark.textContent!, /après/);
  assert.equal(find("[data-test=board-stage-mark] [data-status]")!.getAttribute("data-status"), "unborn");
  mark.click();
  assert.deepEqual(emitted.open, [["stage:landing"]]);
});

test("a delay of the stage steward is said beside its agent", async () => {
  const { find } = await mount(StageMark, { state: { id: "build", label: "Construction" }, steward: stage({ id: "stage:build", state: "build", after: 240 }) });
  assert.match(text(find, "[data-test=board-stage-mark]"), /après 4 h/);
});

test("the archivist is marked as such", async () => {
  const { find } = await mount(StageMark, { state: STATE, steward: stage({ archiving: true }) });
  assert.match(text(find, "[data-test=board-stage-mark]"), /archiviste/);
  assert.equal(find("[data-test=board-stage-mark]")!.getAttribute("data-archiving"), "true");
});

test("a state without a stage steward renders nothing: no mark, no button", async () => {
  const { find, emitted } = await mount(StageMark, { state: STATE, steward: undefined });
  assert.equal(find("[data-test=board-stage-mark]"), null);
  assert.equal(find("[data-test=board-stage-none]"), null);
  assert.equal(find("button"), null);
  assert.equal(find("span"), null);
  assert.deepEqual(emitted, {});
});

test("the mark shows the agent's face and its state in place of its name, the name in the tooltip", async () => {
  const face = { id: "lander", name: "Lander", has_face: false };
  const { find, set } = await mount(StageMark, { state: STATE, steward: stage(), face, presence: "working" });
  const mark = find("[data-test=board-stage-mark]")!;
  assert.ok(mark.querySelector(".persona__face"));
  assert.equal(mark.querySelector("b"), null);
  assert.equal(text(find, "[data-test=board-stage-presence]"), "au travail");
  assert.match(mark.getAttribute("title")!, /Lander/);
  await set({ presence: "quiet" });
  assert.equal(text(find, "[data-test=board-stage-presence]"), "silencieux");
  await set({ presence: undefined });
  assert.equal(find("[data-test=board-stage-presence]"), null);
});

test("an agent that is no recruit has no face to show: its name stays", async () => {
  const { find } = await mount(StageMark, { state: STATE, steward: stage(), presence: "quiet" });
  assert.equal(find("[data-test=board-stage-mark] .persona__face"), null);
  assert.equal(text(find, "[data-test=board-stage-mark] b"), "lander");
});

test("in the board's columns, a board with no stage steward shows no mark, the folded and the final states too: seven states, none", async () => {
  const { h } = await import("vue");
  const { default: Columns } = await import("../../../../../app/components/base/Columns.vue");
  const ids = ["framing", "go", "build", "validation", "landing", "delivered", "closed"];
  const state = (id: string, fold = false) => ({ state: id, label: id.toUpperCase(), start: id === "framing", fold, cards: [] });
  const columns = [
    { id: "a", label: "A", count: 0, groups: [], states: [state("framing"), state("go")] },
    { id: "b", label: "B", count: 0, groups: [], states: [state("build"), state("validation")] },
    { id: "c", label: "C", count: 0, groups: [], states: [state("landing"), state("delivered"), state("closed", true)] },
  ];
  const stewards = [] as BoardStewardState[];
  const slots = { limit: ({ state: id }: { state: string }) => h(StageMark, { state: { id, label: id }, steward: boardStewardFor(stewards, id) }) };
  const { findAll } = await mount(Columns, { columns, strays: [], busy: false, cardTo: () => "", sessionTo: () => "" }, slots as unknown as Record<string, () => unknown>);
  assert.equal(ids.length, 7);
  assert.equal(findAll("[data-test=board-stage-none]").length, 0);
  assert.equal(findAll("[data-test=board-stage-mark]").length, 0);
});

test("a stage steward switched off keeps its mark, struck, and says since when", async () => {
  const { find } = await mount(StageMark, { state: STATE, steward: stage({ status: "off", off_since: "2026-11-19T09:05:00Z" } as Partial<BoardStewardState>) });
  const mark = find("[data-test=board-stage-mark]")!;
  assert.equal(mark.getAttribute("data-status"), "off");
  assert.match(mark.getAttribute("title")!, /suspendu depuis 09:05/);
});

test("a stage steward that awaits the Director lights a badge in the mark, said in its title and its label", async () => {
  const { find } = await mount(StageMark, { state: STATE, steward: stage({ awaits: true }) });
  const mark = find("[data-test=board-stage-mark]")!;
  assert.ok(find("[data-test=board-stage-awaits]"));
  assert.match(mark.getAttribute("title")!, /vous attend/);
  assert.match(mark.getAttribute("aria-label")!, /vous attend/);
});

test("a stage steward that does not await shows no badge", async () => {
  const { find } = await mount(StageMark, { state: STATE, steward: stage({ awaits: false }) });
  assert.equal(find("[data-test=board-stage-awaits]"), null);
  assert.doesNotMatch(find("[data-test=board-stage-mark]")!.getAttribute("title")!, /vous attend/);
});
