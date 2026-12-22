import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import WaitPill from "./WaitPill.vue";

const up = (id: number, tone: string, label = "À valider") => ({ id, title: "t", state: "validation", label, archived: false, tone, still: [], waited: tone !== "arrived", by_director: false });

test("641:C9 the header names the first card still waited for and how many more, and asks for the panel", async () => {
  let asked = 0;
  const { find } = await mount(WaitPill, { blockers: [up(609, "director"), up(610, "working", "Construction"), up(605, "arrived", "Intégrée")], onOpen: () => asked++ });
  const pill = find("button") as HTMLButtonElement;
  assert.equal(pill.textContent!.replace(/\s+/g, " ").trim(), "609 +1");
  assert.equal(pill.getAttribute("data-tone"), "director");
  assert.equal(pill.title, "Attend 609 (À valider), 610 (Construction)");
  pill.click();
  assert.equal(asked, 1);
});

test("641:C9 nothing still waited for, no pill", async () => {
  const { find } = await mount(WaitPill, { blockers: [up(605, "arrived")] });
  assert.equal(find("button"), null);
});
