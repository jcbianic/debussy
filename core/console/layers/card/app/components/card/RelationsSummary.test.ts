import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import RelationsSummary from "./RelationsSummary.vue";

const { card, message, mission, T } = relationsFixture;

test("the centre's summary: its state, its runs, its cost and its sessions", async () => {
  const { find } = await mount(RelationsSummary, { relations: card(2), centre: "assignment:1" });
  assert.match(find("[data-test=relations-summary]")!.textContent!, /card-42/);
  assert.equal(find("[data-test=summary-state]")!.textContent, "fait");
  assert.equal(find("[data-test=summary-runs]")!.textContent, "2 runs · 11:00–…");
  assert.equal(find("[data-test=summary-cost]")!.textContent, "4,00\u00a0$US");
  assert.equal(find("[data-test=summary-sessions]")!.textContent, "1");
});

test("its exchanges come in the order of the star, the one on top first, and each opens its own", async () => {
  const { findAll, emitted } = await mount(RelationsSummary, { relations: card(3), centre: "assignment:1" });
  const rows = findAll("[data-test=summary-exchange]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-key")), ["director", "assignment:2", "assignment:3", "assignment:4"]);
  assert.match(rows[1]!.textContent!, /1\. d1.*↓1 ↑0/);
  rows[2]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.select, [["assignment:3"]]);
});

test("a delegation at the centre lists its owner alone; a party that does not exist draws nothing", async () => {
  const { findAll, find } = await mount(RelationsSummary, { relations: card(3), centre: "assignment:3" });
  assert.deepEqual(findAll("[data-test=summary-exchange]").map((r) => r.getAttribute("data-key")), ["assignment:1"]);
  const none = await mount(RelationsSummary, { relations: card(1), centre: "nobody" });
  assert.equal(none.find("[data-test=relations-summary]"), null);
  assert.ok(find("[data-test=relations-hint]"));
});

test("an agent of several missions lists them with their state, and each one its sessions as sub-lines", async () => {
  const r = card(2);
  Object.assign(r.parties[2]!, { sessions: 3, missions: [mission("assignment:2", "d1", [{ at: T(5), state: "done" }], ["s2", "s2b"]), mission("assignment:9", "d1-bis", [{ at: T(20), state: "running" }], ["s9"])] });
  const { find, findAll } = await mount(RelationsSummary, { relations: r, centre: "assignment:2" });
  assert.match(find("[data-test=summary-missions-title]")!.textContent!, /Missions \(2\)/);
  const rows = findAll("[data-test=summary-mission]");
  assert.deepEqual(rows.map((x) => x.querySelector("[data-test=summary-mission-name]")!.textContent), ["d1", "d1-bis"]);
  assert.deepEqual(rows.map((x) => x.querySelector("[data-test=summary-mission-state]")!.textContent), ["fait", "● actif"]);
  assert.deepEqual(rows.map((x) => x.querySelectorAll("[data-test=summary-session]").length), [2, 1]);
});

test("a session is said by its name when the page knows it, by its id otherwise", async () => {
  const r = card(2);
  Object.assign(r.parties[2]!, { sessions: 3, missions: [mission("assignment:2", "d1", [{ at: T(5), state: "done" }], ["s2", "s2b"]), mission("assignment:9", "d1-bis", [{ at: T(20), state: "running" }], ["s9"])] });
  const { findAll } = await mount(RelationsSummary, { relations: r, centre: "assignment:2", names: { s2: "dev-1", s2b: "dev-2" } });
  assert.deepEqual(findAll("[data-test=summary-session]").map((x) => x.textContent!.trim()), ["dev-1", "dev-2", "s9"]);
});

test("an agent of one mission has no list of missions", async () => {
  const { find } = await mount(RelationsSummary, { relations: card(2), centre: "assignment:2" });
  assert.equal(find("[data-test=summary-missions-title]"), null);
});

test("the contacts beyond the handler are listed with their number, and a line opens its exchange", async () => {
  const r = card(2);
  r.messages.push(message("m9", "assignment:1", "assignment:3", { lateral: true, text: "Dis donc" }) as never);
  Object.assign(r.exchanges[2]!, { lateral: 1 });
  r.exchanges[2]!.messages.push("m9");
  const { find, findAll, emitted } = await mount(RelationsSummary, { relations: r, centre: "assignment:1" });
  assert.match(find("[data-test=summary-offhandler-title]")!.textContent!, /Contacts hors handler \(1\)/);
  const [line] = findAll("[data-test=summary-offhandler]");
  assert.match(line!.textContent!, /card-42.*d2.*Dis donc/);
  line!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.select, [["assignment:3"]]);
});

test("with none, the section is not there, nor a zero", async () => {
  const { find } = await mount(RelationsSummary, { relations: card(2), centre: "assignment:1" });
  assert.equal(find("[data-test=summary-offhandler-title]"), null);
  assert.doesNotMatch(find("[data-test=relations-summary]")!.textContent!, /hors handler/);
});
