import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Roster from "./Roster.vue";

const cards = [{ id: 12, title: "Le tableau" }, { id: 13, title: "Les filtres" }];
const click = (el: Element | null) => (el as HTMLElement).click();

test("the cards the lane holds are listed by their number and title, each with a way out; the lane's page is not left", async () => {
  const { find, findAll, emitted } = await mount(Roster, { cards, busy: false, archived: false });
  assert.equal(findAll("[data-test=lane-roster-card]").length, 2);
  assert.match(find("[data-test=lane-roster-card]")!.textContent!, /12.*Le tableau/s);
  click(find("[data-test=lane-roster-card] [data-test=lane-leave]"));
  assert.deepEqual(emitted.leave, [[12]]);
});

test("a lane that holds none says so", async () => {
  const { find, findAll } = await mount(Roster, { cards: [], busy: false, archived: false });
  assert.equal(findAll("[data-test=lane-roster-card]").length, 0);
  assert.ok(find("[data-test=lane-roster-empty]"));
});

test("while busy, no card leaves", async () => {
  const { find } = await mount(Roster, { cards, busy: true, archived: false });
  assert.equal((find("[data-test=lane-leave]") as HTMLButtonElement).disabled, true);
});
