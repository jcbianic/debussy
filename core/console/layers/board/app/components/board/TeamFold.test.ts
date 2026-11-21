import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import TeamFold from "./TeamFold.vue";
import Team from "./Team.vue";

const recruit = (agent: string, posts = ["Stage Steward todo"]) => ({ agent, agent_name: agent.toUpperCase(), posts, on_duty: false, has_face: false, assignments: 0 });
const recruits = [recruit("satie"), recruit("ravel", ["Board Steward"]), recruit("lucie")];
const rows = (el: Element[]) => el.map((r) => r.textContent!.replace(/\s+/g, " ").trim());

test("the rail's fold « Équipe du board » is open, counts the agents at work, and holds Recruter in its head", async () => {
  const { find } = await mount(TeamFold, { recruits, head: "ravel", atWork: ["satie", "lucie"] });
  const fold = find("[data-test=board-team-fold]")!;
  assert.equal(fold.getAttribute("data-open"), "true");
  assert.equal(fold.querySelector(".fold__title")!.textContent, "Équipe du board");
  assert.equal(fold.querySelector(".fold__head b")!.textContent, "2");
  assert.equal(fold.querySelector(".fold__head b")!.getAttribute("title"), "Agents au travail");
  assert.ok(fold.querySelector(".fold__bar [data-test=board-recruit-add]"));
});

test("on an unreadable board the fold counts nothing", async () => {
  const { find } = await mount(TeamFold, { recruits, head: "ravel", atWork: null });
  assert.equal(find(".fold__head b"), null);
});

test("its lines are the popover's: the same rows in the same order, and the same acts", async () => {
  const props = { recruits, head: "ravel", atWork: ["satie"] };
  const fold = await mount(TeamFold, props);
  const popover = await mount(Team, props);
  assert.deepEqual(rows(fold.findAll("[data-test=board-recruit]")), rows(popover.findAll("[data-test=board-recruit]")));
  assert.match(rows(fold.findAll("[data-test=board-recruit]"))[0]!, /^RRAVEL Board Steward\s*silencieux/);   // the initial of its face, then the Steward first
  (fold.findAll("[data-test=board-recruit-talk]")[1] as HTMLElement).click();
  assert.deepEqual(fold.emitted.open, [["satie"]]);
  (fold.find("[data-test=board-recruit-add]") as HTMLElement).click();
  assert.deepEqual(fold.emitted.toggle, [[]]);
  assert.ok(fold.find("[data-head]"));
});

test("the choice of a recruit opens in the fold", async () => {
  const { find } = await mount(TeamFold, { recruits, head: "ravel", atWork: [], adding: true, options: [{ agent: "dukas", agent_name: "DUKAS", has_face: false, posts: ["Stage Steward done"] }] });
  assert.ok(find("[data-test=board-recruit-option]"));
});
