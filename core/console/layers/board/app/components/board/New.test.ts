import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import New from "./New.vue";

const props = (more = {}) => ({
  busy: false, error: "", ready: false, open: true, form: { name: "", brief: "", repository: "", clone: "" }, ...more,
});

test("the form asks for a name, never an id: the system emits it", async () => {
  const { find } = await mount(New, props());
  assert.ok(find("[data-label=Nom]"));
  assert.ok(find("[data-test=new-board-name]"));
  assert.equal(find("[data-test=new-board-id]"), null);
  assert.equal(find("[data-label=Id]"), null);
  assert.match(find("[data-label=Nom]")!.getAttribute("help")!, /émis par Debussy/);
});
