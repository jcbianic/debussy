import { test } from "node:test";
import { h } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ReviewBar from "./ReviewBar.vue";

const finish = () => h("button", { "data-test": "finish" }, "Terminer");

test("415:C10 the bar is there only once an item waits, and says how many", async () => {
  const none = await mount(ReviewBar, { count: 0 });
  assert.equal(none.find("[data-test=review-bar]"), null);
  const some = await mount(ReviewBar, { count: 3 }, { default: finish });
  assert.match(some.find("[data-test=review-bar]")!.textContent!, /3 en attente/);
  assert.equal(some.find("[data-test=review-bar] [data-test=finish]")!.textContent, "Terminer");
});

test("415:C10 « n en attente » asks for the rail's review", async () => {
  const { find, emitted } = await mount(ReviewBar, { count: 2 });
  (find("[data-test=review-bar-open]") as HTMLElement).click();
  assert.equal(emitted.open!.length, 1);
});
