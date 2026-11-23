import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit } from "../../utils/boards.ts";
import RecruitPill from "./RecruitPill.vue";

const recruit = (o: Partial<BoardRecruit> = {}) =>
  ({ agent: "ravel", agent_name: "Ravel", posts: ["Board Steward", "Review"], working: false, has_face: false, missions: 0, reliefs: 0, ...o }) as BoardRecruit;

test("a recruit's face is a button: a click opens the conversation with it, and no « Converser » stands beside it", async () => {
  const { find, emitted } = await mount(RecruitPill, { recruit: recruit() });
  const face = find("[data-test=board-recruit-pill]") as HTMLButtonElement;
  assert.equal(face.tagName, "BUTTON");
  assert.equal(face.getAttribute("aria-label"), "Parler à Ravel");
  assert.equal(find("[data-test=talk-button]"), null);
  face.click();
  assert.deepEqual(emitted.open, [["ravel"]]);
});

test("its name, its posts and its state are said on hover and focus, in the two words the board always uses", async () => {
  const working = await mount(RecruitPill, { recruit: recruit(), presence: "working" });
  const face = working.find("[data-test=board-recruit-pill]")!;
  assert.equal(face.getAttribute("data-presence"), "working");
  assert.equal(face.getAttribute("aria-label"), "Parler à Ravel (au travail)");
  assert.equal(face.getAttribute("title"), "Parler à Ravel (au travail)");
  assert.equal(working.find("[data-test=board-recruit-tip]")!.textContent, "RavelBoard Steward, Reviewau travail");
  const quiet = await mount(RecruitPill, { recruit: recruit(), presence: "quiet" });
  assert.match(quiet.find("[data-test=board-recruit-tip]")!.textContent!, /silencieux$/);
});

test("the role is in the tip under the name, and absent when the recruit has none", async () => {
  const { find } = await mount(RecruitPill, { recruit: recruit({ title: "Product Owner", description: "Tient le cap." } as never) });
  assert.equal(find("[data-test=board-recruit-tip] [data-test=role]")!.textContent, "Product Owner");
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
