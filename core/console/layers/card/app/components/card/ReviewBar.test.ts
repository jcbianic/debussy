import { test } from "node:test";
import { h } from "vue";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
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

test("459 on both pages the review's bar asks the rail for the review's section (asideShow), and writes no rail state by hand", () => {
  // each page names the review's fold it has: the card's rail (CardRail), the artifact page's own
  for (const [page, fold, declared] of [["../../pages/cards/[id]/index.vue", "card-rail-feedback", "../../components/card/Rail.vue"], ["../../pages/cards/[id]/artifacts/[type]/[n].vue", "card-artifact-feedback", "../../pages/cards/[id]/artifacts/[type]/[n].vue"]] as const) {
    const source = readFileSync(new URL(page, import.meta.url), "utf8");
    assert.match(source, new RegExp(`<CardReviewBar [^>]*@open="asideShow\\(aside, '${fold}'\\)"`), page);
    assert.match(readFileSync(new URL(declared, import.meta.url), "utf8"), new RegExp(`name="${fold}"`), `${fold} is a fold of the rail`);
    assert.doesNotMatch(source, /aside\.open\.value = true/, page);
  }
});
