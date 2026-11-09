import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import New from "./New.vue";

const props = (more = {}) => ({
  busy: false, error: "", ready: false, open: true, form: { id: "", name: "", brief: "", repository: "", clone: "" }, ...more,
});

test("the id's field says, and holds, at most what the gateway says", async () => {
  const { find } = await mount(New, props({ idMax: 40 }));
  assert.match(find("[data-label=Id]")!.getAttribute("help")!, /\(40 au plus\)/);
  assert.equal(find("[data-test=new-board-id]")!.getAttribute("maxlength"), "40");
});

test("with no limit known, the id's field says none", async () => {
  const { find } = await mount(New, props());
  assert.doesNotMatch(find("[data-label=Id]")!.getAttribute("help")!, /au plus/);
  assert.equal(find("[data-test=new-board-id]")!.getAttribute("maxlength"), null);
});
