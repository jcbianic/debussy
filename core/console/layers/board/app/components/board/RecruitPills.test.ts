import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit } from "../../utils/boardTeam.ts";
import RecruitPills from "./RecruitPills.vue";

const recruit = (agent: string, o: Partial<{ awaits: boolean; posts: BoardRecruit["posts"] }> = {}) =>
  ({ agent, agent_name: agent.toUpperCase(), posts: [{ function: "stage-steward", post: "todo" }], department: "", working: false, awaits: false, has_face: false, cards: 0, reliefs: 0, ...o });

test("the header draws three faces with their state, then « +N »; a face opens the conversation with its agent", async () => {
  const shown = [recruit("satie"), recruit("lucie"), recruit("faure")];
  const { find, findAll, emitted } = await mount(RecruitPills, { shown, more: 1, all: 5, working: 1, atWork: ["satie"] });
  const faces = findAll("[data-test=board-recruit-pills] [data-test=board-recruit-pill]");
  assert.equal(find("[data-test=board-recruit-pills]")!.getAttribute("role"), "group");
  assert.deepEqual(faces.map((f) => f.getAttribute("aria-label")), ["Parler à SATIE (au travail)", "Parler à LUCIE (au repos)", "Parler à FAURE (au repos)"]);
  (faces[1] as HTMLElement).click();
  assert.deepEqual(emitted.open, [["lucie"]]);
  const more = find("[data-test=board-recruit-more]")!;
  assert.equal(more.querySelector(".recruit-more__rest")!.textContent, "+1");
  assert.equal(more.querySelector(".recruit-more__all")!.textContent, "1/5 au travail");
  assert.equal(more.getAttribute("title"), "1 agent au travail sur 5");
  assert.equal(more.getAttribute("aria-label"), "1 autre agent : l'équipe entière");
  assert.equal(more.getAttribute("aria-keyshortcuts"), "e");
});

test("on an unreadable board the faces carry no state, and with every agent in view « +N » still leads to the team", async () => {
  const { find, findAll } = await mount(RecruitPills, { shown: [recruit("satie")], more: 0, all: 2, working: null, atWork: null });
  assert.equal(findAll("[data-test=board-recruit-pill]")[0]!.getAttribute("aria-label"), "Parler à SATIE");
  assert.doesNotMatch(find("[data-test=board-recruit-more]")!.textContent!, /[·…]/, "the one « … » of the header is « More actions »");
  assert.equal(find("[data-test=board-recruit-more]")!.getAttribute("aria-label"), "L'équipe entière");
  assert.equal(find("[data-test=board-recruit-more] .recruit-more__all")!.textContent, "2 agents");
  assert.equal(find("[data-test=board-recruit-more]")!.getAttribute("title"), "2 agents");
});

test("a face names the agent that holds the post, then its role", async () => {
  const { find } = await mount(RecruitPills, { shown: [{ ...recruit("a1b2c3"), agent_name: "Chopin", title: "ux-designer" }], more: 0, all: 7, working: 0, atWork: [] });
  assert.equal(find("[data-test=board-recruit-pill]")!.getAttribute("aria-label"), "Parler à Chopin · ux-designer (au repos)");
  assert.equal(find("[data-test=board-recruit-more] .recruit-more__all")!.textContent, "0/7 au travail");
});

test("a board with nobody on its team draws nothing", async () => {
  const { find } = await mount(RecruitPills, { shown: [], more: 0, all: 0, working: 0, atWork: [] });
  assert.equal(find("[data-test=board-recruit-pills]"), null);
});

test("« +N » carries the mark of a conversation waiting for the Director when a hidden agent has one", async () => {
  const quiet = await mount(RecruitPills, { shown: [], more: 2, all: 3, working: null, atWork: null });
  assert.equal(quiet.find("[data-test=board-recruit-more]")!.getAttribute("data-awaits"), null);
  const waiting = await mount(RecruitPills, { shown: [], more: 2, all: 3, working: null, atWork: null, awaiting: true });
  assert.equal(waiting.find("[data-test=board-recruit-more]")!.getAttribute("data-awaits"), "true");
});

test("a face's peek goes up with its agent, and the work read reaches the face it belongs to", async () => {
  const work = { board: "flux", agent: "lucie", cards: [{ id: 3, title: "Trois", state: "todo", state_label: "À faire", working: false }], sessions: [], elsewhere: 0 };
  const { findAll, emitted } = await mount(RecruitPills, { shown: [recruit("satie"), recruit("lucie")], more: 0, all: 2, working: null, atWork: null, work });
  assert.equal(findAll("[data-test=peek-card]").length, 1);
  (findAll("[data-popover]")[1] as HTMLElement).dispatchEvent(new Event("mouseenter"));
  assert.deepEqual(emitted.peek, [["lucie"]]);
});
