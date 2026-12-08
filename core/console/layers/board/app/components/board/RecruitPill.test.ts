import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardAgentWork, BoardRecruit } from "../../utils/boardTeam.ts";
import RecruitPill from "./RecruitPill.vue";

const recruit = (o: Partial<BoardRecruit> = {}) =>
  ({ agent: "ravel", agent_name: "Ravel", posts: ["Board Steward", "Review"], working: false, has_face: false, cards: 0, reliefs: 0, ...o }) as BoardRecruit;

test("a recruit's face is a button: a click opens the conversation with it, and no « Converser » stands beside it", async () => {
  const { find, emitted } = await mount(RecruitPill, { recruit: recruit() });
  const face = find("[data-test=board-recruit-pill]") as HTMLButtonElement;
  assert.equal(face.tagName, "BUTTON");
  assert.equal(face.getAttribute("aria-label"), "Parler à Ravel");
  assert.equal(find("[data-test=talk-button]"), null);
  face.click();
  assert.deepEqual(emitted.open, [["ravel"]]);
});

test("393:C3 a recruit with a title is talked to by name and title, and its state follows", async () => {
  const { find } = await mount(RecruitPill, { recruit: recruit({ title: "Product Owner" }), presence: "quiet" });
  assert.equal(find("[data-test=board-recruit-pill]")!.getAttribute("aria-label"), "Parler à Ravel, Product Owner (au repos)");
});

test("its name, its posts and its state are said on hover and focus, in the two words the board always uses", async () => {
  const working = await mount(RecruitPill, { recruit: recruit(), presence: "working" });
  const face = working.find("[data-test=board-recruit-pill]")!;
  assert.equal(face.getAttribute("data-presence"), "working");
  assert.equal(face.getAttribute("aria-label"), "Parler à Ravel (au travail)");
  assert.equal(face.getAttribute("title"), null);   // the peek says it, a native tooltip would say it twice
  assert.equal(working.find("[data-test=board-recruit-tip]"), null);   // the CSS bubble is gone: the peek is a popover
  assert.match(working.find("[data-test=peek]")!.textContent!, /Ravel/);
  assert.match(working.find("[data-test=peek]")!.textContent!, /au travail/);
  const quiet = await mount(RecruitPill, { recruit: recruit(), presence: "quiet" });
  assert.match(quiet.find("[data-test=peek]")!.textContent!, /au repos/);
});

test("the popover opening says which agent is peeked at, its closing says none, and a click closes it", async () => {
  const { find, emitted, set } = await mount(RecruitPill, { recruit: recruit() });
  const pop = find("[data-popover]") as HTMLElement;
  pop.dispatchEvent(new Event("mouseenter"));
  assert.deepEqual(emitted.peek, [["ravel"]]);
  pop.dispatchEvent(new Event("mouseleave"));
  assert.deepEqual(emitted.peek, [["ravel"], [""]]);
  pop.dispatchEvent(new Event("mouseenter"));
  (find("[data-test=board-recruit-pill]") as HTMLElement).click();
  assert.deepEqual(emitted.peek!.at(-1), [""]);
  await set({ held: true });   // a panel is open: it is not covered again, and a peek asked meanwhile is refused
  const count = emitted.peek!.length;
  pop.dispatchEvent(new Event("mouseenter"));
  assert.equal(emitted.peek!.length, count);
  assert.equal(pop.hasAttribute("data-open"), false);
});

test("the peek is told the read work of its own agent only", async () => {
  const w = { board: "flux", agent: "ravel", cards: [{ id: 4, title: "Quatre", state: "todo", state_label: "À faire", working: false }], sessions: [], elsewhere: 0 } as BoardAgentWork;
  const own = await mount(RecruitPill, { recruit: recruit(), work: w });
  assert.equal(own.findAll("[data-test=peek-card]").length, 1);
  const other = await mount(RecruitPill, { recruit: recruit({ agent: "satie" }), work: w });
  assert.equal(other.findAll("[data-test=peek-card]").length, 0);
});

test("the role is in the tip under the name, and absent when the recruit has none", async () => {
  const { find } = await mount(RecruitPill, { recruit: recruit({ title: "Product Owner", description: "Tient le cap." } as never) });
  assert.equal(find("[data-test=peek] [data-test=role]")!.textContent, "Product Owner");
  const bare = await mount(RecruitPill, { recruit: recruit() });
  assert.equal(bare.find("[data-test=role]"), null);
});

test("with no state to say (an unreadable board) it shows none, and a face or an initial is drawn", async () => {
  const none = await mount(RecruitPill, { recruit: recruit({ awaits: true }) });
  assert.equal(none.find("[data-test=board-recruit-pill]")!.getAttribute("data-presence"), null);
  assert.equal(none.find("[data-test=board-recruit-presence]"), null);
  assert.equal(none.find("[data-test=board-recruit-pill]")!.getAttribute("data-awaits"), "true");
  assert.equal(none.find(".persona__initial")!.textContent!.trim(), "R");
  const face = await mount(RecruitPill, { recruit: recruit({ has_face: true }) });
  assert.equal(face.find("img")!.getAttribute("src"), "/api/agents/ravel/face");
});
