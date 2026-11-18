import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit } from "../../utils/boards.ts";
import RecruitPill from "./RecruitPill.vue";

const recruit = (o: Partial<BoardRecruit> = {}) =>
  ({ agent: "ravel", agent_name: "Ravel", posts: ["Board Master", "Review"], on_duty: false, conversation: false, has_face: false, assignments: 0, ...o }) as BoardRecruit;

test("a recruit's face leads to its page whatever its file says, and « Converser » beside it asks to converse", async () => {
  const { find, emitted } = await mount(RecruitPill, { recruit: recruit() });
  const pill = find("[data-test=board-recruit-pill]")!;
  assert.equal(pill.getAttribute("href"), "/organisation/ravel");
  assert.equal(pill.getAttribute("aria-label"), "Voir Ravel : sa page");
  (find("[data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["ravel"]]);
});

test("named, it is a pill with the posts as its title, and still has its action", async () => {
  const { find } = await mount(RecruitPill, { recruit: recruit({ on_duty: true }), named: true });
  const pill = find("[data-test=board-recruit-pill]")!;
  assert.equal(pill.className, "recruit-pill");
  assert.equal(pill.getAttribute("title"), "Board Master, Review");
  assert.equal(pill.getAttribute("data-duty"), "true");
  assert.equal(find("[data-test=talk-button]")!.getAttribute("aria-label"), "Converser avec Ravel");
});
